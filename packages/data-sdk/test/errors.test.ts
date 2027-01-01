import { describe, it, expect } from 'vitest';
import {
  DataSdkError,
  EXIT_CODES,
  EXIT_OK,
  defaultRetryable,
  errorPayload,
  exitCodeFor,
  exitCodeOf,
  fromResult,
  normalizeCategory,
  withErrorModel,
} from '../src/errors.js';

describe('error model', () => {
  it('normalizes categories and aliases', () => {
    expect(normalizeCategory(' Timeout ')).toBe('transport');
    expect(normalizeCategory('auth')).toBe('authentication');
    expect(normalizeCategory('rate-limit')).toBe('rate_limit');
    expect(normalizeCategory('server')).toBe('upstream');
    expect(normalizeCategory('unknown-value')).toBe('internal');
    expect(normalizeCategory(undefined, 'validation')).toBe('validation');
    expect(normalizeCategory('', 'validation')).toBe('validation');
  });

  it('maps categories to exit codes and retryable flags', () => {
    expect(EXIT_OK).toBe(0);
    expect(EXIT_CODES.validation).toBe(2);
    expect(exitCodeFor('billing')).toBe(3);
    expect(exitCodeFor('transport')).toBe(4);
    expect(exitCodeFor('anything')).toBe(1);
    expect(defaultRetryable('transport')).toBe(true);
    expect(defaultRetryable('upstream')).toBe(true);
    expect(defaultRetryable('validation')).toBe(false);
  });

  it('builds DataSdkError with unified fields', () => {
    const error = new DataSdkError('RATE_LIMITED', 'rate-limit', 'Too many requests', {
      statusCode: 429,
      context: { capability: 'x' },
    });
    expect(error).toBeInstanceOf(Error);
    expect(error.name).toBe('DataSdkError');
    expect(error.code).toBe('RATE_LIMITED');
    expect(error.category).toBe('rate_limit');
    expect(error.retryable).toBe(false);
    expect(error.exitCode).toBe(4);
    expect(error.statusCode).toBe(429);
    expect(error.toJSON().category).toBe('rate_limit');
  });

  it('allows overriding retryable and exitCode on DataSdkError', () => {
    const error = new DataSdkError('CUSTOM', 'validation', 'bad', {
      retryable: true,
      exitCode: 9,
      severity: 'warn',
    });
    expect(error.retryable).toBe(true);
    expect(error.exitCode).toBe(9);
    expect(error.severity).toBe('warn');
  });

  it('extracts ErrorModel from legacy payloads', () => {
    const model = fromResult({
      success: false,
      error: 'upstream down',
      code: 'E500',
      hint: 'retry later',
      degrade_reason: 'degraded',
      exitCode: 7,
    }, 'upstream');
    expect(model.category).toBe('upstream');
    expect(model.retryable).toBe(true);
    expect(model.exitCode).toBe(7);
    expect(model.code).toBe('E500');
    expect(model.message).toBe('upstream down');
    expect(model.hint).toBe('retry later');
    expect(model.degradeReason).toBe('degraded');

    const msgFallback = fromResult({ msg: 'nope', exitCode: 'bad' });
    expect(msgFallback.message).toBe('nope');
    expect(msgFallback.exitCode).toBe(1);
  });

  it('builds error payloads with unified fields', () => {
    const payload = errorPayload('BAD_PARAM', 'param', {
      message: '缺少参数',
      hint: '检查参数',
      degradeReason: '输入错误',
      extra: { field: 'company_name' },
    });
    expect(payload).toEqual({
      success: false,
      category: 'validation',
      retryable: false,
      exitCode: 2,
      code: 'BAD_PARAM',
      error: '缺少参数',
      msg: '缺少参数',
      hint: '检查参数',
      degrade_reason: '输入错误',
      field: 'company_name',
    });
  });

  it('supports explicit retryable and exitCode in errorPayload', () => {
    const payload = errorPayload('NETWORK', 'transport', { retryable: false, exitCode: 9 });
    expect(payload.retryable).toBe(false);
    expect(payload.exitCode).toBe(9);
    expect(payload.error).toBeUndefined();
  });

  it('completes missing fields with withErrorModel and exitCodeOf', () => {
    expect(exitCodeOf({ success: true })).toBe(0);
    expect(exitCodeOf({ success: false, category: 'authentication' })).toBe(3);

    const ok = withErrorModel({ success: true });
    expect(ok.exitCode).toBe(0);

    const failed = withErrorModel({ success: false, error: 'bad', category: 'transport' });
    expect(failed.category).toBe('transport');
    expect(failed.retryable).toBe(true);
    expect(failed.exitCode).toBe(4);

    const fallback = withErrorModel({ success: false }, 'billing');
    expect(fallback.category).toBe('billing');
    expect(fallback.retryable).toBe(false);
    expect(fallback.exitCode).toBe(3);
  });
});
