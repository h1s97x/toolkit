"""有界重试、指数退避 + 抖动、Retry-After、熔断与幂等键保护。

语义权威见 ``docs/retry-spec.md`` 与 ``contract/governance.json``：

- 超时：连接 10s、普通请求总超时 15s、图谱/报告等长耗时 60s；
- 默认最多 3 次尝试（含首次）；有计费/副作用且调用方未提供幂等键时最多 1 次；
- 只对网络错误、超时与契约标记 ``retryable=true`` 的错误重试；
- 退避：exponential + jitter；响应带 ``Retry-After`` 时遵守（超过上限则放弃重试）；
- 错误模型统一 ``category / retryable / exitCode``（见 :mod:`data_sdk_kit.errors`）。
"""
from __future__ import annotations

import json
import os
import random
import time
from dataclasses import dataclass, field
from datetime import timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable

from .errors import NEVER_RETRY_CATEGORIES, RETRYABLE_CATEGORIES, normalize_category

CONNECT_TIMEOUT_SECONDS = 10.0
REQUEST_TIMEOUT_SECONDS = 15.0
LONG_REQUEST_TIMEOUT_SECONDS = 60.0

DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_BASE_DELAY = 0.5
DEFAULT_MAX_DELAY = 8.0
DEFAULT_JITTER_FRACTION = 0.25
DEFAULT_MAX_RETRY_AFTER = 60.0
RETRY_AFTER_HEADER = "Retry-After"
SIDE_EFFECT_MAX_ATTEMPTS = 1

_TIMEOUTS = {
    "connect": CONNECT_TIMEOUT_SECONDS,
    "request": REQUEST_TIMEOUT_SECONDS,
    "long": LONG_REQUEST_TIMEOUT_SECONDS,
}


def timeout_for(kind: str = "request") -> float:
    """按请求类型取超时秒数：connect=10 / request=15 / long=60。"""
    try:
        return _TIMEOUTS[kind]
    except KeyError as exc:
        raise ValueError(f"未知超时类型: {kind!r}（可选 connect / request / long）") from exc


def _config_int(name: str, default: int, minimum: int = 0) -> int:
    try:
        return max(minimum, int(os.getenv(name, str(default))))
    except ValueError:
        return default


def _config_float(name: str, default: float, minimum: float = 0.0) -> float:
    try:
        return max(minimum, float(os.getenv(name, str(default))))
    except ValueError:
        return default


def backoff_delay(
    attempt: int,
    *,
    base: float = DEFAULT_BASE_DELAY,
    max_delay: float = DEFAULT_MAX_DELAY,
    jitter_fraction: float = DEFAULT_JITTER_FRACTION,
    rng: Callable[[], float] = random.random,
) -> float:
    """第 attempt 次失败后的退避秒数（attempt 从 1 开始）。

    delay = min(max_delay, base * 2 ** (attempt - 1))，再按
    ``delay * (1 - jitter_fraction * rng())`` 向下抖动，结果非负且不超过 max_delay。
    """
    if attempt < 1:
        raise ValueError("attempt 必须 >= 1")
    if base <= 0:
        return 0.0
    raw = min(max_delay, base * (2 ** (attempt - 1)))
    fraction = max(0.0, min(1.0, jitter_fraction))
    return max(0.0, raw * (1.0 - fraction * rng()))


def parse_retry_after(value: Any, *, now: float | None = None) -> float | None:
    """解析 ``Retry-After``：支持秒数（含小数）与 HTTP-date；非法/缺失返回 None。"""
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return max(0.0, float(value))
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    try:
        return max(0.0, float(text))
    except ValueError:
        pass
    try:
        parsed = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return None
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    current = time.time() if now is None else now
    return max(0.0, parsed.timestamp() - current)


def _header_value(result: dict[str, Any], name: str) -> Any:
    headers = result.get("headers")
    if isinstance(headers, dict):
        target = name.lower()
        for key, value in headers.items():
            if str(key).lower() == target:
                return value
    direct = result.get("retry_after", result.get("retryAfter"))
    if direct is not None:
        return direct
    return None


@dataclass
class RetryPolicy:
    max_attempts: int = DEFAULT_MAX_ATTEMPTS
    base_delay: float = DEFAULT_BASE_DELAY
    max_delay: float = DEFAULT_MAX_DELAY
    jitter_fraction: float = DEFAULT_JITTER_FRACTION
    retryable_categories: tuple[str, ...] = RETRYABLE_CATEGORIES
    never_retry_categories: tuple[str, ...] = NEVER_RETRY_CATEGORIES
    never_retry_codes: tuple[str, ...] = ()
    honor_retry_after: bool = True
    retry_after_header: str = RETRY_AFTER_HEADER
    max_retry_after: float = DEFAULT_MAX_RETRY_AFTER
    side_effect_max_attempts: int = SIDE_EFFECT_MAX_ATTEMPTS
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_governance(
        cls,
        governance: dict[str, Any] | str | Path,
        project: str | None = None,
        *,
        max_attempts: int | None = None,
    ) -> "RetryPolicy":
        """从 governance.json（或路径）构造策略；project 取 retry.projects 的 key。"""
        if isinstance(governance, (str, Path)):
            data = json.loads(Path(governance).read_text(encoding="utf-8"))
        else:
            data = governance
        retry = data.get("retry") or {}
        timeouts = retry.get("timeouts") or {}
        backoff = retry.get("backoff") or {}
        side_effect = retry.get("sideEffectWithoutIdempotencyKey") or {}
        spec: dict[str, Any] = {}
        if project is not None:
            spec = (retry.get("projects") or {}).get(project) or {}
        attempts = max_attempts if max_attempts is not None else spec.get(
            "defaultMaxAttempts", retry.get("defaultMaxAttempts", DEFAULT_MAX_ATTEMPTS)
        )
        return cls(
            max_attempts=int(attempts),
            base_delay=float(backoff.get("baseSeconds", DEFAULT_BASE_DELAY)),
            max_delay=float(backoff.get("maxSeconds", DEFAULT_MAX_DELAY)),
            jitter_fraction=float(backoff.get("jitterFraction", DEFAULT_JITTER_FRACTION)),
            retryable_categories=tuple(retry.get("retryableCategories") or RETRYABLE_CATEGORIES),
            never_retry_categories=tuple(retry.get("neverRetryCategories") or NEVER_RETRY_CATEGORIES),
            never_retry_codes=tuple(str(code) for code in spec.get("neverRetryCodes") or ()),
            honor_retry_after=bool(retry.get("honorRetryAfter", True)),
            retry_after_header=str(retry.get("retryAfterHeader", RETRY_AFTER_HEADER)),
            max_retry_after=float(retry.get("maxRetryAfterSeconds", DEFAULT_MAX_RETRY_AFTER)),
            side_effect_max_attempts=int(side_effect.get("maxAttempts", SIDE_EFFECT_MAX_ATTEMPTS)),
            extra={
                "timeouts": dict(timeouts) if timeouts else {
                    "connectSeconds": CONNECT_TIMEOUT_SECONDS,
                    "requestSeconds": REQUEST_TIMEOUT_SECONDS,
                    "longRequestSeconds": LONG_REQUEST_TIMEOUT_SECONDS,
                },
                "billable": bool(spec.get("billable", False)),
                "sideEffect": bool(spec.get("sideEffect", False)),
            },
        )

    def effective_max_attempts(
        self,
        *,
        max_attempts: int | None = None,
        side_effect: bool = False,
        billable: bool = False,
        idempotency_key: str | None = None,
    ) -> int:
        """有计费/副作用且没有幂等键时，把尝试次数压到 side_effect_max_attempts（默认 1）。"""
        limit = self.max_attempts if max_attempts is None else int(max_attempts)
        if (side_effect or billable) and not idempotency_key:
            return min(limit, self.side_effect_max_attempts)
        return limit

    def timeout(self, kind: str = "request") -> float:
        timeouts = self.extra.get("timeouts") or {}
        mapping = {
            "connect": timeouts.get("connectSeconds", CONNECT_TIMEOUT_SECONDS),
            "request": timeouts.get("requestSeconds", REQUEST_TIMEOUT_SECONDS),
            "long": timeouts.get("longRequestSeconds", LONG_REQUEST_TIMEOUT_SECONDS),
        }
        if kind not in mapping:
            raise ValueError(f"未知超时类型: {kind!r}（可选 connect / request / long）")
        return float(mapping[kind])


DEFAULT_POLICY = RetryPolicy()


def should_retry(
    result: dict[str, Any],
    attempt: int,
    max_attempts: int,
    *,
    policy: RetryPolicy | None = None,
) -> bool:
    """是否应重试：成功/已达上限/未标记 retryable/不可重试分类或错误码一律不重试。"""
    active = policy or DEFAULT_POLICY
    if attempt >= max_attempts or result.get("success"):
        return False
    if result.get("retryable") is not True:
        return False
    code = str(result.get("code") or "")
    if code and code in active.never_retry_codes:
        return False
    category = normalize_category(result.get("category"), default="")
    if category in active.never_retry_categories:
        return False
    return category in active.retryable_categories


class Breaker:
    """按 key（能力/产品）维度的简单熔断状态机；冷却结束自动回到 closed。"""

    def __init__(
        self,
        threshold: int = 3,
        cooldown: float = 30.0,
        clock: Callable[[], float] = time.time,
    ):
        self.threshold = max(1, int(threshold))
        self.cooldown = float(cooldown)
        self._clock = clock
        self._failures: dict[str, int] = {}
        self._opened_at: dict[str, float] = {}

    def allow(self, key: str) -> bool:
        opened = self._opened_at.get(key)
        if opened is None:
            return True
        if self._clock() - opened >= self.cooldown:
            self._opened_at.pop(key, None)
            self._failures.pop(key, None)
            return True
        return False

    def note(self, key: str, ok: bool) -> None:
        if ok:
            self._failures.pop(key, None)
            self._opened_at.pop(key, None)
            return
        count = self._failures.get(key, 0) + 1
        self._failures[key] = count
        if count >= self.threshold:
            self._opened_at[key] = self._clock()

    def snapshot(self) -> dict[str, dict[str, Any]]:
        now = self._clock()
        keys = set(self._failures) | set(self._opened_at)
        return {
            key: {
                "open": self._opened_at.get(key, 0.0) > 0 and now - self._opened_at[key] < self.cooldown,
                "failures": self._failures.get(key, 0),
            }
            for key in keys
        }

    def reset(self) -> None:
        self._failures.clear()
        self._opened_at.clear()


BREAKER = Breaker(
    threshold=_config_int("SERVICE_BREAKER_THRESHOLD", 3, minimum=1),
    cooldown=_config_float("SERVICE_BREAKER_COOLDOWN", 30.0),
)


def breaker_payload(
    key: str,
    *,
    key_field: str = "product_code",
    code: str | None = None,
    message_field: str = "error",
) -> dict[str, Any]:
    """熔断降级载荷；带统一错误模型字段（category=upstream / retryable=false / exitCode=4）。"""
    message = f"上游熔断中：{key}"
    payload: dict[str, Any] = {
        "success": False,
        message_field: message,
        "category": "upstream",
        "retryable": False,
        "exitCode": 4,
        "degrade_reason": "上游熔断中",
        "hint": "等待冷却后再试；不要把熔断当成查无记录或数据缺失",
        key_field: key,
    }
    if code:
        payload["code"] = code
    return payload


def execute(
    invoke: Callable[[], dict[str, Any]],
    *,
    capability: str = "-",
    args: tuple[Any, ...] = (),
    max_attempts: int | None = None,
    policy: RetryPolicy | None = None,
    side_effect: bool = False,
    billable: bool = False,
    idempotency_key: str | None = None,
    breaker: Breaker | None = None,
    sleep: Callable[[float], None] = time.sleep,
    rng: Callable[[], float] = random.random,
    now: Callable[[], float] = time.time,
) -> dict[str, Any]:
    """执行一次（可重试的）调用。

    - ``capability`` 用作熔断 key；``args`` 兼容旧调用（首参为 str 时作为 key）；
    - 计费/副作用请求未提供幂等键时，最多 1 次尝试（即使 policy.max_attempts=3）；
    - 返回最后一次响应字典；是否重试由 :func:`should_retry` 统一判定。
    """
    active = policy or DEFAULT_POLICY
    key = capability
    if key == "-" and args and isinstance(args[0], str):
        key = args[0]
    active_breaker = breaker if breaker is not None else BREAKER
    if key != "-" and not active_breaker.allow(key):
        return breaker_payload(key)
    limit = active.effective_max_attempts(
        max_attempts=max_attempts,
        side_effect=side_effect,
        billable=billable,
        idempotency_key=idempotency_key,
    )
    attempt = 1
    while True:
        result = invoke()
        ok = bool(result.get("success"))
        active_breaker.note(key, ok)
        if ok or not should_retry(result, attempt, limit, policy=active):
            return result
        delay = backoff_delay(
            attempt,
            base=active.base_delay,
            max_delay=active.max_delay,
            jitter_fraction=active.jitter_fraction,
            rng=rng,
        )
        if active.honor_retry_after:
            retry_after = parse_retry_after(
                _header_value(result, active.retry_after_header), now=now()
            )
            if retry_after is not None:
                if retry_after > active.max_retry_after:
                    return result
                delay = max(delay, retry_after)
        sleep(delay)
        attempt += 1
