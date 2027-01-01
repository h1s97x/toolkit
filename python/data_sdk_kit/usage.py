"""脱敏用量计数：按 caller / capability / product_code 聚合，不记录业务参数。

与三仓现有 ``service/usage.py`` 兼容（同一份进程内计数与字段），并补充：
- ``allowedProducts`` 旧别名（governance tokenPolicy.legacyAliases）；
- 可注入 ``now`` 便于测试；
- 统一 product_code 分桶（缺省 "-"）。
"""
from __future__ import annotations

import threading
import time
from typing import Any

_lock = threading.Lock()
_counters: dict[str, dict[str, Any]] = {}


def _now(now: float | None) -> float:
    return time.time() if now is None else now


def _bucket(caller: str, capability: str, product_code: str | None) -> str:
    return f"{caller}|{capability}|{product_code or '-'}"


def _windows(now: float) -> tuple[int, int, int]:
    return int(now // 60), int(now // 86400), int(now // (30 * 86400))


def _reset_bucket(item: dict[str, Any], now: float) -> None:
    minute, day, month = _windows(now)
    for window, current in (("minute", minute), ("day", day), ("month", month)):
        for key in [k for k in item[window] if k < current]:
            del item[window][key]


def record(
    caller: str,
    capability: str,
    product_code: str | None = None,
    *,
    ok: bool = True,
    retryable: bool = False,
    now: float | None = None,
) -> None:
    current = _now(now)
    minute, day, month = _windows(current)
    with _lock:
        item = _counters.setdefault(_bucket(caller, capability, product_code), {
            "caller": caller,
            "capability": capability,
            "product_code": product_code or "-",
            "total": 0,
            "success": 0,
            "failure": 0,
            "retryable": 0,
            "minute": {},
            "day": {},
            "month": {},
        })
        _reset_bucket(item, current)
        item["total"] += 1
        item["success"] += int(ok)
        item["failure"] += int(not ok)
        item["retryable"] += int(retryable)
        for window, key in (("minute", minute), ("day", day), ("month", month)):
            item[window][key] = item[window].get(key, 0) + 1


def _within(caller: str, window: str, limit: int, capability: str | None = None,
            now: float | None = None) -> bool:
    if limit <= 0:
        return True
    current = _now(now)
    divisor = 60 if window == "minute" else 86400 if window == "day" else 30 * 86400
    key = int(current // divisor)
    with _lock:
        used = 0
        for item in _counters.values():
            if item["caller"] != caller:
                continue
            if capability is not None and item["capability"] != capability:
                continue
            used += item[window].get(key, 0)
        return used < limit


def allowed_capabilities(policy: dict[str, Any]) -> list[str]:
    """读取允许能力清单，兼容 legacyAliases.allowedProducts。"""
    allowed = policy.get("allowedCapabilities")
    if not allowed:
        allowed = policy.get("allowedProducts")
    return list(allowed or [])


def within_quota(caller: str, policy: dict[str, Any] | None, capability: str,
                 *, now: float | None = None) -> bool:
    policy = policy or {}
    allowed = allowed_capabilities(policy)
    if allowed and capability not in allowed:
        return False
    if not _within(caller, "day", int(policy.get("perDay") or 0), now=now):
        return False
    return _within(caller, "month", int(policy.get("monthlyCap") or 0), now=now)


def summary(caller: str | None = None, *, now: float | None = None) -> list[dict[str, Any]]:
    current = _now(now)
    minute, day, month = _windows(current)
    rows: list[dict[str, Any]] = []
    with _lock:
        for item in _counters.values():
            if caller is not None and item["caller"] != caller:
                continue
            _reset_bucket(item, current)
            rows.append({
                "caller": item["caller"],
                "capability": item["capability"],
                "product_code": item["product_code"],
                "total": item["total"],
                "success": item["success"],
                "failure": item["failure"],
                "retryable": item["retryable"],
                "minute": item["minute"].get(minute, 0),
                "day": item["day"].get(day, 0),
                "month": item["month"].get(month, 0),
            })
    return sorted(rows, key=lambda row: (row["caller"], row["capability"], row["product_code"]))


def reset() -> None:
    """仅测试用：清空进程内计数。"""
    with _lock:
        _counters.clear()
