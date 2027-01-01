# @h1s97x/ui

Haina 统一设计系统：设计 token、CSS 基座与 React 基础组件。用于消除各产品前端（Visdom、workbench、InvoiceVision、OneFolio、Haina Portal、OpenIdP）之间的视觉与交互割裂。

## 为什么放在 toolkit

- **Haina** 是前端 Monorepo 底座，已有 `@h1s97x/haina-share` 承载设计 token 雏形；但 Haina 仓库为私有，且新版本只能经 CNB 双 registry 发版。独立业务仓的 GitHub CI 使用 `--frozen-lockfile`，在包未发版前无法消费新的 Haina 构建。
- **toolkit** 是公开 Monorepo，已有 React 业务层包（`@h1s97x/react-hooks`）以及完整的 unbuild / vitest / changeset 发布链路；通过 `github:h1s97x/toolkit#<sha>&path:/packages/ui` 可直接被各业务仓 CI 安装（无需额外凭据）。
- 因此将 `@h1s97x/ui` 作为**可独立发布的设计系统包**放在 toolkit；token 层保持框架无关（纯 TS + CSS 变量），React 组件层作为可选 peer（`react >= 18`）。后续 Haina `@h1s97x/haina-share` 可改为 re-export 本包 token，避免两套真源。

## 安装

npm 发布后：

```bash
pnpm add @h1s97x/ui
```

发布前从公开 git 源消费（推荐在 demo / 试点期使用，提交哈希固定版本）：

```json
{
  "dependencies": {
    "@h1s97x/ui": "github:h1s97x/toolkit#<commit>&path:/packages/ui"
  }
}
```

Next.js 项目在 `next.config.ts` 中允许转译源码入口：

```ts
const nextConfig = {
  transpilePackages: ['@h1s97x/ui'],
};
```

在全局样式中引入 token 与组件样式（Tailwind v4 项目放在 `@import 'tailwindcss';` 之后）：

```css
@import '@h1s97x/ui/styles.css';
```

组件从源码入口导入（发布后可直接从 `@h1s97x/ui` 导入）：

```tsx
import '@h1s97x/ui/styles.css';
import { Button, Card, PageHeader, StatCard, Topbar } from '@h1s97x/ui/source';
```

## 设计语言

| 类别 | 规范 |
| --- | --- |
| 品牌主色 | 深海蓝 `#0B4C8C`，hover `#083B6F`，soft `#EEF5FB` |
| 中性色 | 画布 `#F4F6FA`，卡片 `#FFFFFF`，边框 `#E2E8F0`，正文 `#0F172A`，次要 `#475569`，辅助 `#64748B` |
| 语义色 | success `#047857` / warning `#B45309` / danger `#B91C1C` / info `#1D4ED8` / teal `#0E7C86` / violet `#6D28D9` |
| 字体 | `Inter`, `PingFang SC`, `Noto Sans SC`, `Microsoft YaHei`, system-ui；数字使用 tabular-nums |
| 字号 | 页面标题 24/600，卡片标题 15/600，正文 13/400，辅助 12/400，KPI 数字 30/700 |
| 间距 | 4px 基准：4 / 8 / 12 / 16 / 20 / 24 / 32 / 48 |
| 圆角 | 控件 8px，卡片 12px，弹窗 16px，标签 6px |
| 阴影 | 卡片使用 1px 边框 + 极轻阴影；悬浮/弹窗使用蓝调阴影 |
| 布局 | 顶部深蓝渐变栏 56px；侧栏 236px 白底；内容区最大 1440px，页面内边距 24px |
| 导航 | 顶栏白色文字/激活白色 16% 底；侧栏 active 为品牌浅底 + 品牌字 + 左侧 3px 竖条 |

### 组件清单

- 布局：`Topbar`、`TopbarBrandSlot`、`TopbarBrand`、`TopbarNav`、`TopbarActions`
- 容器：`PageHeader`、`Card`、`CardHeader`、`CardTitle`、`CardDescription`、`CardContent`、`CardFooter`、`StatCard`
- 操作：`Button`（primary / secondary / outline / ghost / danger，sm / md / lg / icon）、`buttonClassName`
- 反馈：`Badge`（brand / info / success / warning / danger / neutral）、`EmptyState`、`Skeleton`、`Spinner`
- 表单：`Field`、`Label`、`Input`、`Textarea`、`Select`
- 数据：`Table`、`TableHeader`、`TableBody`、`TableRow`、`TableHead`、`TableCell`
- 导航样式类：`.ui-sidebar`、`.ui-sidebar-scroll`、`.ui-nav-group`、`.ui-nav-group-label`、`.ui-nav-item`（`.is-active` / `.is-disabled` / `.is-indented`）、`.ui-topnav-item`
- 其他：`Divider`、`applyUiTokens`、`uiTokens`、`uiCssVariables`

## 各业务仓接入清单

| 优先级 | 仓库 | 现状问题 | 接入动作 |
| --- | --- | --- | --- |
| P0 | Visdom | 深蓝顶栏+shadcn，但边框默认 currentColor 偏黑，页面间距/卡片不统一 | 已示范：导入 `@h1s97x/ui/styles.css`，全局 shadcn 变量映射 token，工作台改用共享组件，顶栏/侧栏使用共享类 |
| P0 | workbench | 纯手写 CSS、蓝绿渐变品牌、16px 大圆角，与其余项目割裂 | 已示范：顶栏/侧栏/卡片/按钮/徽标/指标卡统一到共享组件与 token |
| P0 | InvoiceVision | shadcn 默认黑白主题，缺少品牌色与统一导航 | 已示范：映射主题 token、统一深蓝顶栏 + 白色侧栏、组件圆角与语义色 |
| P1 | OneFolio | shadcn 默认主题 + 多主题变体，蓝色偏紫、卡片圆角 10px | 映射 shadcn 变量到 `--ui-*`，将 `.theme-blue` 固定为品牌蓝；替换登录页/首页卡片为共享组件 |
| P1 | Haina Portal | 已有 `haina-share` token，但主色 `#2563eb`、圆角 10/14px、状态标签描边偏旧 | `haina-share` re-export `@h1s97x/ui/tokens`；Portal 壳层接入 `Topbar` / `Card` / `Badge` |
| P1 | OpenIdP web | Tailwind + 自写 UI，主色亮蓝、圆角 10px、品牌可配置 | 将 appearance token 默认值映射为 `--ui-*`，保留用户自定义主题能力；统一按钮/表格/空态 |
| P2 | data-docs | Docusaurus 默认主题，独立视觉 | 通过 CSS 变量覆盖 Infima 主色/字体/圆角，接入统一页脚与文档卡片 |
| P2 | CreditGraph | Vite + 自写 CSS，紫色渐变首页与其余项目差异最大 | 替换首页主色为品牌蓝，接入 token 变量、卡片与按钮规范 |

## v2 设计层（opt-in，`.v2` 作用域）

Visdom v2 原型沉淀出的第二套视觉语言（品牌蓝 `#2155E0` + 墨色 CTA、暖白画布 `#F6F7F8`、232px 侧栏、56px 顶栏、表格/图表规范）。**完全 opt-in**：选择器全部限定在 `.v2` 容器内、变量全部为 `--v2-*`，与上面的 v1 `styles.css` / `uiTokens` 互不影响，InvoiceVision、workbench 无需改动。

```css
/* globals.css（Tailwind v4 项目放在 @import 'tailwindcss'; 之后） */
@import '@h1s97x/ui/v2.css';
```

```tsx
// 应用壳根容器加 .v2，内部即可使用原型同名类（.sb/.tb/.page/.card/.btn/.tbl 等）
<div className="v2">{children}</div>
```

```ts
// 框架无关 token（与 v2.css 的 --v2-* 一一对应）
import { uiV2Tokens, uiV2CssVariables, applyUiV2Tokens } from '@h1s97x/ui/v2-tokens';
```

| 类别 | 规范 |
| --- | --- |
| 品牌/强调 | accent `#2155E0`（hover `#1B47C2`，soft `#EEF2FE`，line `#D3DDFB`）；主 CTA 用墨色 `#16181D` |
| 中性色 | 画布 `#F6F7F8`、卡片 `#FFFFFF`、侧栏 `#FBFBFA`、分割线 `#E8EAEE`、正文 `#1B1E26`、次要 `#5D6575`、辅助 `#8B93A1` |
| 数据色 | teal `#1E9C8F` / amber `#C98A1E` / green `#12805C` / red `#C3463C` / violet `#6E5BD6`（各带 soft 底） |
| 圆角/阴影 | `--v2-r-xs..2xl` 6/8/10/12/14/18px；`--v2-sh-1/2/3/pop` |
| 布局 | 侧栏 `232px`（`--v2-sb-w`）、顶栏 `56px`（`--v2-tb-h`）、内容区 `.page` 最大 1296px |
| 字体 | Inter + PingFang SC / Noto Sans CJK SC；数字 `tabular-nums` |

组件类清单见 `v2.css` 与 Visdom `src/components/v2/*`（原型同名：`.sb`、`.tb`、`.page`、`.ph`、`.card`、`.btn-*`、`.tag`、`.grade-*`、`.stats/.stat`、`.tbl`、`.tabs/.seg/.chips`、`.drawer`、`.cmd`、`.toast`、`.callout`、`.empty`、`.skel`、`.paper` 等）。

## 开发

```bash
pnpm --filter @h1s97x/ui test
pnpm --filter @h1s97x/ui build
pnpm lint
pnpm type-check
```
