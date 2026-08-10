# @h1s97x/api-client

Type-safe API utilities for Next.js applications. Provides a unified **server-side response builder** (`ApiResponse`) and a **browser HTTP client** (`api`) with auth token, timeout, dual-format parsing, and unified error handling via `@h1s97x/errors`.

## Features

- **Server response builder** — `ApiResponse` for consistent `{ code, message, data, timestamp }` responses
- **Browser HTTP client** — `apiGet` / `apiPost` / `apiPut` / `apiPatch` / `apiDelete` with automatic JSON serialization
- **Dual-format parsing** — handles both new `{ code, message, data }` and legacy `{ success, data/error }` formats
- **Auth token** — automatically reads `auth_token` from cookies and sends `Authorization: Bearer`
- **Timeout control** — aborts requests that exceed the timeout
- **Unified errors** — `ApiError` / `ExternalServiceError` via `@h1s97x/errors`
- **Request/response logging** via `@h1s97x/logger`

## Install

```bash
pnpm add @h1s97x/api-client
# or
npm install @h1s97x/api-client
```

> Requires `next >= 14` as a peer dependency.

## Server-Side Response Builder

```ts
import { ApiResponse } from '@h1s97x/api-client/response'
// or
import { ApiResponse } from '@h1s97x/api-client'

export async function GET() {
  const user = await getUser()
  return ApiResponse.success(user)
}
```

### Response Methods

| Method | Description |
|--------|-------------|
| `ApiResponse.success(data, message?, status?)` | Single-item success response |
| `ApiResponse.created(data, message?)` | 201 for created resources |
| `ApiResponse.noContent()` | 204 no content |
| `ApiResponse.list(items, page, pageSize, total)` | Paginated list response |
| `ApiResponse.successList(...)` | Alias for `list` |
| `ApiResponse.error(code, message, errors?)` | Generic error response |
| `ApiResponse.badRequest(message, errors?)` | 400 |
| `ApiResponse.unauthorized(message?)` | 401 |
| `ApiResponse.forbidden(message?)` | 403 |
| `ApiResponse.notFound(message?)` | 404 |
| `ApiResponse.conflict(message)` | 409 |
| `ApiResponse.unprocessable(message, errors?)` | 422 |
| `ApiResponse.tooManyRequests(message?)` | 429 |
| `ApiResponse.internalError(message?)` | 500 |

### Predefined Errors

```ts
import { ApiErrors } from '@h1s97x/api-client'

ApiErrors.NOT_FOUND()
ApiErrors.MISSING_PARAM('userId')
ApiErrors.UNAUTHORIZED()
ApiErrors.TOKEN_EXPIRED()
```

### Handling Database / Unknown Errors

```ts
import { errorResponse, handleDbError } from '@h1s97x/api-client'

try {
  await save()
} catch (err) {
  return errorResponse(err, 'Failed to save')
}

// or for DB-specific handling
return handleDbError(dbError, 'Database operation failed')
```

## Browser HTTP Client

```ts
import { api } from '@h1s97x/api-client'
// or { apiGet, apiPost, ... } / { apiClient } individually

const user = await api.get<{ id: number }>('/api/user')
const created = await api.post('/api/user', { name: 'Alice' })
```

### Methods

```ts
api.get<T>(url, options?)
api.post<T>(url, body?, options?)
api.put<T>(url, body?, options?)
api.patch<T>(url, body?, options?)
api.delete<T>(url, options?)
```

### Options

```ts
interface RequestOptions {
  body?: unknown          // auto JSON-serialized
  parseNewFormat?: boolean // parse new { code, data } format (default true)
  timeout?: number         // ms (default 30000)
  ...RequestInit
}
```

### Building URLs

```ts
import { buildUrl } from '@h1s97x/api-client'

const url = buildUrl('/api/users', { page: 1, pageSize: 20, active: true })
// /api/users?page=1&pageSize=20&active=true
```

### Error Handling

```ts
import { api, ApiError } from '@h1s97x/api-client'

try {
  await api.get('/api/data')
} catch (err) {
  if (err instanceof ApiError) {
    console.log(err.statusCode, err.message, err.details)
  }
}
```

## License

MIT
