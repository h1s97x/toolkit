/**
 * Unified data-SDK error model: category / retryable / exitCode.
 * Aligned with `python/data_sdk_kit/errors.py` and `contract/governance.json#errors`.
 */

import { BaseError, type BaseErrorOptions } from '@h1s97x/errors';

export const CATEGORIES = [
  'validation',
  'configuration',
  'contract',
  'signature',
  'pending',
  'authentication',
  'billing',
  'upstream',
  'transport',
  'verify',
  'rate_limit',
  'internal',
] as const;

export type ErrorCategory = (typeof CATEGORIES)[number];

const CATEGORY_ALIASES: Record<string, ErrorCategory> = {
  auth: 'authentication',
  authorization: 'authentication',
  quota: 'billing',
  network: 'transport',
  timeout: 'transport',
  connection: 'transport',
  ratelimit: 'rate_limit',
  'rate-limit': 'rate_limit',
  server: 'upstream',
  gateway: 'upstream',
  config: 'configuration',
  param: 'validation',
};

export const EXIT_CODES: Record<ErrorCategory, number> = {
  validation: 2,
  configuration: 2,
  contract: 2,
  signature: 2,
  pending: 2,
  authentication: 3,
  billing: 3,
  upstream: 4,
  transport: 4,
  verify: 4,
  rate_limit: 4,
  internal: 1,
};

export const RETRYABLE_CATEGORIES: readonly ErrorCategory[] = ['transport', 'upstream'];
export const NEVER_RETRY_CATEGORIES: readonly ErrorCategory[] = [
  'validation',
  'authentication',
  'billing',
  'rate_limit',
  'configuration',
  'contract',
  'signature',
  'verify',
  'internal',
  'pending',
];

export const EXIT_OK = 0;

export function normalizeCategory(
  category: unknown,
  fallback: ErrorCategory = 'internal',
): ErrorCategory {
  if (typeof category !== 'string' || !category.trim()) {
    return fallback;
  }
  const normalized = category.trim().toLowerCase();
  const alias = CATEGORY_ALIASES[normalized];
  const candidate = alias ?? (normalized as ErrorCategory);
  return (CATEGORIES as readonly string[]).includes(candidate) ? candidate : fallback;
}

export function exitCodeFor(category: unknown, fallback: ErrorCategory = 'internal'): number {
  return EXIT_CODES[normalizeCategory(category, fallback)];
}

export function defaultRetryable(category: unknown): boolean {
  return RETRYABLE_CATEGORIES.includes(normalizeCategory(category));
}

export interface ErrorModel {
  category: ErrorCategory;
  retryable: boolean;
  exitCode: number;
  code: string;
  message: string;
  hint: string;
  degradeReason: string;
}

export interface DataSdkErrorOptions {
  retryable?: boolean;
  exitCode?: number;
  statusCode?: number;
  severity?: BaseErrorOptions['severity'];
  context?: BaseErrorOptions['context'];
  cause?: unknown;
  exposeDetails?: boolean;
}

export class DataSdkError extends BaseError {
  public readonly category: ErrorCategory;

  constructor(
    code: string,
    category: string,
    message: string,
    options: DataSdkErrorOptions = {},
  ) {
    const normalized = normalizeCategory(category);
    super(message, {
      code,
      category: normalized,
      retryable: options.retryable ?? defaultRetryable(normalized),
      exitCode: options.exitCode ?? EXIT_CODES[normalized],
      statusCode: options.statusCode,
      severity: options.severity ?? 'error',
      context: options.context,
      cause: options.cause,
      exposeDetails: options.exposeDetails,
    });
    this.category = normalized;
  }
}

export function fromResult(
  result: Record<string, unknown>,
  fallbackCategory: ErrorCategory = 'internal',
): ErrorModel {
  const category = normalizeCategory(result.category, fallbackCategory);
  const retryable =
    typeof result.retryable === 'boolean' ? result.retryable : defaultRetryable(category);
  const exitCode =
    typeof result.exitCode === 'number' && Number.isInteger(result.exitCode)
      ? result.exitCode
      : EXIT_CODES[category];
  const message = String(result.error ?? result.msg ?? '');
  return {
    category,
    retryable,
    exitCode,
    code: String(result.code ?? ''),
    message,
    hint: String(result.hint ?? ''),
    degradeReason: String(result.degrade_reason ?? ''),
  };
}

export interface ErrorPayloadOptions {
  message?: string;
  retryable?: boolean;
  hint?: string;
  degradeReason?: string;
  exitCode?: number;
  extra?: Record<string, unknown>;
}

export function errorPayload(
  code: string,
  category: string,
  options: ErrorPayloadOptions = {},
): Record<string, unknown> {
  const normalized = normalizeCategory(category);
  const retryable = options.retryable ?? defaultRetryable(normalized);
  const exitCode = options.exitCode ?? EXIT_CODES[normalized];
  const payload: Record<string, unknown> = {
    success: false,
    category: normalized,
    retryable,
    exitCode,
    code,
    ...(options.message ? { error: options.message, msg: options.message } : {}),
    ...(options.hint ? { hint: options.hint } : {}),
    ...(options.degradeReason ? { degrade_reason: options.degradeReason } : {}),
    ...(options.extra ?? {}),
  };
  return payload;
}

export function withErrorModel(
  result: Record<string, unknown>,
  fallbackCategory: ErrorCategory = 'internal',
): Record<string, unknown> {
  if (result.success) {
    if (result.exitCode === undefined) {
      result.exitCode = EXIT_OK;
    }
    return result;
  }
  const model = fromResult(result, fallbackCategory);
  if (result.category === undefined) result.category = model.category;
  if (result.retryable === undefined) result.retryable = model.retryable;
  if (result.exitCode === undefined) result.exitCode = model.exitCode;
  return result;
}

export function exitCodeOf(result: Record<string, unknown>): number {
  if (result.success) {
    return EXIT_OK;
  }
  return fromResult(result).exitCode;
}
