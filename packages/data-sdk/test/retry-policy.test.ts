import { readFileSync } from 'node:fs';
import { describe, it, expect, vi } from 'vitest';
import {
  Breaker,
  DEFAULT_POLICY,
  DEFAULT_MAX_ATTEMPTS,
  backoffDelay,
  breakerPayload,
  execute,
  parseRetryAfter,
  shouldRetry,
  timeoutFor,
  RetryPolicy,
} from '../src/retry-policy.js';

const governance = JSON.parse(
  readFileSync(new URL('../../../contract/governance.json', import.meta.url), 'utf8'),
) as Record<string, unknown>;

function transportFailure(extra: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    success: false,
    category: 'transport',
    retryable: true,
    code: 'NETWORK',
    ...extra,
  };
}

describe('timeouts and backoff', () => {
  it('returns governance timeouts', () => {
    expect(timeoutFor('connect')).toBe(10);
    expect(timeoutFor('request')).toBe(15);
    expect(timeoutFor('long')).toBe(60);
    expect(timeoutFor()).toBe(15);
    expect(() => timeoutFor('bogus' as 'request')).toThrow('未知超时类型');
  });

  it('computes bounded exponential backoff with downward jitter', () => {
    expect(() => backoffDelay(0)).toThrow('attempt 必须 >= 1');
    expect(backoffDelay(1, { base: 0 })).toBe(0);
    expect(backoffDelay(1, { rng: () => 0 })).toBeCloseTo(0.5);
    expect(backoffDelay(1, { rng: () => 1 })).toBeCloseTo(0.375);
    expect(backoffDelay(10, { rng: () => 1 })).toBeCloseTo(6);
    expect(backoffDelay(2, { base: 0.1, maxDelay: 0.2, jitterFraction: 0, rng: () => 1 })).toBeCloseTo(0.2);
  });

  it('re-exports parseRetryAfter', () => {
    expect(parseRetryAfter('2')).toBe(2);
    expect(parseRetryAfter(undefined)).toBeNull();
  });
});

describe('RetryPolicy', () => {
  it('uses default policy values', () => {
    expect(DEFAULT_POLICY.maxAttempts).toBe(DEFAULT_MAX_ATTEMPTS);
    expect(DEFAULT_POLICY.baseDelay).toBe(0.5);
    expect(DEFAULT_POLICY.maxDelay).toBe(8);
    expect(DEFAULT_POLICY.jitterFraction).toBe(0.25);
    expect(DEFAULT_POLICY.maxRetryAfter).toBe(60);
    expect(DEFAULT_POLICY.honorRetryAfter).toBe(true);
    expect(DEFAULT_POLICY.retryAfterHeader).toBe('Retry-After');
    expect(DEFAULT_POLICY.timeout('connect')).toBe(10);
    expect(DEFAULT_POLICY.timeout('long')).toBe(60);
    expect(DEFAULT_POLICY.timeout()).toBe(15);
    expect(DEFAULT_POLICY.billable).toBe(false);
    expect(DEFAULT_POLICY.sideEffect).toBe(false);
  });

  it('is built from the toolkit governance contract', () => {
    const altdatahub = RetryPolicy.fromGovernance(governance, 'altdatahub');
    expect(altdatahub.maxAttempts).toBe(3);
    expect(altdatahub.neverRetryCodes).toEqual(['1000', '2000', '3000']);
    expect(altdatahub.billable).toBe(false);
    expect(altdatahub.timeout('request')).toBe(15);

    const elecredit = RetryPolicy.fromGovernance(governance, 'elecredit');
    expect(elecredit.maxAttempts).toBe(1);
    expect(elecredit.billable).toBe(true);
    expect(elecredit.neverRetryCodes).toEqual(['SYS005']);

    const xyj = RetryPolicy.fromGovernance(governance, 'xyj-api');
    expect(xyj.maxAttempts).toBe(1);
    expect(xyj.sideEffect).toBe(true);
    expect(xyj.neverRetryCodes).toEqual(['BAD_SIGNATURE', 'BAD_PUBLIC_KEY']);

    const fallback = RetryPolicy.fromGovernance({}, 'missing');
    expect(fallback.maxAttempts).toBe(3);
    const overridden = RetryPolicy.fromGovernance(governance, 'altdatahub', { maxAttempts: 5 });
    expect(overridden.maxAttempts).toBe(5);
  });

  it('caps attempts for billable or side-effect calls without an idempotency key', () => {
    const policy = new RetryPolicy({ maxAttempts: 3, billable: true, sideEffect: true });
    expect(policy.effectiveMaxAttempts()).toBe(1);
    expect(policy.effectiveMaxAttempts({ idempotencyKey: 'dsdk-12345678' })).toBe(3);
    expect(policy.effectiveMaxAttempts({ billable: false, sideEffect: false, maxAttempts: 2 })).toBe(2);
  });
});

describe('shouldRetry', () => {
  const policy = new RetryPolicy({ maxAttempts: 3, neverRetryCodes: ['1000'] });

  it('rejects success, exhausted attempts, non-retryable, never codes and missing category', () => {
    expect(shouldRetry({ success: true }, 1, 3, policy)).toBe(false);
    expect(shouldRetry(transportFailure(), 3, 3, policy)).toBe(false);
    expect(shouldRetry(transportFailure({ retryable: false }), 1, 3, policy)).toBe(false);
    expect(shouldRetry(transportFailure({ code: '1000' }), 1, 3, policy)).toBe(false);
    expect(shouldRetry({ success: false, retryable: true }, 1, 3, policy)).toBe(false);
    expect(shouldRetry({ success: false, retryable: true, category: 'validation' }, 1, 3, policy)).toBe(false);
  });

  it('accepts retryable transport and upstream failures', () => {
    expect(shouldRetry(transportFailure(), 1, 3, policy)).toBe(true);
    expect(shouldRetry(transportFailure({ category: 'upstream' }), 1, 3, policy)).toBe(true);
    expect(shouldRetry(transportFailure(), 1, 3)).toBe(true);
  });
});

describe('Breaker', () => {
  it('opens after threshold and recovers after cooldown', () => {
    let now = 1000;
    const breaker = new Breaker({ threshold: 2, cooldownMs: 100, clock: () => now });
    expect(breaker.allow('cap')).toBe(true);
    breaker.note('cap', false);
    expect(breaker.allow('cap')).toBe(true);
    breaker.note('cap', false);
    expect(breaker.allow('cap')).toBe(false);
    expect(breaker.snapshot().cap).toEqual({ open: true, failures: 2 });

    now += 100;
    expect(breaker.allow('cap')).toBe(true);
    breaker.note('cap', true);
    expect(breaker.snapshot()).toEqual({});

    breaker.note('cap', false);
    breaker.reset();
    expect(breaker.snapshot()).toEqual({});
  });

  it('builds breaker fallback payloads', () => {
    const payload = breakerPayload('elecredit', { keyField: 'capability', code: 'OPEN', messageField: 'msg' });
    expect(payload.success).toBe(false);
    expect(payload.category).toBe('upstream');
    expect(payload.retryable).toBe(false);
    expect(payload.exitCode).toBe(4);
    expect(payload.capability).toBe('elecredit');
    expect(payload.code).toBe('OPEN');
    expect(String(payload.msg)).toContain('熔断');
  });
});

describe('execute', () => {
  const policy = new RetryPolicy({ maxAttempts: 3, baseDelay: 0.5, maxDelay: 8, jitterFraction: 0.25 });

  it('returns success without sleeping', async () => {
    const invoke = vi.fn().mockResolvedValue({ success: true, data: { ok: 1 } });
    const result = await execute(invoke, { policy });
    expect(result.success).toBe(true);
    expect(invoke).toHaveBeenCalledTimes(1);
  });

  it('retries retryable failures with backoff and succeeds', async () => {
    const sleeps: number[] = [];
    const invoke = vi.fn()
      .mockResolvedValueOnce(transportFailure())
      .mockResolvedValueOnce({ success: true });
    const result = await execute(invoke, {
      policy,
      sleep: (seconds) => {
        sleeps.push(seconds);
      },
      rng: () => 0,
    });
    expect(result.success).toBe(true);
    expect(invoke).toHaveBeenCalledTimes(2);
    expect(sleeps).toEqual([0.5]);
  });

  it('does not retry non-retryable failures', async () => {
    const invoke = vi.fn().mockResolvedValue({ success: false, category: 'validation', retryable: false });
    const result = await execute(invoke, { policy, sleep: vi.fn() });
    expect(result.category).toBe('validation');
    expect(invoke).toHaveBeenCalledTimes(1);
  });

  it('caps billable calls without idempotency key to one attempt', async () => {
    const invoke = vi.fn().mockResolvedValue(transportFailure());
    await execute(invoke, { policy, billable: true, sleep: vi.fn() });
    expect(invoke).toHaveBeenCalledTimes(1);
  });

  it('retries billable calls when an idempotency key is provided', async () => {
    const invoke = vi.fn()
      .mockResolvedValueOnce(transportFailure())
      .mockResolvedValueOnce({ success: true });
    const result = await execute(invoke, {
      policy,
      billable: true,
      idempotencyKey: 'dsdk-12345678',
      sleep: vi.fn(),
    });
    expect(result.success).toBe(true);
    expect(invoke).toHaveBeenCalledTimes(2);
  });

  it('honors Retry-After headers and direct fields', async () => {
    const sleeps: number[] = [];
    const invoke = vi.fn()
      .mockResolvedValueOnce(transportFailure({ headers: { 'retry-after': '2' } }))
      .mockResolvedValueOnce(transportFailure({ retry_after: 3 }))
      .mockResolvedValueOnce({ success: true });
    const result = await execute(invoke, {
      policy,
      sleep: (seconds) => {
        sleeps.push(seconds);
      },
      rng: () => 0,
    });
    expect(result.success).toBe(true);
    expect(sleeps).toEqual([2, 3]);
  });

  it('stops when Retry-After exceeds the configured cap', async () => {
    const sleeps: number[] = [];
    const invoke = vi.fn().mockResolvedValue(transportFailure({ headers: { 'Retry-After': '120' } }));
    const result = await execute(invoke, {
      policy,
      sleep: (seconds) => {
        sleeps.push(seconds);
      },
    });
    expect(result.success).toBe(false);
    expect(invoke).toHaveBeenCalledTimes(1);
    expect(sleeps).toEqual([]);
  });

  it('ignores Retry-After when disabled', async () => {
    const sleeps: number[] = [];
    const customPolicy = new RetryPolicy({
      maxAttempts: 2,
      baseDelay: 0.5,
      jitterFraction: 0,
      honorRetryAfter: false,
    });
    const invoke = vi.fn()
      .mockResolvedValueOnce(transportFailure({ headers: { 'Retry-After': '120' } }))
      .mockResolvedValueOnce({ success: true });
    await execute(invoke, {
      policy: customPolicy,
      sleep: (seconds) => {
        sleeps.push(seconds);
      },
      rng: () => 0,
    });
    expect(sleeps).toEqual([0.5]);
  });

  it('uses now() for HTTP-date Retry-After', async () => {
    const sleeps: number[] = [];
    const nowMs = Date.UTC(2027, 0, 1, 0, 0, 0);
    const invoke = vi.fn()
      .mockResolvedValueOnce(transportFailure({ retryAfter: 'Thu, 01 Jan 2027 00:00:04 GMT' }))
      .mockResolvedValueOnce({ success: true });
    await execute(invoke, {
      policy,
      now: () => nowMs,
      rng: () => 0,
      sleep: (seconds) => {
        sleeps.push(seconds);
      },
    });
    expect(sleeps).toEqual([4]);
  });

  it('returns breaker payload when the circuit is open', async () => {
    const breaker = new Breaker({ threshold: 1, cooldownMs: 1000 });
    const first = vi.fn().mockResolvedValue({ success: false, category: 'validation', retryable: false });
    await execute(first, { policy, capability: 'cap', breaker });
    expect(first).toHaveBeenCalledTimes(1);

    const second = vi.fn();
    const result = await execute(second, { policy, capability: 'cap', breaker });
    expect(second).not.toHaveBeenCalled();
    expect(result.success).toBe(false);
    expect(result.category).toBe('upstream');
    expect(result.exitCode).toBe(4);
  });
});
