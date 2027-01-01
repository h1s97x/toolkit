/**
 * Governance-driven retry policy built on `@h1s97x/retry`.
 * Aligned with `python/data_sdk_kit/retry.py` and `contract/governance.json#retry`.
 */

import { calculateDelay, parseRetryAfter, retry } from '@h1s97x/retry';
import {
  NEVER_RETRY_CATEGORIES,
  RETRYABLE_CATEGORIES,
  normalizeCategory,
  type ErrorCategory,
} from './errors.js';

export const CONNECT_TIMEOUT_SECONDS = 10;
export const REQUEST_TIMEOUT_SECONDS = 15;
export const LONG_REQUEST_TIMEOUT_SECONDS = 60;

export const DEFAULT_MAX_ATTEMPTS = 3;
export const DEFAULT_BASE_DELAY = 0.5;
export const DEFAULT_MAX_DELAY = 8.0;
export const DEFAULT_JITTER_FRACTION = 0.25;
export const DEFAULT_MAX_RETRY_AFTER = 60;
export const RETRY_AFTER_HEADER = 'Retry-After';
export const SIDE_EFFECT_MAX_ATTEMPTS = 1;

export type TimeoutKind = 'connect' | 'request' | 'long';

const TIMEOUTS: Record<TimeoutKind, number> = {
  connect: CONNECT_TIMEOUT_SECONDS,
  request: REQUEST_TIMEOUT_SECONDS,
  long: LONG_REQUEST_TIMEOUT_SECONDS,
};

export function timeoutFor(kind: TimeoutKind = 'request'): number {
  const value = TIMEOUTS[kind];
  if (value === undefined) {
    throw new Error(`未知超时类型: ${kind}（可选 connect / request / long）`);
  }
  return value;
}

export interface BackoffOptions {
  base?: number;
  maxDelay?: number;
  jitterFraction?: number;
  rng?: () => number;
}

export function backoffDelay(attempt: number, options: BackoffOptions = {}): number {
  if (attempt < 1) {
    throw new Error('attempt 必须 >= 1');
  }
  const base = options.base ?? DEFAULT_BASE_DELAY;
  const maxDelay = options.maxDelay ?? DEFAULT_MAX_DELAY;
  const jitterFraction = Math.min(1, Math.max(0, options.jitterFraction ?? DEFAULT_JITTER_FRACTION));
  const rng = options.rng ?? Math.random;
  if (base <= 0) {
    return 0;
  }
  const rawSeconds = calculateDelay(attempt, 'exponential', base * 1000, maxDelay * 1000) / 1000;
  return Math.max(0, rawSeconds * (1 - jitterFraction * rng()));
}

export { parseRetryAfter };

export interface RetryPolicyInput {
  maxAttempts?: number;
  baseDelay?: number;
  maxDelay?: number;
  jitterFraction?: number;
  retryableCategories?: readonly ErrorCategory[];
  neverRetryCategories?: readonly ErrorCategory[];
  neverRetryCodes?: readonly string[];
  honorRetryAfter?: boolean;
  retryAfterHeader?: string;
  maxRetryAfter?: number;
  sideEffectMaxAttempts?: number;
  timeouts?: Partial<Record<'connectSeconds' | 'requestSeconds' | 'longRequestSeconds', number>>;
  billable?: boolean;
  sideEffect?: boolean;
}

export class RetryPolicy {
  readonly maxAttempts: number;
  readonly baseDelay: number;
  readonly maxDelay: number;
  readonly jitterFraction: number;
  readonly retryableCategories: readonly ErrorCategory[];
  readonly neverRetryCategories: readonly ErrorCategory[];
  readonly neverRetryCodes: readonly string[];
  readonly honorRetryAfter: boolean;
  readonly retryAfterHeader: string;
  readonly maxRetryAfter: number;
  readonly sideEffectMaxAttempts: number;
  readonly timeouts: { connectSeconds: number; requestSeconds: number; longRequestSeconds: number };
  readonly billable: boolean;
  readonly sideEffect: boolean;

  constructor(input: RetryPolicyInput = {}) {
    this.maxAttempts = input.maxAttempts ?? DEFAULT_MAX_ATTEMPTS;
    this.baseDelay = input.baseDelay ?? DEFAULT_BASE_DELAY;
    this.maxDelay = input.maxDelay ?? DEFAULT_MAX_DELAY;
    this.jitterFraction = input.jitterFraction ?? DEFAULT_JITTER_FRACTION;
    this.retryableCategories = input.retryableCategories ?? RETRYABLE_CATEGORIES;
    this.neverRetryCategories = input.neverRetryCategories ?? NEVER_RETRY_CATEGORIES;
    this.neverRetryCodes = input.neverRetryCodes ?? [];
    this.honorRetryAfter = input.honorRetryAfter ?? true;
    this.retryAfterHeader = input.retryAfterHeader ?? RETRY_AFTER_HEADER;
    this.maxRetryAfter = input.maxRetryAfter ?? DEFAULT_MAX_RETRY_AFTER;
    this.sideEffectMaxAttempts = input.sideEffectMaxAttempts ?? SIDE_EFFECT_MAX_ATTEMPTS;
    this.timeouts = {
      connectSeconds: input.timeouts?.connectSeconds ?? CONNECT_TIMEOUT_SECONDS,
      requestSeconds: input.timeouts?.requestSeconds ?? REQUEST_TIMEOUT_SECONDS,
      longRequestSeconds: input.timeouts?.longRequestSeconds ?? LONG_REQUEST_TIMEOUT_SECONDS,
    };
    this.billable = input.billable ?? false;
    this.sideEffect = input.sideEffect ?? false;
  }

  static fromGovernance(
    governance: Record<string, unknown>,
    project?: string | null,
    options: { maxAttempts?: number } = {},
  ): RetryPolicy {
    const retrySpec = (governance.retry ?? {}) as Record<string, unknown>;
    const timeouts = (retrySpec.timeouts ?? {}) as Record<string, number>;
    const backoff = (retrySpec.backoff ?? {}) as Record<string, number>;
    const sideEffect = (retrySpec.sideEffectWithoutIdempotencyKey ?? {}) as Record<string, number>;
    const projects = (retrySpec.projects ?? {}) as Record<string, Record<string, unknown>>;
    const spec = (project && projects[project]) || {};
    const attempts =
      options.maxAttempts ??
      (spec.defaultMaxAttempts as number | undefined) ??
      (retrySpec.defaultMaxAttempts as number | undefined) ??
      DEFAULT_MAX_ATTEMPTS;
    return new RetryPolicy({
      maxAttempts: Number(attempts),
      baseDelay: backoff.baseSeconds ?? DEFAULT_BASE_DELAY,
      maxDelay: backoff.maxSeconds ?? DEFAULT_MAX_DELAY,
      jitterFraction: backoff.jitterFraction ?? DEFAULT_JITTER_FRACTION,
      retryableCategories:
        (retrySpec.retryableCategories as ErrorCategory[] | undefined) ?? RETRYABLE_CATEGORIES,
      neverRetryCategories:
        (retrySpec.neverRetryCategories as ErrorCategory[] | undefined) ?? NEVER_RETRY_CATEGORIES,
      neverRetryCodes: ((spec.neverRetryCodes as unknown[] | undefined) ?? []).map(String),
      honorRetryAfter: (retrySpec.honorRetryAfter as boolean | undefined) ?? true,
      retryAfterHeader: (retrySpec.retryAfterHeader as string | undefined) ?? RETRY_AFTER_HEADER,
      maxRetryAfter: (retrySpec.maxRetryAfterSeconds as number | undefined) ?? DEFAULT_MAX_RETRY_AFTER,
      sideEffectMaxAttempts: sideEffect.maxAttempts ?? SIDE_EFFECT_MAX_ATTEMPTS,
      timeouts: {
        connectSeconds: timeouts.connectSeconds ?? CONNECT_TIMEOUT_SECONDS,
        requestSeconds: timeouts.requestSeconds ?? REQUEST_TIMEOUT_SECONDS,
        longRequestSeconds: timeouts.longRequestSeconds ?? LONG_REQUEST_TIMEOUT_SECONDS,
      },
      billable: Boolean(spec.billable),
      sideEffect: Boolean(spec.sideEffect),
    });
  }

  effectiveMaxAttempts(options: {
    maxAttempts?: number;
    sideEffect?: boolean;
    billable?: boolean;
    idempotencyKey?: string | null;
  } = {}): number {
    const limit = options.maxAttempts ?? this.maxAttempts;
    const sideEffect = options.sideEffect ?? this.sideEffect;
    const billable = options.billable ?? this.billable;
    if ((sideEffect || billable) && !options.idempotencyKey) {
      return Math.min(limit, this.sideEffectMaxAttempts);
    }
    return limit;
  }

  timeout(kind: TimeoutKind = 'request'): number {
    if (kind === 'connect') return this.timeouts.connectSeconds;
    if (kind === 'long') return this.timeouts.longRequestSeconds;
    return this.timeouts.requestSeconds;
  }
}

export const DEFAULT_POLICY = new RetryPolicy();

export function shouldRetry(
  result: Record<string, unknown>,
  attempt: number,
  maxAttempts: number,
  policy: RetryPolicy = DEFAULT_POLICY,
): boolean {
  if (attempt >= maxAttempts || result.success) {
    return false;
  }
  if (result.retryable !== true) {
    return false;
  }
  const code = String(result.code ?? '');
  if (code && policy.neverRetryCodes.includes(code)) {
    return false;
  }
  if (typeof result.category !== 'string' || !result.category.trim()) {
    return false;
  }
  const category = normalizeCategory(result.category, 'internal');
  if (policy.neverRetryCategories.includes(category)) {
    return false;
  }
  return policy.retryableCategories.includes(category);
}

export interface BreakerSnapshot {
  [key: string]: { open: boolean; failures: number };
}

export class Breaker {
  private readonly threshold: number;
  private readonly cooldownMs: number;
  private readonly clock: () => number;
  private readonly failures = new Map<string, number>();
  private readonly openedAt = new Map<string, number>();

  constructor(options: { threshold?: number; cooldownMs?: number; clock?: () => number } = {}) {
    this.threshold = Math.max(1, options.threshold ?? 3);
    this.cooldownMs = options.cooldownMs ?? 30000;
    this.clock = options.clock ?? Date.now;
  }

  allow(key: string): boolean {
    const opened = this.openedAt.get(key);
    if (opened === undefined) {
      return true;
    }
    if (this.clock() - opened >= this.cooldownMs) {
      this.openedAt.delete(key);
      this.failures.delete(key);
      return true;
    }
    return false;
  }

  note(key: string, ok: boolean): void {
    if (ok) {
      this.failures.delete(key);
      this.openedAt.delete(key);
      return;
    }
    const count = (this.failures.get(key) ?? 0) + 1;
    this.failures.set(key, count);
    if (count >= this.threshold) {
      this.openedAt.set(key, this.clock());
    }
  }

  snapshot(): BreakerSnapshot {
    const now = this.clock();
    const keys = new Set([...this.failures.keys(), ...this.openedAt.keys()]);
    const result: BreakerSnapshot = {};
    for (const key of keys) {
      const opened = this.openedAt.get(key);
      result[key] = {
        open: opened !== undefined && now - opened < this.cooldownMs,
        failures: this.failures.get(key) ?? 0,
      };
    }
    return result;
  }

  reset(): void {
    this.failures.clear();
    this.openedAt.clear();
  }
}

export interface BreakerPayloadOptions {
  keyField?: string;
  code?: string;
  messageField?: string;
}

export function breakerPayload(
  key: string,
  options: BreakerPayloadOptions = {},
): Record<string, unknown> {
  const message = `上游熔断中：${key}`;
  const payload: Record<string, unknown> = {
    success: false,
    [options.messageField ?? 'error']: message,
    category: 'upstream',
    retryable: false,
    exitCode: 4,
    degrade_reason: '上游熔断中',
    hint: '等待冷却后再试；不要把熔断当成查无记录或数据缺失',
    [options.keyField ?? 'product_code']: key,
  };
  if (options.code) {
    payload.code = options.code;
  }
  return payload;
}

export interface ExecuteOptions {
  capability?: string;
  maxAttempts?: number;
  policy?: RetryPolicy;
  sideEffect?: boolean;
  billable?: boolean;
  idempotencyKey?: string | null;
  breaker?: Breaker;
  sleep?: (seconds: number) => Promise<void> | void;
  rng?: () => number;
  now?: () => number;
}

class RetryableResultError extends Error {
  public readonly result: Record<string, unknown>;

  constructor(result: Record<string, unknown>) {
    super('retryable result');
    this.name = 'RetryableResultError';
    this.result = result;
  }
}

function headerValue(result: Record<string, unknown>, name: string): unknown {
  const headers = result.headers;
  if (headers && typeof headers === 'object') {
    const target = name.toLowerCase();
    for (const [key, value] of Object.entries(headers as Record<string, unknown>)) {
      if (key.toLowerCase() === target) {
        return value;
      }
    }
  }
  if (result.retry_after !== undefined) return result.retry_after;
  if (result.retryAfter !== undefined) return result.retryAfter;
  return undefined;
}

export async function execute(
  invoke: () => Promise<Record<string, unknown>> | Record<string, unknown>,
  options: ExecuteOptions = {},
): Promise<Record<string, unknown>> {
  const policy = options.policy ?? DEFAULT_POLICY;
  const key = options.capability ?? '-';
  const breaker = options.breaker;
  if (breaker && key !== '-' && !breaker.allow(key)) {
    return breakerPayload(key);
  }
  const limit = policy.effectiveMaxAttempts({
    maxAttempts: options.maxAttempts,
    sideEffect: options.sideEffect,
    billable: options.billable,
    idempotencyKey: options.idempotencyKey,
  });
  const sleep = options.sleep ?? ((seconds: number): Promise<void> =>
    new Promise((resolve) => setTimeout(resolve, Math.max(0, seconds * 1000))));
  const rng = options.rng ?? Math.random;
  const now = options.now ?? Date.now;

  try {
    return await retry(
      async () => {
        const result = await invoke();
        if (breaker) {
          breaker.note(key, Boolean(result.success));
        }
        if (result.success) {
          return result;
        }
        throw new RetryableResultError(result);
      },
      {
        maxAttempts: Math.max(0, limit - 1),
        baseDelay: policy.baseDelay * 1000,
        maxDelay: policy.maxDelay * 1000,
        backoff: 'exponential',
        jitter: 'none',
        jitterFraction: policy.jitterFraction,
        maxRetryAfterDelay: policy.maxRetryAfter * 1000,
        shouldRetry: (error, attempt) =>
          error instanceof RetryableResultError &&
          shouldRetry(error.result, attempt, limit, policy),
        getRetryAfter: (error) => {
          if (!policy.honorRetryAfter || !(error instanceof RetryableResultError)) {
            return undefined;
          }
          const seconds = parseRetryAfter(
            headerValue(error.result, policy.retryAfterHeader),
            now(),
          );
          return seconds === null ? undefined : seconds * 1000;
        },
        sleep: (delayMs) => sleep(delayMs / 1000),
        random: rng,
      },
    );
  } catch (error) {
    if (error instanceof RetryableResultError) {
      return error.result;
    }
    throw error;
  }
}
