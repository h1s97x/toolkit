# 架构与依赖关系

> 返回 [Code Wiki 索引](./README.md) · 上一节 [项目总览](./00-overview.md)

## 1. Monorepo 架构

Toolkit 采用 **pnpm workspace monorepo**：

```yaml
# pnpm-workspace.yaml
packages:
  - 'packages/*'
```

- 根 `package.json` 为 **private**（`"private": true`，version `0.0.0`），不发布；
- 每个 `packages/<name>` 是独立可发布的 npm 包；
- 包间依赖使用 `workspace:*`，由 pnpm 建立符号链接，本地开发即改即生效；
- 根提供统一的工程化脚本（构建/测试/lint/type-check/release），对所有子包递归执行。

### 目录结构

```
toolkit/
├── .changeset/               # Changesets 配置（版本与发布管理）
│   └── config.json
├── .cnb.yml                  # CNB 流水线：质量门禁 / GitHub 同步 / npm 制品库发布
├── docs/wiki/                # 本 Code Wiki 文档
├── packages/                 # 所有子包
│   ├── errors/               # Core
│   ├── result/               # Core
│   ├── logger/               # Base
│   ├── token-bucket/         # Base
│   ├── request-queue/        # Tool
│   ├── retry/                # Tool
│   ├── api-client/           # Business
│   └── react-hooks/          # Business
├── eslint.config.mjs         # ESLint 9 Flat Config
├── package.json              # 根脚本与共享 devDependencies
├── pnpm-workspace.yaml
├── tsconfig.json             # 共享 TS 编译基线
├── vitest.config.ts          # 根覆盖率配置
└── pnpm-lock.yaml
```

### 单个子包的标准结构

```
packages/<name>/
├── build.config.ts     # unbuild 构建配置（entries / declaration / emitCJS）
├── package.json        # 包元信息、exports 映射、scripts
├── tsconfig.json       # extends ../../tsconfig.json
├── vitest.config.ts    # 子包测试配置（环境 node / jsdom）
├── README.md           # 面向使用者的包文档
├── CHANGELOG.md        # Changesets 自动生成
├── LICENSE             # MIT
├── src/                # 源码（唯一入口 index.ts）
└── test/               # vitest 测试
```

## 2. 依赖关系全图

### 2.1 运行时依赖（dependencies）

```
@h1s97x/errors          ── 无依赖
@h1s97x/result          ── 无依赖
@h1s97x/token-bucket    ── 无依赖

@h1s97x/logger          ──▶ errors
@h1s97x/request-queue   ──▶ token-bucket, errors
@h1s97x/retry           ──▶ result
@h1s97x/api-client      ──▶ errors, logger
@h1s97x/react-hooks     ──▶ errors, logger
```

以 `packages/logger/package.json` 为例：

```json
{
  "dependencies": {
    "@h1s97x/errors": "workspace:*"
  }
}
```

发布时 Changesets 会把 `workspace:*` 替换为发布版本号（`updateInternalDependencies: "patch"`）。

### 2.2 外部 peer 依赖

| 包                    | peerDependencies | 用途                            | 开发版本        |
| --------------------- | ---------------- | ------------------------------- | --------------- |
| `@h1s97x/api-client`  | `next >= 14`     | `next/server` 的 `NextResponse` | `next ^16.0.0`  |
| `@h1s97x/react-hooks` | `react >= 18`    | React Hooks 运行时              | `react ^19.0.0` |

> 采用 peerDependency 可避免宿主应用出现多份 `next` / `react` 实例。

### 2.3 依赖分层约束（不可违反）

```
Layer 0 (Core)     : errors, result
Layer 1 (Base)     : logger, token-bucket        ← 只能依赖 Layer 0
Layer 2 (Tool)     : request-queue, retry        ← 只能依赖 Layer 0/1
Layer 3 (Business) : api-client, react-hooks     ← 只能依赖 Layer 0/1/2
```

**约束**：依赖只能自上而下单向流动，禁止循环依赖；Core 层必须保持零依赖，
以保证任何项目都能零成本引入。

## 3. 数据流与协作模式

各包在调用链上承担的职责：

```
                    用户请求
                       │
        ┌──────────────▼──────────────┐
        │   react-hooks / api-client  │  发起请求、管理 loading/error 状态
        └──────────────┬──────────────┘
                       │
        ┌──────────────▼──────────────┐
        │      request-queue          │  并发控制：FIFO 排队 + 令牌桶限流
        └──────────────┬──────────────┘
                       │
        ┌──────────────▼──────────────┐
        │          retry              │  失败重试：退避 + 抖动
        └──────────────┬──────────────┘
                       │
        ┌──────────────▼──────────────┐
        │          logger             │  结构化日志（携带 error 上下文）
        └──────────────┬──────────────┘
                       │
        ┌──────────────▼──────────────┐
        │          errors             │  错误归一化 / 序列化 / 脱敏 / HTTP 状态映射
        └─────────────────────────────┘

                   result / token-bucket
    作为底层「类型/算法」能力，被 retry / request-queue 直接复用
```

## 4. 跨包协作的具体体现

### 4.1 logger ← errors

`LoggerImpl` 使用 `errors` 提供的 `ConfigurationError`（非法 level）、
`isBaseError` / `serializeError`（Error 对象归一化）与 `toBaseError`（transport 异常兜底）：

```ts
// packages/logger/src/logger.ts
import { ConfigurationError, isBaseError, serializeError, toBaseError } from '@h1s97x/errors';
```

### 4.2 request-queue ← token-bucket + errors

队列用 `TokenBucketRateLimiter` 做令牌获取，用 `RateLimitError` 表达
`QUEUE_FULL` / `QUEUE_TIMEOUT` / `QUEUE_EVICTED` / `QUEUE_CLEARED` 等业务语义错误：

```ts
// packages/request-queue/src/request-queue.ts
import { TokenBucketRateLimiter } from '@h1s97x/token-bucket';
import { RateLimitError } from '@h1s97x/errors';
```

### 4.3 retry ← result

`retry` 的 `RetryOptions.shouldRetry` 可直接消费 `Result` 语义；
`with-result.ts` 提供 `retryResult` / `retryResultSync`，
把「抛异常」的重试转换为「返回 `Result<T, E>`」的范式：

```ts
// packages/retry/src/with-result.ts
import { ok, err, type Result } from '@h1s97x/result';
```

### 4.4 api-client / react-hooks ← errors + logger

`api-client` 的 `ApiError` **继承** `ExternalServiceError`，实现向后兼容；
同时内置 `createLogger({ name: 'api-client' })` 记录请求开始/完成/超时/失败：

```ts
// packages/api-client/src/client.ts
export class ApiError extends ExternalServiceError {
  /* ... */
}
const logger = createLogger({ name: 'api-client' });
```

`react-hooks` 的 `useApiFetch` 用 `toBaseError` 归一化异常，
并用 `createLogger({ name: 'react-hooks:useApiFetch' })` 记录失败日志。

## 5. 构建产物与模块解析

每个包的 `exports` 字段都显式声明三条件，确保各种解析策略下都能命中：

```json
{
  "main": "./dist/index.cjs",
  "module": "./dist/index.mjs",
  "types": "./dist/index.d.ts",
  "exports": {
    ".": {
      "import": "./dist/index.mjs",
      "require": "./dist/index.cjs",
      "types": "./dist/index.d.ts"
    }
  },
  "files": ["dist"],
  "sideEffects": false
}
```

`@h1s97x/api-client` 额外提供两个子路径导出（**按平台拆分，避免浏览器包打进 `next/server`**）：

| 子路径                        | 产物              | 面向环境                       |
| ----------------------------- | ----------------- | ------------------------------ |
| `@h1s97x/api-client`          | `dist/index.*`    | 全量（server + client）        |
| `@h1s97x/api-client/response` | `dist/response.*` | 仅服务端（依赖 `next/server`） |
| `@h1s97x/api-client/client`   | `dist/client.*`   | 仅浏览器（fetch / cookie）     |

## 6. 相关文档

- [项目总览](./00-overview.md)
- [模块与分层详解](./02-modules.md)
- [构建、测试与发布](./04-build-and-release.md)
