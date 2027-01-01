"""从 capabilities 注册表派生 MCP 工具（单一真源，参考 xyj-api 的 capabilities.json 模式）。

支持三种注册表形态，自动识别：
1. xyj-api 风格：``{"capabilities": [{"id","method","path","mcpTool","mcpDescription","mcpInputSchema",...}]}``
2. altdatahub 风格：``{"tools": {"name": {"capability","path","description","inputSchema"}}}``
3. 纯能力表（elecredit 风格）：``{"capabilities": [{"id","label","args":{...}}]}``，
   缺 mcp 字段时按 ``prefix`` 派生工具名与 inputSchema（可用 ``routes`` 补 method/path）。
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

from .. import __version__

SAFE_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
DEFAULT_MAX_CHARS = 40000


@dataclass
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]
    method: str = "GET"
    path: str = ""
    capability: str = ""
    auth: bool = True
    requires_gateway: bool = False
    timeout_kind: str = "request"
    timeout_seconds: float | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def mcp_definition(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }

    def to_tools_json_entry(self) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "capability": self.capability or self.name,
            "path": self.path,
            "description": self.description,
            "inputSchema": self.input_schema,
        }
        if self.method:
            entry["method"] = self.method
        if self.timeout_kind != "request":
            entry["timeoutKind"] = self.timeout_kind
        return entry


def _route_for(routes: dict[str, Any] | None, *keys: str) -> dict[str, Any]:
    if not routes:
        return {}
    for key in keys:
        if key and key in routes:
            value = routes[key]
            return value if isinstance(value, dict) else {}
    return {}


def _schema_from_args(entry: dict[str, Any]) -> dict[str, Any]:
    args = entry.get("args")
    if not isinstance(args, dict) or not args:
        return {"type": "object", "properties": {}, "additionalProperties": False}
    optional = entry.get("optional")
    optional_set = set(optional) if isinstance(optional, list) else set()
    properties = {
        str(key): {"type": "string", "description": f"对应上游参数 {value}"}
        for key, value in args.items()
    }
    required = [str(key) for key in args if str(key) not in optional_set]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }
    if required:
        schema["required"] = required
    return schema


def _timeout_from(entry: dict[str, Any], route: dict[str, Any]) -> tuple[str, float | None]:
    kind = entry.get("timeoutKind") or route.get("timeoutKind")
    seconds = entry.get("timeoutSeconds") or route.get("timeoutSeconds")
    if kind not in ("connect", "request", "long"):
        kind = "long" if isinstance(seconds, (int, float)) and seconds > 15 else "request"
    return str(kind), float(seconds) if isinstance(seconds, (int, float)) else None


def _spec_from_capability(
    entry: dict[str, Any],
    *,
    prefix: str,
    default_method: str,
    routes: dict[str, Any] | None,
) -> ToolSpec | None:
    if entry.get("mcp") is False:
        return None
    capability = str(entry.get("id") or "")
    name = entry.get("mcpTool")
    if not name:
        if not prefix:
            return None
        name = f"{prefix}_{capability}" if capability else ""
    if not name:
        return None
    route = _route_for(routes, str(name), capability)
    description = str(
        entry.get("mcpDescription")
        or entry.get("summary")
        or entry.get("label")
        or entry.get("cnName")
        or capability
        or name
    )
    schema = entry.get("mcpInputSchema")
    if not isinstance(schema, dict):
        schema = _schema_from_args(entry)
    method = str(entry.get("method") or route.get("method") or default_method).upper()
    path = str(entry.get("path") or entry.get("pathTemplate") or route.get("path") or "")
    timeout_kind, timeout_seconds = _timeout_from(entry, route)
    return ToolSpec(
        name=str(name),
        description=description,
        input_schema=schema,
        method=method,
        path=path,
        capability=capability or str(name),
        auth=bool(entry.get("auth", True)),
        requires_gateway=bool(entry.get("requiresGateway", False)),
        timeout_kind=timeout_kind,
        timeout_seconds=timeout_seconds,
        extra={
            "skillCommand": entry.get("skillCommand", ""),
            "scope": entry.get("scope", ""),
        },
    )


def _spec_from_tools_entry(
    name: str,
    entry: dict[str, Any],
    *,
    default_method: str,
    routes: dict[str, Any] | None,
) -> ToolSpec | None:
    if entry.get("mcp") is False:
        return None
    capability = str(entry.get("capability") or name)
    route = _route_for(routes, name, capability)
    schema = entry.get("inputSchema")
    if not isinstance(schema, dict):
        schema = {"type": "object", "properties": {}, "additionalProperties": False}
    method = str(entry.get("method") or route.get("method") or default_method).upper()
    path = str(entry.get("path") or route.get("path") or "")
    timeout_kind, timeout_seconds = _timeout_from(entry, route)
    return ToolSpec(
        name=name,
        description=str(entry.get("description") or capability),
        input_schema=schema,
        method=method,
        path=path,
        capability=capability,
        auth=bool(entry.get("auth", True)),
        requires_gateway=bool(entry.get("requiresGateway", False)),
        timeout_kind=timeout_kind,
        timeout_seconds=timeout_seconds,
        extra={"skillCommand": entry.get("skillCommand", ""), "scope": entry.get("scope", "")},
    )


def normalize_registry(
    data: dict[str, Any],
    *,
    prefix: str = "",
    default_method: str = "GET",
    routes: dict[str, Any] | None = None,
) -> list[ToolSpec]:
    tools: list[ToolSpec] = []
    if isinstance(data.get("tools"), dict):
        for name, entry in data["tools"].items():
            if not isinstance(entry, dict):
                continue
            spec = _spec_from_tools_entry(str(name), entry, default_method=default_method, routes=routes)
            if spec is not None:
                tools.append(spec)
        return tools
    capabilities = data.get("capabilities")
    if isinstance(capabilities, list):
        for entry in capabilities:
            if not isinstance(entry, dict):
                continue
            spec = _spec_from_capability(entry, prefix=prefix, default_method=default_method, routes=routes)
            if spec is not None:
                tools.append(spec)
        return tools
    return tools


def validate_registry(tools: Sequence[ToolSpec], *, require_path: bool = False) -> list[str]:
    problems: list[str] = []
    seen: set[str] = set()
    for tool in tools:
        if not SAFE_NAME.match(tool.name):
            problems.append(f"工具名非法（需 ^[a-z][a-z0-9_]*$）: {tool.name!r}")
        if tool.name in seen:
            problems.append(f"重复工具名: {tool.name}")
        seen.add(tool.name)
        if not tool.description.strip():
            problems.append(f"{tool.name}: description 不能为空")
        if not isinstance(tool.input_schema, dict) or tool.input_schema.get("type") != "object":
            problems.append(f"{tool.name}: inputSchema 必须是 type=object 的对象")
        if require_path and not tool.path:
            problems.append(f"{tool.name}: 缺少 path（可在注册表或 routes 文件里提供）")
        if tool.method not in ("GET", "POST", "PUT", "DELETE", "PATCH"):
            problems.append(f"{tool.name}: 不支持的 HTTP method {tool.method!r}")
    return problems


def load_registry(
    path: str | Path,
    *,
    prefix: str = "",
    default_method: str = "GET",
    routes: dict[str, Any] | str | Path | None = None,
    only_mcp: bool = True,
) -> list[ToolSpec]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    route_map: dict[str, Any] | None = None
    if isinstance(routes, (str, Path)):
        route_map = json.loads(Path(routes).read_text(encoding="utf-8"))
    elif isinstance(routes, dict):
        route_map = routes
    tools = normalize_registry(data, prefix=prefix, default_method=default_method, routes=route_map)
    if not only_mcp and isinstance(data.get("capabilities"), list):
        existing = {tool.name for tool in tools}
        for entry in data["capabilities"]:
            if not isinstance(entry, dict):
                continue
            cap_id = str(entry.get("id") or "")
            name = str(entry.get("mcpTool") or (f"{prefix}_{cap_id}" if prefix else cap_id))
            if name and name not in existing:
                spec = _spec_from_capability(
                    {**entry, "mcpTool": name}, prefix=prefix, default_method=default_method, routes=route_map
                )
                if spec is not None:
                    tools.append(spec)
                    existing.add(name)
    return tools


def tool_definitions(tools: Sequence[ToolSpec]) -> list[dict[str, Any]]:
    return [tool.mcp_definition() for tool in tools]


def generate_tools_json(tools: Sequence[ToolSpec]) -> dict[str, Any]:
    return {
        "version": 1,
        "tools": {tool.name: tool.to_tools_json_entry() for tool in tools},
    }


def _type_ok(expected: str, value: Any) -> bool:
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    return True


def validate_args(tool: ToolSpec, args: Any) -> str | None:
    """按 inputSchema 校验参数；返回错误文案，None 表示通过。"""
    if not SAFE_NAME.match(tool.name):
        return "工具名非法"
    if not isinstance(args, dict):
        return "arguments 必须是对象"
    schema = tool.input_schema or {}
    properties = schema.get("properties") or {}
    if schema.get("additionalProperties") is False:
        unknown = set(args) - set(properties)
        if unknown:
            return f"未知参数: {', '.join(sorted(unknown))}"
    for key in schema.get("required", []) or []:
        value = args.get(key)
        prop = properties.get(key) or {}
        expected = prop.get("type", "string")
        if value is None:
            return f"缺少或非法参数: {key}"
        if expected == "string":
            if not isinstance(value, str) or not value.strip():
                return f"缺少或非法参数: {key}"
        elif not _type_ok(expected, value):
            return f"缺少或非法参数: {key}"
        enum = prop.get("enum")
        if isinstance(enum, list) and enum and value not in enum:
            return f"参数 {key} 不在允许取值内"
    for key, value in args.items():
        if value is None or key not in properties:
            continue
        prop = properties[key] or {}
        expected = prop.get("type")
        if expected and not _type_ok(expected, value):
            return f"参数 {key} 类型不合法（需要 {expected}）"
        enum = prop.get("enum")
        if isinstance(enum, list) and enum and value not in enum:
            return f"参数 {key} 不在允许取值内"
    return None


def truncate_result(
    body: dict[str, Any],
    max_chars: int = DEFAULT_MAX_CHARS,
    *,
    hint: str = "结果过大，请缩小查询范围或通过 Skill 脚本获取完整响应",
) -> dict[str, Any]:
    """超过上限时返回结构化摘要（合法 JSON），不回传半截内容。"""
    text = json.dumps(body, ensure_ascii=False)
    if len(text) <= max(default_chars_floor(), max_chars):
        return body
    data = body.get("data")
    data_keys = sorted(str(k) for k in data) if isinstance(data, dict) else []
    return {
        "success": body.get("success"),
        "capability": body.get("capability"),
        "_truncated": True,
        "size_chars": len(text),
        "available_keys": data_keys,
        "top_level_keys": list(body.keys()),
        "hint": hint,
    }


def default_chars_floor() -> int:
    return 2000


def server_info(name: str = "toolkit-data-sdk-mcp", version: str = __version__) -> dict[str, Any]:
    return {"name": name, "version": version}


def iter_tool_names(tools: Iterable[ToolSpec]) -> list[str]:
    return [tool.name for tool in tools]
