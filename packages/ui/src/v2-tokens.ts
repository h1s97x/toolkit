/**
 * Visdom v2 design layer tokens（框架无关）。
 * 与 v2.css 中 `.v2 { --v2-* }` 一一对应；opt-in 使用，不影响现有 uiTokens / styles.css。
 */

export const uiV2Tokens = {
  color: {
    ink: '#16181D',
    ink2: '#333845',
    text: '#1B1E26',
    text2: '#5D6575',
    text3: '#8B93A1',
    text4: '#B3B9C4',
    line: '#E8EAEE',
    line2: '#DDE0E6',
    lineSoft: '#F0F1F4',
    canvas: '#F6F7F8',
    surface: '#FFFFFF',
    surface2: '#FAFAFB',
    surface3: '#F3F4F6',
    sidebarBackground: '#FBFBFA',
    accent: '#2155E0',
    accent600: '#1B47C2',
    accentSoft: '#EEF2FE',
    accentLine: '#D3DDFB',
    teal: '#1E9C8F',
    tealSoft: '#E7F4F2',
    amber: '#C98A1E',
    amberSoft: '#FBF2E2',
    green: '#12805C',
    greenSoft: '#E7F3EE',
    red: '#C3463C',
    redSoft: '#FBEDEB',
    violet: '#6E5BD6',
    violetSoft: '#F0EEFC',
  },
  font: {
    family:
      '"Inter","Inter Variable",-apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI","PingFang SC","HarmonyOS Sans SC","Noto Sans CJK SC","Noto Sans SC","Microsoft YaHei",Arial,sans-serif',
    mono: 'ui-monospace,"SF Mono","JetBrains Mono","Cascadia Mono",Menlo,Consolas,"Liberation Mono",monospace',
  },
  radius: {
    xs: '6px',
    sm: '8px',
    md: '10px',
    lg: '12px',
    xl: '14px',
    '2xl': '18px',
  },
  shadow: {
    1: '0 1px 2px rgba(16,24,40,.035)',
    2: '0 1px 2px rgba(16,24,40,.04), 0 6px 16px -8px rgba(16,24,40,.10)',
    3: '0 2px 4px rgba(16,24,40,.05), 0 16px 40px -12px rgba(16,24,40,.18)',
    pop: '0 4px 8px rgba(16,24,40,.04), 0 24px 56px -16px rgba(16,24,40,.24)',
  },
  layout: {
    sidebarWidth: '232px',
    topbarHeight: '56px',
  },
} as const;

export const uiV2CssVariables: Record<string, string> = {
  '--v2-ink': uiV2Tokens.color.ink,
  '--v2-ink-2': uiV2Tokens.color.ink2,
  '--v2-text': uiV2Tokens.color.text,
  '--v2-text-2': uiV2Tokens.color.text2,
  '--v2-text-3': uiV2Tokens.color.text3,
  '--v2-text-4': uiV2Tokens.color.text4,
  '--v2-line': uiV2Tokens.color.line,
  '--v2-line-2': uiV2Tokens.color.line2,
  '--v2-line-soft': uiV2Tokens.color.lineSoft,
  '--v2-canvas': uiV2Tokens.color.canvas,
  '--v2-surface': uiV2Tokens.color.surface,
  '--v2-surface-2': uiV2Tokens.color.surface2,
  '--v2-surface-3': uiV2Tokens.color.surface3,
  '--v2-sb-bg': uiV2Tokens.color.sidebarBackground,
  '--v2-accent': uiV2Tokens.color.accent,
  '--v2-accent-600': uiV2Tokens.color.accent600,
  '--v2-accent-soft': uiV2Tokens.color.accentSoft,
  '--v2-accent-line': uiV2Tokens.color.accentLine,
  '--v2-teal': uiV2Tokens.color.teal,
  '--v2-teal-soft': uiV2Tokens.color.tealSoft,
  '--v2-amber': uiV2Tokens.color.amber,
  '--v2-amber-soft': uiV2Tokens.color.amberSoft,
  '--v2-green': uiV2Tokens.color.green,
  '--v2-green-soft': uiV2Tokens.color.greenSoft,
  '--v2-red': uiV2Tokens.color.red,
  '--v2-red-soft': uiV2Tokens.color.redSoft,
  '--v2-violet': uiV2Tokens.color.violet,
  '--v2-violet-soft': uiV2Tokens.color.violetSoft,
  '--v2-r-xs': uiV2Tokens.radius.xs,
  '--v2-r-sm': uiV2Tokens.radius.sm,
  '--v2-r-md': uiV2Tokens.radius.md,
  '--v2-r-lg': uiV2Tokens.radius.lg,
  '--v2-r-xl': uiV2Tokens.radius.xl,
  '--v2-r-2xl': uiV2Tokens.radius['2xl'],
  '--v2-sh-1': uiV2Tokens.shadow[1],
  '--v2-sh-2': uiV2Tokens.shadow[2],
  '--v2-sh-3': uiV2Tokens.shadow[3],
  '--v2-sh-pop': uiV2Tokens.shadow.pop,
  '--v2-font': uiV2Tokens.font.family,
  '--v2-mono': uiV2Tokens.font.mono,
  '--v2-sb-w': uiV2Tokens.layout.sidebarWidth,
  '--v2-tb-h': uiV2Tokens.layout.topbarHeight,
};

export type UiV2Tone = 'accent' | 'teal' | 'amber' | 'green' | 'red' | 'violet' | 'neutral';

export function applyUiV2Tokens(target?: HTMLElement): void {
  if (typeof document === 'undefined') return;
  const element = target ?? document.documentElement;
  if (!element.classList.contains('v2')) element.classList.add('v2');
  for (const [key, value] of Object.entries(uiV2CssVariables)) {
    element.style.setProperty(key, value);
  }
}
