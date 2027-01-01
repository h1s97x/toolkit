"""capabilities 注册表 → MCP 工具生成器与通用 MCP 服务端。"""

from __future__ import annotations

from .registry import (
    DEFAULT_MAX_CHARS,
    ToolSpec,
    generate_tools_json,
    load_registry,
    normalize_registry,
    tool_definitions,
    truncate_result,
    validate_args,
    validate_registry,
)
from .server import DEFAULT_PROTOCOL_VERSION, PROTOCOL_VERSIONS, McpServer, timeout_for_tool

__all__ = [
    "DEFAULT_MAX_CHARS",
    "DEFAULT_PROTOCOL_VERSION",
    "McpServer",
    "PROTOCOL_VERSIONS",
    "ToolSpec",
    "generate_tools_json",
    "load_registry",
    "normalize_registry",
    "timeout_for_tool",
    "tool_definitions",
    "truncate_result",
    "validate_args",
    "validate_registry",
]
