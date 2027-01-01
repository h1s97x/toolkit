import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  Input,
  PageHeader,
  StatCard,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
  Topbar,
  TopbarBrand,
  buttonClassName,
} from '../src';
import { uiCssVariables, uiTokens } from '../src/tokens';

describe('@h1s97x/ui tokens', () => {
  it('exposes the unified brand and neutral palette', () => {
    expect(uiTokens.color.brand600).toBe('#0B4C8C');
    expect(uiTokens.color.background).toBe('#F4F6FA');
    expect(uiTokens.radius.lg).toBe('12px');
    expect(uiTokens.layout.topbarHeight).toBe('56px');
  });

  it('maps every css variable to a non-empty value', () => {
    expect(uiCssVariables['--ui-primary']).toBe('#0B4C8C');
    expect(uiCssVariables['--ui-border']).toBe('#E2E8F0');
    expect(Object.values(uiCssVariables).every((value) => value.length > 0)).toBe(true);
  });
});

describe('@h1s97x/ui primitives', () => {
  it('renders buttons with shared variants and sizes', () => {
    expect(buttonClassName({ variant: 'primary', size: 'sm' })).toBe('ui-btn ui-btn-primary ui-btn-sm');
    const html = renderToStaticMarkup(<Button variant="secondary">刷新</Button>);
    expect(html).toContain('ui-btn ui-btn-secondary');
    expect(html).toContain('type="button"');
  });

  it('renders cards, badges and page headers', () => {
    const html = renderToStaticMarkup(
      <div>
        <PageHeader title="工作台" description="统一入口" />
        <Card>
          <CardHeader>
            <CardTitle>概览</CardTitle>
          </CardHeader>
          <CardContent>
            <Badge variant="success" dot>
              正常
            </Badge>
          </CardContent>
        </Card>
      </div>,
    );
    expect(html).toContain('ui-page-title');
    expect(html).toContain('ui-card');
    expect(html).toContain('ui-badge ui-badge-success');
  });

  it('renders stat cards, inputs, tables and empty states', () => {
    const html = renderToStaticMarkup(
      <div>
        <StatCard label="总操作次数" value={12} hint="覆盖 3 个应用" tone="teal" />
        <Input placeholder="搜索" />
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>名称</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            <TableRow>
              <TableCell>睿见 Visdom</TableCell>
            </TableRow>
          </TableBody>
        </Table>
        <EmptyState title="暂无记录" description="稍后再试" />
      </div>,
    );
    expect(html).toContain('data-tone="teal"');
    expect(html).toContain('ui-input');
    expect(html).toContain('ui-table-wrap');
    expect(html).toContain('ui-empty-title');
  });

  it('renders the shared topbar shell', () => {
    const html = renderToStaticMarkup(
      <Topbar>
        <TopbarBrand icon={<span>台</span>} title="统一工作台" subtitle="个人洞察" />
      </Topbar>,
    );
    expect(html).toContain('ui-topbar');
    expect(html).toContain('ui-brand-mark');
    expect(html).toContain('统一工作台');
  });
});
