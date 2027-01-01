/**
 * Cross-language contract vectors validation (structure + consumer markers).
 * Pure/isomorphic counterpart of `python/data_sdk_kit/vectors.py`.
 */

export function inferGroups(data: Record<string, unknown>): string[] {
  return Object.entries(data)
    .filter(([, value]) => Array.isArray(value))
    .map(([key]) => key);
}

export function validateVectors(
  data: Record<string, unknown>,
  options: { groups?: readonly string[] } = {},
): string[] {
  const problems: string[] = [];
  if (typeof data.version !== 'number' || !Number.isInteger(data.version) || data.version < 1) {
    problems.push('vectors.version 必须是 >=1 的整数');
  }
  if (typeof data.note !== 'string' || !data.note.trim()) {
    problems.push('vectors.note 不能为空');
  }
  const meta = data.meta;
  if (!isRecord(meta)) {
    problems.push('vectors.meta 必须是对象');
  } else {
    if (typeof meta.authority !== 'string' || !meta.authority.trim()) {
      problems.push('vectors.meta.authority 不能为空');
    }
    const consumers = meta.consumers;
    if (
      !Array.isArray(consumers) ||
      consumers.length === 0 ||
      !consumers.every((item) => typeof item === 'string' && item.length > 0)
    ) {
      problems.push('vectors.meta.consumers 必须是非空字符串数组');
    }
  }

  const targetGroups = options.groups ? [...options.groups] : inferGroups(data);
  if (targetGroups.length === 0) {
    problems.push('vectors 未包含任何行为组（case 数组）');
  }
  const seenIds: Record<string, string> = {};
  for (const group of targetGroups) {
    const cases = data[group];
    if (!Array.isArray(cases) || cases.length === 0) {
      problems.push(`组 ${group} 必须是非空数组`);
      continue;
    }
    cases.forEach((item, index) => {
      if (!isRecord(item)) {
        problems.push(`${group}[${index}] 必须是对象`);
        return;
      }
      const caseId = item.id;
      if (typeof caseId !== 'string' || !caseId.trim()) {
        problems.push(`${group}[${index}] 缺少稳定 id`);
        return;
      }
      if (caseId in seenIds) {
        problems.push(`重复 case id: ${caseId}（${seenIds[caseId]} 与 ${group}）`);
        return;
      }
      seenIds[caseId] = group;
    });
  }
  return problems;
}

export interface ConsumerMarkerOptions {
  version: number;
  groups?: readonly string[];
  vectorsName?: string;
  requireMarkers?: boolean;
}

export function checkConsumerMarkers(
  contents: Record<string, string>,
  consumers: readonly string[],
  options: ConsumerMarkerOptions,
): string[] {
  const problems: string[] = [];
  const targetGroups = options.groups ? [...options.groups] : [];
  const vectorsName = options.vectorsName ?? 'vectors.json';
  const requireMarkers = options.requireMarkers ?? true;
  for (const rel of consumers) {
    const text = contents[rel];
    if (text === undefined) {
      problems.push(`消费者文件不存在: ${rel}`);
      continue;
    }
    if (!text.includes(vectorsName)) {
      problems.push(`${rel}: 未引用 ${vectorsName}`);
    }
    for (const group of targetGroups) {
      if (!text.includes(group)) {
        problems.push(`${rel}: 未覆盖组 ${group}`);
      }
    }
    if (requireMarkers) {
      if (!text.includes(`PARITY_VECTOR_VERSION: ${options.version}`)) {
        problems.push(`${rel}: 缺少 PARITY_VECTOR_VERSION: ${options.version}`);
      }
      if (!text.includes('PARITY_COVERAGE: all')) {
        problems.push(`${rel}: 缺少 PARITY_COVERAGE: all`);
      }
    }
  }
  return problems;
}

export function verifyVectors(
  data: Record<string, unknown>,
  consumerContents?: Record<string, string>,
  options: {
    groups?: readonly string[];
    vectorsName?: string;
    requireMarkers?: boolean;
    checkConsumers?: boolean;
  } = {},
): string[] {
  const problems = validateVectors(data, { groups: options.groups });
  if (options.checkConsumers === false || consumerContents === undefined) {
    return problems;
  }
  const meta = isRecord(data.meta) ? data.meta : {};
  const consumers = Array.isArray(meta.consumers)
    ? meta.consumers.filter((item): item is string => typeof item === 'string')
    : [];
  problems.push(
    ...checkConsumerMarkers(consumerContents, consumers, {
      version: typeof data.version === 'number' ? data.version : 0,
      groups: options.groups ?? inferGroups(data),
      vectorsName: options.vectorsName,
      requireMarkers: options.requireMarkers,
    }),
  );
  return problems;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
