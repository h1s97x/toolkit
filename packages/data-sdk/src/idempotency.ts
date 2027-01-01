/**
 * Idempotency key helpers (aligned with `python/data_sdk_kit/idempotency.py`).
 * Isomorphic: no Node-only imports.
 */

export const HEADER = 'Idempotency-Key';
export const KEY_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$/;

interface CryptoLike {
  randomUUID?: () => string;
  getRandomValues?: (array: Uint8Array) => Uint8Array;
}

function randomUuid(): string {
  const cryptoObj = (globalThis as { crypto?: CryptoLike }).crypto;
  if (cryptoObj?.randomUUID) {
    return cryptoObj.randomUUID();
  }
  const bytes = new Uint8Array(16);
  if (cryptoObj?.getRandomValues) {
    cryptoObj.getRandomValues(bytes);
  } else {
    for (let index = 0; index < bytes.length; index += 1) {
      bytes[index] = Math.floor(Math.random() * 256);
    }
  }
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

export function isValidKey(key: unknown): key is string {
  return typeof key === 'string' && KEY_PATTERN.test(key);
}

export function generateKey(prefix = 'dsdk', uuidFactory: () => string = randomUuid): string {
  const safePrefix = prefix.replace(/[^A-Za-z0-9._:-]/g, '') || 'dsdk';
  return `${safePrefix}-${uuidFactory().replace(/-/g, '')}`;
}

export function ensureKey(
  key?: string | null,
  options: { prefix?: string; generator?: () => string } = {},
): { key: string; generated: boolean } {
  if (key === undefined || key === null) {
    const produced = options.generator
      ? options.generator()
      : generateKey(options.prefix ?? 'dsdk');
    if (!isValidKey(produced)) {
      throw new Error(`生成的幂等键不符合约定: ${produced}`);
    }
    return { key: produced, generated: true };
  }
  if (!isValidKey(key)) {
    throw new Error('Idempotency-Key 不合法：需 8–128 位，只允许字母/数字/._:-，且以字母或数字开头');
  }
  return { key, generated: false };
}

export function headersFor(key?: string | null): Record<string, string> {
  if (key === undefined || key === null) {
    return {};
  }
  return { [HEADER]: ensureKey(key).key };
}

export function hasKey(headers?: Record<string, string> | null): boolean {
  if (!headers) {
    return false;
  }
  for (const [name, value] of Object.entries(headers)) {
    if (name.toLowerCase() === HEADER.toLowerCase() && isValidKey(value)) {
      return true;
    }
  }
  return false;
}
