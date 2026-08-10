# @h1s97x/result

Type-safe `Result<T, E>` and `Option<T>` types for functional error and nullable-value handling in TypeScript — no more `try/catch` spaghetti or scattered `null` checks.

## Features

- **`Result<T, E>`** — `Ok<T>` / `Err<E>` discriminated union
- **`Option<T>`** — `Some<T>` / `None` for safe nullable handling
- **Async wrappers** — `AsyncResult` / `AsyncOption` with chainable methods
- **Combinators** — `combine`, `combineOptions`, `collectOk`, `collectErr`, `partition`
- **Convenience helpers** — `trySync`, `tryAsync`, `fromNullable`, `fromResult`
- **Chainable** — `map`, `mapErr`, `flatMap`, `match`, `unwrap` variants
- **Zero runtime dependencies**

## Install

```bash
pnpm add @h1s97x/result
# or
npm install @h1s97x/result
```

## Quick Start

```ts
import { ok, err, some, none, tryAsync } from '@h1s97x/result'

const result = ok(42)
if (result.isOk()) {
  console.log(result.value) // 42
}
```

## Result

### Creating Results

```ts
import { ok, err, trySync, tryAsync } from '@h1s97x/result'

const success = ok(42)            // Result<number, Error>
const failure = err('boom')       // Result<never, string>

// Wrap sync code that may throw
const r = trySync(() => JSON.parse(text))

// Wrap async code that may reject
const r2 = await tryAsync(() => fetchUser(id))
```

### Result Methods

```ts
const result: Result<number, string> = ...

result.map(n => n * 2)            // Result<number, string>
result.mapErr(e => `err: ${e}`)   // Result<number, string>
result.flatMap(n => ok(n + 1))    // chain
result.unwrap()                   // number (throws on Err)
result.unwrapOr(0)                // number (default on Err)
result.unwrapOrElse(() => 0)
result.match(n => n, e => 0)
result.toOption()                 // Option<number>
result.isOk() / result.isErr()
```

### Result with Errors

```ts
import { ok, err } from '@h1s97x/result'
import { ValidationError } from '@h1s97x/errors'

function parseUserId(input: string): Result<number, ValidationError> {
  const n = Number(input)
  return Number.isFinite(n)
    ? ok(n)
    : err(new ValidationError('Invalid user id'))
}
```

## Option

```ts
import { some, none, fromNullable, fromResult } from '@h1s97x/result'

const option = some(42)
const empty = none()

fromNullable(user?.email)   // Option<Email> — null/undefined → None
fromResult(result)          // discards the error, keeps Ok value
```

### Option Methods

```ts
option.map(v => v.toUpperCase())       // Option<string>
option.flatMap(v => some(v.trim()))    // chain
option.unwrap()                        // throws on None
option.unwrapOr('default')
option.unwrapOrElse(() => 'default')
option.match(v => v, () => 'default')
option.isSome() / option.isNone()
```

## AsyncResult / AsyncOption

Wrap promises of `Result` / `Option` for chainable async pipelines.

```ts
import { asyncResult, ok } from '@h1s97x/result'

const result = asyncResult(Promise.resolve(ok(42)))

await result.map(n => n * 2)      // Promise<Result<number, Error>>
await result.flatMap(n => fetchUser(n))
await result.unwrap()             // Promise<number>
await result.match(n => n, e => 0)
await result.get()                // Promise<Result<number, Error>>
```

## Combinators

```ts
import { combine, combineOptions, collectOk, collectErr, partition } from '@h1s97x/result'

// Combine into a single Result (first Err short-circuits)
const r = combine(ok(1), ok('a'))        // Ok<[number, string]>
const r2 = combine(ok(1), err('oops'))   // Err<string>

// Combine Options (None short-circuits)
const o = combineOptions(some(1), some('a'))

// Collect successes / failures
const oks = collectOk([ok(1), err('e')])   // [1]
const errs = collectErr([ok(1), err('e')]) // ['e']

// Split into [oks, errs]
const [oks, errs] = partition([ok(1), err('e')])
```

## License

MIT
