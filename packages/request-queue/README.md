# @h1s97x/request-queue

FIFO request queue manager with rate limiting for Node.js and browser. Enqueues tasks for rate-limited execution with a fair FIFO order, configurable queue limits, timeout-based eviction, and rich statistics.

## Features

- **FIFO ordering** for fairness
- **Rate-limited execution** via `@h1s97x/token-bucket`
- **Configurable max queue length** and max wait time
- **Timeout-based task eviction** and periodic stale cleanup
- **Wait-time estimation** and enqueue pre-checks
- **Rich queue statistics**
- **Singleton accessor** `getRequestQueue()`

## Install

```bash
pnpm add @h1s97x/request-queue
# or
npm install @h1s97x/request-queue
```

## Quick Start

```ts
import { RequestQueueManager } from '@h1s97x/request-queue'

const queue = new RequestQueueManager({
  maxSize: 100,
  maxWaitTime: 60000,
  bucketCapacity: 20,   // burst
  requestsPerSecond: 10,
})

const result = await queue.enqueue(() => fetchUser(id))
```

## API

### new RequestQueueManager(options?)

```ts
const queue = new RequestQueueManager({
  maxSize: 100,            // maximum queue length
  maxWaitTime: 60000,      // max task wait time in ms
  bucketCapacity: 20,      // token bucket capacity (burst)
  requestsPerSecond: 10,   // requests allowed per second
})
```

All options are optional and have sensible defaults.

### enqueue(task, timeout?)

Enqueues a task for rate-limited execution. Resolves with the task's result once a token is acquired and the task completes. Throws `RateLimitError` if the queue is full or the task waits too long.

```ts
try {
  const result = await queue.enqueue(() => apiCall(id), 5000)
} catch (err) {
  // QUEUE_FULL | QUEUE_TIMEOUT
}
```

### getRequestQueue()

Returns a process-wide singleton instance.

```ts
import { getRequestQueue } from '@h1s97x/request-queue'

const queue = getRequestQueue()
```

### getStats()

Returns detailed queue statistics.

```ts
const stats = queue.getStats()
// {
//   waiting, processing, completed, failed, timeout,
//   avgWaitTime, maxQueueLength, totalProcessed,
//   currentTokenBucket,
// }
```

### getEstimatedWaitTime()

Estimates the wait time (ms) for a new task based on current queue depth.

```ts
const waitMs = queue.getEstimatedWaitTime()
```

### canEnqueue()

Checks whether a new task can be enqueued, with a reason and estimated wait when not allowed.

```ts
const check = queue.canEnqueue()
if (check.allowed) {
  await queue.enqueue(task)
} else {
  console.log(check.reason) // 'Queue is full (100/100)'
}
```

### updateRateLimit(refillRate, capacity?)

Updates the underlying rate limiting configuration.

```ts
queue.updateRateLimit(20)
queue.updateRateLimit(20, 50)
```

### clear()

Rejects all queued tasks and empties the queue.

```ts
queue.clear()
```

### destroy()

Releases resources: stops the cleanup interval and clears the queue.

```ts
queue.destroy()
```

## License

MIT
