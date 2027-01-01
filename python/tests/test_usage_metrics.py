"""usage + metrics 共享实现测试（兼容三仓现有输出）。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from data_sdk_kit import metrics, usage  # noqa: E402


class UsageTests(unittest.TestCase):
    def setUp(self):
        usage.reset()

    def test_record_and_summary(self):
        now = 1_800_000_000.0
        usage.record("a", "upstream", "P001", ok=True, now=now)
        usage.record("a", "upstream", "P001", ok=False, retryable=True, now=now)
        usage.record("b", "upstream", now=now)
        rows = usage.summary(now=now)
        self.assertEqual(len(rows), 2)
        first = rows[0]
        self.assertEqual(first["caller"], "a")
        self.assertEqual(first["capability"], "upstream")
        self.assertEqual(first["product_code"], "P001")
        self.assertEqual(first["total"], 2)
        self.assertEqual(first["success"], 1)
        self.assertEqual(first["failure"], 1)
        self.assertEqual(first["retryable"], 1)
        self.assertEqual(first["minute"], 2)
        self.assertEqual(first["day"], 2)
        self.assertEqual(first["month"], 2)
        second = rows[1]
        self.assertEqual(second["caller"], "b")
        self.assertEqual(second["product_code"], "-")

    def test_summary_filter_by_caller(self):
        usage.record("a", "x")
        usage.record("b", "y")
        rows = usage.summary("a")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["caller"], "a")

    def test_quota_day_and_month(self):
        policy = {"perDay": 1}
        usage.record("a", "upstream")
        self.assertFalse(usage.within_quota("a", policy, "upstream"))
        self.assertTrue(usage.within_quota("b", policy, "upstream"))
        self.assertEqual(usage.allowed_capabilities({"allowedProducts": ["q"]}), ["q"])

    def test_allowed_capabilities(self):
        policy = {"allowedCapabilities": ["upstream"]}
        self.assertTrue(usage.within_quota("a", policy, "upstream"))
        self.assertFalse(usage.within_quota("a", policy, "report_apply"))
        legacy = {"allowedProducts": ["upstream"]}
        self.assertTrue(usage.within_quota("a", legacy, "upstream"))
        self.assertFalse(usage.within_quota("a", legacy, "other"))

    def test_window_rollover(self):
        day = 86400.0
        base = 1_800_000_000.0
        usage.record("a", "x", now=base)
        self.assertFalse(usage.within_quota("a", {"perDay": 1}, "x", now=base))
        self.assertTrue(usage.within_quota("a", {"perDay": 1}, "x", now=base + day))


class MetricsTests(unittest.TestCase):
    def setUp(self):
        usage.reset()

    def test_elecredit_style_with_product_code(self):
        usage.record("a", "basic", "P0010058")
        text = metrics.render(usage.summary(), {"P0010058": {"open": False}},
                              project="elecredit")
        self.assertIn("elecredit_requests_total", text)
        self.assertIn('product_code="P0010058"', text)
        self.assertIn('outcome="success"', text)
        self.assertIn('elecredit_breaker_open{product_code="P0010058"} 0', text)
        self.assertNotIn("company_name", text)

    def test_xyj_style_without_product_code(self):
        usage.record("a", "upstream")
        text = metrics.render(
            usage.summary(),
            {"upstream": {"open": True}},
            project="xyj",
            include_product_code=False,
            breaker_label="capability",
        )
        self.assertIn('xyj_requests_total{caller="a",capability="upstream",outcome="success"} 1', text)
        self.assertIn('xyj_breaker_open{capability="upstream"} 1', text)
        self.assertNotIn("product_code", text)
        self.assertNotIn("nsrsbh", text)

    def test_label_escaping(self):
        renderer = metrics.MetricsRenderer("svc", include_product_code=False)
        text = renderer.render(
            [{"caller": 'a"b\\c\nd', "capability": "x", "success": 1, "failure": 0}],
            {"k": {"open": False}},
        )
        self.assertIn(r'caller="a\"b\\c\nd"', text)

    def test_empty_render(self):
        text = metrics.render(project="svc")
        self.assertIn("# TYPE svc_requests_total counter", text)
        self.assertTrue(text.endswith("\n"))


if __name__ == "__main__":
    unittest.main()
