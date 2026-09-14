# 开发指南与约定

> 返回 [Code Wiki 索引](./README.md) · 上一节 [构建、测试与发布](./04-build-and-release.md)

## 1. 环境准备

```bash
git clone https://cnb.cool/h1s97x/tools/toolkit.git
cd toolkit
corepack enable
pnpm install
```

## 2. 常见开发工作流

### 2.1 修改某个包

```bash
# 开发模式：生成 stub 产物，源码改动即时生效
pnpm --filter @h1s97x/logger dev

# 另开终端：watch 模式跑测试
pnpm --filter @h1s97x/logger test:watch

# 提交前：完整校验
pnpm lint && pnpm type-check && pnpm build && pnpm test
```

> 由于包间通过 `workspace:*` 符号链接关联，**修改底层包后无需重新发布**，
> 上层包会直接读到新源码（配合各包 `dev` stub 或重新 `pnpm build`）。

### 2.2 新增一个包

1. 创建 `packages/<name>/`，复制任一现有包的骨架：
   `package.json`、`build.config.ts`、`tsconfig.json`、`vitest.config.ts`、`README.md`、`LICENSE`；
2. `package.json` 中命名遵循 `@h1s97x/<name>`，初始版本建议 `0.1.0`，
   并设置 `main` / `module` / `types` / `exports` / `files: ["dist"]` / `sideEffects: false`；
3. 依赖下层包时使用 `"@h1s97x/xxx": "workspace:*"`；
4. 新增 `src/index.ts` 作为唯一入口，`test/` 下放置 `*.test.ts`；
5. `pnpm install` 建立链接；
6. 记录变更集：`pnpm changeset`。

### 2.3 依赖分层自检

新增包/新增依赖前，确认未违反分层约束：

```
Core(0) → Base(1) → Tool(2) → Business(3)
```

- ✗ 反例：`errors` 依赖 `logger`（Core 依赖 Base，方向错误且引入循环）
- ✗ 反例：`token-bucket` 依赖 `request-queue`（Base 依赖 Tool）
- ✓ 正例：`api-client` 依赖 `errors` + `logger`（Business 依赖 Core/Base）

## 3. 编码约定

### 3.1 代码风格

| 项         | 约定                       |
| ---------- | -------------------------- |
| 引号       | 单引号                     |
| 分号       | 必须有                     |
| 缩进       | 2 空格                     |
| 尾随逗号   | 多行时必须有               |
| 行宽       | 100                        |
| 未使用参数 | 以 `_` 前缀（ESLint 放行） |
| `any`      | 尽量不用（warn 级别）      |
| 换行符     | LF                         |

### 3.2 TypeScript 约定

- 使用 **type-only import**：`import type { Foo } from './types'`；
- 公开 API 必须有显式返回类型；
- 避免 `enum`，使用字符串字面量联合类型（如 `LogLevel`、`BackoffStrategy`）；
- 内部模块间引用带 `.js` 后缀（`from './result.js'`），保证 ESM 产物路径正确；
- 不使用 Node 专有 API 于 Core/Base 层，保持同构能力。

### 3.3 注释约定

对外 API 使用 JSDoc，含 `@example`：

````ts
/**
 * Convert any error to BaseError
 *
 * @example
 * ```typescript
 * catch (error) {
 *   const baseError = toBaseError(error)
 * }
 * ```
 */
export function toBaseError(
  error: unknown,
  defaultMessage = 'An unknown error occurred',
): BaseError;
````

### 3.4 错误处理约定

- **库内部抛错**：一律使用 `errors` 包的语义化错误类，携带 `code` 与 `context`；
- **库边界**：不吞异常。若必须捕获，需通过 `toBaseError` 归一化后再抛出/记录；
- **用户输入校验**：使用 `ValidationError`；
- **上下文敏感数据**：放入 `context` 交由 `sanitizeContext` 自动脱敏。

### 3.5 日志约定

```ts
const logger = createLogger({ name: '<pkg>:<module>' });

logger.info({ url, method }, 'operation started');
logger.error({ error: toBaseError(err), url }, 'operation failed');
```

- `name` 采用 `<包名>:<模块>` 格式（如 `react-hooks:useApiFetch`）；
- 结构化字段放在第一个参数对象中，可读消息放第二个参数；
- Error 对象传给 `error(obj)` 时会自动序列化，无需手工 `JSON.stringify`。

## 4. 测试约定

- 测试文件放在 `test/` 目录，命名 `*.test.ts`（React Hooks 可用 `.test.tsx`）；
- 使用 `describe` / `it` / `expect`（全局注入，`globals: true`）；
- 需要 DOM 的包在自身 `vitest.config.ts` 中设置 `environment: 'jsdom'`；
- 日志、请求等副作用通过**注入自定义 transport / mock fetch** 的方式断言，
  避免依赖控制台输出；
- 覆盖率门槛 **80%**（lines/functions/branches/statements），PR 增量要求 **90%**。

## 5. 提交与 PR 约定

### 5.1 提交信息（Conventional Commits）

```
feat: 新功能
fix: 修复缺陷
docs: 文档
refactor: 重构
test: 测试
chore: 杂项
ci: 流水线
```

示例（来自本仓库历史）：

```
feat: tag push 时同步版本号并发布 npm 制品库
docs: 更新项目简介
fix: 修正 github-sync 密钥引用并抽取仓库级配置
ci: add CNB pipeline
```

### 5.2 分支命名

```
feat/<topic>
fix/<topic>
docs/<topic>
ci/<topic>
```

### 5.3 PR 要求

- 标题遵循语义化提交格式，**不写括号、不写分支名**；
- 描述区需包含 `Ref: #<ISSUE_ID>` 关联 Issue；
- 必须通过质量门禁（lint / build / type-check / test + 覆盖率）；
- PR 会自动指派处理人 `h1s97x`。

### 5.4 发布前检查清单

- [ ] `pnpm lint` 通过
- [ ] `pnpm type-check` 通过
- [ ] `pnpm build` 通过
- [ ] `pnpm test` 全部通过
- [ ] 覆盖率 ≥ 80%
- [ ] 已执行 `pnpm changeset` 记录变更
- [ ] 相关包的 `README.md` 已同步更新
- [ ] `CHANGELOG.md` 由 `changeset:version` 自动生成，无需手改

## 6. 常见问题（FAQ）

**Q: `pnpm install` 报 only-allow 错误？**
A: 使用了 npm/yarn。改用 pnpm（`corepack enable` 后重试）。

**Q: 修改 `errors` 后 `logger` 读到的还是旧代码？**
A: 上层包解析的是 `dist` 产物。在 `errors` 目录执行 `pnpm build`，
或在两个包中都运行 `pnpm dev`（stub 模式）。

**Q: `type-check` 报 `Error.cause` 不存在？**
A: 该包 `tsconfig.json` 的 `lib` 需包含 `ES2022`。

**Q: 新增 API 后忘记写 changeset 会怎样？**
A: `changeset version` 不会为其升版本，发布时会漏掉该改动。

**Q: 为什么 `api-client` 要拆 `/response` 与 `/client` 子路径？**
A: `response.ts` 依赖 `next/server`（仅服务端可用），`client.ts` 依赖浏览器 `fetch`/`document`。
拆分子路径可避免纯前端构建被动引入 `next/server`。

**Q: 为什么要 `sideEffects: false`？**
A: 让打包器可以安全 tree-shaking，剔除未使用的导出。

## 7. 已知设计取舍

| 取舍                                                 | 说明                                                                    |
| ---------------------------------------------------- | ----------------------------------------------------------------------- |
| `retrySync` 忙等待                                   | 同步场景无更好的休眠手段，注释已明确建议优先使用异步版本                |
| `useDebouncedFilters` 的 `debounceKeys` 必须稳定引用 | 存入 `useRef` 后不再随渲染变化，避免每次渲染重置 timer                  |
| `useApiFetch` 失败时返回 `null` 而非抛错             | 便于 UI 直接消费 `error` 状态；需要抛出语义时可改用 `api-client`        |
| `TokenBucketRateLimiter.acquire` 超时抛普通 `Error`  | 保持核心包对 `errors` 的零依赖                                          |
| `request-queue` 每实例一个 cleanup 定时器            | 长时间运行需显式 `destroy()`，否则定时器不会释放                        |
| `errors.toJSON()` 依据 `process.env.NODE_ENV`        | 浏览器环境无 `process` 时该判断为 `undefined`，等价于非生产，行为偏宽松 |

## 相关文档

- [项目总览](./00-overview.md)
- [架构与依赖关系](./01-architecture.md)
- [构建、测试与发布](./04-build-and-release.md)
