"""幂等键辅助测试。"""

from __future__ import annotations

import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from data_sdk_kit import idempotency  # noqa: E402


class IdempotencyTests(unittest.TestCase):
    def test_generate_key_valid_and_unique(self):
        key1 = idempotency.generate_key()
        key2 = idempotency.generate_key()
        self.assertTrue(key1.startswith("dsdk-"))
        self.assertTrue(idempotency.is_valid_key(key1))
        self.assertNotEqual(key1, key2)

    def test_generate_key_injectable_uuid_and_prefix(self):
        fixed = uuid.UUID("12345678-1234-5678-1234-567812345678")
        key = idempotency.generate_key("xyj", uuid_factory=lambda: fixed)
        self.assertEqual(key, "xyj-12345678123456781234567812345678")
        self.assertTrue(idempotency.is_valid_key(key))

    def test_validation_rules(self):
        self.assertTrue(idempotency.is_valid_key("abcdefgh"))
        self.assertTrue(idempotency.is_valid_key("A1.b_c:d-e"))
        self.assertFalse(idempotency.is_valid_key("short"))
        self.assertFalse(idempotency.is_valid_key("-starts-with-dash"))
        self.assertFalse(idempotency.is_valid_key("has space 123"))
        self.assertFalse(idempotency.is_valid_key("a" * 129))
        self.assertFalse(idempotency.is_valid_key(None))
        self.assertFalse(idempotency.is_valid_key(123))

    def test_ensure_key(self):
        key, generated = idempotency.ensure_key(None)
        self.assertTrue(generated)
        self.assertTrue(idempotency.is_valid_key(key))
        same, generated2 = idempotency.ensure_key("provided-key-123")
        self.assertEqual(same, "provided-key-123")
        self.assertFalse(generated2)
        with self.assertRaises(ValueError):
            idempotency.ensure_key("bad")
        with self.assertRaises(ValueError):
            idempotency.ensure_key(None, generator=lambda: "bad")

    def test_headers_and_detection(self):
        self.assertEqual(idempotency.headers_for(None), {})
        self.assertEqual(idempotency.headers_for("abc12345"), {"Idempotency-Key": "abc12345"})
        with self.assertRaises(ValueError):
            idempotency.headers_for("bad")
        self.assertTrue(idempotency.has_key({"idempotency-key": "abc12345"}))
        self.assertFalse(idempotency.has_key({"Idempotency-Key": "bad"}))
        self.assertFalse(idempotency.has_key(None))


if __name__ == "__main__":
    unittest.main()
