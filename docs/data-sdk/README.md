# data-sdk 共享基线

`data-sdk` 是 toolkit 中面向数据 SDK（`elecredit` / `altdatahub` / `xyj-api`）的共享层，包含两层：

| 层 | 位置 | 形态 | 说明 |
| --- | --- | --- | --- |
| TypeScript | [`packages/data-sdk`](../../packages/data-sdk)（`@h1s97x/data-sdk`） | pnpm 包 | 复用 `@h1s97x/errors` / `@h1s97x/retry`，提供治理策略、错误模型、幂等、usage/metrics、向量校验、MCP 生成器 |
| Python | [`python/`](../../python) | 独立子包（`toolkit-data-sdk`） | 仅标准库（Python ≥3.10），模块名 `data_sdk_kit`，与 TS 侧同口径 |
| 治理基线 | [`contract/governance.json`](../../contract/governance.json) | 单一真源 JSON | 重试/超时/错误模型/信封/usage/metrics/日志的权威契约 |
| 同步与校验 | [`tools/kit_sync.py`](../../tools/kit_sync.py)、[`tools/check_governance.py`](../../tools/check_governance.py) | stdlib 脚本 | 消费者仓库 fixed vendor 钉版本、防漂移校验 |
| 示例 | [`examples/data-sdk/`](../../examples/data-sdk) | JSON/TS/Python | 三仓注册表形态与契约向量样例 |

不需要 npm / PyPI 发布 token：消费者通过 `tools/kit_sync.py` 复制治理文件并写入 `contract/kit-pin.json`（版本 + ref + sha256），CI 运行 `check` 即可阻止漂移。

## 文档索引

| 文档 | 内容 |
| --- | --- |
| [retry-spec.md](./retry-spec.md) | 超时、重试次数、退避/抖动、`Retry-After`、计费/副作用保护、熔断 |
| [idempotency.md](./idempotency.md) | `Idempotency-Key` 契约、生成/校验、与重试的关系 |
| [errors.md](./errors.md) | 统一错误模型：`category` / `retryable` / `exitCode` 与迁移说明 |
| [mcp-generator.md](./mcp-generator.md) | capabilities 注册表 → MCP 工具生成器与 stdio/HTTP 服务 |
| [adoption.md](./adoption.md) | 三仓接入命令、改动点、CI 门禁、升级流程 |
| [cnb-mirror.md](./cnb-mirror.md) | CNB 源仓与 GitHub 镜像、流水线与发布说明 |

## 快速验证（toolkit 仓库内）

```bash
# TypeScript
pnpm lint && pnpm type-check && pnpm build && pnpm test

# Python（仅标准库）
python3 -m unittest discover -s python/tests

# 治理契约自检
python3 tools/check_governance.py --project altdatahub --metric-prefix altdatahub
python3 tools/check_governance.py --project elecredit --metric-prefix elecredit
python3 tools/check_governance.py --project xyj-api --metric-prefix xyj
```

## 版本

- 共享基线版本由 [`kit-files.json`](../../kit-files.json) 的 `version` 字段声明（当前 `1.0.0`）。
- 消费者 pin 的默认 ref 为 `data-sdk-v<version>`（如 `data-sdk-v1.0.0`）。
- `@h1s97x/data-sdk` 的 npm 版本独立演进（当前 `0.1.0`），随 Changesets / CNB tag 流水线发布。
