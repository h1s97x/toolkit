/**
 * capabilities registry -> MCP tool definitions generator.
 * Pure/isomorphic counterpart of `python/data_sdk_kit/mcp/registry.py`.
 *
 * Supported registry shapes (auto-detected):
 * 1. xyj style: { capabilities: [{ id, method, path, mcpTool, mcpDescription, mcpInputSchema }] }
 * 2. altdatahub style: { tools: { name: { capability, path, description, inputSchema } } }
 * 3. capability list without mcp fields: derived via `prefix` and optional `routes`.
 */

export const SAFE_NAME = /^[a-z][a-z0-9_]*$/;
export const DEFAULT_MAX_CHARS = 40000;

export type ToolTimeoutKind = 'connect' | 'request' | 'long';
const METHODS = ['GET', 'POST', 'PUT', 'DELETE', 'PATCH'];
const EMPTY_SCHEMA = {
  type: 'object',
  properties: {},
  additionalProperties: false,
};

export interface ToolSpecInit {
  name: string;
  description: string;
  inputSchema: Record<string, unknown>;
  method?: string;
  path?: string;
  capability?: string;
  auth?: boolean;
  requiresGateway?: boolean;
  timeoutKind?: ToolTimeoutKind;
  timeoutSeconds?: number | null;
  extra?: Record<string, unknown>;
}

export class ToolSpec {
  name: string;
  description: string;
  inputSchema: Record<string, unknown>;
  method: string;
  path: string;
  capability: string;
  auth: boolean;
  requiresGateway: boolean;
  timeoutKind: ToolTimeoutKind;
  timeoutSeconds: number | null;
  extra: Record<string, unknown>;

  constructor(init: ToolSpecInit) {
    this.name = init.name;
    this.description = init.description;
    this.inputSchema = init.inputSchema;
    this.method = init.method ?? 'GET';
    this.path = init.path ?? '';
    this.capability = init.capability ?? '';
    this.auth = init.auth ?? true;
    this.requiresGateway = init.requiresGateway ?? false;
    this.timeoutKind = init.timeoutKind ?? 'request';
    this.timeoutSeconds = init.timeoutSeconds ?? null;
    this.extra = init.extra ?? {};
  }

  mcpDefinition(): Record<string, unknown> {
    return {
      name: this.name,
      description: this.description,
      inputSchema: this.inputSchema,
    };
  }

  toToolsJsonEntry(): Record<string, unknown> {
    const entry: Record<string, unknown> = {
      capability: this.capability || this.name,
      path: this.path,
      description: this.description,
      inputSchema: this.inputSchema,
    };
    if (this.method) {
      entry.method = this.method;
    }
    if (this.timeoutKind !== 'request') {
      entry.timeoutKind = this.timeoutKind;
    }
    return entry;
  }
}

export interface NormalizeOptions {
  prefix?: string;
  defaultMethod?: string;
  routes?: Record<string, Record<string, unknown>> | null;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function routeFor(
  routes: Record<string, Record<string, unknown>> | null | undefined,
  ...keys: string[]
): Record<string, unknown> {
  if (!routes) {
    return {};
  }
  for (const key of keys) {
    if (key && isRecord(routes[key])) {
      return routes[key];
    }
  }
  return {};
}

function schemaFromArgs(entry: Record<string, unknown>): Record<string, unknown> {
  const args = entry.args;
  if (!isRecord(args) || Object.keys(args).length === 0) {
    return { ...EMPTY_SCHEMA, properties: {} };
  }
  const optional = Array.isArray(entry.optional) ? new Set(entry.optional.map(String)) : new Set<string>();
  const properties: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(args)) {
    properties[key] = { type: 'string', description: `对应上游参数 ${String(value)}` };
  }
  const required = Object.keys(args).filter((key) => !optional.has(key));
  const schema: Record<string, unknown> = {
    type: 'object',
    properties,
    additionalProperties: false,
  };
  if (required.length > 0) {
    schema.required = required;
  }
  return schema;
}

function timeoutFrom(
  entry: Record<string, unknown>,
  route: Record<string, unknown>,
): [ToolTimeoutKind, number | null] {
  let kind = entry.timeoutKind ?? route.timeoutKind;
  const rawSeconds = entry.timeoutSeconds ?? route.timeoutSeconds;
  const seconds = typeof rawSeconds === 'number' ? rawSeconds : null;
  if (kind !== 'connect' && kind !== 'request' && kind !== 'long') {
    kind = seconds !== null && seconds > 15 ? 'long' : 'request';
  }
  return [kind as ToolTimeoutKind, seconds];
}

function specFromCapability(
  entry: Record<string, unknown>,
  options: { prefix: string; defaultMethod: string; routes?: Record<string, Record<string, unknown>> | null },
): ToolSpec | null {
  if (entry.mcp === false) {
    return null;
  }
  const capability = String(entry.id ?? '');
  let name = typeof entry.mcpTool === 'string' ? entry.mcpTool : '';
  if (!name) {
    if (!options.prefix) {
      return null;
    }
    name = capability ? `${options.prefix}_${capability}` : '';
  }
  if (!name) {
    return null;
  }
  const route = routeFor(options.routes, name, capability);
  const description = String(
    entry.mcpDescription ??
      entry.summary ??
      entry.label ??
      entry.cnName ??
      capability ??
      name,
  );
  const schema = isRecord(entry.mcpInputSchema) ? entry.mcpInputSchema : schemaFromArgs(entry);
  const method = String(entry.method ?? route.method ?? options.defaultMethod).toUpperCase();
  const path = String(entry.path ?? entry.pathTemplate ?? route.path ?? '');
  const [timeoutKind, timeoutSeconds] = timeoutFrom(entry, route);
  return new ToolSpec({
    name,
    description,
    inputSchema: schema,
    method,
    path,
    capability: capability || name,
    auth: entry.auth === undefined ? true : Boolean(entry.auth),
    requiresGateway: Boolean(entry.requiresGateway),
    timeoutKind,
    timeoutSeconds,
    extra: {
      skillCommand: entry.skillCommand ?? '',
      scope: entry.scope ?? '',
    },
  });
}

function specFromToolsEntry(
  name: string,
  entry: Record<string, unknown>,
  options: { defaultMethod: string; routes?: Record<string, Record<string, unknown>> | null },
): ToolSpec | null {
  if (entry.mcp === false) {
    return null;
  }
  const capability = String(entry.capability ?? name);
  const route = routeFor(options.routes, name, capability);
  const schema = isRecord(entry.inputSchema)
    ? entry.inputSchema
    : { ...EMPTY_SCHEMA, properties: {} };
  const method = String(entry.method ?? route.method ?? options.defaultMethod).toUpperCase();
  const path = String(entry.path ?? route.path ?? '');
  const [timeoutKind, timeoutSeconds] = timeoutFrom(entry, route);
  return new ToolSpec({
    name,
    description: String(entry.description ?? capability),
    inputSchema: schema,
    method,
    path,
    capability,
    auth: entry.auth === undefined ? true : Boolean(entry.auth),
    requiresGateway: Boolean(entry.requiresGateway),
    timeoutKind,
    timeoutSeconds,
    extra: {
      skillCommand: entry.skillCommand ?? '',
      scope: entry.scope ?? '',
    },
  });
}

export function normalizeRegistry(
  data: Record<string, unknown>,
  options: NormalizeOptions = {},
): ToolSpec[] {
  const prefix = options.prefix ?? '';
  const defaultMethod = (options.defaultMethod ?? 'GET').toUpperCase();
  const routes = options.routes ?? null;
  const tools: ToolSpec[] = [];
  if (isRecord(data.tools)) {
    for (const [name, entry] of Object.entries(data.tools)) {
      if (!isRecord(entry)) continue;
      const spec = specFromToolsEntry(name, entry, { defaultMethod, routes });
      if (spec !== null) tools.push(spec);
    }
    return tools;
  }
  if (Array.isArray(data.capabilities)) {
    for (const entry of data.capabilities) {
      if (!isRecord(entry)) continue;
      const spec = specFromCapability(entry, { prefix, defaultMethod, routes });
      if (spec !== null) tools.push(spec);
    }
  }
  return tools;
}

export function validateRegistry(
  tools: readonly ToolSpec[],
  options: { requirePath?: boolean } = {},
): string[] {
  const problems: string[] = [];
  const seen = new Set<string>();
  for (const tool of tools) {
    if (!SAFE_NAME.test(tool.name)) {
      problems.push(`工具名非法（需 ^[a-z][a-z0-9_]*$）: ${JSON.stringify(tool.name)}`);
    }
    if (seen.has(tool.name)) {
      problems.push(`重复工具名: ${tool.name}`);
    }
    seen.add(tool.name);
    if (!tool.description.trim()) {
      problems.push(`${tool.name}: description 不能为空`);
    }
    if (!isRecord(tool.inputSchema) || tool.inputSchema.type !== 'object') {
      problems.push(`${tool.name}: inputSchema 必须是 type=object 的对象`);
    }
    if (options.requirePath && !tool.path) {
      problems.push(`${tool.name}: 缺少 path（可在注册表或 routes 文件里提供）`);
    }
    if (!METHODS.includes(tool.method)) {
      problems.push(`${tool.name}: 不支持的 HTTP method ${JSON.stringify(tool.method)}`);
    }
  }
  return problems;
}

export function toolDefinitions(tools: readonly ToolSpec[]): Record<string, unknown>[] {
  return tools.map((tool) => tool.mcpDefinition());
}

export function generateToolsJson(tools: readonly ToolSpec[]): Record<string, unknown> {
  const entries: Record<string, Record<string, unknown>> = {};
  for (const tool of tools) {
    entries[tool.name] = tool.toToolsJsonEntry();
  }
  return { version: 1, tools: entries };
}

function typeOk(expected: string, value: unknown): boolean {
  if (expected === 'string') return typeof value === 'string';
  if (expected === 'integer') return typeof value === 'number' && Number.isInteger(value);
  if (expected === 'number') return typeof value === 'number' && Number.isFinite(value);
  if (expected === 'boolean') return typeof value === 'boolean';
  if (expected === 'object') return isRecord(value);
  if (expected === 'array') return Array.isArray(value);
  return true;
}

export function validateArgs(tool: ToolSpec, args: unknown): string | null {
  if (!SAFE_NAME.test(tool.name)) {
    return '工具名非法';
  }
  if (!isRecord(args)) {
    return 'arguments 必须是对象';
  }
  const schema = tool.inputSchema || {};
  const properties = isRecord(schema.properties) ? schema.properties : {};
  if (schema.additionalProperties === false) {
    const unknown = Object.keys(args).filter((key) => !(key in properties));
    if (unknown.length > 0) {
      return `未知参数: ${unknown.sort().join(', ')}`;
    }
  }
  const required = Array.isArray(schema.required) ? schema.required : [];
  for (const rawKey of required) {
    const key = String(rawKey);
    const value = args[key];
    const prop = isRecord(properties[key]) ? properties[key] : {};
    const expected = typeof prop.type === 'string' ? prop.type : 'string';
    if (value === undefined || value === null) {
      return `缺少或非法参数: ${key}`;
    }
    if (expected === 'string') {
      if (typeof value !== 'string' || !value.trim()) {
        return `缺少或非法参数: ${key}`;
      }
    } else if (!typeOk(expected, value)) {
      return `缺少或非法参数: ${key}`;
    }
    if (Array.isArray(prop.enum) && prop.enum.length > 0 && !prop.enum.includes(value)) {
      return `参数 ${key} 不在允许取值内`;
    }
  }
  for (const [key, value] of Object.entries(args)) {
    if (value === null || value === undefined || !(key in properties)) {
      continue;
    }
    const prop = isRecord(properties[key]) ? properties[key] : {};
    const expected = typeof prop.type === 'string' ? prop.type : '';
    if (expected && !typeOk(expected, value)) {
      return `参数 ${key} 类型不合法（需要 ${expected}）`;
    }
    if (Array.isArray(prop.enum) && prop.enum.length > 0 && !prop.enum.includes(value)) {
      return `参数 ${key} 不在允许取值内`;
    }
  }
  return null;
}

export function truncateResult(
  body: Record<string, unknown>,
  maxChars: number = DEFAULT_MAX_CHARS,
  hint: string = '结果过大，请缩小查询范围或通过 Skill 脚本获取完整响应',
): Record<string, unknown> {
  const text = JSON.stringify(body);
  if (text.length <= Math.max(2000, maxChars)) {
    return body;
  }
  const data = body.data;
  const dataKeys = isRecord(data) ? Object.keys(data).sort() : [];
  return {
    success: body.success,
    capability: body.capability,
    _truncated: true,
    size_chars: text.length,
    available_keys: dataKeys,
    top_level_keys: Object.keys(body),
    hint,
  };
}
