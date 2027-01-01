# @h1s97x/data-sdk

Shared data-SDK baseline for `elecredit` / `altdatahub` / `xyj-api`. Built on top of
`@h1s97x/errors` (unified error model fields) and `@h1s97x/retry` (retry engine with
`Retry-After` and fractional jitter support). Python counterpart lives in `python/data_sdk_kit`
(`toolkit-data-sdk`), governance source of truth in `contract/governance.json`.

## Features

- **Governance-driven retry policy** — `RetryPolicy.fromGovernance(governance, project)`,
  `execute`, `shouldRetry`, `timeoutFor`, `backoffDelay`, `parseRetryAfter`, `Breaker`,
  `breakerPayload`
- **Unified error model** — `DataSdkError`, `errorPayload`, `fromResult`, `withErrorModel`,
  `exitCodeOf`, `normalizeCategory`, `exitCodeFor`
- **Idempotency keys** — `HEADER`, `KEY_PATTERN`, `isValidKey`, `generateKey`, `ensureKey`,
  `headersFor`, `hasKey` (isomorphic)
- **Usage & metrics** — `record`, `withinQuota`, `summary`, `reset`, `MetricsRenderer`, `render`
- **Contract vectors** — `validateVectors`, `checkConsumerMarkers`, `verifyVectors`
- **MCP generator** — `ToolSpec`, `normalizeRegistry`, `validateRegistry`, `toolDefinitions`,
  `generateToolsJson`, `validateArgs`, `truncateResult`

## Install

```bash
pnpm add @h1s97x/data-sdk
```

## Quick Start

```ts
import { RetryPolicy, execute, ensureKey, errorPayload } from '@h1s97x/data-sdk';
import governance from '../../contract/governance.json' assert { type: 'json' };

const policy = RetryPolicy.fromGovernance(governance, 'altdatahub');
const { key } = ensureKey();

const result = await execute(() => callUpstream(key), {
  capability: 'company_query',
  policy,
  idempotencyKey: key,
});

if (!result.success) {
  console.error(errorPayload(String(result.code ?? ''), String(result.category ?? 'internal')));
}
```

## API

See the package source and [`docs/data-sdk/`](../../docs/data-sdk/README.md):

- [Retry spec](../../docs/data-sdk/retry-spec.md)
- [Idempotency](../../docs/data-sdk/idempotency.md)
- [Errors](../../docs/data-sdk/errors.md)
- [MCP generator](../../docs/data-sdk/mcp-generator.md)
- [Adoption guide](../../docs/data-sdk/adoption.md)

## Notes

- `execute` treats `maxAttempts` as **total attempts including the first call** (governance semantics);
  `@h1s97x/retry` itself treats `maxAttempts` as retries excluding the first.
- Billable or side-effect requests without an idempotency key are clamped to 1 attempt.
- `Retry-After` greater than `maxRetryAfterSeconds` (60s) aborts retrying and returns the last failure.

## License

MIT
