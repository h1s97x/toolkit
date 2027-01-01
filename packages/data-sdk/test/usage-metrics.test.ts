import { beforeEach, describe, it, expect } from 'vitest';
import {
  MetricsRenderer,
  render,
} from '../src/metrics.js';
import {
  allowedCapabilities,
  record,
  reset,
  summary,
  withinQuota,
} from '../src/usage.js';

beforeEach(() => {
  reset();
});

describe('usage', () => {
  it('records success/failure/retryable counters by bucket and window', () => {
    const now = Date.UTC(2027, 0, 1, 0, 0, 0);
    record('caller-a', 'cap1', 'product1', { nowMs: now });
    record('caller-a', 'cap1', 'product1', { ok: false, retryable: true, nowMs: now + 1000 });
    record('caller-b', 'cap2', null, { nowMs: now });

    const rows = summary(undefined, now);
    expect(rows.map((row) => [row.caller, row.capability, row.product_code])).toEqual([
      ['caller-a', 'cap1', 'product1'],
      ['caller-b', 'cap2', '-'],
    ]);
    expect(rows[0]).toMatchObject({ total: 2, success: 1, failure: 1, retryable: 1, minute: 2, day: 2, month: 2 });
    expect(summary('caller-b', now)).toHaveLength(1);
  });

  it('prunes old buckets when time advances', () => {
    const now = Date.UTC(2027, 0, 1, 0, 0, 0);
    record('caller', 'cap', 'p', { nowMs: now });
    const later = now + 3 * 86400 * 1000;
    record('caller', 'cap', 'p', { nowMs: later });
    const row = summary('caller', later)[0];
    expect(row.minute).toBe(1);
    expect(row.day).toBe(1);
    expect(row.month).toBe(1);
    expect(row.total).toBe(2);
  });

  it('supports allowed capabilities with legacy allowedProducts fallback', () => {
    expect(allowedCapabilities({ allowedCapabilities: ['a'] })).toEqual(['a']);
    expect(allowedCapabilities({ allowedProducts: ['b'] })).toEqual(['b']);
    expect(allowedCapabilities({})).toEqual([]);
  });

  it('enforces quota limits', () => {
    const now = Date.UTC(2027, 0, 1, 0, 0, 0);
    record('caller', 'cap', 'p', { nowMs: now });
    expect(withinQuota('caller', null, 'cap', now)).toBe(true);
    expect(withinQuota('caller', { allowedCapabilities: ['other'] }, 'cap', now)).toBe(false);
    expect(withinQuota('caller', { allowedCapabilities: ['cap'], perDay: 2 }, 'cap', now)).toBe(true);
    expect(withinQuota('caller', { allowedCapabilities: ['cap'], perDay: 1 }, 'cap', now)).toBe(false);
    expect(withinQuota('caller', { monthlyCap: 1 }, 'cap', now)).toBe(false);
    expect(withinQuota('caller', { monthlyCap: 2 }, 'cap', now)).toBe(true);
  });
});

describe('metrics', () => {
  it('renders Prometheus text with default labels', () => {
    const text = render(
      [
        { caller: 'c', capability: 'cap', product_code: 'p', success: 2, failure: 1 },
        { caller: 'c', capability: 'cap2', product_code: 'p2', success: 1, failure: 0 },
      ],
      { p: { open: true }, other: { open: false } },
      { project: 'altdatahub' },
    );
    expect(text).toContain('# TYPE altdatahub_requests_total counter');
    expect(text).toContain('altdatahub_requests_total{caller="c",capability="cap",product_code="p",outcome="success"} 2');
    expect(text).toContain('altdatahub_requests_total{caller="c",capability="cap",product_code="p",outcome="failure"} 1');
    expect(text).toContain('altdatahub_breaker_open{product_code="p"} 1');
    expect(text).toContain('altdatahub_breaker_open{product_code="other"} 0');
  });

  it('supports xyj-style output without product_code and capability breaker labels', () => {
    const renderer = new MetricsRenderer({
      project: 'xyj',
      includeProductCode: false,
      breakerLabel: 'capability',
    });
    const text = renderer.render(
      [{ caller: 'c', capability: 'cap', success: 1, failure: 0 }],
      { cap: { open: false } },
    );
    expect(text).not.toContain('product_code=');
    expect(text).toContain('xyj_breaker_open{capability="cap"} 0');
  });

  it('escapes label values and handles empty input', () => {
    const text = render(
      [{ caller: 'a"b\\c\nd', capability: 'cap', product_code: 'p', success: 1, failure: 0 }],
      {},
      { project: 'svc' },
    );
    expect(text).toContain('caller="a\\"b\\\\c\\nd"');
    expect(render([], {}, { project: 'svc' })).toContain('# TYPE svc_breaker_open gauge');
    expect(new MetricsRenderer().project).toBe('service');
  });
});
