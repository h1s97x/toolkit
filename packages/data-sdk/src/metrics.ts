/**
 * Prometheus text metrics aligned with `python/data_sdk_kit/metrics.py`.
 */

function escapeLabel(value: unknown): string {
  return String(value ?? '')
    .replace(/\\/g, '\\\\')
    .replace(/"/g, '\\"')
    .replace(/\n/g, '\\n');
}

export interface MetricsOptions {
  project?: string;
  includeProductCode?: boolean;
  breakerLabel?: string;
}

export class MetricsRenderer {
  readonly project: string;
  readonly includeProductCode: boolean;
  readonly breakerLabel: string;

  constructor(options: MetricsOptions = {}) {
    this.project = options.project ?? 'service';
    this.includeProductCode = options.includeProductCode ?? true;
    this.breakerLabel = options.breakerLabel ?? 'product_code';
  }

  render(
    usageRows: Array<Record<string, unknown>> = [],
    breakerStates: Record<string, { open?: boolean }> = {},
  ): string {
    const counter = `${this.project}_requests_total`;
    const breaker = `${this.project}_breaker_open`;
    const lines: string[] = [
      `# HELP ${counter} 能力调用次数（本地计数）`,
      `# TYPE ${counter} counter`,
    ];
    for (const row of usageRows) {
      const parts = [
        `caller="${escapeLabel(row.caller)}"`,
        `capability="${escapeLabel(row.capability)}"`,
      ];
      if (this.includeProductCode) {
        parts.push(`product_code="${escapeLabel(row.product_code)}"`);
      }
      const labels = parts.join(',');
      lines.push(`${counter}{${labels},outcome="success"} ${row.success ?? 0}`);
      lines.push(`${counter}{${labels},outcome="failure"} ${row.failure ?? 0}`);
    }
    lines.push(`# HELP ${breaker} 上游熔断状态（1=打开）`);
    lines.push(`# TYPE ${breaker} gauge`);
    for (const [key, state] of Object.entries(breakerStates ?? {})) {
      lines.push(`${breaker}{${this.breakerLabel}="${escapeLabel(key)}"} ${state.open ? 1 : 0}`);
    }
    return `${lines.join('\n')}\n`;
  }
}

export function render(
  usageRows: Array<Record<string, unknown>> = [],
  breakerStates: Record<string, { open?: boolean }> = {},
  options: MetricsOptions = {},
): string {
  return new MetricsRenderer(options).render(usageRows, breakerStates);
}
