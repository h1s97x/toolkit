# 模块与分层详解

> 返回 [Code Wiki 索引](./README.md) · 上一节 [架构与依赖关系](./01-architecture.md)

本文按层自下而上说明每个包的**职责、内部模块拆分与关键设计点**。

---

## Core 核心层

### 1. `@h1s97x/errors` — 统一错误体系

**版本** 0.2.0 ｜ **依赖** 无 ｜ **入口** `src/index.ts`

#### 职责

为整个产品组提供统一的错误抽象：一处定义、全局可识别、可安全序列化到 API 响应与日志。

#### 模块拆分

| 文件                | 职责                                                                      |
| ------------------- | ------------------------------------------------------------------------- |
| `src/base-error.ts` | `BaseError` 基类：原型链修复、堆栈保持、cause 链、`toJSON()`、脱敏        |
| `src/errors.ts`     | 11 个语义化错误子类，预设 `code` / `statusCode` / `severity`              |
| `src/types.ts`      | `ErrorSeverity` / `ErrorContext` / `SerializedError` / `BaseErrorOptions` |
| `src/utils.ts`      | 6 个工具函数：判定、归一化、序列化、包装、类型判断、cause 链提取          |
| `src/index.ts`      | 统一导出                                                                  |

#### 关键设计点

1. **原型链修复**：`Object.setPrototypeOf(this, new.target.prototype)` 保证
   继承 `Error` 后 `instanceof` 依然成立（TS 编译到 ES5 时的经典坑）。
2. **`name` 自动取类名**：`this.name = new.target.name`，无需子类重复声明。
3. **ES2022 cause 链**：`options.cause` 非 Error 时包装为 `new Error(String(cause))`，
   保证 `cause` 始终是 Error 实例。
4. **RFC 7807 序列化**：`toJSON()` 输出 `code / message / statusCode / severity / details / cause / stack`；
   生产环境（`NODE_ENV === 'production'`）默认隐藏 `stack` 与 `details`。
5. **敏感字段脱敏**：`sanitizeContext()` 对 key 命中
   `password | token | secret | apikey | authorization`（大小写不敏感、子串匹配）的字段替换为 `'***'`。

#### 语义化错误类

| 类                        | `code` 默认值             | HTTP | severity  |
| ------------------------- | ------------------------- | ---- | --------- |
| `ValidationError`         | `VALIDATION_ERROR`        | 400  | warn      |
| `AuthenticationError`     | `AUTHENTICATION_ERROR`    | 401  | warn      |
| `AuthorizationError`      | `AUTHORIZATION_ERROR`     | 403  | warn      |
| `NotFoundError`           | `NOT_FOUND`               | 404  | info      |
| `ConflictError`           | `CONFLICT`                | 409  | warn      |
| `BusinessRuleError`       | `BUSINESS_RULE_VIOLATION` | 422  | warn      |
| `RateLimitError`          | `RATE_LIMIT_EXCEEDED`     | 429  | warn      |
| `ExternalServiceError`    | `EXTERNAL_SERVICE_ERROR`  | 502  | error     |
| `ConfigurationError`      | `CONFIGURATION_ERROR`     | 500  | **fatal** |
| `DatabaseError`           | `DATABASE_ERROR`          | 500  | error     |
| `ServiceUnavailableError` | `SERVICE_UNAVAILABLE`     | 503  | error     |

> 所有子类的构造参数均为 `Partial<BaseErrorOptions>`，传入的 `code` 等字段可覆盖默认值。
> `RateLimitError` 额外携带 `retryAfter?: number`；`ExternalServiceError` 额外携带 `service?: string`。

---

### 2. `@h1s97x/result` — 函数式错误处理

**版本** 0.1.1 ｜ **依赖** 无 ｜ **入口** `src/index.ts`

#### 职责

用类型系统编码「成功/失败」与「有值/无值」，把运行时异常变成编译期可穷尽的返回值，
避免 `try/catch` 与 `null` 检查散落各处。

#### 模块拆分

| 文件                 | 职责                                                                                  |
| -------------------- | ------------------------------------------------------------------------------------- |
| `src/result.ts`      | `Ok` / `Err` 类、`Result<T,E>` 类型、`ok` / `err` / `trySync` / `tryAsync`            |
| `src/option.ts`      | `Some` / `None` 类、`Option<T>` 类型、`some` / `none` / `fromNullable` / `fromResult` |
| `src/async.ts`       | `AsyncResult` / `AsyncOption` 包装器与工厂函数                                        |
| `src/combinators.ts` | 组合子：`combine` / `combineOptions` / `collectOk` / `collectErr` / `partition`       |
| `src/index.ts`       | 统一导出                                                                              |

#### 关键设计点

1. **判别联合 + 类型谓词**：`Result<T,E> = Ok<T,E> | Err<T,E>`，
   `isOk(): this is Ok<T,E>` 让 `if (r.isOk())` 之后自动收窄类型。
2. **方法在类上而非自由函数**：链式风格 `r.map(...).flatMap(...).unwrapOr(...)`。
3. **`Err` 上 `map` 短路**：`Err.map` 直接返回自身错误，`Err.flatMap` 不执行回调，
   形成「错误传播」语义。
4. **`unwrap()` 抛错 vs `unwrapOr` 兜底**：显式区分「必须成功」与「允许默认值」两种意图。
5. **Async 版本**：`AsyncResult.flatMap` 会识别回调返回的是 `AsyncResult` 还是裸 `Promise`，
   避免嵌套 `Promise<Result<...>>`。
6. **`fromNullable` 类型优化**：返回 `Option<NonNullable<T>>`，自动剔除 `null | undefined`。

#### 典型用法

```ts
import { ok, err, tryAsync, combine, partition } from '@h1s97x/result';

const parsed = trySync(() => JSON.parse(raw)); // Result<any, Error>
const user = await tryAsync(() => fetchUser(id)); // Result<User, Error>

const r = combine(ok(1), ok('a')); // Ok<[number, string]>
const [oks, errs] = partition(results); // 批量分流
```

---

## Base 基础层

### 3. `@h1s97x/logger` — 同构结构化日志

**版本** 0.1.1 ｜ **依赖** `@h1s97x/errors`

#### 职责

输出机器可读的 **JSON 结构化日志**，支持子 logger 继承上下文、自定义 transport、
字段级 serializer 与脱敏，且在 Node 与浏览器中行为一致。

#### 模块拆分

| 文件                        | 职责                                                                                      |
| --------------------------- | ----------------------------------------------------------------------------------------- |
| `src/types.ts`              | `LogLevel` / `LOG_LEVEL_NUMBERS` / `Transport` / `LogObject` / `LoggerOptions` / `Logger` |
| `src/logger.ts`             | `LoggerImpl` 实现：level 过滤、序列化、redact、组装、分发 transport                       |
| `src/levels.ts`             | `isLevelEnabled` / `isValidLevel` / `LOG_LEVELS`                                          |
| `src/serializers/err.ts`    | `errSerializer`：递归提取 `name/message/stack/cause` 与自定义字段                         |
| `src/transports/console.ts` | `createConsoleTransport`：按 level 映射到 `console.debug/log/info/warn/error`             |
| `src/transports/types.ts`   | `Transport` 类型转发                                                                      |
| `src/utils/env.ts`          | `isBrowser` / `isNode` 环境探测                                                           |
| `src/utils/format.ts`       | `formatLogObject`（循环引用兜底）/ `timestamp`（ISO 8601）                                |
| `src/utils/redact.ts`       | `redact`：`structuredClone` 深拷贝后按 dot-path 替换为 `[Redacted]`                       |
| `src/index.ts`              | `createLogger` 工厂 + `stdSerializers` + 类型导出                                         |

#### 日志级别（对齐 pino / syslog）

| 级别    | 数值           |
| ------- | -------------- |
| `trace` | 10             |
| `debug` | 20             |
| `info`  | 30（默认阈值） |
| `warn`  | 40             |
| `error` | 50             |
| `fatal` | 60             |

#### 关键设计点

1. **日志对象组装顺序（后者覆盖前者）**：
   `{ level, time, msg }` → `base` → `bindings`(child) → 调用参数 `obj` → `mixin()`；
   最后若配置了 `name` 则写入 `name` 字段。
2. **Error 特殊处理**：`_log` 中识别三类入参 ——
   `BaseError`（保留实例到 `err` 字段并展开 `serializeError()` 的 code/statusCode/severity）、
   普通 `Error`（仅保留实例）、普通对象（原样合并）。
3. **Serializer 按 key 匹配**：`serializers: { err: stdSerializers.err }` 对 `err` 字段生效；
   未注册 serializer 的 key 原样传递。
4. **Redact 使用 dot-path**：`redact: ['password', 'user.token']`，
   基于 `structuredClone` 深拷贝，**不污染原始对象**；缺失路径静默跳过。
5. **Transport 容错**：单个 transport 抛错不影响其它 transport，
   若实现了 `onError` 会被回调（错误经 `toBaseError` 归一化）。
6. **无效 level 立即报错**：构造时用 `isValidLevel` 校验，非法值抛
   `ConfigurationError`（code `LOG_INVALID_LEVEL`，context 内含 `provided` 与 `valid` 列表）。
7. **`child()` 复制配置 + 合并 bindings**：共享 transports 数组，bindings 浅合并，
   实现「一次配置、多模块打标」。

#### 典型用法

```ts
import { createLogger, stdSerializers } from '@h1s97x/logger';

const logger = createLogger({
  name: 'my-app',
  level: 'info',
  base: { env: process.env.NODE_ENV },
  redact: ['password', 'user.token'],
  serializers: { err: stdSerializers.err },
  mixin: () => ({ traceId: getTraceId() }),
});

logger.info({ userId: 'u1' }, 'user login');
logger.error(new Error('boom'), 'operation failed');

const reqLogger = logger.child({ requestId: 'r-123' });
```

---

### 4. `@h1s97x/token-bucket` — 令牌桶限流器

**版本** 0.1.1 ｜ **依赖** 无

#### 职责

以令牌桶算法实现限流：允许**突发流量**（桶容量）并按**恒定速率**补充令牌。
Node 与浏览器通用。

#### 模块拆分

| 文件                  | 职责                                                                    |
| --------------------- | ----------------------------------------------------------------------- |
| `src/token-bucket.ts` | `TokenBucketRateLimiter` 类 + `RateLimiterConfig` / `TokenBucketStatus` |
| `src/index.ts`        | 导出                                                                    |

#### 关键设计点

1. **惰性补充（lazy refill）**：不依赖定时器，每次操作时按
   `elapsed = (now - lastRefillTime) / 1000` 计算应补令牌数 `elapsed * refillRate`；
   只有累计 `>= 1` 个令牌时才写回并更新 `lastRefillTime`，避免浮点误差累积。
2. **容量上限**：`tokens = Math.min(capacity, tokens + tokensToAdd)`，桶不会溢出。
3. **`tryAcquire()` 非阻塞**：立即返回 boolean，适合「拿到就跑、拿不到就退」的场景。
4. **`acquire(timeoutMs)` 异步阻塞**：内部用 `setTimeout` 自轮询，
   步长为 `Math.min(timeToNextToken, 100)`（避免空转，同时保证 100ms 内响应配置变化）；
   超时 reject `Error('TIMEOUT: Token acquisition timed out')`。
5. **`updateConfig(refillRate, capacity?)` 热更新**：下调容量时
   `tokens = Math.min(tokens, capacity)`，保证不变量成立。
6. **`getStatus()`**：返回 `availableTokens`（向下取整）、`capacity`、`timeToNextToken`。

---

## Tool 工具层

### 5. `@h1s97x/request-queue` — FIFO 请求队列

**版本** 0.1.2 ｜ **依赖** `@h1s97x/token-bucket`、`@h1s97x/errors`

#### 职责

在限流器之上提供**任务队列**：保证 FIFO 公平性、限制队列长度、对等待过久的任务做超时淘汰，
并输出可观测的统计指标。

#### 模块拆分

| 文件                   | 职责                                                                           |
| ---------------------- | ------------------------------------------------------------------------------ |
| `src/request-queue.ts` | `RequestQueueManager` / `getRequestQueue` 单例 + `QueueOptions` / `QueueStats` |
| `src/index.ts`         | 导出                                                                           |

#### 默认配置

```ts
const DEFAULT_OPTIONS: QueueOptions = {
  maxSize: 100, // 队列最大长度
  maxWaitTime: 60000, // 单任务最长等待 60s
  bucketCapacity: 20, // 令牌桶突发容量
  requestsPerSecond: 10, // 令牌补充速率
};
```

#### 关键设计点

1. **FIFO 公平性**：内部 `queue: QueuedJob[]`，`enqueue` 入队尾、`processQueue` 取队头。
2. **任务 ID 唯一**：`job_${Date.now()}_${++idCounter}`，用于超时后精确摘除。
3. **双重超时保护**：
   - `enqueue` 时 `setTimeout(waitTimeout)` 到点后从队列摘除并 reject `QUEUE_TIMEOUT`；
   - 每 **10s** 的 `cleanup()` 定时器扫描 `now - createdAt > maxWaitTime` 的陈旧任务，
     reject `QUEUE_EVICTED`（覆盖任务被取出执行但因故未走完超时回调的情况）。
4. **背压拒绝**：队列长度 `>= maxSize` 时立即抛 `RateLimitError`（code `QUEUE_FULL`）。
5. **令牌获取重试**：`processQueue` 中 `tryAcquire()` 失败会 `await 50ms` 后继续循环，
   而非忙等。
6. **串行执行**：`await job.task()` 逐个执行，天然限制并发；完成后更新
   `completed` / `failed` / `processing` 计数。
7. **统计指标 `QueueStats`**：`waiting / processing / completed / failed / timeout /
avgWaitTime / maxQueueLength / totalProcessed / currentTokenBucket`，
   其中 `avgWaitTime` 与 `currentTokenBucket` 为**实时计算**而非累加值。
8. **容量预估 `canEnqueue()`**：返回 `{ allowed, reason?, estimatedWait? }`，
   在估算等待超过 `maxWaitTime` 时提前拒绝，避免无效排队。
9. **资源释放 `destroy()`**：清理 `cleanupInterval` 并 reject 所有等待任务，
   防止测试或热更新场景下泄漏定时器。
10. **单例工厂 `getRequestQueue()`**：进程内共享一个队列，便于全局统一限流。

#### 错误码一览

| code            | 触发场景                     |
| --------------- | ---------------------------- |
| `QUEUE_FULL`    | 入队时队列已达 `maxSize`     |
| `QUEUE_TIMEOUT` | 单任务等待超过 `waitTimeout` |
| `QUEUE_EVICTED` | 周期性 cleanup 淘汰陈旧任务  |
| `QUEUE_CLEARED` | 调用 `clear()` 清空队列      |

---

### 6. `@h1s97x/retry` — 类型安全重试

**版本** 0.1.1 ｜ **依赖** `@h1s97x/result`

#### 职责

为不稳定的异步/同步操作提供统一重试策略，支持三种退避、三种抖动与自定义重试判定。

#### 模块拆分

| 文件                 | 职责                                                                            |
| -------------------- | ------------------------------------------------------------------------------- |
| `src/retry.ts`       | `retry` / `retrySync` / `createRetryer` + `calculateDelay` / `applyJitter`      |
| `src/types.ts`       | `RetryOptions` / `BackoffStrategy` / `JitterStrategy` / `DEFAULT_RETRY_OPTIONS` |
| `src/with-result.ts` | `retryResult` / `retryResultSync` / `withRetry` / `withRetrySync`               |
| `src/index.ts`       | 导出                                                                            |

#### 默认配置

```ts
const DEFAULT_RETRY_OPTIONS = {
  maxAttempts: 3, // 最多重试 3 次（总计 4 次尝试）
  baseDelay: 100, // 基础延迟 100ms
  maxDelay: 30000, // 延迟上限 30s
  backoff: 'exponential', // 指数退避
  jitter: 'full', // 全抖动
  shouldRetry: () => true,
  onRetry: () => {},
};
```

#### 退避算法

| 策略          | 公式                          |
| ------------- | ----------------------------- |
| `fixed`       | `baseDelay`                   |
| `linear`      | `baseDelay * attempt`         |
| `exponential` | `baseDelay * 2^(attempt - 1)` |

最终延迟统一 `Math.min(delay, maxDelay)` 截断。

#### 抖动算法

| 策略    | 公式                           | 效果                       |
| ------- | ------------------------------ | -------------------------- |
| `none`  | `delay`                        | 无抖动，可能造成惊群       |
| `full`  | `random(0, delay)`             | 完全随机，打散最彻底       |
| `equal` | `delay/2 + random(0, delay/2)` | 保留一半下限，延迟更可预期 |

#### 关键设计点

1. **循环次数为 `maxAttempts + 1`**：语义上 `maxAttempts` 是「重试次数」，首次调用不计入。
2. **`shouldRetry(error, attempt)` 短路**：返回 `false` 立即抛出，不做无谓等待
   ——用于「4xx 不重试、5xx 才重试」这类判定。
3. **`onRetry(error, attempt, delay)` 回调**：在等待前触发，便于打点与日志。
4. **`retrySync` 显式标注为忙等待**：内部用 `while (Date.now() - start < delay)` 阻塞，
   文档与注释均建议优先使用异步版本。
5. **`createRetryer(defaults)`**：预置默认参数，调用时用 overrides 覆盖，
   适合为「同一个第三方服务」建立一个专用 retryer。
6. **Result 集成**：`retryResult` 内部捕获异常并返回 `Result<T, E>`，
   与 `@h1s97x/result` 范式统一。
7. **装饰器式包装**：`withRetry(fn, opts)` / `withRetrySync(fn, opts)`
   保留原函数签名 `(...args: TArgs) => TReturn`，可直接替换原函数引用。

---

## Business 业务层

### 7. `@h1s97x/api-client` — Next.js API 工具

**版本** 0.1.2 ｜ **依赖** `@h1s97x/errors`、`@h1s97x/logger` ｜ **peer** `next >= 14`

#### 职责

统一前后端的 API 契约：

- **服务端**（`response.ts`）：统一响应体构建器，保证所有 Route Handler 返回结构一致；
- **浏览器**（`client.ts`）：类型安全的 `fetch` 封装，自动处理 token、超时、新旧响应格式。

#### 模块拆分

| 文件              | 职责                                                                        |
| ----------------- | --------------------------------------------------------------------------- |
| `src/response.ts` | `ApiResponse` 静态类 + `ApiErrors` 预设 + `errorResponse` / `handleDbError` |
| `src/client.ts`   | `apiGet/Post/Put/Patch/Delete`、`buildUrl`、`ApiError`、`api` 便捷导出      |
| `src/index.ts`    | `export * from './response'` + `export * from './client'`                   |

#### 统一响应格式

```ts
// 成功（单条）
{ success: true, code: 200 | 201, message: string, data: T, timestamp: number }

// 成功（列表分页）
{ success: true, code: 200, message: string,
  data: { items: T[], pagination: { page, page_size, total, total_pages } },
  timestamp: number }

// 失败
{ code: 400|401|403|404|409|422|429|500, message: string, errors?: ErrorDetail[], timestamp: number }
```

#### 关键设计点

1. **服务端静态构建器**：`ApiResponse.success / created / noContent / list / error` 等
   直接返回 `NextResponse.json(...)`，并同时设置 body 中的 `code` 与 HTTP status。
2. **`ApiErrors` 预设**：把高频错误（`UNAUTHORIZED` / `TOKEN_EXPIRED` / `ADMIN_REQUIRED` /
   `MISSING_PARAM` / `DB_ERROR` 等）收敛为一行调用，减少各路由重复拼装。
3. **`ApiError extends ExternalServiceError`**：`code` 形如 `API_<status>`，
   `statusCode` 为 HTTP 状态码，`details` 承载字段级错误数组，实现向后兼容。
4. **双格式解析 `parseResponse`**：
   - 新格式：body 含 `code` → `2xx` 取 `data`，否则抛 `ApiError(code, message, errors)`；
   - 旧格式：body 含 `success` → `true` 取 `data`，否则抛 `ApiError`；
   - 其它：原样返回 JSON。
     可通过 `parseNewFormat: false` 关闭新格式识别。
5. **空响应处理**：`204` 返回 `null`；非 204 但 body 为空则抛 `ApiError(status, 'Empty response')`。
6. **自动注入 token**：`getAuthToken()` 从 `document.cookie` 读取 `auth_token`
   （SSR 环境 `typeof document === 'undefined'` 时直接返回 `null`），
   存在则加 `Authorization: Bearer <token>`。
7. **超时控制**：`AbortController` + `setTimeout`，默认 `DEFAULT_TIMEOUT = 30000`；
   触发 abort 时抛出 `ApiError(408, 'Request timeout', [{ field: 'timeout', message }])`。
8. **请求日志**：`createLogger({ name: 'api-client' })` 记录
   「request started / completed (含 duration) / timeout / failed」。
9. **`buildUrl(base, params)`**：自动过滤 `null` / `undefined`，并对 key/value 做
   `encodeURIComponent`。
10. **平台拆分导出**：`/response` 与 `/client` 子路径避免浏览器构建卷入 `next/server`。

#### 典型用法

```ts
// 服务端：Route Handler
import { ApiResponse, ApiErrors } from '@h1s97x/api-client/response';

export async function GET() {
  try {
    const items = await db.list();
    return ApiResponse.list(items, 1, 20, items.length);
  } catch {
    return ApiErrors.DB_ERROR();
  }
}

// 浏览器
import { apiGet, apiPost } from '@h1s97x/api-client/client';

const user = await apiGet<User>('/api/users/1');
const created = await apiPost<User>('/api/users', { name: 'a' });
```

---

### 8. `@h1s97x/react-hooks` — 生产级 React Hooks

**版本** 0.1.2 ｜ **依赖** `@h1s97x/errors`、`@h1s97x/logger` ｜ **peer** `react >= 18`

#### 职责

沉淀业务中反复出现的 React 交互模式，统一 loading/error 状态管理与请求入口。

#### 模块拆分

| 文件                     | 导出                   | 职责                                                                    |
| ------------------------ | ---------------------- | ----------------------------------------------------------------------- |
| `src/use-debounce.ts`    | `useDebounce`          | 值防抖                                                                  |
|                          | `useDebouncedSearch`   | 搜索框：立即值 + 防抖值 + `clearSearch`                                 |
|                          | `useDebouncedFilters`  | 筛选器：仅指定 key 防抖，其余立即生效                                   |
|                          | `useDebouncedCallback` | 函数防抖，基于 ref 避免闭包陈旧                                         |
| `src/use-async-state.ts` | `useAsyncState`        | 通用异步状态机：`data / loading / error / execute / setData`            |
| `src/use-mobile.ts`      | `useIsMobile`          | 基于 `matchMedia` 的移动端判定（断点 768px）                            |
| `src/use-api-fetch.ts`   | `useApiFetch`          | 统一 API 请求：兼容双格式、自动 loading/error、`credentials: 'include'` |

#### 关键设计点

1. **`useDebounce` 的清理语义**：`useEffect` 返回 `clearTimeout`，
   `value`/`delay` 变化时重置计时，实现「最后一次输入后 delay 才生效」。
2. **`useDebouncedSearch` 双值模式**：
   `searchTerm` 用于受控输入（保证输入不卡顿），`debouncedSearch` 用于触发请求。
3. **`useDebouncedFilters` 按 key 选择性防抖**：
   `debounceKeysRef` 保存需要防抖的 key（**必须是稳定引用**，建议组件外定义或 `useMemo`）；
   仅文本类 key 走 `setTimeout`，下拉/选择类 key 立即写入。
   组件卸载时统一清理全部 timer。
4. **`useDebouncedCallback` 用 ref 保存最新 fn**：`fnRef.current = fn` 每次渲染更新，
   配合 `useCallback([delay])` 保证返回函数引用稳定，同时避免闭包捕获旧 state。
5. **`useAsyncState` 的 `fetcher` 依赖**：内部 `useCallback` 依赖 `fetcher`，
   调用方需保证 `fetcher` 引用稳定（`useCallback` 包裹），否则 `execute` 会重建。
   另提供 `setData` 支持函数式更新。
6. **`useIsMobile` SSR 友好**：初始 state 为 `undefined`，`useEffect` 中才访问 `window`，
   返回前 `!!isMobile` 归一化为 boolean；监听 `matchMedia('change')` 实时响应。
7. **`useApiFetch` 双格式兼容**：
   `json.success ?? (json.code >= 200 && json.code < 300)` 同时兼容新旧格式；
   失败时用 `toBaseError` 归一化并写日志，返回 `null` 而不抛出，便于 UI 直接消费。

#### 典型用法

```tsx
import { useDebouncedSearch, useApiFetch, useIsMobile } from '@h1s97x/react-hooks';

function UserList() {
  const { searchTerm, debouncedSearch, setSearchTerm } = useDebouncedSearch('', 500);
  const { data, loading, error, fetchApi } = useApiFetch<User[]>();
  const isMobile = useIsMobile();

  useEffect(() => {
    fetchApi(`/api/users?q=${debouncedSearch}`);
  }, [debouncedSearch, fetchApi]);

  if (loading) return <Spinner />;
  if (error) return <Error msg={error} />;
  return <List items={data ?? []} compact={isMobile} />;
}
```

## 相关文档

- [关键类与函数速查](./03-api-reference.md)
- [构建、测试与发布](./04-build-and-release.md)
