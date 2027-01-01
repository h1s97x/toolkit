# 构建、测试与发布

> 返回 [Code Wiki 索引](./README.md) · 上一节 [关键类与函数速查](./03-api-reference.md)

## 1. 环境要求

| 项           | 要求     | 说明                                                         |
| ------------ | -------- | ------------------------------------------------------------ |
| Node.js      | `>= 18`  | 根 `package.json` 的 `engines` 声明                          |
| pnpm         | `9.15.4` | 由 `packageManager` 字段锁定，建议 `corepack enable`         |
| 包管理器限制 | 仅 pnpm  | `preinstall` 执行 `npx only-allow pnpm`，npm/yarn 安装会失败 |

`.npmrc` 中为兼容 ESLint 9 / Prettier 3 的插件解析设置了：

```ini
shamefully-hoist=true
public-hoist-pattern[]=*eslint*
public-hoist-pattern[]=*prettier*
```

## 2. 快速开始

```bash
corepack enable          # 启用 pnpm（按 packageManager 版本）
pnpm install             # 安装全部依赖并建立 workspace 链接
pnpm build               # 递归构建所有包（unbuild）
pnpm test                # 递归执行所有包的单测（vitest run）
```

## 3. 根级脚本一览

| 脚本                | 命令                                                                                | 说明                                    |
| ------------------- | ----------------------------------------------------------------------------------- | --------------------------------------- |
| `build`             | `pnpm -r build`                                                                     | 递归构建所有包                          |
| `test`              | `pnpm -r test`                                                                      | 递归运行测试（`vitest run`）            |
| `test:coverage`     | `pnpm -r --filter './packages/*' test -- --coverage`                                | 带覆盖率运行                            |
| `lint`              | `eslint packages`                                                                   | ESLint 9 Flat Config                    |
| `lint:fix`          | `eslint packages --fix`                                                             | 自动修复                                |
| `type-check`        | `pnpm -r exec tsc --noEmit`                                                         | 全量类型检查（不产出文件）              |
| `format`            | `prettier --write .`                                                                | 格式化                                  |
| `format:check`      | `prettier --check .`                                                                | 格式校验（CI 用）                       |
| `changeset`         | `changeset`                                                                         | 交互式记录变更集                        |
| `changeset:version` | `changeset version`                                                                 | 消费 changeset，升版本 + 生成 CHANGELOG |
| `changeset:publish` | `changeset publish`                                                                 | 发布到 npm registry                     |
| `release`           | `pnpm lint && pnpm type-check && pnpm build && pnpm test && pnpm changeset:publish` | 本地完整发布链                          |

## 4. 子包脚本约定

每个包遵循同一套脚本（以 `packages/errors` 为例）：

```json
{
  "scripts": {
    "build": "unbuild",
    "dev": "unbuild --stub",
    "test": "vitest run",
    "test:watch": "vitest",
    "prepublishOnly": "pnpm build"
  }
}
```

- `dev` 使用 `unbuild --stub` 生成 stub 产物，实现源码改动即生效，无需反复构建；
- `prepublishOnly` 保证发布前一定重新构建。

## 5. 构建配置（unbuild）

几乎所有包使用同一模板：

```ts
// packages/<name>/build.config.ts
import { defineBuildConfig } from 'unbuild';

export default defineBuildConfig({
  entries: ['./src/index'],
  outDir: 'dist',
  declaration: 'compatible', // errors 包用 true
  rollup: {
    emitCJS: true,
    esbuild: { target: 'es2020' },
  },
});
```

产物：

```
packages/<name>/dist/
├── index.mjs          # ESM
├── index.cjs          # CJS
├── index.d.ts         # 类型声明
└── ...
```

`@h1s97x/api-client` 入口为多文件（`src/index.ts` 内部 `export *`），
额外产出 `client.*` 与 `response.*` 两份独立 chunk，对应 `/client`、`/response` 子路径导出。

### TypeScript 编译配置

根 `tsconfig.json` 作为基线（`target: ES2020`、`module: ESNext`、
`moduleResolution: bundler`、`strict: true`、`noUnusedLocals`、`noImplicitReturns` 等），
子包通过 `extends` 继承并按需覆盖：

- `errors` / `logger` / `api-client` / `react-hooks` 等将 `lib` 提升到 `ES2022`（使用 `Error.cause`）；
- `logger` 增加 `DOM` lib（`structuredClone`）；
- 子包 `include` 仅含 `src`，`exclude` 掉 `test`，保证类型检查聚焦源码。

## 6. 测试（vitest）

### 根覆盖率配置（`vitest.config.ts`）

```ts
coverage: {
  provider: 'v8',
  reporter: ['text', 'json', 'html', 'lcov'],
  include: ['packages/*/src/**/*.ts'],
  exclude: ['**/*.test.ts', '**/*.spec.ts', '**/dist/**', '**/node_modules/**'],
  lines: 80, functions: 80, branches: 80, statements: 80,
}
```

### 子包测试环境

| 包            | environment | 说明                                             |
| ------------- | ----------- | ------------------------------------------------ |
| 除下列外全部  | `node`      | 纯逻辑测试                                       |
| `api-client`  | `node`      | fetch 通过 mock/`jsdom` 能力测试                 |
| `react-hooks` | `jsdom`     | 需要 DOM 与 React 渲染，`@testing-library/react` |

### 当前测试覆盖（实测）

| 包              | 测试文件 | 用例数  |
| --------------- | -------- | ------- |
| `errors`        | 1        | 35      |
| `result`        | 3        | 37      |
| `logger`        | 4        | 36      |
| `token-bucket`  | 1        | 7       |
| `request-queue` | 1        | 12      |
| `retry`         | 3        | 25      |
| `api-client`    | 2        | 29      |
| `react-hooks`   | 4        | 21      |
| `data-sdk`      | 6        | 62      |
| **合计**        | **25**   | **264** |

```bash
# 单包测试
pnpm --filter @h1s97x/errors test

# 覆盖率
pnpm test:coverage

# Python 共享层（仅标准库）
python3 -m unittest discover -s python/tests
```

## 7. 代码规范

### ESLint 9 Flat Config（`eslint.config.mjs`）

- 忽略 `node_modules` / `dist` / `coverage` / `.changeset` / `*.cjs` / `*.mjs` / `*.d.ts`；
- 基于 `typescript-eslint` recommended；
- 通过 `@stylistic` 统一风格：`semi: always`、`quotes: single`、`indent: 2`、`comma-dangle: always-multiline`；
- `@typescript-eslint/no-unused-vars` 忽略以 `_` 开头的参数；
- `no-console` 为 warn（允许 `warn`/`error`/`info`），仅 `**/transports/console.ts` 关闭。

### Prettier（`.prettierrc`）

```json
{
  "semi": true,
  "singleQuote": true,
  "tabWidth": 2,
  "trailingComma": "all",
  "printWidth": 100,
  "arrowParens": "always",
  "endOfLine": "lf"
}
```

## 8. 版本管理与发布（Changesets）

### 配置（`.changeset/config.json`）

```json
{
  "changelog": "@changesets/cli/changelog",
  "commit": false,
  "access": "public",
  "baseBranch": "main",
  "updateInternalDependencies": "patch",
  "ignore": []
}
```

- `access: public` → 所有包以公开包发布；
- `updateInternalDependencies: patch` → 内部依赖以 patch 粒度联动升级；
- `baseBranch: main` → 对比基线分支。

### 标准发布流程

```bash
# 1. 改动后记录变更集（选择受影响的包与 semver 级别）
pnpm changeset

# 2. 消费变更集：升版本、写 CHANGELOG、替换 workspace:* 为具体版本
pnpm changeset:version

# 3. 发布到 registry
pnpm changeset:publish
```

## 9. CNB 流水线（`.cnb.yml`）

流水线覆盖三条触发路径：**push**、**pull_request**、**tag_push**。

### 9.1 公共配置

```yaml
.node-env: &node-env
  docker:
    image: node:20
    volumes:
      - node_modules
      - cache:/root/.pnpm-store:rw
```

使用 `node:20` 镜像，并挂载 `node_modules` 卷与 pnpm store 缓存卷加速安装。

### 9.2 质量门禁 `stages`（push 与 PR 共用）

| 阶段                 | 命令                                                       | 说明                                                                |
| -------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------- |
| `install`            | `corepack enable && pnpm install --frozen-lockfile`        | 锁定依赖，禁止漂移                                                  |
| `lint`               | `pnpm lint`                                                | 代码规范                                                            |
| `build`              | `pnpm build`                                               | 全量构建                                                            |
| `type-check`         | `pnpm type-check`                                          | 类型检查                                                            |
| `test-with-coverage` | `pnpm test:coverage`                                       | 单测 + 覆盖率                                                       |
| `coverage-report`    | `type: testing:coverage`，`pattern: **/coverage/lcov.info` | 覆盖率门禁：`lines: 80`、`diffLines: 90`、`breakIfNoCoverage: true` |

### 9.3 分支/触发行为

| 触发                   | 任务                                  | 行为                                                                                   |
| ---------------------- | ------------------------------------- | -------------------------------------------------------------------------------------- |
| `main` 分支 `push`     | `quality-gates`                       | 质量门禁 → `sync-to-github`（`tencentcom/git-sync`，`push_tags: true`，`force: true`） |
| `**` 的 `pull_request` | `pr-quality-gates` + `pr-auto-assign` | 质量门禁；并用 `cnbcool/cnb-cli` 自动指派 `h1s97x` 为处理人                            |
| `$` 的 `issue.open`    | `issue-auto-assign`                   | 新 Issue 自动指派 `h1s97x`                                                             |
| `tag_push`             | `publish`                             | 见下                                                                                   |

### 9.4 Tag 发布流程

```yaml
tag_push:
  - name: publish
    stages:
      - install → build → test
      - Update version:  npm version $CNB_BRANCH --no-git-tag-version
      - publish-npm:     tencentcom/npm，registry: $NPM_REGISTRY，fail_on_version_conflict: true
    endStages:
      - sync-tag-to-github: tencentcom/git-sync
```

要点：

1. 打 tag 时先 `install / build / test` 再发布；
2. `npm version $CNB_BRANCH --no-git-tag-version` 将 `package.json` 的 version
   **改写为当前 tag 名**但不产生提交（仅影响构建环境内的文件）；
3. `fail_on_version_conflict: true` 保证版本号冲突时**直接失败**而非静默跳过；
4. 结束后把 tag 同步到 GitHub 镜像仓库。

### 9.5 仓库级变量（非敏感）

```yaml
GITHUB_TARGET_URL: 'https://github.com/h1s97x/toolkit'
NPM_REGISTRY: 'https://npm.cnb.cool/h1s97x/toolkit/-/packages/'
```

敏感信息（`GIT_USERNAME` / `GIT_ACCESS_TOKEN` / `CNB_TOKEN` 等）通过
`imports: https://cnb.cool/h1s97x/tools/secret/-/blob/main/env.yml` 注入，
**不入库**。

### 9.6 发布链路总览

```
本地开发 ──git push──▶ CNB main 分支
                          │
                          ├─ install → lint → build → type-check → test/coverage
                          │        │
                          │        └─ 覆盖率 < 80% / 增量 < 90% → 失败
                          ▼
                    sync-to-github（镜像到 GitHub）

打 tag ──▶ CNB tag_push
              │
              ├─ install → build → test
              ├─ npm version <tag>
              ├─ publish-npm（npm.cnb.cool 制品库）
              ▼
          sync-tag-to-github
```

## 相关文档

- [项目总览](./00-overview.md)
- [开发指南与约定](./05-development.md)
