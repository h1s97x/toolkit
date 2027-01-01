"""MCP CLI：``serve`` 启动 stdio/HTTP 服务；``generate`` 从注册表导出工具定义。

示例：

    python -m data_sdk_kit.mcp serve --registry contract/capabilities.json --service-url http://127.0.0.1:8804
    python -m data_sdk_kit.mcp serve --registry contract/capabilities.json --http --port 8805
    python -m data_sdk_kit.mcp generate --from contract/capabilities.json --format tools-json -o mcp/tools.json
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from .registry import generate_tools_json, load_registry, tool_definitions, validate_registry
from .server import DEFAULT_PROTOCOL_VERSION, McpServer


def _cmd_serve(args: argparse.Namespace) -> int:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        stream=sys.stderr,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    tools = load_registry(
        args.registry,
        prefix=args.prefix,
        default_method=args.default_method,
        routes=args.routes or None,
    )
    problems = validate_registry(tools, require_path=True)
    if problems:
        for problem in problems:
            print("  -", problem, file=sys.stderr)
        return 1
    server = McpServer(
        tools,
        service_url=args.service_url or os.getenv("MCP_SERVICE_URL", "http://127.0.0.1:8800"),
        service_token=args.service_token or os.getenv("MCP_SERVICE_TOKEN", ""),
        max_chars=args.max_chars,
        server_name=args.server_name,
    )
    if args.http:
        from .http import serve

        serve(
            server,
            host=args.host,
            port=args.port,
            auth_token=args.auth_token,
            allowed_cidrs=args.allowed_cidrs,
            rate_limit_per_min=args.rate_limit_per_min,
        )
        return 0
    server.run_stdio()
    return 0


def _cmd_generate(args: argparse.Namespace) -> int:
    tools = load_registry(
        args.source,
        prefix=args.prefix,
        default_method=args.default_method,
        routes=args.routes or None,
    )
    problems = validate_registry(tools)
    if problems:
        for problem in problems:
            print("  -", problem, file=sys.stderr)
        return 1
    if args.format == "tools-json":
        payload: object = generate_tools_json(tools)
    else:
        payload = {"version": 1, "tools": tool_definitions(tools)}
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.output and args.output != "-":
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(f"[OK] wrote {len(tools)} tools -> {target}")
    else:
        sys.stdout.write(text)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="启动 MCP 服务（默认 stdio，--http 用 Streamable HTTP）")
    serve.add_argument("--registry", required=True, help="capabilities 注册表路径")
    serve.add_argument("--service-url", default="", help="能力服务地址（默认读 MCP_SERVICE_URL）")
    serve.add_argument("--service-token", default="", help="出向调用 Token（默认读 MCP_SERVICE_TOKEN）")
    serve.add_argument("--prefix", default="", help="能力表缺 mcpTool 时派生工具名的前缀")
    serve.add_argument("--routes", default="", help="routes JSON：capability -> {method,path,timeoutKind}")
    serve.add_argument("--default-method", default="GET", help="注册表条目缺少 method 时的默认值")
    serve.add_argument("--max-chars", type=int, default=None, help="单次 tool 结果上限（默认 MCP_MAX_CHARS 或 40000）")
    serve.add_argument("--server-name", default="toolkit-data-sdk-mcp")
    serve.add_argument("--http", action="store_true", help="启用 Streamable HTTP transport")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8803)
    serve.add_argument("--auth-token", default="", help="HTTP 入站 Token（默认读 MCP_AUTH_TOKEN）")
    serve.add_argument("--allowed-cidrs", default="", help="HTTP 入站 CIDR 白名单（逗号分隔）")
    serve.add_argument("--rate-limit-per-min", type=int, default=120)
    serve.set_defaults(func=_cmd_serve)

    generate = sub.add_parser("generate", help="从注册表导出 MCP 工具定义文件")
    generate.add_argument("--from", dest="source", required=True, help="capabilities 注册表或 tools.json 路径")
    generate.add_argument("--output", "-o", default="", help="输出路径（省略或 - 写 stdout）")
    generate.add_argument("--format", choices=("tools-json", "list"), default="tools-json")
    generate.add_argument("--prefix", default="")
    generate.add_argument("--routes", default="")
    generate.add_argument("--default-method", default="GET")
    generate.set_defaults(func=_cmd_generate)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
