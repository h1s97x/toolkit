# Toolkit Code Wiki

> 本 Wiki 面向**接入方**与**贡献者**，系统说明 `h1s97x/tools/toolkit` 的整体架构、模块职责、
> 关键类与函数、依赖关系以及项目运行方式。

## 目录

| 文档                                               | 内容                                                        |
| -------------------------------------------------- | ----------------------------------------------------------- |
| [00 · 项目总览](./00-overview.md)                  | 项目定位、分层理念、包清单、整体架构图、组合用法            |
| [01 · 架构与依赖关系](./01-architecture.md)        | Monorepo 结构、依赖全图、分层约束、数据流、产物解析         |
| [02 · 模块与分层详解](./02-modules.md)             | 8 个包逐一拆解：职责、文件划分、关键设计点                  |
| [03 · 关键类与函数速查](./03-api-reference.md)     | 全部对外导出的签名与说明                                    |
| [04 · 构建、测试与发布](./04-build-and-release.md) | 环境要求、脚本、unbuild/vitest 配置、Changesets、CNB 流水线 |
| [05 · 开发指南与约定](./05-development.md)         | 工作流、新增包、编码/测试/提交约定、FAQ、设计取舍           |

## 30 秒速览

**Toolkit** 是一个 **pnpm workspace monorepo**，提供 8 个可独立发布的 TypeScript 基础设施包，
按 **core → base → tool → business** 四层组织：

```
Business  @h1s97x/api-client      @h1s97x/react-hooks
Tool      @h1s97x/request-queue   @h1s97x/retry
Base      @h1s97x/logger          @h1s97x/token-bucket
Core      @h1s97x/errors          @h1s97x/result
```

- **技术栈**：TypeScript 5.x · unbuild（ESM+CJS 双产物）· vitest · ESLint 9 · Prettier · Changesets
- **运行环境**：Node.js ≥ 18 / 浏览器（同构）/ Next.js ≥ 14 / React ≥ 18
- **零依赖地基**：`errors`、`result`、`token-bucket` 无任何运行时依赖

```bash
corepack enable && pnpm install
pnpm build && pnpm test          # 193 个测试用例
pnpm lint && pnpm type-check
```

## 相关链接

- 仓库：https://cnb.cool/h1s97x/tools/toolkit
- GitHub 镜像：https://github.com/h1s97x/toolkit
- 根 README：[../README.md](../../README.md)
- Data-SDK 共享基线：[../data-sdk/README.md](../data-sdk/README.md)（治理契约、重试/幂等/错误模型规范、Python 共享层、MCP 生成器、三仓接入）
