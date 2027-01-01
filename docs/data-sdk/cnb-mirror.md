# CNB 源仓与 GitHub 镜像说明

本仓库的**源仓是 CNB**：`https://cnb.cool/h1s97x/tools/toolkit`；`https://github.com/h1s97x/toolkit`
是公开镜像。流水线定义以仓库根的 [`.cnb.yml`](../../.cnb.yml) 为准。

## 现有流水线（`.cnb.yml`）

| 触发 | 任务 | 内容 |
| --- | --- | --- |
| `main` push | `quality-gates` | `install`（pnpm frozen-lockfile）→ `lint` → `build` → `type-check` → `test-with-coverage` → `coverage-report`（lcov 行覆盖 ≥80%、diff ≥90%） |
| `main` push 收尾 | `sync-to-github` | `tencentcom/git-sync` 把 `main` 强制同步到 GitHub（`push_tags: true`，含 tag） |
| PR（`"**"`） | `pr-quality-gates` + `pr-auto-assign` | 同样质量门禁（增量覆盖率）+ 自动指派 `h1s97x` |
| `tag_push` | `publish` | `install` → `build` → `test` → `pin-version`（`pnpm -r exec pnpm version $CNB_BRANCH --no-git-tag-version`）→ `publish`（`pnpm -r publish --registry="$NPM_REGISTRY"` 到 `https://npm.cnb.cool/h1s97x/toolkit/-/packages/`）→ `sync-tag-to-github` |
| `issue.open` | `issue-auto-assign` | 自动指派 `h1s97x` |

- `NPM_REGISTRY` 与 GitHub 目标地址在 `.cnb.yml` 顶部配置；GitHub 同步凭据来自
  `https://cnb.cool/h1s97x/tools/secret/-/blob/main/env.yml`（CNB 侧密钥，不在本仓）。
- 规格化发布 tag 形如 `@h1s97x/retry@0.1.1`（一个包一个 tag，与 `changeset publish` 产物一致）。
- GitHub 仓库自身**没有** `.github/workflows` 历史；GitHub Actions 在仓库设置中默认关闭（本次在 GitHub
  侧补了等价的只读 CI workflow 以便 PR 可观测，见下）。

## 本次新增内容如何生效

1. 本次改动合入 `main` 后，CNB `quality-gates` 会在下一次 push/PR 时执行；新增的 Python 质量任务（见下）
   会在同一流水线中运行标准库 unittest 与治理校验。
2. `sync-to-github` 会以 CNB `main` 为准强制覆盖 GitHub `main`；因此**必须把改动落到 CNB 源仓**，
   仅在 GitHub 合并不会回写 CNB。
3. 当前沙箱没有 CNB 凭据（无法登录 CNB 创建 PR/直接 push），已在 GitHub 建立可 review 的 PR；
   合入 CNB 源仓的可行路径：
   - **路径 A（推荐）**：在 CNB 仓库从本次分支/提交建 PR 合并，或在 CNB 仓库直接拉取 GitHub 分支提交后
     push 到 CNB `main`（需要用户或持有 CNB 凭据的环境操作）；
   - **路径 B**：若 CNB 仓库配置了 GitHub 反向同步/手工导入，则先合并 GitHub 镜像 PR，再由持有权限者把
     `main` 同步回 CNB 并等待 CNB 流水线通过；
   - GitHub 镜像上的 PR 检查（若 Actions 可启用）只作预检，不替代 CNB 门禁。

## 新增的 Python 质量任务（`python-quality-gates`）

`.cnb.yml` 在 `main.push` 与 PR 任务中新增独立任务（`python:3.12` 镜像，不依赖 pip）：

```yaml
- name: python-quality-gates
  docker:
    image: python:3.12
  stages:
    - name: python unit tests
      script: python -m unittest discover -s python/tests
    - name: governance contract check
      script: |
        python tools/check_governance.py --project altdatahub --metric-prefix altdatahub
        python tools/check_governance.py --project elecredit --metric-prefix elecredit
        python tools/check_governance.py --project xyj-api --metric-prefix xyj
```

> ⚠️ 本沙箱无法运行 CNB 流水线，YAML 仅做了本地语法检查；首次在 CNB 运行后如发现镜像/脚本差异需在 CNB 侧微调。

## 制品库发布（需要用户/CNB 侧操作）

- 本次新增 `@h1s97x/data-sdk@0.1.0`，并对 `@h1s97x/errors`（minor → 0.3.0）、`@h1s97x/retry`（minor → 0.2.0）
  补了 changeset。`changeset version` 后的版本号变更由发布流程决定；未执行发布前制品库无新版本。
- 现有 `tag_push` 按“包版本 tag”（如 `@h1s97x/data-sdk@0.1.0`）触发并会 `pnpm -r publish` 全部包；
  发布需在 CNB 侧打对应 tag（或走 Changesets 发布流程），本次不自动打发布 tag。
- **基线 tag `data-sdk-v1.0.0`**：`tools/kit_sync.py` 默认 pin ref 为 `data-sdk-v<kit-files.json version>`。
  该 tag 用于治理基线（不是 npm 发布 tag），需要：
  1. 在 CNB 源仓创建 tag `data-sdk-v1.0.0`（由 `sync-to-github`/`push_tags` 同步到 GitHub；也可同时在 GitHub
     镜像创建，保证 `sync --kit-ref data-sdk-v1.0.0` 与 `check --remote` 可读）；
  2. ⚠️ 当前 `tag_push` 任务会用 `$CNB_BRANCH` 作为版本号执行 `pnpm -r exec pnpm version ...`，遇到非 semver
     的 `data-sdk-v*` tag 会失败。建议 CNB 侧为 `tag_push` 增加非发布 tag 的跳过条件（例如仅匹配 `@h1s97x/*`），
     或先只创建基线 tag 而不触发发布流水线；在未处理前，消费仓也可用
     `python tools/kit_sync.py sync --kit-dir <toolkit 路径> --ref <commit sha>` 以 commit 钉版本。

## Python 子包发布（可选，本次不做）

`python/` 子包（`toolkit-data-sdk`）仅通过 git 依赖（`git+https://...#subdirectory=python`）或 fixed vendor
使用，**不需要 PyPI 发布 token**。如未来要发布到 CNB PyPI 制品库，再另行补充流水线。
