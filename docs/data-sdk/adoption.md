# 三仓接入指南（elecredit / altdatahub / xyj-api）

共享基线版本 `1.0.0`，本文说明如何把 toolkit 的治理基线、TS/Python 共享层接入消费仓，**不使用 npm / PyPI 发布 token**。

> 本次改动只落在 toolkit；下列步骤需在各消费仓单独提交。未执行前不影响三仓现有发布。

## 1. 治理基线：fixed vendor + pin（必须）

每个消费仓提交/维护四个文件：

```text
tools/kit_sync.py            # 从 toolkit 复制一次作为 bootstrap（与 toolkit 同版本）
contract/governance.json     # kit 权威治理契约（由 sync 覆盖，禁止手改）
tools/check_governance.py    # kit 权威校验脚本（由 sync 覆盖）
contract/kit-pin.json        # 由 sync 生成：kit / version / ref / 各文件 sha256
```

### 1.1 首次接入（在消费仓根目录）

```bash
# 1) 放入 bootstrap 脚本（二选一）
cp ../toolkit/tools/kit_sync.py tools/kit_sync.py
# 或从 GitHub 指定 tag 取：
#   curl -fsSL https://raw.githubusercontent.com/h1s97x/toolkit/data-sdk-v1.0.0/tools/kit_sync.py -o tools/kit_sync.py

# 2) 从本地 toolkit 同步（开发期），或直接从 GitHub tag/commit 浅克隆同步（CI/无本地 toolkit 时）
python tools/kit_sync.py sync --kit-dir ../toolkit --ref data-sdk-v1.0.0
python tools/kit_sync.py sync --kit-ref data-sdk-v1.0.0

# 3) 校验本地文件与 pin（漂移即 exit 1）
python tools/kit_sync.py check

# 4) 校验治理契约字段（按项目）
python tools/check_governance.py --project elecredit --metric-prefix elecredit
python tools/check_governance.py --project altdatahub --metric-prefix altdatahub
python tools/check_governance.py --project xyj-api --metric-prefix xyj

# 5) 提交
git add tools/kit_sync.py contract/governance.json tools/check_governance.py contract/kit-pin.json
git commit -m "chore: pin data-sdk governance baseline data-sdk-v1.0.0"
```

说明：

- `contract/governance.json` 同步后 `source` 为 `h1s97x/toolkit/contract/governance.json`、`version: 2`，
  `check_governance.py --project <p>` 会校验 `retry.projects.<p>.metricPrefix` 与 `--metric-prefix` 一致。
- `check --remote` 通过 GitHub Contents API 读取 `pin.ref` 对应文件并比对 sha256；私有/触发限流时设置
  `KIT_GITHUB_TOKEN`（或 `GH_TOKEN` / `GITHUB_TOKEN`）。
- kit 版本来自 toolkit 根 `kit-files.json` 的 `version`，默认 pin ref 为 `data-sdk-v<version>`。
- **不要手改** `contract/governance.json` 或 `tools/check_governance.py`：CI 会因哈希漂移失败；需要调整时改
  toolkit 的 `contract/governance.json` 并重新 `sync`。

### 1.2 CI 门禁（各仓 `.cnb.yml` 追加）

```yaml
- name: governance baseline check
  script: |
    set -e
    python tools/check_governance.py --project <project> --metric-prefix <prefix>
    python tools/kit_sync.py check
```

可选增强：`python tools/kit_sync.py check --remote`（需要外网/可用 token；CNB 内网环境若无法出网则只跑本地
`check`，由 toolkit 侧 review 保障同步内容）。

### 1.3 升级流程

1. toolkit 修改 `contract/governance.json`、或修改 `tools/check_governance.py` / `tools/kit_sync.py`，在 toolkit
   合并并升 `kit-files.json#version`，由 CNB 源仓打对应 `data-sdk-vX.Y.Z` tag（见 `cnb-mirror.md`）；
2. 消费仓运行 `python tools/kit_sync.py sync --kit-ref data-sdk-vX.Y.Z`；
3. 运行 `check` 与 `check_governance.py`，按需更新业务代码并提交 `contract/governance.json`、
   `tools/check_governance.py`、`contract/kit-pin.json`（`kit_sync.py` 本身若有更新也一并提交）。

## 2. Python 共享层（`python/data_sdk_kit`）

toolkit 的 `python/` 子是独立包 `toolkit-data-sdk`（仅标准库，模块名 `data_sdk_kit`），⚠️ **未发布 PyPI**。
消费仓不引入发布 token，二选一：

**方式 A：git 依赖钉 tag（推荐，无需复制代码）**

```bash
# 在消费仓 pyproject.toml 或 requirements 中（示例路径：service 需要）
pip install "git+https://github.com/h1s97x/toolkit.git@data-sdk-v1.0.0#subdirectory=python"
```

或在 `pyproject.toml`：

```toml
dependencies = [
  "toolkit-data-sdk @ git+https://github.com/h1s97x/toolkit.git@data-sdk-v1.0.0#subdirectory=python",
]
```

**方式 B：fixed vendor 子目录（离线/CI 出网受限时）**

```bash
mkdir -p vendor/toolkit-data-sdk
cp -R ../toolkit/python/data_sdk_kit vendor/toolkit-data-sdk/
cp ../toolkit/python/pyproject.toml vendor/toolkit-data-sdk/
# 版本号/哈希写进 README 或 contract/kit-pin.json 备注，随仓提交
pip install -e ./vendor/toolkit-data-sdk
```

注意：`data_sdk_kit` 使用**顶层模块名**，消费仓现有的 `service/retry.py`、`service/usage.py`、
`service/metrics.py` 仍保留为薄封装（re-export 或委托），避免同时安装出现同名冲突；通过 `import data_sdk_kit`
按模块引用。

### 2.1 三仓 Python 改动点

| 仓 | 现有分叉 | 接入后改动点 |
| --- | --- | --- |
| `elecredit` | `service/retry.py`（`defaultMaxAttempts` 1、`SYS005` 不重试、计费保护）<br>`service/usage.py`、`service/metrics.py`<br>`mcp/server.py` 硬编码工具列表 | `service/retry.py` 改为 `from data_sdk_kit.retry import ...` 委托（`RetryPolicy.from_governance(..., project="elecredit")` 即得默认 1 次、`SYS005` 不重试、billable=true）；`usage.py` / `metrics.py` 委托 `data_sdk_kit.usage`/`metrics`（`MetricsRenderer(project="elecredit")`）；`mcp/server.py` 改为 `McpServer(load_registry("contract/capabilities.json", prefix="elecredit", routes=...))` 或先用 `python -m data_sdk_kit.mcp generate` 生成 `mcp/tools.json` 并保持现有 `tool_definitions()` 输出不变；`contract/verify.py` 可改用 `data_sdk_kit.vectors.verify_vectors` |
| `altdatahub` | `service/retry.py`（默认 3 次、`1000`/`2000`/`3000` 不重试、`9999` 可重试）<br>`service/usage.py`、`service/metrics.py`<br>`mcp/tools.json` 由 `contract/capabilities.json` 生成 | 同上委托，policy 用 `project="altdatahub"`；`mcp/server.py` 的注册表可直接交给 `McpServer`（`load_registry("mcp/tools.json")` 或从 `contract/capabilities.json` 派生），保留 `mcp/tools.json` 的生成链路（可用 `python -m data_sdk_kit.mcp generate --from mcp/tools.json --format tools-json` 或 TS `generateToolsJson`）；`service/capabilities.py` 中 `from . import metrics, retry, usage` 调用签名保持不变 |
| `xyj-api` | `service/retry.py`（默认 1 次、`BAD_SIGNATURE`/`BAD_PUBLIC_KEY` 不重试、`_NO_RETRY_CODES`、计费+副作用）<br>`service/usage.py`（无 product_code 分桶）、`service/metrics.py`（无 `product_code` 标签、熔断 label 用 `capability`）<br>`mcp/server.py` 从 `capabilities.json` 派生 5 个 tools | policy 用 `project="xyj-api"`；metrics 用 `MetricsRenderer(project="xyj", include_product_code=False, breaker_label="capability")` 保持现有输出；`mcp/server.py` 改用 `McpServer` + `load_registry("contract/capabilities.json")`（自动识别 `mcpTool`/`mcpInputSchema`），保持 5 个工具与 `tool_definitions()` 结构；错误模型 `UpstreamError` 的 legacy `exitCode=5` 兼容解析见 `errors.md`；`service/usage.py` 如保持无 product_code 分桶可按旧版封装，或对齐统一分桶（需同步检查指标/测试断言） |

## 3. TypeScript 共享层（`@h1s97x/data-sdk`）

当前 `@h1s97x/data-sdk@0.1.0` 仅存在于 toolkit workspace，**未发布到 npm 公共源**；不是本次交付的必需步骤。
如需在消费仓使用：

- 方式 A（推荐，随制品库发布后）：CNB tag 发布到 `https://npm.cnb.cool/h1s97x/toolkit/-/packages/` 后，
  在消费仓 `.npmrc` 配置该 registry 并 `pnpm add @h1s97x/data-sdk@0.1.0 @h1s97x/errors@0.2.0 @h1s97x/retry@0.1.1`
  （版本号以 Changesets 实际 bump/发布为准）。
- 方式 B（不依赖发布）：git 依赖钉 tag（pnpm 支持 `github:h1s97x/toolkit#<tag>` 的包路径由 workspace 包名匹配；
  也可以把构建后的 `packages/data-sdk/dist` 作为 fixed vendor 文件固定在消费仓，禁止手改并由 CI 校验哈希）。

TS 侧可复用能力：`RetryPolicy.fromGovernance`、`execute`、`breakerPayload`、`DataSdkError`、`errorPayload`、
`ensureKey`/`headersFor`、`MetricsRenderer`、`validateVectors`、`normalizeRegistry`/`generateToolsJson` 等，
与 Python 侧同口径（见 `examples/data-sdk/` 与各包测试）。

## 4. 契约向量（可选）

`data_sdk_kit.vectors` / `@h1s97x/data-sdk` 的 `verifyVectors` 与三仓 `contract/verify.py` 的 vectors 校验同口径：

```bash
python -m data_sdk_kit.vectors --vectors contract/vectors.json --root .
```

要求 `vectors.json` 含 `version`、`note`、`meta.authority`、`meta.consumers` 与各行为组（非空数组、case 有唯一 `id`），
且每个消费者文件包含 `PARITY_VECTOR_VERSION: <version>`、`PARITY_COVERAGE: all`、引用 `vectors.json` 文件名的字符串
以及每个组名。示例见 `examples/data-sdk/vectors/`。

## 5. 排查

| 现象 | 原因/处理 |
| --- | --- |
| `kit-pin 缺失或非法` | 先执行 `sync` |
| `文件与 pin 不一致（发生漂移）` | 不要手改 governance/check_governance；重新 `sync` 或回退改动 |
| `pin.version 与 kit 版本不一致` | `--kit-dir` 指向的 toolkit 与 pin 版本不同，升级 toolkit 后重新 `sync` |
| `check --remote` HTTP 403/404 | 私有仓或限流，设置 `KIT_GITHUB_TOKEN` / `GH_TOKEN`；或改用本地 `check` |
| `state`/`pin` 与 GitHub tag 不一致 | 确认 tag `data-sdk-v<version>` 已在源仓创建并同步（见 `cnb-mirror.md`） |
