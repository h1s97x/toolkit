# 幂等键契约

实现：TS [`packages/data-sdk/src/idempotency.ts`](../../packages/data-sdk/src/idempotency.ts)、
Python [`python/data_sdk_kit/idempotency.py`](../../python/data_sdk_kit/idempotency.py)。
请求头名由 `contract/governance.json#envelope.idempotencyHeader` 声明，当前为 `Idempotency-Key`。

## 格式

- 8–128 个字符；
- 仅允许 `[A-Za-z0-9._:-]`；
- 首字符必须是字母或数字（不允许 `.` `_` `:` `-` 开头）；
- 正则：`^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$`（TS `KEY_PATTERN` / Python `KEY_PATTERN` 一致）。

推荐生成格式：`dsdk-<uuid4 hex>`（32 位随机 hex，总长 37，全局唯一，不携带任何业务信息）。
**不得**把 token、公司名、证件号等敏感信息编码进幂等键。

## 何时必须提供

以下请求应携带幂等键：

- 计费/扣费请求（`billable: true`，例如 `elecredit` 查询、`xyj-api` 报告申请）；
- 有副作用/写操作（`sideEffect: true`）；
- 任何可能被客户端重试的 POST/PUT/DELETE。

## 与重试的关系

- 合法幂等键允许请求在上游侧去重，因此可按项目策略重试；
- **没有**合法幂等键时，计费/副作用请求最多尝试 1 次（`sideEffectWithoutIdempotencyKey.maxAttempts = 1`），
  即使策略 `defaultMaxAttempts` 为 3；
- 幂等键应在一个“逻辑操作”的所有重试间保持不变：在发起调用前生成一次，重试时复用同一个 key；
- 请求头存在但格式非法，等价于未提供（不会提升重试次数），服务端应拒绝或忽略并记录。

## 辅助 API

TypeScript：

```ts
import { HEADER, KEY_PATTERN, isValidKey, generateKey, ensureKey, headersFor, hasKey } from '@h1s97x/data-sdk';

const { key, generated } = ensureKey(userProvidedKey); // 非法输入抛错；缺省生成 dsdk-<hex>
const headers = { ...headersFor(key), 'Content-Type': 'application/json' };
isValidKey(key); // true
hasKey(headers); // true（大小写不敏感）
headers[HEADER]; // Idempotency-Key
// Python 侧返回二元组：key, generated = ensure_key(user_key)
```

Python：

```python
from data_sdk_kit.idempotency import HEADER, KEY_PATTERN, is_valid_key, generate_key, ensure_key, headers_for, has_key

key, generated = ensure_key(user_key)  # 缺省生成 dsdk-<hex>；非法输入抛 ValueError
headers = headers_for(key)             # {"Idempotency-Key": key}；key 为 None 时返回 {}
has_key(headers)                       # True
```

## 已知限制

- 当前辅助函数只负责生成/校验/组装请求头，不在客户端本地做去重缓存；服务端需要实现幂等键去重语义
  （建议窗口 ≥ 最大重试耗时）。
- `generateKey` 在浏览器使用 `globalThis.crypto.randomUUID` / `getRandomValues`，缺失时回落到
  `Math.random`（仅用于非安全场景的兜底）。
