import { afterEach, describe, it, expect, vi } from 'vitest';
import {
  HEADER,
  ensureKey,
  generateKey,
  hasKey,
  headersFor,
  isValidKey,
} from '../src/idempotency.js';

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('idempotency keys', () => {
  it('validates key format', () => {
    expect(isValidKey('dsdk-abc12345')).toBe(true);
    expect(isValidKey('A1._:-zzzz')).toBe(true);
    expect(isValidKey('short')).toBe(false);
    expect(isValidKey('-leading-dash')).toBe(false);
    expect(isValidKey(123)).toBe(false);
    expect(isValidKey('has space in it')).toBe(false);
  });

  it('generates keys with a prefix and injected uuid', () => {
    expect(generateKey('my_prefix!', () => '1234-5678')).toBe('my_prefix-12345678');
    expect(generateKey('!!!', () => 'abcd')).toBe('dsdk-abcd');
  });

  it('generates valid keys by default', () => {
    const key = generateKey('order');
    expect(key.startsWith('order-')).toBe(true);
    expect(isValidKey(key)).toBe(true);
  });

  it('falls back to getRandomValues or Math.random when randomUUID is missing', () => {
    vi.stubGlobal('crypto', {});
    const fallback = generateKey('x');
    expect(isValidKey(fallback)).toBe(true);

    vi.stubGlobal('crypto', {
      getRandomValues: (array: Uint8Array) => array.fill(7),
    });
    const withRandomValues = generateKey('x');
    expect(isValidKey(withRandomValues)).toBe(true);
  });

  it('ensures keys and reports whether they were generated', () => {
    expect(ensureKey('valid-key-123')).toEqual({ key: 'valid-key-123', generated: false });
    expect(ensureKey(null, { generator: () => 'generated-key-1' })).toEqual({
      key: 'generated-key-1',
      generated: true,
    });
    expect(ensureKey(undefined, { prefix: 'caller' }).generated).toBe(true);
    expect(() => ensureKey('bad key')).toThrow('Idempotency-Key 不合法');
    expect(() => ensureKey(null, { generator: () => 'x' })).toThrow('生成的幂等键不符合约定');
  });

  it('builds headers and detects existing keys case-insensitively', () => {
    expect(headersFor(null)).toEqual({});
    expect(headersFor('valid-key-123')).toEqual({ [HEADER]: 'valid-key-123' });
    expect(hasKey(null)).toBe(false);
    expect(hasKey({})).toBe(false);
    expect(hasKey({ [HEADER.toLowerCase()]: 'valid-key-123' })).toBe(true);
    expect(hasKey({ [HEADER]: 'short' })).toBe(false);
  });
});
