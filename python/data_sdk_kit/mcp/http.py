"""MCP Streamable HTTP transport（无状态单端点 ``POST /mcp``）。

与 stdio 共享 :meth:`McpServer.handle_request`。入向 ``MCP_AUTH_TOKEN`` 与
``MCP_ALLOWED_CIDRS`` 做 defence-in-depth；非回环监听无 Token 时拒绝启动。
"""
from __future__ import annotations

import hmac
import ipaddress
import json
import logging
import os
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Type

from .server import McpServer

logger = logging.getLogger("data_sdk_kit.mcp.http")


def _allowed_cidrs(raw: str) -> list[ipaddress._BaseNetwork]:
    result: list[ipaddress._BaseNetwork] = []
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        try:
            result.append(ipaddress.ip_network(item, strict=False))
        except ValueError:
            logger.error("忽略非法 CIDR: %s", item)
    return result


def make_handler(
    server: McpServer,
    *,
    auth_token: str = "",
    allowed_cidrs: str = "",
    rate_limit_per_min: int = 120,
) -> Type[BaseHTTPRequestHandler]:
    cidrs = _allowed_cidrs(allowed_cidrs)
    window: deque[float] = deque()

    def rate_allow() -> bool:
        limit = max(1, int(rate_limit_per_min))
        now = time.monotonic()
        while window and window[0] <= now - 60:
            window.popleft()
        if len(window) >= limit:
            return False
        window.append(now)
        return True

    class Handler(BaseHTTPRequestHandler):
        server_version = "toolkit-data-sdk-mcp-http/1.0"

        def log_message(self, fmt: str, *args: Any) -> None:
            logger.info("%s - %s", self.address_string(), fmt % args)

        def _send(self, status: int, payload: dict[str, Any] | None = None, version: str = "") -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else b""
            self.send_response(status)
            if payload is not None:
                self.send_header("Content-Type", "application/json; charset=utf-8")
            if version:
                self.send_header("MCP-Protocol-Version", version)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if body:
                self.wfile.write(body)

        def _authorized(self) -> bool:
            if auth_token:
                presented = self.headers.get("Authorization", "").removeprefix("Bearer ")
                if not hmac.compare_digest(presented, auth_token):
                    self._send(401, {"jsonrpc": "2.0", "error": {"code": -32001, "message": "Unauthorized"}})
                    return False
            if cidrs:
                try:
                    address = ipaddress.ip_address(self.client_address[0])
                except ValueError:
                    self._send(403, {"jsonrpc": "2.0", "error": {"code": -32003, "message": "Forbidden"}})
                    return False
                if not any(address in cidr for cidr in cidrs):
                    self._send(403, {"jsonrpc": "2.0", "error": {"code": -32003, "message": "Forbidden"}})
                    return False
            if not rate_allow():
                self._send(429, {"jsonrpc": "2.0", "error": {"code": -32029, "message": "Rate limited"}})
                return False
            return True

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0].rstrip("/") or "/"
            if path == "/healthz":
                self._send(200, {"status": "ok"})
            elif path == "/mcp":
                self._send(
                    405,
                    {"jsonrpc": "2.0", "error": {"code": -32000, "message": "SSE stream not supported (stateless mode)"}},
                )
            else:
                self._send(404, {"jsonrpc": "2.0", "error": {"code": -32000, "message": "Not found"}})

        def do_POST(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0].rstrip("/") or "/"
            if path != "/mcp":
                self._send(404, {"jsonrpc": "2.0", "error": {"code": -32000, "message": "Not found"}})
                return
            if not self._authorized():
                return
            length = min(int(self.headers.get("Content-Length", "0") or "0"), 1024 * 1024)
            raw = self.rfile.read(length)
            try:
                request = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self._send(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
                return
            version = self.headers.get("MCP-Protocol-Version", "")
            if isinstance(request, list):
                responses = [server.handle_request(item) for item in request]
                responses = [item for item in responses if item is not None]
                if responses:
                    self._send_json(responses, version)
                else:
                    self._send(202, None)
                return
            response = server.handle_request(request)
            if response is None:
                self._send(202, None)
                return
            self._send_json(response, version)

        def _send_json(self, payload: Any, version: str = "") -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            if version:
                self.send_header("MCP-Protocol-Version", version)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Handler


def serve(
    server: McpServer,
    *,
    host: str = "127.0.0.1",
    port: int = 8803,
    auth_token: str = "",
    allowed_cidrs: str = "",
    rate_limit_per_min: int = 120,
) -> ThreadingHTTPServer:
    token = auth_token or os.getenv("MCP_AUTH_TOKEN", "")
    cidrs = allowed_cidrs or os.getenv("MCP_ALLOWED_CIDRS", "")
    loopback = host in ("127.0.0.1", "localhost", "::1")
    if not loopback and not token:
        raise ValueError("非回环监听必须设置 MCP_AUTH_TOKEN（或 --auth-token）")
    handler = make_handler(
        server, auth_token=token, allowed_cidrs=cidrs, rate_limit_per_min=rate_limit_per_min
    )
    httpd = ThreadingHTTPServer((host, port), handler)
    logger.info("MCP HTTP 服务监听 http://%s:%s/mcp", host, port)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return httpd
