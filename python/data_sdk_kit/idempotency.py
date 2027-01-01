"""幂等键约定与辅助（见 docs/idempotency.md）。

约定：
- 请求头：``Idempotency-Key``；
- 格式：8–128 个字符，仅允许 ``[A-Za-z0-9._:-]``，首字符为字母或数字；
- 生成：``dsdk-<uuid4 hex>``（32 位随机 hex，全局唯一，不携带业务信息）；
- 有计费/副作用的请求若调用方未提供幂等键，不得自动重试（最多 1 次尝试）。
"""
from __future__ import annotations

import re
import uuid
from typing import Callable

HEADER = "Idempotency-Key"
KEY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$")


def is_valid_key(key: object) -> bool:
    return isinstance(key, str) and bool(KEY_PATTERN.match(key))


def generate_key(prefix: str = "dsdk", *, uuid_factory: Callable[[], uuid.UUID] = uuid.uuid4) -> str:
    safe_prefix = re.sub(r"[^A-Za-z0-9._:-]", "", prefix) or "dsdk"
    return f"{safe_prefix}-{uuid_factory().hex}"


def ensure_key(
    key: str | None = None,
    *,
    prefix: str = "dsdk",
    generator: Callable[[], str] | None = None,
) -> tuple[str, bool]:
    """返回 ``(key, generated)``；调用方传了非法 key 则抛 ValueError。"""
    if key is None:
        produced = generator() if generator is not None else generate_key(prefix=prefix)
        if not is_valid_key(produced):
            raise ValueError(f"生成的幂等键不符合约定: {produced!r}")
        return produced, True
    if not is_valid_key(key):
        raise ValueError(
            "Idempotency-Key 不合法：需 8–128 位，只允许字母/数字/._:-，且以字母或数字开头"
        )
    return key, False


def headers_for(key: str | None) -> dict[str, str]:
    """按需构造请求头；key 为 None 时返回空字典。非法 key 抛 ValueError。"""
    if key is None:
        return {}
    validated, _ = ensure_key(key)
    return {HEADER: validated}


def has_key(headers: dict[str, str] | None) -> bool:
    """大小写不敏感地判断请求头里是否带了合法幂等键。"""
    if not headers:
        return False
    for name, value in headers.items():
        if name.lower() == HEADER.lower() and is_valid_key(value):
            return True
    return False
