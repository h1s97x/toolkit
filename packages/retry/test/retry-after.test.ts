import { describe, it, expect, vi } from 'vitest';
import { retry, parseRetryAfter } from '../src/index.js';

describe('parseRetryAfter', () => {
  it('parses numeric seconds', () => {
    expect(parseRetryAfter('3')).toBe(3);
    expect(parseRetryAfter('1.5')).toBe(1.5);
    expect(parseRetryAfter(2)).toBe(2);
    expect(parseRetryAfter('-1')).toBe(0);
  });

  it('parses HTTP-date relative to now', () => {
    const now = Date.UTC(2027, 0, 1, 0, 0, 0);
    expect(parseRetryAfter('Thu, 01 Jan 2027 00:00:05 GMT', now)).toBe(5);
  });

  it('returns null for missing or invalid values', () => {
    expect(parseRetryAfter(undefined)).toBeNull();
    expect(parseRetryAfter('')).toBeNull();
    expect(parseRetryAfter('not-a-date')).toBeNull();
    expect(parseRetryAfter(Number.NaN)).toBeNull();
    expect(parseRetryAfter({})).toBeNull();
  });
});

describe('retry with Retry-After and fractional jitter', () => {
  it('honors getRetryAfter over backoff delay', async () => {
    const sleeps: number[] = [];
    const fn = vi.fn()
      .mockRejectedValueOnce(new Error('rate limited'))
      .mockResolvedValue('ok');

    const result = await retry(fn, {
      maxAttempts: 1,
      baseDelay: 10,
      jitter: 'none',
      getRetryAfter: () => 500,
      sleep: (ms) => {
        sleeps.push(ms);
      },
    });

    expect(result).toBe('ok');
    expect(sleeps).toEqual([500]);
  });

  it('stops retrying when Retry-After exceeds the cap', async () => {
    const fn = vi.fn().mockRejectedValue(new Error('retry later'));
    const sleep = vi.fn();

    await expect(
      retry(fn, {
        maxAttempts: 3,
        baseDelay: 1,
        jitter: 'none',
        getRetryAfter: () => 120000,
        maxRetryAfterDelay: 60000,
        sleep,
      }),
    ).rejects.toThrow('retry later');

    expect(fn).toHaveBeenCalledTimes(1);
    expect(sleep).not.toHaveBeenCalled();
  });

  it('applies fractional jitter when configured', async () => {
    const sleeps: number[] = [];
    const fn = vi.fn()
      .mockRejectedValueOnce(new Error('fail'))
      .mockResolvedValue('ok');

    await retry(fn, {
      maxAttempts: 1,
      baseDelay: 1000,
      jitterFraction: 0.25,
      random: () => 1,
      sleep: (ms) => {
        sleeps.push(ms);
      },
    });

    expect(sleeps).toEqual([750]);
  });

  it('ignores non-finite Retry-After values', async () => {
    const sleeps: number[] = [];
    const fn = vi.fn()
      .mockRejectedValueOnce(new Error('fail'))
      .mockResolvedValue('ok');

    await retry(fn, {
      maxAttempts: 1,
      baseDelay: 100,
      jitter: 'none',
      getRetryAfter: () => undefined,
      sleep: (ms) => {
        sleeps.push(ms);
      },
    });

    expect(sleeps).toEqual([100]);
  });
});
