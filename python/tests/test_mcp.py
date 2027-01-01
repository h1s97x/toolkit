"""MCP 注册表派生 / 参数校验 / 结果截断 / 协议 / HTTP transport 测试。"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from data_sdk_kit.mcp import McpServer, generate_tools_json, load_registry, tool_definitions  # noqa: E402
from data_sdk_kit.mcp import __main__ as mcp_cli  # noqa: E402
from data_sdk_kit.mcp import registry, server as mcp_server  # noqa: E402
from data_sdk_kit.mcp.http import make_handler  # noqa: E402

EXAMPLES = ROOT / "examples" / "data-sdk"


class RegistryTests(unittest.TestCase):
    def test_xyj_style_registry(self):
        tools = load_registry(EXAMPLES / "xyj-capabilities.json")
        self.assertEqual([t.name for t in tools], ["xyj_capabilities", "xyj_report_apply"])
        report = tools[1]
        self.assertEqual(report.method, "POST")
        self.assertEqual(report.path, "/v1/query/report-apply")
        self.assertEqual(report.timeout_kind, "long")
        self.assertIn("company_name", report.input_schema["required"])
        defs = tool_definitions(tools)
        self.assertEqual(defs[0]["inputSchema"]["additionalProperties"], False)

    def test_altdatahub_style_registry(self):
        tools = load_registry(EXAMPLES / "altdatahub-tools.json")
        self.assertEqual([t.name for t in tools], ["altdatahub_categories", "altdatahub_catalog"])
        self.assertEqual(tools[0].method, "GET")
        self.assertEqual(tools[1].path, "/v1/catalog")
        self.assertEqual(registry.validate_registry(tools, require_path=True), [])

    def test_elecredit_style_with_prefix_and_routes(self):
        tools = load_registry(
            EXAMPLES / "elecredit-capabilities.json",
            prefix="elecredit",
            default_method="POST",
            routes=EXAMPLES / "elecredit-routes.json",
        )
        self.assertEqual([t.name for t in tools], ["elecredit_basic", "elecredit_shareholding", "elecredit_normalize"])
        holding = tools[1]
        self.assertEqual(holding.path, "/v1/query/shareholding")
        self.assertEqual(holding.timeout_kind, "long")
        self.assertEqual(holding.input_schema["required"], ["company_name"])
        self.assertIn("level", holding.input_schema["properties"])
        self.assertEqual(registry.validate_registry(tools, require_path=True), [])

    def test_capabilities_without_prefix_and_mcp_fields_skipped(self):
        tools = load_registry(EXAMPLES / "elecredit-capabilities.json")
        self.assertEqual(tools, [])

    def test_generate_tools_json_round_trip(self):
        tools = load_registry(EXAMPLES / "xyj-capabilities.json")
        payload = generate_tools_json(tools)
        self.assertEqual(payload["version"], 1)
        self.assertIn("xyj_report_apply", payload["tools"])
        self.assertEqual(payload["tools"]["xyj_report_apply"]["method"], "POST")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tools.json"
            path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            rebuilt = load_registry(path)
        self.assertEqual([t.name for t in rebuilt], [t.name for t in tools])
        self.assertEqual(rebuilt[1].input_schema, tools[1].input_schema)

    def test_validate_registry_problems(self):
        bad = [
            registry.ToolSpec(name="Bad-Name", description="x", input_schema={"type": "object"}, path="/x"),
            registry.ToolSpec(name="ok", description="x", input_schema={"type": "object"}, path="/x"),
            registry.ToolSpec(name="ok", description="x", input_schema={"type": "array"}, path="/x"),
            registry.ToolSpec(name="nopath", description="x", input_schema={"type": "object"}),
        ]
        problems = registry.validate_registry(bad, require_path=True)
        joined = "\n".join(problems)
        self.assertIn("工具名非法", joined)
        self.assertIn("重复工具名", joined)
        self.assertIn("inputSchema", joined)
        self.assertIn("缺少 path", joined)


class ValidateArgsTests(unittest.TestCase):
    def setUp(self):
        self.tools = {t.name: t for t in load_registry(EXAMPLES / "xyj-capabilities.json")}
        self.report = self.tools["xyj_report_apply"]

    def test_valid(self):
        self.assertIsNone(registry.validate_args(
            self.report,
            {"company_name": "X", "nsrsbh": "Y", "report_key": "Z"},
        ))

    def test_unknown_arg(self):
        error = registry.validate_args(
            self.report,
            {"company_name": "X", "nsrsbh": "Y", "report_key": "Z", "extra": "1"},
        )
        self.assertEqual(error, "未知参数: extra")

    def test_missing_and_empty(self):
        self.assertEqual(
            registry.validate_args(self.report, {"nsrsbh": "Y", "report_key": "Z"}),
            "缺少或非法参数: company_name",
        )
        self.assertEqual(
            registry.validate_args(self.report, {"company_name": "  ", "nsrsbh": "Y", "report_key": "Z"}),
            "缺少或非法参数: company_name",
        )

    def test_non_dict(self):
        self.assertEqual(registry.validate_args(self.report, []), "arguments 必须是对象")

    def test_types_enum_optional(self):
        tool = registry.ToolSpec(
            name="t",
            description="d",
            input_schema={
                "type": "object",
                "properties": {
                    "query_type": {"type": "string", "enum": ["1", "2"]},
                    "level": {"type": "integer"},
                    "ratio": {"type": "number"},
                    "flag": {"type": "boolean"},
                    "params": {"type": "object"},
                    "list": {"type": "array"},
                },
                "required": ["query_type"],
                "additionalProperties": False,
            },
        )
        self.assertIsNone(registry.validate_args(tool, {
            "query_type": "1", "level": 3, "ratio": 5.5, "flag": True, "params": {}, "list": [1],
        }))
        self.assertIn("不在允许取值内", registry.validate_args(tool, {"query_type": "9"}))
        self.assertIn("类型不合法", registry.validate_args(tool, {"query_type": "1", "level": "3"}))
        self.assertIn("类型不合法", registry.validate_args(tool, {"query_type": "1", "flag": 1}))
        self.assertIn("类型不合法", registry.validate_args(tool, {"query_type": "1", "params": []}))
        self.assertIn("缺少或非法参数", registry.validate_args(tool, {"query_type": 1}))


class TruncateTests(unittest.TestCase):
    def test_under_limit_returns_same(self):
        body = {"success": True, "data": {"a": 1}}
        self.assertIs(registry.truncate_result(body, 40000), body)

    def test_over_limit_summary(self):
        body = {"success": True, "capability": "x", "data": {"b": 1, "a": 2, "big": "y" * 5000}}
        result = registry.truncate_result(body, 2000)
        self.assertTrue(result["_truncated"])
        self.assertEqual(result["success"], True)
        self.assertEqual(result["capability"], "x")
        self.assertEqual(result["available_keys"], ["a", "b", "big"])
        self.assertIn("hint", result)
        json.dumps(result, ensure_ascii=False)

    def test_floor_2000(self):
        body = {"success": True, "data": {"big": "y" * 3000}}
        result = registry.truncate_result(body, 10)
        self.assertTrue(result["_truncated"])


class FakeServer(McpServer):
    def __init__(self, tools, **kwargs):
        super().__init__(tools, service_url="http://service.local", **kwargs)
        self.calls = []
        self.response = {"success": True, "code": "OK", "capability": "upstream", "data": {"n": 1}}

    def call_service(self, path, params=None, method="GET", *, timeout=15.0):
        self.calls.append({"path": path, "params": params, "method": method, "timeout": timeout})
        return self.response


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.tools = load_registry(EXAMPLES / "xyj-capabilities.json")
        # 注入 POST 工具的参数可过校验
        self.server = FakeServer(self.tools)

    def test_tools_list(self):
        response = self.server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = [t["name"] for t in response["result"]["tools"]]
        self.assertEqual(names, ["xyj_capabilities", "xyj_report_apply"])

    def test_initialize_and_ping(self):
        response = self.server.handle_request({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-03-26"},
        })
        self.assertEqual(response["result"]["protocolVersion"], "2025-03-26")
        self.assertEqual(response["result"]["serverInfo"]["name"], "toolkit-data-sdk-mcp")
        fallback = self.server.handle_request({
            "jsonrpc": "2.0", "id": 2, "method": "initialize",
            "params": {"protocolVersion": "1999-01-01"},
        })
        self.assertEqual(fallback["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(
            self.server.handle_request({"jsonrpc": "2.0", "id": 3, "method": "ping"})["result"], {}
        )

    def test_notification_unknown_method_resources(self):
        self.assertIsNone(self.server.handle_request({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        unknown = self.server.handle_request({"jsonrpc": "2.0", "id": 3, "method": "does/not/exist"})
        self.assertEqual(unknown["error"]["code"], -32601)
        resources = self.server.handle_request({"jsonrpc": "2.0", "id": 4, "method": "resources/list"})
        self.assertEqual(resources["result"], {"resources": []})
        prompts = self.server.handle_request({"jsonrpc": "2.0", "id": 5, "method": "prompts/list"})
        self.assertEqual(prompts["result"], {"prompts": []})
        invalid = self.server.handle_request("not a dict")
        self.assertEqual(invalid["error"]["code"], -32600)

    def test_call_tool_ok_post(self):
        response = self.server.handle_request({
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {"name": "xyj_report_apply", "arguments": {
                "company_name": "X", "nsrsbh": "Y", "report_key": "Z"}},
        })
        self.assertFalse(response["result"].get("isError", False))
        call = self.server.calls[0]
        self.assertEqual(call["path"], "/v1/query/report-apply")
        self.assertEqual(call["method"], "POST")
        self.assertEqual(call["timeout"], 60.0)
        self.assertEqual(call["params"], {"company_name": "X", "nsrsbh": "Y", "report_key": "Z"})

    def test_call_tool_get_without_args(self):
        response = self.server.handle_request({
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {"name": "xyj_capabilities", "arguments": {}},
        })
        self.assertFalse(response["result"].get("isError", False))
        call = self.server.calls[0]
        self.assertEqual(call["method"], "GET")
        self.assertEqual(call["timeout"], 15.0)
        self.assertIsNone(call["params"])

    def test_call_tool_rejects_unknown_arg(self):
        response = self.server.handle_request({
            "jsonrpc": "2.0", "id": 6, "method": "tools/call",
            "params": {"name": "xyj_report_apply", "arguments": {"unexpected": 1}},
        })
        self.assertTrue(response["result"]["isError"])
        self.assertEqual(self.server.calls, [])

    def test_call_tool_unknown_tool(self):
        response = self.server.handle_request({
            "jsonrpc": "2.0", "id": 7, "method": "tools/call",
            "params": {"name": "nope", "arguments": {}},
        })
        self.assertTrue(response["result"]["isError"])

    def test_call_tool_missing_name_error(self):
        response = self.server.handle_request({
            "jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {},
        })
        self.assertEqual(response["error"]["code"], -32602)

    def test_call_tool_failure_is_error(self):
        self.server.response = {"success": False, "msg": "missing credentials"}
        response = self.server.handle_request({
            "jsonrpc": "2.0", "id": 9, "method": "tools/call",
            "params": {"name": "xyj_report_apply", "arguments": {
                "company_name": "X", "nsrsbh": "Y", "report_key": "Z"}},
        })
        self.assertTrue(response["result"]["isError"])

    def test_call_tool_truncates_large_result(self):
        self.server = FakeServer(self.tools, max_chars=2000)
        self.server.response = {"success": True, "capability": "x", "data": {"big": "y" * 5000}}
        result = self.server.call_tool("xyj_capabilities", {})
        body = json.loads(result["content"][0]["text"])
        self.assertTrue(body["_truncated"])

    def test_path_placeholder_and_query(self):
        tools = [
            registry.ToolSpec(
                name="altdatahub_schema",
                description="schema",
                input_schema={
                    "type": "object",
                    "properties": {"product_code": {"type": "string"}, "category": {"type": "string"}},
                    "required": ["product_code"],
                    "additionalProperties": False,
                },
                method="GET",
                path="/v1/schema/{product_code}",
            )
        ]
        server = FakeServer(tools)
        server.call_tool("altdatahub_schema", {"product_code": "S0101", "category": "judicial"})
        call = server.calls[0]
        self.assertEqual(call["path"], "/v1/schema/S0101")
        self.assertEqual(call["params"], {"category": "judicial"})

    def test_stdio_roundtrip(self):
        source = io.StringIO(
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}) + "\n"
            "not-json\n"
            + json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"
        )
        sink = io.StringIO()
        self.server.run_stdio(source, sink)
        lines = [json.loads(line) for line in sink.getvalue().strip().splitlines()]
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0]["result"], {})
        self.assertEqual(lines[1]["error"]["code"], -32700)

    def test_call_service_transport_error(self):
        real = McpServer(self.tools, service_url="http://service.local")
        orig = mcp_server.urllib.request.urlopen

        def boom(*args, **kwargs):
            raise urllib.error.URLError("down")

        mcp_server.urllib.request.urlopen = boom
        try:
            body = real.call_service("/v1/x")
        finally:
            mcp_server.urllib.request.urlopen = orig
        self.assertFalse(body["success"])
        self.assertEqual(body["category"], "transport")
        self.assertTrue(body["retryable"])
        self.assertEqual(body["exitCode"], 4)

    def test_call_service_http_error(self):
        real = McpServer(self.tools, service_url="http://service.local")
        orig = mcp_server.urllib.request.urlopen

        def boom(*args, **kwargs):
            raise urllib.error.HTTPError("http://x", 429, "limited", {}, io.BytesIO(b""))

        mcp_server.urllib.request.urlopen = boom
        try:
            body = real.call_service("/v1/x")
        finally:
            mcp_server.urllib.request.urlopen = orig
        self.assertFalse(body["success"])
        self.assertEqual(body["category"], "rate_limit")
        self.assertEqual(body["code"], "HTTP_429")


class HttpTransportTests(unittest.TestCase):
    def setUp(self):
        self.tools = load_registry(EXAMPLES / "xyj-capabilities.json")
        self.server = FakeServer(self.tools)
        handler = make_handler(self.server, auth_token="secret-token")
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def _post(self, payload, token="secret-token"):
        data = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/mcp", data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()

    def test_healthz(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/healthz", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(json.loads(resp.read())["status"], "ok")

    def test_auth_required(self):
        status, _ = self._post({"jsonrpc": "2.0", "id": 1, "method": "ping"}, token="wrong")
        self.assertEqual(status, 401)
        status, _ = self._post({"jsonrpc": "2.0", "id": 1, "method": "ping"}, token="")
        self.assertEqual(status, 401)

    def test_ping_and_notification(self):
        status, body = self._post({"jsonrpc": "2.0", "id": 1, "method": "ping"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["result"], {})
        status, body = self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.assertEqual(status, 202)
        self.assertEqual(body, b"")

    def test_batch_and_methods(self):
        status, body = self._post([
            {"jsonrpc": "2.0", "id": 1, "method": "ping"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        ])
        self.assertEqual(status, 200)
        responses = json.loads(body)
        self.assertEqual(len(responses), 2)
        self.assertEqual(len(responses[1]["result"]["tools"]), 2)
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/mcp", method="GET")
        try:
            urllib.request.urlopen(req, timeout=5)
            self.fail("GET /mcp 应返回 405")
        except urllib.error.HTTPError as exc:
            self.assertEqual(exc.code, 405)
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/nope", method="GET")
        try:
            urllib.request.urlopen(req, timeout=5)
            self.fail("未知路径应返回 404")
        except urllib.error.HTTPError as exc:
            self.assertEqual(exc.code, 404)


class CliTests(unittest.TestCase):
    def test_generate_tools_json_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "tools.json"
            code = mcp_cli.main([
                "generate",
                "--from", str(EXAMPLES / "elecredit-capabilities.json"),
                "--prefix", "elecredit",
                "--default-method", "POST",
                "--routes", str(EXAMPLES / "elecredit-routes.json"),
                "-o", str(out),
            ])
            self.assertEqual(code, 0)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(len(data["tools"]), 3)
            self.assertEqual(data["tools"]["elecredit_basic"]["path"], "/v1/query/basic")

    def test_generate_list_stdout(self):
        import contextlib

        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = mcp_cli.main([
                "generate", "--from", str(EXAMPLES / "xyj-capabilities.json"), "--format", "list",
            ])
        self.assertEqual(code, 0)
        data = json.loads(buffer.getvalue())
        self.assertEqual(data["tools"][0]["name"], "xyj_capabilities")

    def test_serve_rejects_missing_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry_path = Path(tmp) / "caps.json"
            registry_path.write_text(json.dumps({
                "capabilities": [{"id": "x", "label": "x"}],
            }), encoding="utf-8")
            err = io.StringIO()
            import contextlib
            with contextlib.redirect_stderr(err):
                code = mcp_cli.main(["serve", "--registry", str(registry_path), "--prefix", "p"])
            self.assertEqual(code, 1)
            self.assertIn("缺少 path", err.getvalue())


if __name__ == "__main__":
    unittest.main()
