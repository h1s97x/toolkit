/**
 * Sanitized usage counting aligned with `python/data_sdk_kit/usage.py`.
 */

export interface UsageRow {
  caller: string;
  capability: string;
  product_code: string;
  total: number;
  success: number;
  failure: number;
  retryable: number;
  minute: number;
  day: number;
  month: number;
}

interface Bucket {
  caller: string;
  capability: string;
  productCode: string;
  total: number;
  success: number;
  failure: number;
  retryable: number;
  minute: Map<number, number>;
  day: Map<number, number>;
  month: Map<number, number>;
}

const counters = new Map<string, Bucket>();

function windows(nowMs: number): { minute: number; day: number; month: number } {
  const seconds = nowMs / 1000;
  return {
    minute: Math.floor(seconds / 60),
    day: Math.floor(seconds / 86400),
    month: Math.floor(seconds / (30 * 86400)),
  };
}

function prune(map: Map<number, number>, current: number): void {
  for (const key of [...map.keys()]) {
    if (key < current) {
      map.delete(key);
    }
  }
}

function bucketKey(caller: string, capability: string, productCode?: string | null): string {
  return `${caller}|${capability}|${productCode || '-'}`;
}

export function record(
  caller: string,
  capability: string,
  productCode?: string | null,
  options: { ok?: boolean; retryable?: boolean; nowMs?: number } = {},
): void {
  const now = options.nowMs ?? Date.now();
  const { minute, day, month } = windows(now);
  const key = bucketKey(caller, capability, productCode);
  let bucket = counters.get(key);
  if (!bucket) {
    bucket = {
      caller,
      capability,
      productCode: productCode || '-',
      total: 0,
      success: 0,
      failure: 0,
      retryable: 0,
      minute: new Map(),
      day: new Map(),
      month: new Map(),
    };
    counters.set(key, bucket);
  }
  prune(bucket.minute, minute);
  prune(bucket.day, day);
  prune(bucket.month, month);
  bucket.total += 1;
  bucket.success += options.ok === false ? 0 : 1;
  bucket.failure += options.ok === false ? 1 : 0;
  bucket.retryable += options.retryable ? 1 : 0;
  bucket.minute.set(minute, (bucket.minute.get(minute) ?? 0) + 1);
  bucket.day.set(day, (bucket.day.get(day) ?? 0) + 1);
  bucket.month.set(month, (bucket.month.get(month) ?? 0) + 1);
}

function within(
  caller: string,
  window: 'minute' | 'day' | 'month',
  limit: number,
  nowMs?: number,
): boolean {
  if (limit <= 0) {
    return true;
  }
  const current = windows(nowMs ?? Date.now())[window];
  let used = 0;
  for (const bucket of counters.values()) {
    if (bucket.caller !== caller) continue;
    used += bucket[window].get(current) ?? 0;
  }
  return used < limit;
}

export interface QuotaPolicy {
  allowedCapabilities?: string[];
  allowedProducts?: string[];
  perMinute?: number;
  perDay?: number;
  monthlyCap?: number;
}

export function allowedCapabilities(policy: QuotaPolicy = {}): string[] {
  const allowed = policy.allowedCapabilities?.length
    ? policy.allowedCapabilities
    : policy.allowedProducts ?? [];
  return [...allowed];
}

export function withinQuota(
  caller: string,
  policy: QuotaPolicy | null | undefined,
  capability: string,
  nowMs?: number,
): boolean {
  const active = policy ?? {};
  const allowed = allowedCapabilities(active);
  if (allowed.length && !allowed.includes(capability)) {
    return false;
  }
  if (!within(caller, 'day', active.perDay ?? 0, nowMs)) {
    return false;
  }
  return within(caller, 'month', active.monthlyCap ?? 0, nowMs);
}

export function summary(caller?: string, nowMs?: number): UsageRow[] {
  const now = nowMs ?? Date.now();
  const { minute, day, month } = windows(now);
  const rows: UsageRow[] = [];
  for (const bucket of counters.values()) {
    if (caller !== undefined && bucket.caller !== caller) continue;
    prune(bucket.minute, minute);
    prune(bucket.day, day);
    prune(bucket.month, month);
    rows.push({
      caller: bucket.caller,
      capability: bucket.capability,
      product_code: bucket.productCode,
      total: bucket.total,
      success: bucket.success,
      failure: bucket.failure,
      retryable: bucket.retryable,
      minute: bucket.minute.get(minute) ?? 0,
      day: bucket.day.get(day) ?? 0,
      month: bucket.month.get(month) ?? 0,
    });
  }
  return rows.sort((a, b) =>
    a.caller.localeCompare(b.caller) ||
    a.capability.localeCompare(b.capability) ||
    a.product_code.localeCompare(b.product_code),
  );
}

export function reset(): void {
  counters.clear();
}
