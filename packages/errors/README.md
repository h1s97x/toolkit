# @h1s97x/errors

Unified error hierarchy for TypeScript applications. Provides a `BaseError` base class plus a set of semantic error subclasses, with proper stack preservation, cause chaining, context sanitization, and serialization for API responses and logging.

## Features

- **BaseError** — typed base class with `code`, `statusCode`, `severity`, and `context`
- **Semantic error classes** — `ValidationError`, `AuthenticationError`, `NotFoundError`, `RateLimitError`, etc.
- **Cause chaining** — ES2022 `Error.cause` support
- **RFC 7807 serialization** — `toJSON()` output ready for API responses and logs
- **Context sanitization** — sensitive fields (password, token, secret…) automatically masked in production
- **Utility helpers** — `isBaseError`, `toBaseError`, `serializeError`, `fromUnknown`, `getErrorChain`
- **Zero runtime dependencies**

## Install

```bash
pnpm add @h1s97x/errors
# or
npm install @h1s97x/errors
```

## Quick Start

```ts
import { BaseError } from '@h1s97x/errors'

throw new BaseError('User not found', {
  code: 'USER_NOT_FOUND',
  statusCode: 404,
  context: { userId: '123' },
})
```

## API

### BaseError

```ts
class BaseError extends Error {
  code: string
  statusCode: number
  severity: 'fatal' | 'error' | 'warn' | 'info'
  context: Record<string, unknown>
  exposeDetails: boolean
  cause?: Error | unknown
  toJSON(): SerializedError
}
```

```ts
import { BaseError } from '@h1s97x/errors'

const error = new BaseError('Payment gateway timeout', {
  code: 'EXTERNAL_SERVICE_ERROR',
  statusCode: 502,
  severity: 'error',
  context: { service: 'stripe' },
  cause: originalError,
  exposeDetails: false,
})
```

### Semantic Error Classes

Every class follows the same constructor signature `(message, options?)` and maps to a sensible default HTTP status and severity.

| Class | Default `code` | Status | Severity |
|-------|----------------|--------|----------|
| `ValidationError` | `VALIDATION_ERROR` | 400 | warn |
| `AuthenticationError` | `AUTHENTICATION_ERROR` | 401 | warn |
| `AuthorizationError` | `AUTHORIZATION_ERROR` | 403 | warn |
| `NotFoundError` | `NOT_FOUND` | 404 | info |
| `ConflictError` | `CONFLICT` | 409 | warn |
| `BusinessRuleError` | `BUSINESS_RULE_VIOLATION` | 422 | warn |
| `RateLimitError` | `RATE_LIMIT_EXCEEDED` | 429 | warn |
| `ExternalServiceError` | `EXTERNAL_SERVICE_ERROR` | 502 | error |
| `ConfigurationError` | `CONFIGURATION_ERROR` | 500 | fatal |
| `DatabaseError` | `DATABASE_ERROR` | 500 | error |
| `ServiceUnavailableError` | `SERVICE_UNAVAILABLE` | 503 | error |

```ts
import { ValidationError, RateLimitError, ExternalServiceError } from '@h1s97x/errors'

// 400
throw new ValidationError('Invalid email format', {
  context: { field: 'email', value: 'not-an-email' },
})

// 429 (includes a retryAfter hint)
throw new RateLimitError('Rate limit exceeded', { retryAfter: 60 })

// 502 (with cause chaining)
throw new ExternalServiceError('Payment gateway timeout', {
  cause: gatewayError,
  context: { service: 'stripe', endpoint: '/charges' },
})
```

### Utilities

```ts
import {
  isBaseError,
  toBaseError,
  serializeError,
  fromUnknown,
  isErrorOfType,
  getErrorChain,
} from '@h1s97x/errors'

// Type guard
if (isBaseError(error)) {
  console.log(error.code)
}

// Normalize any thrown value to a BaseError
const baseError = toBaseError(error, 'An unknown error occurred')

// Serialize to RFC 7807 shape
const serialized = serializeError(error)
res.status(serialized.statusCode).json(serialized)

// Wrap an unknown error in a new BaseError
throw fromUnknown(error, 'Operation failed', { code: 'OPERATION_FAILED' })

// Check by code or class
isErrorOfType(error, 'VALIDATION_ERROR')
isErrorOfType(error, ValidationError)

// Walk the cause chain for debugging
const chain = getErrorChain(error)
// [{ code: 'A', message }, { code: 'B', message }]
```

### Serialization & Sanitization

`toJSON()` follows [RFC 7807](https://datatracker.ietf.org/doc/html/rfc7807) (Problem Details for HTTP APIs):

```json
{
  "code": "VALIDATION_ERROR",
  "message": "Invalid email format",
  "statusCode": 400,
  "severity": "warn",
  "details": { "field": "email", "value": "not-an-email" },
  "stack": "..."
}
```

In production (`NODE_ENV === 'production'`):
- `stack` is omitted
- `details` is omitted unless `exposeDetails: true`
- context is sanitized (fields like `password`, `token`, `secret`, `apikey`, `authorization` become `'***'`)

## License

MIT
