# 统一错误模型

权威真源：[`contract/governance.json`](../../contract/governance.json) 的 `errors` 段与 `envelope.optionalFields`。
实现：TS [`packages/data-sdk/src/errors.ts`](../../packages/data-sdk/src/errors.ts)（复用 `@h1s97x/errors` 的
`BaseError`）、Python [`python/data_sdk_kit/errors.py`](../../python/data_sdk_kit/errors.py)。

## 字段

失败信封在原有 `success` / `code` / `error`(`msg`) / `hint` / `degrade_reason` 基础上增加：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `category` | string | 规范化分类（见下表），别名自动归一 |
| `retryable` | boolean | 默认由 `category` 推导（仅 `transport` / `upstream` 为 `true`），调用方可覆盖 |
| `exitCode` | number | CLI 进程退出码，成功为 0 |

`envelope.optionalFields` 声明失败信封的可选字段：`request_id`、`retryable`、`degrade_reason`、`category`、`code`。
成功响应 `exitCode = 0`。

## 分类与退出码

| category | exitCode | 默认 retryable | 典型场景 |
| --- | --- | --- | --- |
| `validation` | 2 | false | 参数缺失/格式错误（如 altdatahub `1000`） |
| `configuration` | 2 | false | 配置缺失或非法 |
| `contract` | 2 | false | 契约/注册表不一致 |
| `signature` | 2 | false | 签名构造/验签失败（`BAD_SIGNATURE`、`BAD_PUBLIC_KEY`） |
| `pending` | 2 | false | 任务处理中（如需要分页/轮询，altdatahub `2000`） |
| `authentication` | 3 | false | 鉴权失败、token 无效 |
| `billing` | 3 | false | 配额/余额不足（如 elecredit `SYS005`） |
| `upstream` | 4 | true | 上游返回错误、熔断降级（如 altdatahub `9999`） |
| `transport` | 4 | true | 网络错误、超时、连接失败 |
| `verify` | 4 | false | 结果核验失败 |
| `rate_limit` | 4 | false | 429 限流 |
| `internal` | 1 | false | 内部异常/未知错误 |

退出码语义：`0` 成功、`1` 内部错误、`2` 输入/配置/契约类、`3` 凭据/计费类、`4` 上游/传输/核验/限流类。

### 别名归一

| 输入 | 归一为 |
| --- | --- |
| `auth`、`authorization` | `authentication` |
| `quota` | `billing` |
| `network`、`timeout`、`connection` | `transport` |
| `ratelimit`、`rate-limit` | `rate_limit` |
| `server`、`gateway` | `upstream` |
| `config` | `configuration` |
| `param` | `validation` |

未识别的分类回落到 `internal`（TS 可选 fallback；Python 默认 `internal`，`should_retry` 中缺省按无效分类处理）。

## 向后兼容与迁移

- 既有响应缺少 `category`/`retryable`/`exitCode` 时，由 `withErrorModel` / `with_error_model` 补全，
  不改动原有字段名与业务错误码。
- `@h1s97x/errors` 的 `BaseError` 新增可选字段 `category`、`retryable`、`exitCode`；`toJSON()` 仅在显式提供时输出，
  不影响既有序列化结果。
- `@h1s97x/data-sdk` 的 `DataSdkError` 继承 `BaseError`，构造时按 category 推导 `retryable` 与 `exitCode`。
- **xyj-api 迁移提示**：现有 `UpstreamError` 的退出码为 `5`，新模型统一到 `exitCode = 4`（仍保留 legacy 解析，
  读取旧响应时若显式带 `exitCode` 则原样透传）。迁移期间兼容解析旧码 `5 → 4`；服务端新响应一律输出 4。

## 使用

TypeScript：

```ts
import {
  DataSdkError,
  errorPayload,
  withErrorModel,
  exitCodeOf,
  normalizeCategory,
  exitCodeFor,
  fromResult,
} from '@h1s97x/data-sdk';

throw new DataSdkError('SYS005', 'billing', '余额不足', { hint: '充值后重试' });
const payload = errorPayload('1000', 'validation', { message: '缺少 company' });
const enriched = withErrorModel({ success: false, code: '9999', category: 'upstream' });
process.exit(exitCodeOf(enriched)); // 4
```

Python：

```python
from data_sdk_kit.errors import ErrorModel, error_payload, with_error_model, exit_code_of

payload = error_payload("1000", "validation", message="缺少 company")
enriched = with_error_model({"success": False, "code": "9999", "category": "upstream"})
raise SystemExit(exit_code_of(enriched))  # 4
model = ErrorModel(category="billing", message="余额不足")
```

### BaseError 扩展字段（TS）

```ts
import { BaseError } from '@h1s97x/errors';

const err = new BaseError('upstream failed', {
  code: '9999',
  category: 'upstream',
  retryable: true,
  exitCode: 4,
});
err.toJSON(); // 含 category / retryable / exitCode
```
