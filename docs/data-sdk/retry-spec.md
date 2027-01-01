# 重试 / 超时 / 退避规范

权威真源：[`contract/governance.json`](../../contract/governance.json) 的 `retry` 段。
TS 实现：[`packages/data-sdk/src/retry-policy.ts`](../../packages/data-sdk/src/retry-policy.ts)（基于 `@h1s97x/retry`）。
Python 实现：[`python/data_sdk_kit/retry.py`](../../python/data_sdk_kit/retry.py)。

## 1. 超时

| 类型 | 常量 | 默认值 | 用途 |
| --- | --- | --- | --- |
| `connect` | `CONNECT_TIMEOUT_SECONDS` | 10s | 建连（TCP/TLS） |
| `request` | `REQUEST_TIMEOUT_SECONDS` | 15s | 常规请求 |
| `long` | `LONG_REQUEST_TIMEOUT_SECONDS` | 60s | 长查询 / 报告类请求 |

取值：TS `timeoutFor(kind)`，Python `timeout_for(kind)`；策略对象上为 `policy.timeout(kind)` / `policy.timeout_for(kind)`。

## 2. 重试次数

- 全局默认 `defaultMaxAttempts = 3`，含义是**总尝试次数（含首次）**，即最多重试 2 次。
- 项目覆盖（`retry.projects.<project>.defaultMaxAttempts`）：

| 项目 | defaultMaxAttempts | billable | sideEffect | neverRetryCodes | 备注 |
| --- | --- | --- | --- | --- | --- |
| `altdatahub` | 3 | false | false | `1000` `2000` `3000` | EDS 语义：`9999` 可重试；`2000` 要分页；`3000` 无权限不重试 |
| `elecredit` | 1 | true | false | `SYS005` | 按次计费，查无结果也计费；余额不足永不重试 |
| `xyj-api` | 1 | true | true | `BAD_SIGNATURE` `BAD_PUBLIC_KEY` | 签名/验签失败与报告申请类操作不重试，避免重复计费 |

> 注意：`@h1s97x/retry` 的 `maxAttempts` 选项语义是“重试次数（不含首次）”。`@h1s97x/data-sdk` 的
> `execute` 已换算为 `limit - 1`，调用方使用 data-sdk 接口时按“总尝试次数”理解即可。

## 3. 哪些情况可以重试

只有同时满足以下条件才重试：

1. 未达到尝试上限（`attempt < maxAttempts`，`attempt` 从 1 开始）；
2. 响应 `success !== true` 且 `retryable === true`；
3. `code` 不在策略的 `neverRetryCodes` 中；
4. `category` 归一后属于 `retryableCategories`（默认仅 `transport`、`upstream`），且不在 `neverRetryCategories`
   （`validation` / `authentication` / `billing` / `rate_limit` / `configuration` / `contract` /
   `signature` / `verify` / `internal` / `pending`）中。

缺 `retryable` 或 `category` 时默认**不重试**（保守策略）。成功响应、参数错误、鉴权失败、配额/计费错误、
签名/验签失败、熔断降级一律不重试。

## 4. 退避与抖动

- 指数退避：`raw = min(maxSeconds, baseSeconds * 2 ** (attempt - 1))`
- 默认 `baseSeconds = 0.5`、`maxSeconds = 8.0`、`jitterFraction = 0.25`
- 抖动：`delay = raw * (1 - jitterFraction * rng())`，即向下抖动 0–25%，结果非负且不超过 `maxSeconds`
- 调用方可注入 `rng` / `sleep` 以便测试（TS `execute({ rng, sleep, now })`，Python `execute(..., rng=, sleep=, now=)`）

## 5. Retry-After

- 头名：`Retry-After`（`retryAfterHeader`）；也可从响应字段 `retry_after` / `retryAfter` 读取。
- 解析（`parseRetryAfter` / `parse_retry_after`）：支持数字秒（含小数）与 HTTP-date；非法/缺失返回空。
- 启用 `honorRetryAfter: true` 时，退避等待取 `max(backoffDelay, retryAfter)`。
- 若 `Retry-After` 超过 `maxRetryAfterSeconds = 60`，**放弃重试**并直接返回最后一次失败结果
  （不睡眠等待超长冷却）。
- 429 限流响应本身属于 `rate_limit` 分类（不可重试）；若上游以 `upstream`/`transport` + `Retry-After`
  返回，则遵守上述等待与上限规则。

## 6. 计费 / 副作用保护

- `sideEffectWithoutIdempotencyKey.maxAttempts = 1`。
- 请求标记为 `billable` 或 `sideEffect` 且**未**提供合法幂等键时，`effectiveMaxAttempts` 将总尝试次数压到 1
  （即使策略默认是 3）。
- 提供合法 `Idempotency-Key` 后可按策略正常重试（是否提升默认次数由项目在 `governance.json` 中决定）。
- `elecredit`、`xyj-api` 默认即为 1 次；`altdatahub` 非计费无副作用，默认 3 次。

## 7. 熔断（Breaker）

- 按 key（能力 / 产品）统计连续失败，达到阈值后打开，冷却结束后自动回到 closed。
- 默认阈值 3、冷却 30s；Python 从环境变量 `SERVICE_BREAKER_THRESHOLD` / `SERVICE_BREAKER_COOLDOWN` 读取。
- 熔断期间直接返回降级载荷（`breakerPayload` / `breaker_payload`）：
  `category=upstream`、`retryable=false`、`exitCode=4`、`degrade_reason=上游熔断中`。
- 熔断是“不调用上游”的快速失败，不要把它当成“查无记录/数据缺失”。

## 8. 调用示例

TypeScript：

```ts
import { RetryPolicy, execute } from '@h1s97x/data-sdk';

const policy = RetryPolicy.fromGovernance(governance, 'altdatahub');
const result = await execute(() => client.get('/v1/query', params), {
  capability: 'company_query',
  policy,
  idempotencyKey: key,
});
```

Python：

```python
from data_sdk_kit.retry import Breaker, RetryPolicy, execute

policy = RetryPolicy.from_governance("contract/governance.json", project="altdatahub")
breaker = Breaker(threshold=3, cooldown=30.0)
result = execute(
    lambda: client.get("/v1/query", params),
    capability="company_query",
    policy=policy,
    breaker=breaker,
    billable=False,
    side_effect=False,
    idempotency_key=key,
)
```

## 9. 环境变量覆盖

`governance.json#env` 声明下列非敏感运行时变量：

- `SERVICE_RETRY_MAX_ATTEMPTS`：覆盖默认最大尝试次数（Python 旧 `service/retry.py` 兼容口径）
- `SERVICE_BREAKER_THRESHOLD`：熔断阈值
- `SERVICE_BREAKER_COOLDOWN`：熔断冷却秒数

值为空或非法时回落到默认值；非法值不会被放行成负数或 0（阈值最小 1）。
