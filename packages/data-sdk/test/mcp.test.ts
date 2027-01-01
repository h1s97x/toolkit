import { readFileSync } from 'node:fs';
import { describe, it, expect } from 'vitest';
import {
  DEFAULT_MAX_CHARS,
  ToolSpec,
  generateToolsJson,
  normalizeRegistry,
  toolDefinitions,
  truncateResult,
  validateArgs,
  validateRegistry,
} from '../src/mcp.js';

function loadJson(rel: string): Record<string, unknown> {
  return JSON.parse(
    readFileSync(new URL(`../../../examples/data-sdk/${rel}`, import.meta.url), 'utf8'),
  ) as Record<string, unknown>;
}

describe('registry normalization', () => {
  it('supports xyj-style capabilities', () => {
    const tools = normalizeRegistry(loadJson('xyj-capabilities.json'));
    expect(tools.map((tool) => tool.name)).toEqual(['xyj_capabilities', 'xyj_report_apply']);
    const report = tools[1];
    expect(report.method).toBe('POST');
    expect(report.path).toBe('/v1/query/report-apply');
    expect(report.timeoutKind).toBe('long');
    expect(report.inputSchema.required).toContain('company_name');
    const defs = toolDefinitions(tools);
    expect((defs[0].inputSchema as Record<string, unknown>).additionalProperties).toBe(false);
  });

  it('supports altdatahub-style tools map', () => {
    const tools = normalizeRegistry(loadJson('altdatahub-tools.json'));
    expect(tools.map((tool) => tool.name)).toEqual(['altdatahub_categories', 'altdatahub_catalog']);
    expect(tools[0].method).toBe('GET');
    expect(tools[1].path).toBe('/v1/catalog');
    expect(validateRegistry(tools, { requirePath: true })).toEqual([]);
  });

  it('supports elecredit-style capability list with prefix and routes', () => {
    const tools = normalizeRegistry(loadJson('elecredit-capabilities.json'), {
      prefix: 'elecredit',
      defaultMethod: 'POST',
      routes: loadJson('elecredit-routes.json'),
    });
    expect(tools.map((tool) => tool.name)).toEqual([
      'elecredit_basic',
      'elecredit_shareholding',
      'elecredit_normalize',
    ]);
    const holding = tools[1];
    expect(holding.path).toBe('/v1/query/shareholding');
    expect(holding.timeoutKind).toBe('long');
    expect(holding.inputSchema.required).toEqual(['company_name']);
    expect((holding.inputSchema.properties as Record<string, unknown>).level).toBeDefined();
    expect(validateRegistry(tools, { requirePath: true })).toEqual([]);
  });

  it('skips capability entries without mcp fields when no prefix is given', () => {
    expect(normalizeRegistry(loadJson('elecredit-capabilities.json'))).toEqual([]);
  });

  it('skips mcp:false entries and non-object entries', () => {
    const tools = normalizeRegistry({
      tools: {
        hidden: { mcp: false, path: '/x' },
        shown: { description: 'shown', path: '/shown' },
        ignored: 'not-an-object',
      },
    });
    expect(tools.map((tool) => tool.name)).toEqual(['shown']);
    expect(tools[0].method).toBe('GET');
    expect(tools[0].capability).toBe('shown');

    const capTools = normalizeRegistry({
      capabilities: [
        { id: 'hidden', mcp: false },
        'ignored',
        { id: 'empty' },
        { id: '', mcpTool: '' },
        { id: 'ok', mcpTool: 'derived', args: { q: 'query', opt: 'optional' }, optional: ['opt'], timeoutSeconds: 30 },
      ],
    }, { prefix: '' });
    expect(capTools.map((tool) => tool.name)).toEqual(['derived']);
    expect(capTools[0].timeoutKind).toBe('long');
    expect(capTools[0].inputSchema.required).toEqual(['q']);
  });

  it('round-trips tools-json output', () => {
    const tools = normalizeRegistry(loadJson('xyj-capabilities.json'));
    const payload = generateToolsJson(tools);
    expect(payload.version).toBe(1);
    const entries = payload.tools as Record<string, Record<string, unknown>>;
    expect(entries.xyj_report_apply.method).toBe('POST');
    const rebuilt = normalizeRegistry({ tools: entries });
    expect(rebuilt.map((tool) => tool.name)).toEqual(tools.map((tool) => tool.name));
    expect(rebuilt[1].inputSchema).toEqual(tools[1].inputSchema);
  });

  it('reports registry validation problems', () => {
    const bad = [
      new ToolSpec({ name: 'Bad-Name', description: 'x', inputSchema: { type: 'object' }, path: '/x' }),
      new ToolSpec({ name: 'ok', description: 'x', inputSchema: { type: 'object' }, path: '/x' }),
      new ToolSpec({ name: 'ok', description: 'x', inputSchema: { type: 'array' }, path: '/x' }),
      new ToolSpec({ name: 'nopath', description: 'x', inputSchema: { type: 'object' } }),
      new ToolSpec({ name: 'empty', description: ' ', inputSchema: { type: 'object' }, method: 'TRACE' }),
    ];
    const joined = validateRegistry(bad, { requirePath: true }).join('\n');
    expect(joined).toContain('工具名非法');
    expect(joined).toContain('重复工具名');
    expect(joined).toContain('inputSchema');
    expect(joined).toContain('缺少 path');
    expect(joined).toContain('description 不能为空');
    expect(joined).toContain('不支持的 HTTP method');
  });

  it('serializes ToolSpec with defaults and tools-json entries', () => {
    const minimal = new ToolSpec({ name: 't', description: 'd', inputSchema: { type: 'object' } });
    expect(minimal.method).toBe('GET');
    expect(minimal.auth).toBe(true);
    expect(minimal.requiresGateway).toBe(false);
    expect(minimal.timeoutSeconds).toBeNull();
    expect(minimal.toToolsJsonEntry().method).toBe('GET');
    expect(minimal.toToolsJsonEntry().timeoutKind).toBeUndefined();

    const long = new ToolSpec({
      name: 'long_tool',
      description: 'd',
      inputSchema: { type: 'object' },
      timeoutKind: 'long',
    });
    expect(long.mcpDefinition()).toEqual({
      name: 'long_tool',
      description: 'd',
      inputSchema: { type: 'object' },
    });
    expect(long.toToolsJsonEntry().timeoutKind).toBe('long');
  });
});

describe('validateArgs', () => {
  const tools = normalizeRegistry(loadJson('xyj-capabilities.json'));
  const report = tools[1];

  it('accepts valid arguments and rejects unknown arguments', () => {
    expect(validateArgs(report, { company_name: 'X', nsrsbh: 'Y', report_key: 'Z' })).toBeNull();
    expect(validateArgs(report, { company_name: 'X', nsrsbh: 'Y', report_key: 'Z', extra: '1' }))
      .toBe('未知参数: extra');
  });

  it('rejects missing/empty and non-object arguments', () => {
    expect(validateArgs(report, { nsrsbh: 'Y', report_key: 'Z' }))
      .toBe('缺少或非法参数: company_name');
    expect(validateArgs(report, { company_name: '  ', nsrsbh: 'Y', report_key: 'Z' }))
      .toBe('缺少或非法参数: company_name');
    expect(validateArgs(report, [])).toBe('arguments 必须是对象');
  });

  it('validates types, enums and optional fields', () => {
    const tool = new ToolSpec({
      name: 't',
      description: 'd',
      inputSchema: {
        type: 'object',
        properties: {
          query_type: { type: 'string', enum: ['1', '2'] },
          level: { type: 'integer' },
          ratio: { type: 'number' },
          flag: { type: 'boolean' },
          params: { type: 'object' },
          list: { type: 'array' },
        },
        required: ['query_type'],
        additionalProperties: false,
      },
    });
    expect(validateArgs(tool, { query_type: '1' })).toBeNull();
    expect(validateArgs(tool, { query_type: '3' })).toBe('参数 query_type 不在允许取值内');
    expect(validateArgs(tool, { query_type: '1', level: 1.5 })).toBe('参数 level 类型不合法（需要 integer）');
    expect(validateArgs(tool, { query_type: '1', ratio: 'x' })).toBe('参数 ratio 类型不合法（需要 number）');
    expect(validateArgs(tool, { query_type: '1', flag: 'yes' })).toBe('参数 flag 类型不合法（需要 boolean）');
    expect(validateArgs(tool, { query_type: '1', params: [] })).toBe('参数 params 类型不合法（需要 object）');
    expect(validateArgs(tool, { query_type: '1', list: {} })).toBe('参数 list 类型不合法（需要 array）');
    expect(validateArgs(tool, { query_type: 1 })).toBe('缺少或非法参数: query_type');
    expect(validateArgs(tool, { query_type: '1', flag: null })).toBeNull();

    const badName = new ToolSpec({ name: 'Bad', description: 'd', inputSchema: { type: 'object' } });
    expect(validateArgs(badName, {})).toBe('工具名非法');
  });

  it('handles required non-string types and enums', () => {
    const tool = new ToolSpec({
      name: 't',
      description: 'd',
      inputSchema: {
        type: 'object',
        properties: {
          count: { type: 'integer' },
          mode: { type: 'string', enum: ['a', 'b'] },
        },
        required: ['count', 'mode'],
      },
    });
    expect(validateArgs(tool, { count: 2, mode: 'a' })).toBeNull();
    expect(validateArgs(tool, { count: '2', mode: 'a' })).toBe('缺少或非法参数: count');
    expect(validateArgs(tool, { count: 2, mode: 'c' })).toBe('参数 mode 不在允许取值内');
  });
});

describe('truncateResult', () => {
  it('returns small bodies unchanged', () => {
    const body = { success: true, data: { a: 1 } };
    expect(truncateResult(body)).toBe(body);
  });

  it('returns a structured summary for oversized bodies', () => {
    const body = {
      success: true,
      capability: 'cap',
      data: { zeta: 'x'.repeat(3000), alpha: 'y' },
    };
    const result = truncateResult(body, 2000);
    expect(result).toMatchObject({
      success: true,
      capability: 'cap',
      _truncated: true,
      available_keys: ['alpha', 'zeta'],
      hint: '结果过大，请缩小查询范围或通过 Skill 脚本获取完整响应',
    });
    expect(result.top_level_keys).toEqual(['success', 'capability', 'data']);
    expect(result.size_chars).toBeGreaterThan(2000);
  });

  it('handles non-object data and custom hint/max', () => {
    const body = { success: false, data: ['x'], blob: 'z'.repeat(3000) };
    const result = truncateResult(body, 100, '缩小范围');
    expect(result.available_keys).toEqual([]);
    expect(result.hint).toBe('缩小范围');
    expect(DEFAULT_MAX_CHARS).toBe(40000);
  });
});
