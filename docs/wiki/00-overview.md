# 项目总览

> 返回 [Code Wiki 索引](./README.md)

## 1. 项目定位

**Toolkit** 是一套面向产品组的**共享基础设施包集合（shared infrastructure monorepo）**，
目标是消除重复代码与技术债：把错误处理、日志、限流、重试、API 交互、React Hooks
等横切能力沉淀为**可独立复用、可独立发布**的 TypeScript 包。

- 仓库：`h1s97x/tools/toolkit`
- 包名前缀：`@h1s97x/*`
- 语言：TypeScript 5.x（`strict: true`）
- 运行时目标：Node.js ≥ 18 / 浏览器（同构）/ Next.js / React ≥ 18
- 许可证：MIT

## 2. 核心设计理念

### 2.1 分层架构（core → base → tool → business）

所有包按依赖方向严格分层，**层内可并列，层间单向依赖**，不允许反向依赖：

| 层                  | 包                          | 说明                                   |
| ------------------- | --------------------------- | -------------------------------------- |
| **Core 核心层**     | `errors`、`result`          | 零业务假设的基础抽象，其它层的公共地基 |
| **Base 基础层**     | `logger`、`token-bucket`    | 通用基础设施能力，仅依赖 Core          |
| **Tool 工具层**     | `request-queue`、`retry`    | 由基础能力组合而成的可复用工具         |
| **Business 业务层** | `api-client`、`react-hooks` | 面向 Next.js / React 的业务组件        |

### 2.2 依赖倒置：核心包零运行时依赖

- `@h1s97x/errors`、`@h1s97x/result`、`@h1s97x/token-bucket` **没有任何运行时依赖**；
- 上层包通过 `workspace:*` 协议引用下层包，发布时由 Changesets 自动重写为具体版本号。

### 2.3 同构（Isomorphic）优先

`logger`、`token-bucket`、`request-queue`、`result` 均避免直接引用 Node 专有 API，
可在 Node 与浏览器中运行；仅在 `api-client`（`next/server` + `document.cookie`）
与 `react-hooks`（React / `window`）中引入了平台相关的 peerDependency。

### 2.4 双产物输出

每个包都通过 `unbuild` 输出 **ESM（`.mjs`）+ CJS（`.cjs`）+ 类型声明（`.d.ts`）**，
并在 `package.json` 的 `exports` 中声明 `import` / `require` / `types` 三个条件，
保证在 Node、Bundler、Next.js 各种模块解析策略下都能正确指向。

## 3. 包清单

| 包                                                                | 版本  | 层       | 一句话职责                                                   |
| ----------------------------------------------------------------- | ----- | -------- | ------------------------------------------------------------ |
| [`@h1s97x/errors`](../../packages/errors/README.md)               | 0.2.0 | Core     | 统一错误层次：`BaseError` + 语义化错误子类 + 序列化/脱敏工具 |
| [`@h1s97x/result`](../../packages/result/README.md)               | 0.1.1 | Core     | 函数式错误处理：`Result<T,E>` / `Option<T>` / `AsyncResult`  |
| [`@h1s97x/logger`](../../packages/logger/README.md)               | 0.1.1 | Base     | 同构结构化 JSON 日志：子 logger、可插拔 transport、字段脱敏  |
| [`@h1s97x/token-bucket`](../../packages/token-bucket/README.md)   | 0.1.1 | Base     | 令牌桶限流器，支持突发容量、异步等待、超时                   |
| [`@h1s97x/request-queue`](../../packages/request-queue/README.md) | 0.1.2 | Tool     | FIFO 请求队列 + 限流 + 超时淘汰 + 统计                       |
| [`@h1s97x/retry`](../../packages/retry/README.md)                 | 0.1.1 | Tool     | 类型安全重试：固定/线性/指数退避 + 三种抖动策略              |
| [`@h1s97x/api-client`](../../packages/api-client/README.md)       | 0.1.2 | Business | Next.js 统一响应构建器（服务端）+ HTTP 客户端（浏览器）      |
| [`@h1s97x/react-hooks`](../../packages/react-hooks/README.md)     | 0.1.2 | Business | 生产级 React Hooks：防抖、异步状态、移动端检测、API 请求     |
| [`@h1s97x/data-sdk`](../../packages/data-sdk/README.md)           | 0.1.0 | Business | 数据 SDK 共享基线：治理重试策略、错误模型、幂等、MCP 工具生成（另有 Python 子包 `python/data_sdk_kit` 与 `contract/governance.json`，见 [data-sdk 文档](../data-sdk/README.md)） |

## 4. 整体架构图

```
                         ┌──────────────────────────────────────────┐
                         │           Business 业务层                 │
                         │  @h1s97x/api-client  @h1s97x/react-hooks  │
                         │   (Next.js server)     (React client)     │
                         └───────────────┬──────────────────────────┘
                                         │
                         ┌───────────────▼──────────────────────────┐
                         │             Tool 工具层                   │
                         │ @h1s97x/request-queue   @h1s97x/retry     │
                         └──────┬──────────────────────┬────────────┘
                                │                      │
                         ┌──────▼──────┐        ┌──────▼──────┐
                         │  Base 基础层 │        │  Base 基础层 │
                         │token-bucket │        │   logger    │
                         └──────┬──────┘        └──────┬──────┘
                                │                      │
                         ┌──────▼──────────────────────▼──────┐
                         │            Core 核心层              │
                         │   @h1s97x/errors   @h1s97x/result   │
                         │        (零运行时依赖)                │
                         └────────────────────────────────────┘
```

## 5. 典型组合用法

业务代码通常按「请求 → 限流排队 → 重试 → 日志 → 错误归一化」串联各包：

```ts
import { createLogger } from '@h1s97x/logger';
import { getRequestQueue } from '@h1s97x/request-queue';
import { retry } from '@h1s97x/retry';
import { toBaseError } from '@h1s97x/errors';

const logger = createLogger({ name: 'order-service', redact: ['token'] });
const queue = getRequestQueue();

const data = await queue
  .enqueue(() =>
    retry(() => fetch('https://api.example.com/orders').then((r) => r.json()), {
      maxAttempts: 3,
      backoff: 'exponential',
      jitter: 'full',
      onRetry: (err, attempt, delay) => logger.warn({ attempt, delay }, 'retrying'),
    }),
  )
  .catch((err) => {
    logger.error(toBaseError(err), 'order fetch failed');
    throw toBaseError(err);
  });
```

## 6. 相关文档

- [架构与依赖关系](./01-architecture.md)
- [模块与分层详解](./02-modules.md)
- [关键类与函数速查](./03-api-reference.md)
- [构建、测试与发布](./04-build-and-release.md)
- [开发指南与约定](./05-development.md)
