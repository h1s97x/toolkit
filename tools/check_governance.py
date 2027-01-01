"""校验项目内的平台治理契约镜像（stdlib only）。

权威版本在 h1s97x/toolkit（contract/governance.json）；各仓的 ``tools/check_governance.py`` 与
``contract/governance.json`` 由 ``tools/kit_sync.py`` 同步并钉版本，禁止手改。

用法：python tools/check_governance.py --project altdatahub --metric-prefix altdatahub

同时兼容 version 1（旧镜像，仅校验原有字段）与 version 2（kit 权威版本，
额外校验超时/退避/幂等/错误模型）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_TOP = ("version", "source", "env", "tokenPolicy", "envelope",
                "usageEvent", "metrics", "logs", "retry")
REQUIRED_ENV = ("authBackend", "quotaBackend", "metricsBackend",
                "retryMaxAttempts", "breakerThreshold", "breakerCooldown")
REQUIRED_TOKEN = ("perMinute", "perDay", "monthlyCap", "allowedCapabilities")
AUTHORITATIVE_SOURCE = "h1s97x/toolkit/contract/governance.json"
REQUIRED_ERROR_FIELDS = ("category", "retryable", "exitCode")
REQUIRED_TIMEOUTS = ("connectSeconds", "requestSeconds", "longRequestSeconds")
REQUIRED_BACKOFF = ("baseSeconds", "maxSeconds", "jitterFraction")


def _load(root: Path) -> dict[str, Any]:
    path = root / "contract" / "governance.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _is_positive_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def _check_v2(data: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    if data.get("source") != AUTHORITATIVE_SOURCE:
        problems.append(f"source 必须为 {AUTHORITATIVE_SOURCE}（kit 权威真源）")

    envelope = data.get("envelope") or {}
    if envelope.get("idempotencyHeader") != "Idempotency-Key":
        problems.append("envelope.idempotencyHeader 必须是 Idempotency-Key")

    retry = data.get("retry") or {}
    if not isinstance(retry.get("defaultMaxAttempts"), int) or retry["defaultMaxAttempts"] < 1:
        problems.append("retry.defaultMaxAttempts 必须是 >=1 的整数")
    retryable = retry.get("retryableCategories") or []
    for cat in ("transport", "upstream"):
        if cat not in retryable:
            problems.append(f"retry.retryableCategories 缺少 {cat}")
    never = retry.get("neverRetryCategories") or []
    for cat in ("validation", "authentication", "rate_limit", "billing", "configuration", "contract"):
        if cat not in never:
            problems.append(f"retry.neverRetryCategories 缺少 {cat}")

    timeouts = retry.get("timeouts") or {}
    for key in REQUIRED_TIMEOUTS:
        if not _is_positive_number(timeouts.get(key)):
            problems.append(f"retry.timeouts.{key} 必须是正数")
    if all(_is_positive_number(timeouts.get(key)) for key in REQUIRED_TIMEOUTS):
        if timeouts["connectSeconds"] > timeouts["requestSeconds"]:
            problems.append("retry.timeouts.connectSeconds 不应大于 requestSeconds")
        if timeouts["requestSeconds"] > timeouts["longRequestSeconds"]:
            problems.append("retry.timeouts.requestSeconds 不应大于 longRequestSeconds")

    backoff = retry.get("backoff") or {}
    for key in REQUIRED_BACKOFF:
        if not _is_positive_number(backoff.get(key)) and backoff.get(key) != 0:
            problems.append(f"retry.backoff.{key} 必须是非负数")
    if _is_positive_number(backoff.get("baseSeconds")) and _is_positive_number(backoff.get("maxSeconds")):
        if backoff["maxSeconds"] < backoff["baseSeconds"]:
            problems.append("retry.backoff.maxSeconds 必须 >= baseSeconds")
    jitter = backoff.get("jitterFraction")
    if not isinstance(jitter, (int, float)) or isinstance(jitter, bool) or not 0 <= jitter <= 1:
        problems.append("retry.backoff.jitterFraction 必须在 [0,1] 之间")

    if retry.get("honorRetryAfter") is not True:
        problems.append("retry.honorRetryAfter 必须为 true")
    if retry.get("retryAfterHeader") != "Retry-After":
        problems.append("retry.retryAfterHeader 必须是 Retry-After")
    if not _is_positive_number(retry.get("maxRetryAfterSeconds")):
        problems.append("retry.maxRetryAfterSeconds 必须是正数")

    side_effect = retry.get("sideEffectWithoutIdempotencyKey") or {}
    if side_effect.get("maxAttempts") != 1:
        problems.append("retry.sideEffectWithoutIdempotencyKey.maxAttempts 必须为 1")

    for name, spec in (retry.get("projects") or {}).items():
        if not isinstance(spec, dict):
            problems.append(f"retry.projects.{name} 必须是对象")
            continue
        for flag in ("billable", "sideEffect"):
            if not isinstance(spec.get(flag), bool):
                problems.append(f"retry.projects.{name}.{flag} 必须是布尔值")

    errors = data.get("errors") or {}
    fields = errors.get("fields") or []
    for field in REQUIRED_ERROR_FIELDS:
        if field not in fields:
            problems.append(f"errors.fields 缺少 {field}")
    categories = errors.get("categories") or []
    if not categories:
        problems.append("errors.categories 不能为空")
    exit_codes = errors.get("exitCodes") or {}
    for cat in categories:
        code = exit_codes.get(cat)
        if not isinstance(code, int) or isinstance(code, bool) or code < 1:
            problems.append(f"errors.exitCodes.{cat} 必须是 >=1 的整数")
    return problems


def check(root: Path, project: str, metric_prefix: str | None = None) -> list[str]:
    """返回问题列表；空列表表示该项目镜像符合共享契约。"""
    try:
        data = _load(root)
    except (OSError, json.JSONDecodeError) as exc:
        return [f"contract/governance.json 无法读取: {exc}"]

    problems: list[str] = []
    if not isinstance(data.get("version"), int):
        problems.append("version 必须是整数")
    for key in REQUIRED_TOP:
        if key not in data:
            problems.append(f"缺少顶层字段 {key}")

    for key in REQUIRED_ENV:
        if not (data.get("env") or {}).get(key):
            problems.append(f"env.{key} 不能为空")
    token = data.get("tokenPolicy") or {}
    if not all(field in (token.get("fields") or []) for field in REQUIRED_TOKEN):
        problems.append("tokenPolicy.fields 缺少规范字段")
    if token.get("hashOnlyRegistry") is not True:
        problems.append("tokenPolicy.hashOnlyRegistry 必须为 true")

    envelope = data.get("envelope") or {}
    if envelope.get("rateLimitStatus") != 429:
        problems.append("envelope.rateLimitStatus 必须是 429")
    if envelope.get("rateLimitHeader") != "Retry-After":
        problems.append("envelope.rateLimitHeader 必须是 Retry-After")
    if envelope.get("quotaRetryable") is not False:
        problems.append("envelope.quotaRetryable 必须为 false")

    usage = data.get("usageEvent") or {}
    for field in ("caller", "capability", "outcome", "count"):
        if field not in (usage.get("fields") or []):
            problems.append(f"usageEvent.fields 缺少 {field}")
    for field in ("token", "authorization", "company_name"):
        if field not in (usage.get("forbidden") or []):
            problems.append(f"usageEvent.forbidden 缺少 {field}")

    metrics = data.get("metrics") or {}
    if "{project}" not in str(metrics.get("counterTemplate", "")):
        problems.append("metrics.counterTemplate 必须含 {project}")
    if "{project}" not in str(metrics.get("breakerTemplate", "")):
        problems.append("metrics.breakerTemplate 必须含 {project}")
    logs = data.get("logs") or {}
    for field in ("token", "authorization"):
        if field not in (logs.get("forbidden") or []):
            problems.append(f"logs.forbidden 缺少 {field}")

    retry = data.get("retry") or {}
    if "transport" not in (retry.get("retryableCategories") or []):
        problems.append("retry.retryableCategories 缺少 transport")
    projects = retry.get("projects") or {}
    spec = projects.get(project)
    if not isinstance(spec, dict):
        problems.append(f"retry.projects 缺少 {project}")
    else:
        if metric_prefix and spec.get("metricPrefix") != metric_prefix:
            problems.append(
                f"{project}.metricPrefix 应为 {metric_prefix}，实际 {spec.get('metricPrefix')!r}"
            )
        if not isinstance(spec.get("defaultMaxAttempts"), int) or spec["defaultMaxAttempts"] < 1:
            problems.append(f"{project}.defaultMaxAttempts 必须是 >=1 的整数")
        if not isinstance(spec.get("neverRetryCodes"), list):
            problems.append(f"{project}.neverRetryCodes 必须是数组")

    if isinstance(data.get("version"), int) and data["version"] >= 2:
        problems.extend(_check_v2(data))
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="项目名，对应 retry.projects 的 key")
    parser.add_argument("--metric-prefix", default="", help="期望的指标前缀")
    parser.add_argument("--root", default="", help="仓库根目录，默认为脚本上两级")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else Path(__file__).resolve().parent.parent
    problems = check(root, args.project, args.metric_prefix or None)
    for problem in problems:
        print("  -", problem)
    print(f"[{'FAIL' if problems else 'OK'}] governance:{args.project}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
