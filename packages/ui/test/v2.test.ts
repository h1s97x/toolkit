import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { uiV2CssVariables, uiV2Tokens } from '../src/v2-tokens';

const cssPath = fileURLToPath(new URL('../v2.css', import.meta.url));

describe('@h1s97x/ui v2 design layer', () => {
  it('exposes the Visdom v2 palette and layout tokens', () => {
    expect(uiV2Tokens.color.accent).toBe('#2155E0');
    expect(uiV2Tokens.color.canvas).toBe('#F6F7F8');
    expect(uiV2Tokens.color.ink).toBe('#16181D');
    expect(uiV2Tokens.radius.lg).toBe('12px');
    expect(uiV2Tokens.layout.sidebarWidth).toBe('232px');
    expect(uiV2Tokens.layout.topbarHeight).toBe('56px');
  });

  it('maps every v2 css variable to a non-empty value', () => {
    expect(uiV2CssVariables['--v2-accent']).toBe('#2155E0');
    expect(uiV2CssVariables['--v2-line']).toBe('#E8EAEE');
    expect(Object.values(uiV2CssVariables).every((value) => value.length > 0)).toBe(true);
  });

  it('keeps v2.css scoped under .v2 and aligned with uiV2Tokens', () => {
    const css = readFileSync(cssPath, 'utf8');
    expect(css).toContain('.v2{');
    expect(css).toContain('--v2-accent:#2155E0');
    expect(css).toContain('--v2-sb-w:232px');
    expect(css).not.toMatch(/var\(--(?!v2-)/);
    expect(css).not.toMatch(/^:root\b/m);
    expect(css).toContain('@media print');
  });
});
