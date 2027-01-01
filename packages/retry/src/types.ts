/**
 * Retry configuration options
 */

export type BackoffStrategy = 'fixed' | 'exponential' | 'linear';

export type JitterStrategy = 'none' | 'full' | 'equal';

export interface RetryOptions {
  /** Maximum number of retry attempts (default: 3) */
  maxAttempts?: number
  /** Base delay in milliseconds (default: 100) */
  baseDelay?: number
  /** Maximum delay in milliseconds (default: 30000) */
  maxDelay?: number
  /** Backoff strategy (default: 'exponential') */
  backoff?: BackoffStrategy
  /** Jitter strategy to add randomness (default: 'full') */
  jitter?: JitterStrategy
  /**
   * When > 0, overrides `jitter` with fractional downward jitter:
   * delay * (1 - jitterFraction * random()). Range [0, 1].
   */
  jitterFraction?: number
  /** Resolve a Retry-After delay in ms for an error; null/undefined falls back to backoff */
  getRetryAfter?: (error: unknown, attempt: number) => number | null | undefined
  /** Abort retrying when the resolved Retry-After delay exceeds this cap in ms (default: 60000) */
  maxRetryAfterDelay?: number
  /** Custom condition to determine if error should be retried */
  shouldRetry?: (error: unknown, attempt: number) => boolean
  /** Called before each retry attempt */
  onRetry?: (error: unknown, attempt: number, delay: number) => void
  /** Injectable sleep for tests/custom schedulers (delay in ms) */
  sleep?: (delayMs: number) => Promise<void> | void
  /** Injectable random source for jitter (default: Math.random) */
  random?: () => number
}

export const DEFAULT_RETRY_OPTIONS: Required<RetryOptions> = {
  maxAttempts: 3,
  baseDelay: 100,
  maxDelay: 30000,
  backoff: 'exponential',
  jitter: 'full',
  jitterFraction: 0,
  getRetryAfter: () => undefined,
  maxRetryAfterDelay: 60000,
  shouldRetry: () => true,
  onRetry: () => {},
  sleep: (delayMs: number) => new Promise(resolve => setTimeout(resolve, delayMs)),
  random: Math.random,
};
