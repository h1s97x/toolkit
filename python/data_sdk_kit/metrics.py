"""Prometheus 文本指标渲染（不含业务明文与凭据）。

模板遵循 governance.json metrics.counterTemplate / breakerTemplate：
- ``{project}_requests_total{caller,capability[,product_code],outcome}``
- ``{project}_breaker_open{<breaker_label>}``

``include_product_code=False`` 时与 xyj-api 现有输出兼容（只带 caller/capability），
``breaker_label="capability"`` 时熔断 gauge 用 capability 标签（xyj-api 现有口径）。
"""
from __future__ import annotations

from typing import Any

DEFAULT_PROJECT = "service"


def _label(value: Any) -> str:
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


class MetricsRenderer:
    def __init__(
        self,
        project: str = DEFAULT_PROJECT,
        *,
        include_product_code: bool = True,
        breaker_label: str = "product_code",
    ):
        self.project = project
        self.include_product_code = include_product_code
        self.breaker_label = breaker_label

    def render(
        self,
        usage_rows: list[dict[str, Any]] | None = None,
        breaker_states: dict[str, dict[str, Any]] | None = None,
    ) -> str:
        counter = f"{self.project}_requests_total"
        breaker = f"{self.project}_breaker_open"
        lines = [
            f"# HELP {counter} 能力调用次数（本地计数）",
            f"# TYPE {counter} counter",
        ]
        for row in usage_rows or []:
            parts = [
                f'caller="{_label(row.get("caller"))}"',
                f'capability="{_label(row.get("capability"))}"',
            ]
            if self.include_product_code:
                parts.append(f'product_code="{_label(row.get("product_code"))}"')
            labels = ",".join(parts)
            lines.append(f'{counter}{{{labels},outcome="success"}} {row.get("success", 0)}')
            lines.append(f'{counter}{{{labels},outcome="failure"}} {row.get("failure", 0)}')
        lines.extend([
            f"# HELP {breaker} 上游熔断状态（1=打开）",
            f"# TYPE {breaker} gauge",
        ])
        for key, state in (breaker_states or {}).items():
            lines.append(
                f'{breaker}{{{self.breaker_label}="{_label(key)}"}} '
                f'{1 if state.get("open") else 0}'
            )
        return "\n".join(lines) + "\n"


def render(
    usage_rows: list[dict[str, Any]] | None = None,
    breaker_states: dict[str, dict[str, Any]] | None = None,
    *,
    project: str = DEFAULT_PROJECT,
    include_product_code: bool = True,
    breaker_label: str = "product_code",
) -> str:
    return MetricsRenderer(
        project,
        include_product_code=include_product_code,
        breaker_label=breaker_label,
    ).render(usage_rows, breaker_states)
