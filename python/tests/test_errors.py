"""统一错误模型测试（category / retryable / exitCode）。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from data_sdk_kit import errors  # noqa: E402


class ErrorModelTests(unittest.TestCase):
    def test_normalize_aliases(self):
        self.assertEqual(errors.normalize_category("auth"), "authentication")
        self.assertEqual(errors.normalize_category("network"), "transport")
        self.assertEqual(errors.normalize_category("quota"), "billing")
        self.assertEqual(errors.normalize_category("rate-limit"), "rate_limit")
        self.assertEqual(errors.normalize_category("nonsense"), "internal")
        self.assertEqual(errors.normalize_category(None, default="validation"), "validation")

    def test_exit_codes(self):
        self.assertEqual(errors.exit_code_for("validation"), 2)
        self.assertEqual(errors.exit_code_for("configuration"), 2)
        self.assertEqual(errors.exit_code_for("signature"), 2)
        self.assertEqual(errors.exit_code_for("authentication"), 3)
        self.assertEqual(errors.exit_code_for("billing"), 3)
        self.assertEqual(errors.exit_code_for("upstream"), 4)
        self.assertEqual(errors.exit_code_for("transport"), 4)
        self.assertEqual(errors.exit_code_for("rate_limit"), 4)
        self.assertEqual(errors.exit_code_for("internal"), 1)

    def test_default_retryable(self):
        self.assertTrue(errors.default_retryable("transport"))
        self.assertTrue(errors.default_retryable("upstream"))
        self.assertFalse(errors.default_retryable("validation"))
        self.assertFalse(errors.default_retryable("rate_limit"))
        self.assertFalse(errors.default_retryable("billing"))

    def test_error_payload(self):
        payload = errors.error_payload("SYS005", "billing", message="余额不足", hint="充值")
        self.assertFalse(payload["success"])
        self.assertEqual(payload["category"], "billing")
        self.assertIs(payload["retryable"], False)
        self.assertEqual(payload["exitCode"], 3)
        self.assertEqual(payload["code"], "SYS005")
        self.assertEqual(payload["error"], "余额不足")
        self.assertEqual(payload["msg"], "余额不足")

    def test_from_result_legacy_shapes(self):
        legacy = {"success": False, "code": "9999", "category": "upstream", "msg": "系统错误"}
        model = errors.ErrorModel.from_result(legacy)
        self.assertEqual(model.category, "upstream")
        self.assertTrue(model.retryable)
        self.assertEqual(model.exit_code, 4)
        self.assertEqual(model.message, "系统错误")

        explicit = {"success": False, "category": "upstream", "retryable": False, "exitCode": 5}
        model2 = errors.ErrorModel.from_result(explicit)
        self.assertFalse(model2.retryable)
        self.assertEqual(model2.exit_code, 5)

    def test_with_error_model_fills_defaults(self):
        failed = {"success": False, "category": "transport"}
        errors.with_error_model(failed)
        self.assertTrue(failed["retryable"])
        self.assertEqual(failed["exitCode"], 4)
        ok = {"success": True}
        errors.with_error_model(ok)
        self.assertEqual(ok["exitCode"], 0)

    def test_exit_code_of(self):
        self.assertEqual(errors.exit_code_of({"success": True}), 0)
        self.assertEqual(errors.exit_code_of({"success": False, "category": "authentication"}), 3)
        self.assertEqual(errors.exit_code_of({"success": False, "category": "contract"}), 2)
        self.assertEqual(errors.exit_code_of({"success": False, "category": "verify"}), 4)

    def test_model_to_dict(self):
        model = errors.ErrorModel(category="rate_limit", retryable=True, exit_code=4, code="HTTP_429", message="too many")
        payload = model.to_dict()
        self.assertEqual(payload["category"], "rate_limit")
        self.assertTrue(payload["retryable"])
        self.assertEqual(payload["exitCode"], 4)
        self.assertEqual(payload["code"], "HTTP_429")


if __name__ == "__main__":
    unittest.main()
