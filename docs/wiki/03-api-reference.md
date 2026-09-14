# 关键类与函数速查

> 返回 [Code Wiki 索引](./README.md) · 上一节 [模块与分层详解](./02-modules.md)

本页按包汇总对外导出的**全部**类与函数签名，便于快速检索。

---

## 1. `@h1s97x/errors`

### 类：`BaseError`

```ts
class BaseError extends Error {
  readonly code: string;
  readonly statusCode: number; // 默认 500
  readonly severity: ErrorSeverity; // 默认 'error'
  readonly context: ErrorContext; // 默认 {}
  readonly exposeDetails: boolean; // 默认 false
  readonly cause?: Error | unknown;

  constructor(message: string, options: BaseErrorOptions);

  toJSON(): SerializedError; // RFC 7807 格式，生产环境自动脱敏/去栈
  protected sanitizeContext(ctx: ErrorContext): Record<string, unknown>;
  toString(): string; // `${name} [${code}]: ${message}`
}
```

### 类型

```ts
type ErrorSeverity = 'fatal' | 'error' | 'warn' | 'info';

interface ErrorContext {
  [key: string]: unknown;
}

interface SerializedError {
  code: string;
  message: string;
  statusCode?: number;
  severity?: ErrorSeverity;
  details?: Record<string, unknown>;
  cause?: SerializedError | null;
  stack?: string;
}

interface BaseErrorOptions {
  code: string;
  statusCode?: number;
  severity?: ErrorSeverity;
  context?: ErrorContext;
  cause?: Error | unknown;
  exposeDetails?: boolean;
}
```

### 语义化错误类

| 类                        | HTTP | severity                           |
| ------------------------- | ---- | ---------------------------------- |
| `ValidationError`         | 400  | warn                               |
| `AuthenticationError`     | 401  | warn                               |
| `AuthorizationError`      | 403  | warn                               |
| `NotFoundError`           | 404  | info                               |
| `ConflictError`           | 409  | warn                               |
| `BusinessRuleError`       | 422  | warn                               |
| `RateLimitError`          | 429  | warn（额外 `retryAfter?: number`） |
| `ExternalServiceError`    | 502  | error（额外 `service?: string`）   |
| `ConfigurationError`      | 500  | fatal                              |
| `DatabaseError`           | 500  | error                              |
| `ServiceUnavailableError` | 503  | error                              |

### 工具函数

| 函数             | 签名                                             | 说明                                                           |
| ---------------- | ------------------------------------------------ | -------------------------------------------------------------- |
| `isBaseError`    | `(error: unknown) => error is BaseError`         | 类型守卫                                                       |
| `toBaseError`    | `(error: unknown, defaultMessage?) => BaseError` | 任意值归一化为 `BaseError`，code 为 `UNKNOWN_ERROR`            |
| `serializeError` | `(error: unknown) => SerializedError`            | 兼容 `BaseError` 与普通 `Error`，后者 code 为 `INTERNAL_ERROR` |
| `fromUnknown`    | `(error, message, options?) => BaseError`        | 用新消息包装原错误为 cause（默认 code `WRAPPED_ERROR`）        |
| `isErrorOfType`  | `(error, type: string \| Ctor) => boolean`       | 按 code 字符串或类判断                                         |
| `getErrorChain`  | `(error: BaseError) => {code, message}[]`        | 展开 cause 链（末端普通 Error 记为 `CAUSE`）                   |

---

## 2. `@h1s97x/result`

### `Result<T, E = Error>`

```ts
type Result<T, E = Error> = Ok<T, E> | Err<T, E>;

class Ok<T, E = Error> {
  readonly value: T;
  isOk(): this is Ok<T, E>;
  isErr(): this is Err<T, E>;
  map<U>(fn: (value: T) => U): Result<U, E>;
  mapErr<F>(fn: (error: E) => F): Result<T, F>;
  flatMap<U, F = E>(fn: (value: T) => Result<U, F>): Result<U, E | F>;
  unwrap(): T;
  unwrapOr(defaultValue: T): T;
  unwrapOrElse(fn: () => T): T;
  match<U>(onOk: (value: T) => U, onErr: (error: E) => U): U;
  toOption(): Option<T>;
}

class Err<T, E = Error> {
  readonly error: E;
  isOk(): this is Ok<T, E>;
  isErr(): this is Err<T, E>;
  map<U>(fn: (value: T) => U): Result<U, E>;
  mapErr<F>(fn: (error: E) => F): Result<T, F>;
  flatMap<U, F = E>(fn: (value: T) => Result<U, F>): Result<U, E | F>;
  unwrap(): never;
  unwrapOr(defaultValue: T): T;
  unwrapOrElse(fn: () => T): T;
  match<U>(onOk: (value: T) => U, onErr: (error: E) => U): U;
  toOption(): Option<T>; // 恒为 None
}
```

| 工厂函数   | 签名                                                     | 说明                |
| ---------- | -------------------------------------------------------- | ------------------- |
| `ok`       | `<T, E = Error>(value: T) => Result<T, E>`               | 构造成功            |
| `err`      | `<T = never, E = Error>(error: E) => Result<T, E>`       | 构造失败            |
| `trySync`  | `<T>(fn: () => T) => Result<T, Error>`                   | 同步 try/catch 包装 |
| `tryAsync` | `<T>(fn: () => Promise<T>) => Promise<Result<T, Error>>` | 异步 try/catch 包装 |

### `Option<T>`

```ts
type Option<T> = Some<T> | None<T>;

class Some<T> {
  readonly value: T;
  isSome(): this is Some<T>;
  isNone(): this is None<T>;
  unwrap(): T;
  unwrapOr(defaultValue: T): T;
  unwrapOrElse(fn: () => T): T;
  map<U>(fn: (value: T) => U): Option<U>;
  flatMap<U>(fn: (value: T) => Option<U>): Option<U>;
  match<U>(onSome: (value: T) => U, onNone: () => U): U;
}

class None<T> {
  // 同签名；unwrap() 抛 Error('Cannot unwrap None')
  // map / flatMap 恒返回 none()
}
```

| 工厂函数       | 签名                                                           | 说明                        |
| -------------- | -------------------------------------------------------------- | --------------------------- |
| `some`         | `<T>(value: T) => Option<T>`                                   | 构造有值                    |
| `none`         | `<T>() => Option<T>`                                           | 构造空值                    |
| `fromNullable` | `<T>(value: T \| null \| undefined) => Option<NonNullable<T>>` | null/undefined → None       |
| `fromResult`   | `<T>(result: {isOk(): boolean; value: T}) => Option<T>`        | Result → Option，丢弃 error |

### 异步包装

```ts
class AsyncResult<T, E = Error> {
  constructor(promise: Promise<Result<T, E>>);
  map<U>(fn: (value: T) => U | Promise<U>): Promise<Result<U, E>>;
  mapErr<F>(fn: (error: E) => F | Promise<F>): Promise<Result<T, F>>;
  flatMap<U, F = E>(
    fn: (value: T) => Promise<Result<U, F>> | AsyncResult<U, F>,
  ): Promise<Result<U, E | F>>;
  unwrap(): Promise<T>;
  unwrapOr(defaultValue: T): Promise<T>;
  unwrapOrElse(fn: () => T | Promise<T>): Promise<T>;
  match<U>(onOk, onErr): Promise<U>;
  get(): Promise<Result<T, E>>;
}

class AsyncOption<T> {
  /* 同构：map / flatMap / unwrapOr / unwrapOrElse / match / get */
}

function asyncResult<T, E = Error>(
  promise: Promise<Result<T, E>> | AsyncResult<T, E>,
): AsyncResult<T, E>;
function asyncOption<T>(promise: Promise<Option<T>> | AsyncOption<T>): AsyncOption<T>;
```

### 组合子

| 函数             | 签名                                               | 说明                                          |
| ---------------- | -------------------------------------------------- | --------------------------------------------- |
| `combine`        | `(...results: Result[]) => Result<[...values], E>` | 全 Ok 才 Ok，返回元组；否则返回**第一个** Err |
| `combineOptions` | `(...options: Option[]) => Option<[...values]>`    | 全 Some 才 Some，否则 None                    |
| `collectOk`      | `<T,E>(results: Result<T,E>[]) => T[]`             | 收集所有 Ok 值                                |
| `collectErr`     | `<T,E>(results: Result<T,E>[]) => E[]`             | 收集所有 Err 值                               |
| `partition`      | `<T,E>(results: Result<T,E>[]) => [T[], E[]]`      | 分流为 `[oks, errs]`                          |

---

## 3. `@h1s97x/logger`

### 工厂函数

```ts
function createLogger(options?: LoggerOptions): Logger;
const stdSerializers: { err: (value: unknown) => Record<string, unknown> };
function createConsoleTransport(): Transport;
```

### 接口

```ts
interface Logger {
  readonly level: LogLevel;
  trace(obj: Record<string, unknown>, msg?: string): void;
  debug(obj: Record<string, unknown>, msg?: string): void;
  info(obj: Record<string, unknown>, msg?: string): void;
  warn(obj: Record<string, unknown>, msg?: string): void;
  error(obj: Record<string, unknown> | Error, msg?: string): void;
  fatal(obj: Record<string, unknown> | Error, msg?: string): void;
  child(bindings: Record<string, unknown>): Logger;
}

interface LoggerOptions {
  name?: string;
  level?: LogLevel; // 默认 'info'
  base?: Record<string, unknown>; // 默认 {}
  serializers?: Record<string, SerializerFn>; // 默认 {}
  redact?: string[]; // dot-path，默认 []
  transport?: Transport | Transport[]; // 默认 console transport
  mixin?: () => Record<string, unknown>; // 默认 () => ({})
  timestamp?: boolean | (() => string); // 默认 true（ISO 8601）
}

interface Transport {
  write(logObject: LogObject): void;
  onError?: (error: Error, logObject: LogObject) => void;
}

interface LogObject {
  level: number;
  time: string;
  name?: string;
  msg: string;
  [key: string]: unknown;
}

type SerializerFn = (value: unknown) => unknown;
type LogLevel = 'trace' | 'debug' | 'info' | 'warn' | 'error' | 'fatal';
```

### 常量与工具

| 导出                               | 说明                                                                 |
| ---------------------------------- | -------------------------------------------------------------------- |
| `LOG_LEVEL_NUMBERS`                | `{ trace: 10, debug: 20, info: 30, warn: 40, error: 50, fatal: 60 }` |
| `isLevelEnabled(level, threshold)` | 数值比较                                                             |
| `isValidLevel(level)`              | 类型守卫                                                             |
| `LOG_LEVELS`                       | 升序级别数组                                                         |
| `timestamp()`                      | ISO 8601 字符串                                                      |
| `formatLogObject(obj)`             | JSON 化，循环引用兜底                                                |
| `redact(obj, paths)`               | 深拷贝后按 dot-path 替换为 `[Redacted]`                              |
| `isBrowser()` / `isNode()`         | 环境探测                                                             |

> `LoggerImpl` 为内部实现类，未从包入口导出；请始终通过 `createLogger()` 创建实例。

---

## 4. `@h1s97x/token-bucket`

```ts
class TokenBucketRateLimiter {
  constructor(config: RateLimiterConfig);

  tryAcquire(): boolean; // 非阻塞，立即取令牌
  acquire(timeoutMs?: number): Promise<void>; // 阻塞等待，默认 0 = 无限等待
  getStatus(): TokenBucketStatus;
  updateConfig(refillRate: number, capacity?: number): void;
}

interface RateLimiterConfig {
  capacity: number; // 桶容量（最大突发）
  refillRate: number; // 每秒补充令牌数
}

interface TokenBucketStatus {
  availableTokens: number; // 向下取整
  capacity: number;
  timeToNextToken: number; // ms，0 表示有可用令牌
}
```

> `acquire` 超时抛出 `Error('TIMEOUT: Token acquisition timed out')`（普通 Error，非 `BaseError`）。

---

## 5. `@h1s97x/request-queue`

```ts
class RequestQueueManager {
  constructor(options?: Partial<QueueOptions>);

  enqueue<T>(task: () => Promise<T>, timeout?: number): Promise<T>;
  getStats(): QueueStats;
  getEstimatedWaitTime(): number;
  canEnqueue(): { allowed: boolean; reason?: string; estimatedWait?: number };
  updateRateLimit(refillRate: number, capacity?: number): void;
  clear(): void;
  destroy(): void;
}

function getRequestQueue(): RequestQueueManager; // 进程内单例

interface QueueOptions {
  maxSize: number; // 默认 100
  maxWaitTime: number; // 默认 60000
  bucketCapacity: number; // 默认 20
  requestsPerSecond: number; // 默认 10
}

interface QueueStats {
  waiting: number;
  processing: number;
  completed: number;
  failed: number;
  timeout: number;
  avgWaitTime: number; // 实时计算（队列内平均等待）
  maxQueueLength: number; // 历史峰值
  totalProcessed: number;
  currentTokenBucket: TokenBucketStatus;
}
```

错误码：`QUEUE_FULL` / `QUEUE_TIMEOUT` / `QUEUE_EVICTED` / `QUEUE_CLEARED`（均为 `RateLimitError`）。

---

## 6. `@h1s97x/retry`

```ts
function retry<T>(fn: () => Promise<T>, options?: RetryOptions): Promise<T>;
function retrySync<T>(fn: () => T, options?: RetryOptions): T;
function createRetryer(defaults?: RetryOptions): {
  retry<T>(fn: () => Promise<T>, overrides?: RetryOptions): Promise<T>;
  retrySync<T>(fn: () => T, overrides?: RetryOptions): T;
};

// Result 集成
function retryResult<T, E = Error>(
  fn: () => Promise<T>,
  options?: RetryOptions,
): Promise<Result<T, E>>;
function retryResultSync<T, E = Error>(fn: () => T, options?: RetryOptions): Result<T, E>;

// 装饰器式包装
function withRetry<TArgs, TReturn>(
  fn: (...args: TArgs) => Promise<TReturn>,
  options?: RetryOptions,
): (...args: TArgs) => Promise<TReturn>;
function withRetrySync<TArgs, TReturn>(
  fn: (...args: TArgs) => TReturn,
  options?: RetryOptions,
): (...args: TArgs) => TReturn;

// 底层算法
function calculateDelay(
  attempt: number,
  strategy: BackoffStrategy,
  baseDelay: number,
  maxDelay: number,
): number;
function applyJitter(delay: number, strategy: JitterStrategy): number;

interface RetryOptions {
  maxAttempts?: number; // 默认 3
  baseDelay?: number; // 默认 100
  maxDelay?: number; // 默认 30000
  backoff?: 'fixed' | 'exponential' | 'linear'; // 默认 'exponential'
  jitter?: 'none' | 'full' | 'equal'; // 默认 'full'
  shouldRetry?: (error: unknown, attempt: number) => boolean; // 默认 () => true
  onRetry?: (error: unknown, attempt: number, delay: number) => void;
}
```

---

## 7. `@h1s97x/api-client`

### 服务端（`./response`）

```ts
class ApiResponse {
  static success<T>(
    data: T,
    message?: string,
    status?: 200 | 201,
  ): NextResponse<SuccessResponse<T>>;
  static created<T>(data: T, message?: string): NextResponse<SuccessResponse<T>>;
  static noContent(): NextResponse;
  static list<T>(
    items: T[],
    page: number,
    pageSize: number,
    total: number,
  ): NextResponse<ListResponse<T>>;
  static successList<T>(items, page, pageSize, total): NextResponse<ListResponse<T>>; // list 别名
  static error(
    code: ErrorCode,
    message: string,
    errors?: ErrorDetail[],
  ): NextResponse<ErrorResponse>;
  static badRequest(message: string, errors?: ErrorDetail[]): NextResponse<ErrorResponse>;
  static unauthorized(message?: string): NextResponse<ErrorResponse>;
  static forbidden(message?: string): NextResponse<ErrorResponse>;
  static notFound(message?: string): NextResponse<ErrorResponse>;
  static conflict(message: string): NextResponse<ErrorResponse>;
  static unprocessable(message: string, errors?: ErrorDetail[]): NextResponse<ErrorResponse>;
  static tooManyRequests(message?: string): NextResponse<ErrorResponse>;
  static internalError(message?: string): NextResponse<ErrorResponse>;
}

const ApiErrors: {
  UNAUTHORIZED;
  TOKEN_EXPIRED;
  FORBIDDEN;
  ADMIN_REQUIRED;
  NOT_FOUND;
  BAD_REQUEST;
  INTERNAL_ERROR;
  MISSING_PARAM;
  DB_ERROR;
  UNKNOWN_ERROR;
  forbidden;
  notFound;
  badRequest;
  conflict;
  internalError;
};

function errorResponse(error: unknown, message: string): NextResponse<ErrorResponse>;
function handleDbError(error: unknown, message: string): NextResponse<ErrorResponse>;

type ErrorCode = 400 | 401 | 403 | 404 | 409 | 422 | 429 | 500;

interface Pagination {
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}
interface ErrorDetail {
  field: string;
  message: string;
}
```

### 浏览器（`./client`）

```ts
class ApiError extends ExternalServiceError {
  details?: Array<{ field: string; message: string }>;
  constructor(code: number, message: string, details?: Array<{ field: string; message: string }>);
}

function apiGet<T = unknown>(url: string, options?: RequestOptions): Promise<T>;
function apiPost<T = unknown>(url: string, body?: unknown, options?: RequestOptions): Promise<T>;
function apiPut<T = unknown>(url: string, body?: unknown, options?: RequestOptions): Promise<T>;
function apiPatch<T = unknown>(url: string, body?: unknown, options?: RequestOptions): Promise<T>;
function apiDelete<T = unknown>(url: string, options?: RequestOptions): Promise<T>;
function buildUrl(base: string, params?: Record<string, string | number | boolean>): string;

const api: { get; post; put; patch; delete; buildUrl; ApiError };
const apiClient: typeof api;

interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown;
  parseNewFormat?: boolean; // 默认 true
  timeout?: number; // 默认 30000
}
```

---

## 8. `@h1s97x/react-hooks`

```ts
function useDebounce<T>(value: T, delay?: number): T; // delay 默认 300

function useDebouncedSearch(
  initialSearch?: string,
  delay?: number,
): {
  searchTerm: string;
  debouncedSearch: string;
  setSearchTerm: Dispatch<SetStateAction<string>>;
  clearSearch: () => void;
}; // delay 默认 500

function useDebouncedFilters<T extends Record<string, unknown>>(
  initialFilters: T,
  debounceKeys: readonly (keyof T)[] | (keyof T)[],
  delay?: number, // 默认 500
): {
  filters: T;
  debouncedFilters: T;
  setFilter: <K extends keyof T>(key: K, value: T[K]) => void;
  setFilters: Dispatch<SetStateAction<T>>;
  clearFilters: () => void;
};

function useDebouncedCallback<T extends (...args: unknown[]) => unknown>(fn: T, delay?: number): T;

interface AsyncState<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
}

function useAsyncState<TData, TParams extends unknown[] = []>(
  fetcher: (...params: TParams) => Promise<TData | null>,
  initialData?: TData | null,
): AsyncState<TData> & {
  execute: (...params: TParams) => Promise<TData | null>;
  setData: (updater: TData | ((prev: TData | null) => TData | null)) => void;
};

function useIsMobile(): boolean; // 断点 768px

function useApiFetch<T = unknown>(): {
  data: T | null;
  error: string | null;
  loading: boolean;
  fetchApi: (url: string, options?: RequestInit) => Promise<T | null>;
};
```

## 相关文档

- [模块与分层详解](./02-modules.md)
- [开发指南与约定](./05-development.md)
