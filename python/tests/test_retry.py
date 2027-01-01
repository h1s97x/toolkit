"""重试/退避/Retry-After/熔断/幂等键保护测试。"""

from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from data_sdk_kit import retry  # noqa: E402

GOVERNANCE = ROOT / "contract" / "governance.json"


def _transport_error(**extra):
    payload = {"success": False, "category": "transport", "retryable": True, "code": "NETWORK"}
    payload.update(extra)
    return payload


class TimeoutTests(unittest.TestCase):
    def test_timeout_defaults(self):
        self.assertEqual(retry.timeout_for("connect"), 10.0)
        self.assertEqual(retry.timeout_for("request"), 15.0)
        self.assertEqual(retry.timeout_for("long"), 60.0)
        with self.assertRaises(ValueError):
            retry.timeout_for("unknown")


class BackoffTests(unittest.TestCase):
    def test_exponential_and_jitter_bounds(self):
        self.assertAlmostEqual(retry.backoff_delay(1, rng=lambda: 0.0), 0.5)
        self.assertAlmostEqual(retry.backoff_delay(2, rng=lambda: 0.0), 1.0)
        self.assertAlmostEqual(retry.backoff_delay(3, rng=lambda: 0.0), 2.0)
        # rng=1 时只向下抖动 jitter_fraction
        self.assertAlmostEqual(retry.backoff_delay(1, rng=lambda: 1.0), 0.5 * 0.75)
        # 封顶 max_delay
        self.assertAlmostEqual(retry.backoff_delay(10, rng=lambda: 0.0), 8.0)
        value = retry.backoff_delay(4, rng=lambda: 0.5)
        self.assertTrue(0.75 * 4.0 <= value <= 4.0)
        with self.assertRaises(ValueError):
            retry.backoff_delay(0)

    def test_zero_base(self):
        self.assertEqual(retry.backoff_delay(3, base=0.0), 0.0)


class RetryAfterTests(unittest.TestCase):
    def test_seconds_and_http_date(self):
        self.assertEqual(retry.parse_retry_after("7"), 7.0)
        self.assertEqual(retry.parse_retry_after(3), 3.0)
        self.assertEqual(retry.parse_retry_after("1.5"), 1.5)
        self.assertIsNone(retry.parse_retry_after(None))
        self.assertIsNone(retry.parse_retry_after("not-a-date"))
        self.assertEqual(retry.parse_retry_after("-5"), 0.0)
        now = datetime(2027, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        header = format_datetime(now + timedelta(seconds=30), usegmt=True)
        self.assertAlmostEqual(retry.parse_retry_after(header, now=now.timestamp()), 30.0, places=3)


class ShouldRetryTests(unittest.TestCase):
    def test_only_retryable_contract_errors(self):
        self.assertFalse(retry.should_retry({"success": True}, 1, 3))
        self.assertFalse(retry.should_retry({"success": False, "retryable": False, "category": "upstream"}, 1, 3))
        self.assertFalse(retry.should_retry({"success": False, "category": "transport"}, 1, 3))
        self.assertFalse(retry.should_retry({"success": False, "retryable": True, "category": "validation"}, 1, 3))
        self.assertFalse(retry.should_retry({"success": False, "retryable": True, "category": "rate_limit"}, 1, 3))
        self.assertTrue(retry.should_retry({"success": False, "retryable": True, "category": "transport"}, 1, 3))
        self.assertTrue(retry.should_retry({"success": False, "retryable": True, "category": "upstream"}, 1, 3))
        self.assertFalse(retry.should_retry({"success": False, "retryable": True, "category": "transport"}, 3, 3))

    def test_never_retry_codes(self):
        policy = retry.RetryPolicy(never_retry_codes=("SYS005",))
        result = {"success": False, "retryable": True, "category": "upstream", "code": "SYS005"}
        self.assertFalse(retry.should_retry(result, 1, 3, policy=policy))

    def test_category_alias_normalized(self):
        result = {"success": False, "retryable": True, "category": "network"}
        self.assertTrue(retry.should_retry(result, 1, 3))


class ExecuteTests(unittest.TestCase):
    def setUp(self):
        self.slept: list[float] = []
        self.breaker = retry.Breaker(threshold=10, cooldown=60)

    def test_default_max_attempts_three(self):
        calls = []

        def invoke():
            calls.append(1)
            return _transport_error()

        result = retry.execute(invoke, breaker=self.breaker, sleep=self.slept.append, rng=lambda: 0.0)
        self.assertEqual(len(calls), 3)
        self.assertEqual(result["category"], "transport")
        self.assertEqual(self.slept, [0.5, 1.0])

    def test_recovers_after_retry(self):
        responses = [_transport_error(), {"success": True, "data": {}}]

        def invoke():
            return responses.pop(0)

        result = retry.execute(invoke, breaker=self.breaker, sleep=self.slept.append, rng=lambda: 0.0)
        self.assertTrue(result["success"])
        self.assertEqual(len(self.slept), 1)

    def test_max_attempts_override(self):
        calls = []

        def invoke():
            calls.append(1)
            return _transport_error()

        retry.execute(invoke, max_attempts=2, breaker=self.breaker, sleep=self.slept.append, rng=lambda: 0.0)
        self.assertEqual(len(calls), 2)

    def test_non_retryable_validation_no_sleep(self):
        calls = []

        def invoke():
            calls.append(1)
            return {"success": False, "category": "validation", "retryable": False, "code": "BAD"}

        retry.execute(invoke, breaker=self.breaker, sleep=self.slept.append)
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.slept, [])

    def test_billable_or_side_effect_without_key_single_attempt(self):
        for flags in ({"billable": True}, {"side_effect": True}):
            calls = []

            def invoke():
                calls.append(1)
                return _transport_error()

            retry.execute(invoke, breaker=self.breaker, sleep=self.slept.append, **flags)
            self.assertEqual(len(calls), 1)

    def test_billable_with_idempotency_key_retries(self):
        calls = []

        def invoke():
            calls.append(1)
            return _transport_error()

        retry.execute(
            invoke,
            billable=True,
            idempotency_key="dsdk-0123456789abcdef0123456789abcdef",
            breaker=self.breaker,
            sleep=self.slept.append,
            rng=lambda: 0.0,
        )
        self.assertEqual(len(calls), 3)

    def test_retry_after_honored(self):
        responses = [
            _transport_error(headers={"Retry-After": "5"}),
            _transport_error(),
            {"success": True},
        ]

        def invoke():
            return responses.pop(0)

        retry.execute(invoke, breaker=self.breaker, sleep=self.slept.append, rng=lambda: 0.0)
        self.assertEqual(self.slept, [5.0, 1.0])

    def test_retry_after_beyond_cap_gives_up(self):
        calls = []

        def invoke():
            calls.append(1)
            return _transport_error(retry_after=3600)

        result = retry.execute(invoke, breaker=self.breaker, sleep=self.slept.append)
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.slept, [])
        self.assertEqual(result["category"], "transport")

    def test_breaker_open_returns_structured_payload(self):
        breaker = retry.Breaker(threshold=1, cooldown=60)
        breaker.note("upstream", False)
        calls = []

        def invoke():
            calls.append(1)
            return {"success": True}

        payload = retry.execute(invoke, capability="upstream", breaker=breaker, sleep=self.slept.append)
        self.assertEqual(calls, [])
        self.assertFalse(payload["success"])
        self.assertEqual(payload["degrade_reason"], "上游熔断中")
        self.assertEqual(payload["category"], "upstream")
        self.assertIs(payload["retryable"], False)
        self.assertEqual(payload["exitCode"], 4)

    def test_breaker_payload_custom_fields(self):
        payload = retry.breaker_payload("upstream", key_field="capability", code="BREAKER_OPEN", message_field="msg")
        self.assertEqual(payload["capability"], "upstream")
        self.assertEqual(payload["code"], "BREAKER_OPEN")
        self.assertIn("上游熔断中", payload["msg"])

    def test_args_compat_key(self):
        breaker = retry.Breaker(threshold=1, cooldown=60)
        breaker.note("S0101", False)

        def invoke():
            return {"success": True}

        payload = retry.execute(invoke, args=("S0101",), breaker=breaker)
        self.assertEqual(payload.get("product_code"), "S0101")


class BreakerTests(unittest.TestCase):
    def test_cooldown_reopens(self):
        clock = {"now": 100.0}
        breaker = retry.Breaker(threshold=2, cooldown=30, clock=lambda: clock["now"])
        breaker.note("a", False)
        self.assertTrue(breaker.allow("a"))
        breaker.note("a", False)
        self.assertFalse(breaker.allow("a"))
        self.assertTrue(breaker.snapshot()["a"]["open"])
        clock["now"] += 31
        self.assertTrue(breaker.allow("a"))
        self.assertEqual(breaker.snapshot(), {})
        breaker.note("a", True)
        self.assertTrue(breaker.allow("a"))


class GovernancePolicyTests(unittest.TestCase):
    def test_from_governance_projects(self):
        alt = retry.RetryPolicy.from_governance(GOVERNANCE, "altdatahub")
        self.assertEqual(alt.max_attempts, 3)
        self.assertEqual(alt.timeout("connect"), 10.0)
        self.assertEqual(alt.timeout("request"), 15.0)
        self.assertEqual(alt.timeout("long"), 60.0)
        self.assertEqual(alt.never_retry_codes, ("1000", "2000", "3000"))

        ele = retry.RetryPolicy.from_governance(GOVERNANCE, "elecredit")
        self.assertEqual(ele.max_attempts, 1)
        self.assertEqual(ele.never_retry_codes, ("SYS005",))
        self.assertTrue(ele.extra["billable"])
        self.assertEqual(ele.effective_max_attempts(billable=True, idempotency_key=None), 1)
        self.assertEqual(ele.effective_max_attempts(billable=True, idempotency_key="k" * 16), 1)

        default = retry.RetryPolicy.from_governance(GOVERNANCE, None)
        self.assertEqual(default.max_attempts, 3)

        override = retry.RetryPolicy.from_governance(GOVERNANCE, None, max_attempts=5)
        self.assertEqual(override.max_attempts, 5)

    def test_execute_with_elecredit_policy_blocks_retry(self):
        policy = retry.RetryPolicy.from_governance(GOVERNANCE, "elecredit")
        calls = []

        def invoke():
            calls.append(1)
            return _transport_error()

        retry.execute(invoke, billable=True, policy=policy, breaker=retry.Breaker(), sleep=lambda _: None)
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
