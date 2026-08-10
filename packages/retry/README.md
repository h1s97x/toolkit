# @h1s97x/retry

Type-safe retry logic with exponential backoff and jitter for TypeScript. Retries async or sync functions with configurable backoff strategies and optional integration with `@h1s97x/result`.

## Features

- **Async & sync retry** — `retry` and `retrySync`
- **Backoff strategies** — `fixed`, `linear`, `exponential`
- **Jitter strategies** — `none`, `full`, `equal`
- **Customizable** — `maxAttempts`, `baseDelay`, `maxDelay`, `shouldRetry`, `onRetry`
- **Reusable wrapper** — `createRetryer` for predefined defaults
- **Result integration** — `retryResult`, `retryResultSync`, `withRetry`, `withRetrySync` returning `Result` types instead of throwing
- **Zero runtime dependencies**

## Install

```bash
pnpm add @h1s97x/retry
# or
npm install @h1s97x/retry
```

## Quick Start

```ts
import { retry } from '@h1s97x/retry'

const data = await retry(
  () => fetch('/api/data').then(r => r.json()),
  { maxAttempts: 3 },
)
```

## API

### retry(fn, options?)

Retries an async function until it succeeds or attempts are exhausted.

```ts
import { retry } from '@h1s97x/retry'

const data = await retry(() => apiCall(), {
  maxAttempts: 5,
  baseDelay: 200,          // ms
  maxDelay: 5000,          // ms
  backoff: 'exponential',  // 'fixed' | 'linear' | 'exponential'
  jitter: 'full',          // 'none' | 'full' | 'equal'
  shouldRetry: (error, attempt) => error.status !== 400,
  onRetry: (error, attempt, delay) => {
    console.log(`Attempt ${attempt} failed, retrying in ${delay}ms`)
  },
})
```

### retrySync(fn, options?)

Same as `retry`, but for synchronous functions. **Note:** uses a blocking busy-wait — prefer the async version when possible.

```ts
import { retrySync } from '@h1s97x/retry'

const value = retrySync(() => riskySyncOp())
```

### createRetryer(defaultOptions)

Creates a reusable wrapper with predefined options, with per-call overrides.

```ts
import { createRetryer } from '@h1s97x/retry'

const retryer = createRetryer({ maxAttempts: 4, backoff: 'fixed', baseDelay: 100 })

const a = await retryer.retry(() => apiCall('a'))
const b = await retryer.retry(() => apiCall('b'), { maxAttempts: 2 })
const c = retryer.retrySync(() => syncOp())
```

## Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `maxAttempts` | `number` | `3` | Maximum number of retry attempts |
| `baseDelay` | `number` | `100` | Base delay in ms |
| `maxDelay` | `number` | `30000` | Maximum delay cap in ms |
| `backoff` | `'fixed' \| 'linear' \| 'exponential'` | `'exponential'` | Delay growth strategy |
| `jitter` | `'none' \| 'full' \| 'equal'` | `'full'` | Randomness applied to delay |
| `shouldRetry` | `(error, attempt) => boolean` | `() => true` | Whether a failure should be retried |
| `onRetry` | `(error, attempt, delay) => void` | `() => {}` | Called before each retry |

## Result Integration

Use `@h1s97x/result` types instead of throwing.

```ts
import { retryResult, retryResultSync, withRetry, withRetrySync } from '@h1s97x/retry'

// Returns Promise<Result<T, E>> instead of throwing
const result = await retryResult(() => apiCall())

// Sync variant
const r2 = retryResultSync(() => syncOp())

// Decorator-style: wrap a function to make it retryable
const safeFetch = withRetry(fetchJson, { maxAttempts: 4 })
const data = await safeFetch('/api/data')

// Sync decorator
const safeOp = withRetrySync(riskySyncOp, { maxAttempts: 3 })
```

## License

MIT
