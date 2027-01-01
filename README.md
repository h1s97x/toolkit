# Toolkit

Shared infrastructure packages for the product group — reducing duplication and technical debt.

`toolkit` is a pnpm-workspace monorepo providing a set of reusable, independently-publishable TypeScript packages for building robust Node / browser / Next.js / React applications, organized into **core → base → tool → business** layers.

## Documentation

📖 **[Code Wiki](./docs/wiki/README.md)** — full architecture, module responsibilities, API reference, dependency graph and run/publish instructions.

| Doc                                                                | Content                                                         |
| ------------------------------------------------------------------ | --------------------------------------------------------------- |
| [00 · Overview](./docs/wiki/00-overview.md)                        | Positioning, layering, package list, architecture diagram       |
| [01 · Architecture & Dependencies](./docs/wiki/01-architecture.md) | Monorepo layout, dependency graph, layer constraints, data flow |
| [02 · Modules & Layers](./docs/wiki/02-modules.md)                 | Per-package file breakdown and key design decisions             |
| [03 · API Reference](./docs/wiki/03-api-reference.md)              | All public exports with signatures                              |
| [04 · Build, Test & Release](./docs/wiki/04-build-and-release.md)  | Scripts, unbuild/vitest config, Changesets, CNB pipeline        |
| [05 · Development Guide](./docs/wiki/05-development.md)            | Workflows, conventions, FAQ, design tradeoffs                   |

### Data-SDK shared baseline

📦 **[docs/data-sdk](./docs/data-sdk/README.md)** — governance contract, retry/idempotency/error model spec,
MCP generator, Python stdlib package and adoption guide for `elecredit` / `altdatahub` / `xyj-api`.

| Doc                                                                  | Content                                                          |
| -------------------------------------------------------------------- | ---------------------------------------------------------------- |
| [data-sdk/README](./docs/data-sdk/README.md)                         | Overview, layout, version and quick verification                 |
| [data-sdk/retry-spec](./docs/data-sdk/retry-spec.md)                 | Timeouts, retry limits, backoff/jitter, Retry-After, breaker     |
| [data-sdk/idempotency](./docs/data-sdk/idempotency.md)               | `Idempotency-Key` contract and helpers                           |
| [data-sdk/errors](./docs/data-sdk/errors.md)                         | Unified error model: category / retryable / exitCode             |
| [data-sdk/mcp-generator](./docs/data-sdk/mcp-generator.md)           | Capabilities registry → MCP tools generator and server           |
| [data-sdk/adoption](./docs/data-sdk/adoption.md)                     | Consumer repo integration steps, CI gates and upgrade flow       |
| [data-sdk/cnb-mirror](./docs/data-sdk/cnb-mirror.md)                 | CNB source repo vs GitHub mirror, pipelines, baseline tag notes  |

Shared baseline files: `contract/governance.json`, `tools/check_governance.py`, `tools/kit_sync.py`,
`kit-files.json`; Python package in `python/` (`data_sdk_kit`, stdlib only); examples in `examples/data-sdk/`.

## Packages

| Package                                           | Version | Layer    | Description                                                                                                |
| ------------------------------------------------- | ------- | -------- | ---------------------------------------------------------------------------------------------------------- |
| [@h1s97x/errors](./packages/errors)               | 0.2.0   | Core     | Unified error hierarchy (`BaseError`, `ExternalServiceError`, `RateLimitError`, …)                         |
| [@h1s97x/result](./packages/result)               | 0.1.1   | Core     | Type-safe `Result<T, E>` and `Option<T>` for functional error handling                                     |
| [@h1s97x/logger](./packages/logger)               | 0.1.1   | Base     | Universal isomorphic logger with structured JSON output, child loggers, pluggable transports and redaction |
| [@h1s97x/token-bucket](./packages/token-bucket)   | 0.1.1   | Base     | Token-bucket rate limiter for Node.js and browser                                                          |
| [@h1s97x/request-queue](./packages/request-queue) | 0.1.2   | Tool     | FIFO request queue manager with rate limiting                                                              |
| [@h1s97x/retry](./packages/retry)                 | 0.1.1   | Tool     | Type-safe retry logic with exponential backoff and jitter                                                  |
| [@h1s97x/api-client](./packages/api-client)       | 0.1.2   | Business | Type-safe API response format (server) and HTTP client (browser) for Next.js                               |
| [@h1s97x/react-hooks](./packages/react-hooks)     | 0.1.2   | Business | Production-ready React hooks: debounce, async state, mobile detection, API fetch                           |
| [@h1s97x/data-sdk](./packages/data-sdk)           | 0.1.0   | Business | Data-SDK shared baseline: governance retry policy, error model, idempotency, MCP generator (TS)            |

### Dependency layering

```
errors (core, no deps)          token-bucket (no deps)
├── logger                      └── request-queue (token-bucket + errors)
├── api-client (errors + logger)     ← business layer
└── react-hooks (errors + logger)    ← business layer

result → retry
```

Packages are organized into **core → base → tool → business** layers and can be reused and published independently.

## Setup

```bash
pnpm install
pnpm build
pnpm test

# Python shared layer (stdlib only)
python3 -m unittest discover -s python/tests
```

## Publishing

We use [Changesets](https://github.com/changesets/changesets) for versioning and publishing.

```bash
# 1. Record a changeset
pnpm changeset

# 2. Bump versions
pnpm changeset:version

# 3. Publish (or via GitHub Actions)
pnpm changeset:publish
```

## License

MIT
