# @h1s97x/token-bucket

Token-bucket rate limiter for Node.js and browser. Configurable bucket capacity (burst) and refill rate, with both non-blocking and async timeout-aware token acquisition.

## Features

- **Configurable capacity** — burst size and refill rate (tokens/sec)
- **Non-blocking acquire** — `tryAcquire()` returns immediately
- **Async acquire** — `acquire(timeoutMs)` waits for a token with timeout
- **Status monitoring** — `getStatus()` reports available tokens and next-refill time
- **Runtime updates** — `updateConfig()` adjusts limits on the fly
- **Thread-safe for concurrent use**
- **Zero runtime dependencies**

## Install

```bash
pnpm add @h1s97x/token-bucket
# or
npm install @h1s97x/token-bucket
```

## Quick Start

```ts
import { TokenBucketRateLimiter } from '@h1s97x/token-bucket'

const limiter = new TokenBucketRateLimiter({
  capacity: 20,      // max burst
  refillRate: 10,    // tokens per second
})

if (limiter.tryAcquire()) {
  // allowed — proceed
} else {
  // rate limited
}
```

## API

### new TokenBucketRateLimiter(config)

```ts
const limiter = new TokenBucketRateLimiter({
  capacity: 20,      // bucket capacity (max burst size)
  refillRate: 10,    // token refill rate (tokens per second)
})
```

### tryAcquire()

Attempts to acquire a token immediately.

```ts
if (limiter.tryAcquire()) {
  await doWork()
}
```

Returns `true` if a token was available and consumed, `false` otherwise. Never blocks.

### acquire(timeoutMs?)

Acquires a token asynchronously, waiting up to `timeoutMs`. Throws on timeout.

```ts
try {
  await limiter.acquire(5000)   // wait up to 5s for a token
  await doWork()
} catch (err) {
  // TIMEOUT: Token acquisition timed out
}
```

With `timeoutMs: 0` (default) it waits indefinitely until a token is available.

### getStatus()

Returns the current bucket state.

```ts
const status = limiter.getStatus()
// { availableTokens: 12, capacity: 20, timeToNextToken: 100 }
```

| Field | Description |
|-------|-------------|
| `availableTokens` | Currently available tokens |
| `capacity` | Bucket capacity |
| `timeToNextToken` | Time until next token refill (ms) |

### updateConfig(refillRate, capacity?)

Updates rate limiting at runtime.

```ts
limiter.updateConfig(20)         // faster refill
limiter.updateConfig(20, 50)     // also raise capacity
```

## Use Case: Throttle an API

```ts
import { TokenBucketRateLimiter } from '@h1s97x/token-bucket'

const limiter = new TokenBucketRateLimiter({ capacity: 5, refillRate: 2 })

async function throttledRequest(url: string) {
  await limiter.acquire(10_000)
  return fetch(url)
}
```

## License

MIT
