---
'@h1s97x/data-sdk': minor
'@h1s97x/errors': minor
'@h1s97x/retry': minor
---

feat: add data-sdk shared baseline

- new `@h1s97x/data-sdk` package: governance-driven retry policy, unified error model (category / retryable / exitCode), idempotency helpers, usage/metrics, contract vectors validation and capabilities-to-MCP generator
- `@h1s97x/errors`: optional `category`, `retryable`, `exitCode` fields on `BaseError` / serialized errors (backwards compatible)
- `@h1s97x/retry`: optional `jitterFraction`, `getRetryAfter`, `maxRetryAfterDelay`, `sleep`, `random` options and exported `parseRetryAfter` (backwards compatible)
- Python shared package `toolkit-data-sdk` (`python/data_sdk_kit`, stdlib only) aligned with the TS implementation
- governance baseline single source `contract/governance.json` + `tools/check_governance.py` + `tools/kit_sync.py` fixed-vendor pinning, plus docs under `docs/data-sdk/`
