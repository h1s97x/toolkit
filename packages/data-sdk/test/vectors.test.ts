import { readFileSync } from 'node:fs';
import { describe, it, expect } from 'vitest';
import {
  checkConsumerMarkers,
  inferGroups,
  validateVectors,
  verifyVectors,
} from '../src/vectors.js';

const vectorsPath = new URL('../../../examples/data-sdk/vectors/vectors.json', import.meta.url);
const data = JSON.parse(readFileSync(vectorsPath, 'utf8')) as Record<string, unknown>;
const consumerPy = readFileSync(new URL('../../../examples/data-sdk/vectors/consumer.py', import.meta.url), 'utf8');
const consumerTs = readFileSync(new URL('../../../examples/data-sdk/vectors/consumer.ts', import.meta.url), 'utf8');

function clone(): Record<string, unknown> {
  return JSON.parse(JSON.stringify(data)) as Record<string, unknown>;
}

describe('vectors validation', () => {
  it('accepts the example vectors and infers groups', () => {
    expect(validateVectors(data)).toEqual([]);
    expect(inferGroups(data)).toEqual(['canonical', 'errors']);
  });

  it('rejects bad version, note and meta', () => {
    const bad = clone();
    bad.version = 0;
    bad.note = '';
    bad.meta = { authority: '', consumers: [] };
    const problems = validateVectors(bad).join('\n');
    expect(problems).toContain('version');
    expect(problems).toContain('note');
    expect(problems).toContain('authority');
    expect(problems).toContain('consumers');
  });

  it('rejects missing or duplicate case ids and non-object cases', () => {
    const bad = clone();
    const canonical = bad.canonical as Array<Record<string, unknown>>;
    const errors = bad.errors as Array<Record<string, unknown>>;
    canonical[1].id = canonical[0].id;
    errors[0].id = '';
    bad.extra = [null, { id: 'dup-ok' }, { id: 'dup-ok' }];
    const problems = validateVectors(bad).join('\n');
    expect(problems).toContain('重复 case id');
    expect(problems).toContain('缺少稳定 id');
    expect(problems).toContain('必须是对象');
    expect(problems).toContain('重复 case id: dup-ok');
  });

  it('rejects missing and empty groups', () => {
    const missing = validateVectors(data, { groups: ['canonical', 'sign'] }).join('\n');
    expect(missing).toContain('sign');

    const empty = clone();
    empty.canonical = [];
    expect(validateVectors(empty).join('\n')).toContain('非空数组');

    expect(validateVectors({ version: 1, note: 'x', meta: { authority: 'a', consumers: ['c'] } }).join('\n'))
      .toContain('未包含任何行为组');
  });

  it('validates consumer markers', () => {
    const contents: Record<string, string> = {
      'consumer.py': consumerPy,
      'consumer.ts': consumerTs,
    };
    const consumers = ['consumer.py', 'consumer.ts'];
    expect(
      checkConsumerMarkers(contents, consumers, {
        version: 3,
        groups: ['canonical', 'errors'],
        vectorsName: 'vectors.json',
      }),
    ).toEqual([]);

    const problems = checkConsumerMarkers(
      { 'consumer.py': '// only vectors.json and canonical', 'consumer.ts': consumerTs },
      ['consumer.py', 'missing.ts'],
      { version: 3, groups: ['canonical', 'errors'], vectorsName: 'vectors.json' },
    ).join('\n');
    expect(problems).toContain('消费者文件不存在: missing.ts');
    expect(problems).toContain('未覆盖组 errors');
    expect(problems).toContain('缺少 PARITY_VECTOR_VERSION: 3');
    expect(problems).toContain('缺少 PARITY_COVERAGE: all');

    expect(
      checkConsumerMarkers(
        { 'consumer.py': 'vectors.json canonical errors' },
        ['consumer.py'],
        { version: 3, groups: ['canonical', 'errors'], vectorsName: 'vectors.json', requireMarkers: false },
      ),
    ).toEqual([]);
  });

  it('verifies vectors with and without consumers', () => {
    const contents: Record<string, string> = {
      'examples/data-sdk/vectors/consumer.py': consumerPy,
      'examples/data-sdk/vectors/consumer.ts': consumerTs,
    };
    expect(verifyVectors(data, contents)).toEqual([]);
    expect(verifyVectors(data, contents, { checkConsumers: false })).toEqual([]);
    expect(verifyVectors(data)).toEqual([]);

    const bad = clone();
    bad.version = 'bad';
    expect(verifyVectors(bad, {}).join('\n')).toContain('version');
  });
});
