"""MCP JSON-RPC 核心（stdio 默认，Streamable HTTP 见 :mod:`.http`）。

工具清单 / 输入 schema 唯一真源为 capabilities 注册表（见 :mod:`.registry`）；
本模块只做协议适配：``initialize`` / ``ping`` / ``tools/list`` / ``tools/call``，
结果与错误都转成 MCP content。
"""
from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Sequence

from .. import __version__
from ..errors import error_payload
from ..retry import CONNECT_TIMEOUT_SECONDS, LONG_REQUEST_TIMEOUT_SECONDS, REQUEST_TIMEOUT_SECONDS
from .registry import (
    DEFAULT_MAX_CHARS,
    ToolSpec,
    tool_definitions as _tool_definitions,
    truncate_result as _truncate_result,
    validate_args,
)

logger = logging.getLogger("data_sdk_kit.mcp")

PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
DEFAULT_PROTOCOL_VERSION = "2025-06-18"


def timeout_for_tool(tool: ToolSpec) -> float:
    if tool.timeout_seconds and tool.timeout_seconds > 0:
        return float(tool.timeout_seconds)
    if tool.timeout_kind == "long":
        return LONG_REQUEST_TIMEOUT_SECONDS
    if tool.timeout_kind == "connect":
        return CONNECT_TIMEOUT_SECONDS
    return REQUEST_TIMEOUT_SECONDS


class McpServer:
    """把能力注册表暴露成 MCP tools 的可复用实现。"""

    def __init__(
        self,
        tools: Sequence[ToolSpec],
        *,
        service_url: str,
        service_token: str = "",
        max_chars: int | None = None,
        server_name: str = "toolkit-data-sdk-mcp",
        server_version: str = __version__,
    ):
        self.tools = list(tools)
        self._by_name = {tool.name: tool for tool in self.tools}
        self.service_url = service_url.rstrip("/")
        self.service_token = service_token
        self.max_chars = self._resolve_max_chars(max_chars)
        self.server_name = server_name
        self.server_version = server_version

    @staticmethod
    def _resolve_max_chars(value: int | None) -> int:
        if value is not None:
            return max(2000, int(value))
        try:
            return max(2000, int(os.getenv("MCP_MAX_CHARS", str(DEFAULT_MAX_CHARS))))
        except (TypeError, ValueError):
            return DEFAULT_MAX_CHARS

    def tool_definitions(self) -> list[dict[str, Any]]:
        return _tool_definitions(self.tools)

    def call_service(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        method: str = "GET",
        *,
        timeout: float = REQUEST_TIMEOUT_SECONDS,
    ) -> dict[str, Any]:
        """调用能力服务；HTTP/网络异常转成结构化错误信封（可被测试 monkeypatch）。"""
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.service_token:
            headers["Authorization"] = "Bearer " + self.service_token
        params = params or {}
        url = self.service_url + path
        data: bytes | None = None
        if method == "POST":
            data = json.dumps(params, ensure_ascii=False).encode("utf-8")
        elif params:
            query = urllib.parse.urlencode(
                {k: v for k, v in params.items() if v is not None}, doseq=True
            )
            if query:
                url += ("&" if "?" in url else "?") + query
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                return json.loads(exc.read().decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                if exc.code in (401, 403):
                    category = "authentication"
                elif exc.code == 429:
                    category = "rate_limit"
                elif exc.code >= 500:
                    category = "upstream"
                else:
                    category = "validation"
                return error_payload(
                    f"HTTP_{exc.code}", category, message=f"HTTP {exc.code}", retryable=exc.code >= 500
                )
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            return error_payload(
                "TRANSPORT_ERROR", "transport", message=f"能力服务不可达: {exc}", retryable=True
            )

    def _resolve_path(self, tool: ToolSpec, arguments: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        path = tool.path
        remaining = dict(arguments)
        for key, value in list(arguments.items()):
            placeholder = "{" + key + "}"
            if placeholder in path:
                path = path.replace(placeholder, urllib.parse.quote(str(value), safe=""))
                remaining.pop(key, None)
        return path, remaining

    def call_tool(self, name: str, arguments: Any) -> dict[str, Any]:
        tool = self._by_name.get(name)
        if tool is None:
            return {"content": [{"type": "text", "text": f"未知工具: {name}"}], "isError": True}
        error = validate_args(tool, arguments)
        if error:
            return {"content": [{"type": "text", "text": error}], "isError": True}
        path, remaining = self._resolve_path(tool, dict(arguments or {}))
        if not path:
            return {
                "content": [{"type": "text", "text": f"工具 {name} 未配置 path"}],
                "isError": True,
            }
        body = self.call_service(
            path,
            remaining if tool.method != "GET" or remaining else None,
            method=tool.method,
            timeout=timeout_for_tool(tool),
        )
        failed = body.get("success") is False
        text = json.dumps(_truncate_result(body, self.max_chars), ensure_ascii=False)
        return {"content": [{"type": "text", "text": text}], "isError": failed}

    def handle_request(self, request: Any) -> dict[str, Any] | None:
        """处理一条 JSON-RPC 请求；通知（无 id）返回 ``None``。"""
        if not isinstance(request, dict):
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
        req_id = request.get("id")
        method = request.get("method")
        params = request.get("params") or {}

        if req_id is None:
            return None  # notification

        if method == "initialize":
            requested = params.get("protocolVersion", DEFAULT_PROTOCOL_VERSION)
            version = requested if requested in PROTOCOL_VERSIONS else DEFAULT_PROTOCOL_VERSION
            result: dict[str, Any] = {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": self.server_name, "version": self.server_version},
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": self.tool_definitions()}
        elif method == "tools/call":
            name = params.get("name")
            arguments = params.get("arguments") or {}
            if not isinstance(name, str):
                return {
                    "jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602, "message": "Invalid params: name required"},
                }
            return {"jsonrpc": "2.0", "id": req_id, "result": self.call_tool(name, arguments)}
        elif method in ("resources/list", "prompts/list"):
            result = {("resources" if method == "resources/list" else "prompts"): []}
        else:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": "Method not found"}}
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def run_stdio(self, input_stream: Any = None, output_stream: Any = None) -> None:
        import sys

        source = input_stream if input_stream is not None else sys.stdin
        sink = output_stream if output_stream is not None else sys.stdout
        for line in source:
            line = line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
            except ValueError:
                response: dict[str, Any] | None = {
                    "jsonrpc": "2.0", "id": None,
                    "error": {"code": -32700, "message": "Parse error"},
                }
            else:
                response = self.handle_request(request)
            if response is not None:
                sink.write(json.dumps(response, ensure_ascii=False) + "\n")
                sink.flush()
