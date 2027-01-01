"""toolkit-data-sdk：toolkit 中面向数据 SDK（elecredit / altdatahub / xyj-api）的 Python 共享层。

模块划分：
- ``retry``      有界重试、退避抖动、Retry-After、超时常量、熔断与幂等键保护
- ``errors``     category / retryable / exitCode 统一错误模型
- ``idempotency`` 幂等键生成/校验/请求头辅助
- ``usage``      脱敏用量计数与配额判断
- ``metrics``    Prometheus 文本指标渲染
- ``vectors``    跨语言契约向量结构与消费者标记校验
- ``mcp``        capabilities 注册表 → MCP 工具派生、参数校验、结果截断、stdio/HTTP 服务

核心零第三方依赖（仅 Python 3.10+ 标准库）。
"""

from __future__ import annotations

__version__ = "1.0.0"

__all__ = ["__version__"]
