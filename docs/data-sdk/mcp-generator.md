# MCP 工具生成器

把 capabilities 注册表（单一真源）派生为 MCP 工具定义与可运行服务，避免在各仓手写/硬编码工具列表。
Python 实现：`data_sdk_kit.mcp`（标准库，含 stdio 与 Streamable HTTP）；TS 实现：`@h1s97x/data-sdk` 的纯函数
生成器（同口径，供 Node 侧脚本/CI 生成 `mcp/tools.json`）。

## 支持的注册表形态（自动识别）

1. **xyj-api 风格**：`{"capabilities": [{"id", "method", "path", "mcpTool", "mcpDescription", "mcpInputSchema", ...}]}`
   —— 已带 `mcpTool`/`mcpInputSchema` 时直接映射（如 xyj-api 从 `capabilities.json` 派生 5 个工具）。
2. **altdatahub 风格**：`{"tools": {"name": {"capability", "path", "description", "inputSchema"}}}`
   —— 对应 altdatahub 现有 `mcp/tools.json`。
3. **纯能力表（elecredit 风格）**：`{"capabilities": [{"id", "label", "args": {...}, "optional": [...]}]}`
   —— 缺 `mcp` 字段时按 `prefix` 派生工具名与 inputSchema，可用 `routes` 补 `method`/`path`/`timeoutKind`
   （如 elecredit 硬编码 tools，可由 `contract/capabilities.json` + `routes` 派生）。

工具名必须匹配 `^[a-z][a-z0-9_]*$`（TS `SAFE_NAME` / Python `SAFE_NAME`）；结果默认截断上限 40000 字符
（`DEFAULT_MAX_CHARS` / `MCP_MAX_CHARS`，最小 2000）。

## Python CLI

```bash
# 生成 tools.json（altdatahub 形态）或工具列表（--format list）
python -m data_sdk_kit.mcp generate --from contract/capabilities.json --format tools-json -o mcp/tools.json

# 纯能力表 + routes（elecredit）
python -m data_sdk_kit.mcp generate \
  --from contract/capabilities.json --routes contract/routes.json --prefix elecredit \
  --format list -o mcp/tools.json

# 启动 stdio MCP 服务
python -m data_sdk_kit.mcp serve --registry contract/capabilities.json --service-url http://127.0.0.1:8804

# 启动 Streamable HTTP（无状态 POST /mcp）
python -m data_sdk_kit.mcp serve --registry contract/capabilities.json --http --port 8805 \
  --auth-token "$MCP_AUTH_TOKEN" --allowed-cidrs 127.0.0.1/32 --rate-limit-per-min 120
```

`serve` 会先 `validate_registry(tools, require_path=True)`，注册表有问题直接退出码 1。
HTTP 入站安全：非回环监听且未配置 `MCP_AUTH_TOKEN` 时拒绝启动；支持 `MCP_ALLOWED_CIDRS` 白名单与每分钟限流
（默认 120）。服务端默认名 `toolkit-data-sdk-mcp`。

## Python API

```python
from data_sdk_kit.mcp import (
    McpServer, load_registry, normalize_registry, validate_registry,
    tool_definitions, generate_tools_json, validate_args, truncate_result,
)

tools = load_registry("contract/capabilities.json", routes=routes_dict)
problems = validate_registry(tools, require_path=True)
server = McpServer(tools, service_url="http://127.0.0.1:8804", service_token=token)
server.run_stdio()          # 或 from data_sdk_kit.mcp.http import serve; serve(server, port=8805)
```

协议：JSON-RPC 2.0 的 `initialize` / `ping` / `tools/list` / `tools/call`；支持 MCP 协议版本
`2024-11-05`、`2025-03-26`、`2025-06-18`（默认 `2025-06-18`）。工具超时按 `timeoutKind`
（`connect` 10s / `request` 15s / `long` 60s）或自定义 `timeoutSeconds` 决定。

## TypeScript API

```ts
import {
  normalizeRegistry, validateRegistry, toolDefinitions, generateToolsJson,
  validateArgs, truncateResult, ToolSpec, SAFE_NAME, DEFAULT_MAX_CHARS,
} from '@h1s97x/data-sdk';

const tools = normalizeRegistry(registryJson, {
  prefix: 'elecredit',
  routes: routesJson,
  defaultMethod: 'GET',
});
const problems = validateRegistry(tools);      // 空数组 = 通过
const toolsJson = generateToolsJson(tools);    // 写成 mcp/tools.json
const defs = toolDefinitions(tools);           // MCP tools/list 形态
const err = validateArgs(tools[0], { company: 'x' }); // null = 合法
const trimmed = truncateResult(bigResultObject, 40000); // 结果过大时截断并附提示
```

## 示例文件（`examples/data-sdk/`）

| 文件 | 形态 |
| --- | --- |
| `xyj-capabilities.json` | xyj-api 风格（带 mcpTool/mcpInputSchema） |
| `altdatahub-tools.json` | altdatahub 工具表 |
| `elecredit-capabilities.json` + `elecredit-routes.json` | 纯能力表 + routes 派生 |
| `vectors/vectors.json` + `consumer.py` / `consumer.ts` | 向量结构与消费者标记样例 |
| `legacy-governance.v1.json` | v1 治理契约兼容样例（`check_governance.py` 兼容 v1/v2） |
