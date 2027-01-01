"""统一错误模型：category / retryable / exitCode。

三仓历史口径（elecredit 错误码表、xyj-api sdk.json errors、altdatahub vectors errors）
在此收敛为一份规范：

- category：规范化分类（见 :data:`CATEGORIES`），别名自动归一（auth→authentication 等）；
- retryable：默认由 category 推导（transport / upstream 可重试，其余不可），调用方可覆盖；
- exitCode：CLI 退出码，按 category 查表（0=成功、1=内部、2=输入/配置、3=凭据/计费、4=上游侧）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

CATEGORIES = (
    "validation",
    "configuration",
    "contract",
    "signature",
    "pending",
    "authentication",
    "billing",
    "upstream",
    "transport",
    "verify",
    "rate_limit",
    "internal",
)

CATEGORY_ALIASES = {
    "auth": "authentication",
    "authorization": "authentication",
    "quota": "billing",
    "network": "transport",
    "timeout": "transport",
    "connection": "transport",
    "ratelimit": "rate_limit",
    "rate-limit": "rate_limit",
    "server": "upstream",
    "gateway": "upstream",
    "config": "configuration",
    "param": "validation",
}

EXIT_CODES = {
    "validation": 2,
    "configuration": 2,
    "contract": 2,
    "signature": 2,
    "pending": 2,
    "authentication": 3,
    "billing": 3,
    "upstream": 4,
    "transport": 4,
    "verify": 4,
    "rate_limit": 4,
    "internal": 1,
}

RETRYABLE_CATEGORIES = ("transport", "upstream")
NEVER_RETRY_CATEGORIES = (
    "validation",
    "authentication",
    "billing",
    "rate_limit",
    "configuration",
    "contract",
    "signature",
    "verify",
    "internal",
    "pending",
)

EXIT_OK = 0


def normalize_category(category: Any, *, default: str = "internal") -> str:
    """把别名/None 归一成规范 category；未知值回落到 default。"""
    if not isinstance(category, str) or not category.strip():
        return default
    normalized = category.strip().lower()
    normalized = CATEGORY_ALIASES.get(normalized, normalized)
    return normalized if normalized in CATEGORIES else default


def exit_code_for(category: Any, *, default: str = "internal") -> int:
    return EXIT_CODES[normalize_category(category, default=default)]


def default_retryable(category: Any) -> bool:
    return normalize_category(category) in RETRYABLE_CATEGORIES


@dataclass
class ErrorModel:
    """结构化错误；``to_dict`` 与对外信封字段名保持一致。"""

    category: str = "internal"
    retryable: bool = False
    exit_code: int = 1
    code: str = ""
    message: str = ""
    hint: str = ""
    degrade_reason: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.category = normalize_category(self.category)
        if not isinstance(self.exit_code, int) or isinstance(self.exit_code, bool):
            self.exit_code = exit_code_for(self.category)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "success": False,
            "category": self.category,
            "retryable": self.retryable,
            "exitCode": self.exit_code,
        }
        if self.code:
            payload["code"] = self.code
        if self.message:
            payload["error"] = self.message
            payload["msg"] = self.message
        if self.hint:
            payload["hint"] = self.hint
        if self.degrade_reason:
            payload["degrade_reason"] = self.degrade_reason
        payload.update(self.extra)
        return payload

    @classmethod
    def from_result(cls, result: dict[str, Any], *, default_category: str = "internal") -> "ErrorModel":
        """从既有响应字典提取/补全错误模型字段（兼容三仓现有 payload）。"""
        category = normalize_category(result.get("category"), default=default_category)
        retryable = result.get("retryable")
        if not isinstance(retryable, bool):
            retryable = default_retryable(category)
        exit_code = result.get("exitCode")
        if not isinstance(exit_code, int) or isinstance(exit_code, bool):
            exit_code = exit_code_for(category)
        message = str(result.get("error") or result.get("msg") or "")
        return cls(
            category=category,
            retryable=retryable,
            exit_code=exit_code,
            code=str(result.get("code") or ""),
            message=message,
            hint=str(result.get("hint") or ""),
            degrade_reason=str(result.get("degrade_reason") or ""),
        )


def error_payload(
    code: str,
    category: str,
    *,
    message: str = "",
    retryable: bool | None = None,
    hint: str = "",
    degrade_reason: str = "",
    extra: dict[str, Any] | None = None,
    exit_code: int | None = None,
) -> dict[str, Any]:
    """构造带统一错误模型字段的失败信封。"""
    normalized = normalize_category(category)
    if retryable is None:
        retryable = default_retryable(normalized)
    if exit_code is None:
        exit_code = exit_code_for(normalized)
    model = ErrorModel(
        category=normalized,
        retryable=retryable,
        exit_code=exit_code,
        code=code,
        message=message,
        hint=hint,
        degrade_reason=degrade_reason,
        extra=dict(extra or {}),
    )
    return model.to_dict()


def with_error_model(result: dict[str, Any], *, default_category: str = "internal") -> dict[str, Any]:
    """就地补全响应的 category / retryable / exitCode（成功响应 exitCode=0）。"""
    if result.get("success"):
        result.setdefault("exitCode", EXIT_OK)
        return result
    model = ErrorModel.from_result(result, default_category=default_category)
    result.setdefault("category", model.category)
    result.setdefault("retryable", model.retryable)
    result.setdefault("exitCode", model.exit_code)
    return result


def exit_code_of(result: dict[str, Any]) -> int:
    """从响应/错误字典取退出码：成功 0，失败走统一映射。"""
    if result.get("success"):
        return EXIT_OK
    return ErrorModel.from_result(result).exit_code
