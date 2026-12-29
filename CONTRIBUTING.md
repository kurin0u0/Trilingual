# Contributing · 参与开发

**Not on the team? You can skip almost everything below.** Trilingual is built by one person and a few AI agents, and this page is mostly their rulebook, in Chinese. All you need is this:

- **Found a tricky kanji reading, missing katakana loanword, false friend, or onomatopoeia trap?** [Report it](https://github.com/kurin0u0/Trilingual/issues/new?template=0-edge-case-report.yml). The Japanese sentence and expected reading are the most useful thing you can send. English, Chinese, or Japanese are all fine.
- **Want to send a pull request?** Open an issue first if it's more than a small lexicon or bug fix. In the PR, say what you changed and how you tested it. We take care of the naming rules.
- **Keep private things private.** Never paste private chat logs, personal file paths, emails, or API keys into issues, tests, or lexicons.

**不是团队成员？下面的规则基本不用看。** 遇到读错的汉字词、漏掉的片假名外来词、同形异义词或拟声词陷阱，[填一张边界用例反馈](https://github.com/kurin0u0/Trilingual/issues/new?template=0-edge-case-report.yml)就很有用。想提 PR，写清改了什么、怎么测的就行，命名规则由我们来补。不要提交私人聊天记录、真实本机路径、邮箱或凭证。

---

下面是写给 Owner（产品经理）和五个 AI 角色（Claude、Gemini、ChatGPT、Grok、DeepSeek）的：Git 分支、每张单的合并流程、commit 和 PR 规范，以及自动检查的分工。谁在什么阶段做什么，见[多 Agent 协作流程 v2](docs/00-workflow/collaboration-process-neon.md)。规则参考 [refiLLMe](https://github.com/kurin0u0/refiLLMe/blob/main/CONTRIBUTING.md)，改了哪些见[协作流程第 12 节](docs/00-workflow/collaboration-process-neon.md#12-和-refillme-版本的差别)。

## 1. 每张单怎么走（一单一分支 → 作者开 PR → 审阅 → 自动检查 → 作者合并）

本仓库采用 **主干 `main` + 一单一个短分支 + Pull Request 合并**：

```mermaid
flowchart LR
    M0["main"] --> B["type/topic-模型名<br/>一单一个短分支"]
    B -->|"和 main 冲突：作者 rebase"| B
    B --> PR["作者开 PR<br/>写清改了什么、怎么测的"]
    PR --> RV["审阅方一和审阅方二各审一遍"]
    RV -->|"带 CR：作者改完发回复查"| PR
    RV -->|"都批准"| CI["自动检查全绿"]
    CI -->|"不过：作者修"| PR
    CI -->|"作者合并并删分支"| M1["main"]
    M1 --> REL["预发 → 验收 → 灰度 → 全量"]
```

**PR 不问 Owner。** 开、审、改、合都由 Agent 自己走完。只有[协作流程 1.1](docs/00-workflow/collaboration-process-neon.md#11-什么时候找-owner) 列的几件事才找 Owner。

团队 PR 调不到 Antigravity 时，作者按[协作流程 6.6](docs/00-workflow/collaboration-process-neon.md#66-antigravity-不可用时的独立双会话)自动开两个独立会话。两位分别审完整份 PR，作者修改后交回两位复审。两位都批准最新版本、意见已解决、依赖就绪且 CI 全绿，作者直接合并。无需 Owner 在会话之间传话。

### 方案阶段
- Claude、Gemini、ChatGPT 三方各自从最新 `main` 切 `docs/<topic>-proposal-<模型名>` 分支，**写完推送前互不看**。
- Claude 的合成分支把三份原稿的分支合进来（保留原作者提交），再加上合成方案，标清采纳了谁、没采纳为什么。Owner 拍板后，它和设计稿、接口设计文档、节点文档一起作为这个需求的第一张单（契约单）走合并闭环。

### 开发阶段
- Claude 按目录把需求拆成派活单，每单标好风险等级，派给目录负责人。哪个目录归谁见[协作流程 6.1](docs/00-workflow/collaboration-process-neon.md#61-按目录派单)。
- 每张单从最新 `main` 切出一个短分支，**一两天内合**。做不完的功能先藏在功能开关后面。
- **作者开 PR，作者合并**：审阅方都批准、自动检查全绿以后，由作者自己合进 `main` 并删除分支。

### 同时做多个功能

一个人同时做两项、两个 Agent 分工或同一模型开两个会话，都按独立写入者处理。每个并行任务有自己的派活单、短分支和工作目录。先分配目录，再动文件。使用 [开工命令与成果链接](docs/00-workflow/agent-workflow.md#并行开发与成果链接)，为每个实现开独立 PR。只读审阅按协作流程另取隔离副本。

### 开发节点
- 一个需求从 Owner 拍板到全量发布算一个开发节点。Spec、AC、TDD、HLD、LLD、ADR、API doc 在契约单里建好，之后每张单只更新受影响的部分，`CHANGELOG.md` 每张单追加一条，每次更新同步写入三语 README 底部，涉及功能或用法的还要改对应说明。详见[规则 4](docs/00-workflow/agent-workflow.md#规则-4开发节点按需求算)。

## 2. 分支命名与生命周期

**所有 Agent 上传前必须遵守 [Agent 分支、提交与文档命名规则](docs/00-workflow/agent-workflow.md)**。每个并行任务都先切新分支。单人串行任务仅在 Owner 明确决定时才直接合入 `main`。分支名、每条 commit subject（含 merge / squash）、PR 标题以及 Agent 新写的文档文件名，都以执行者自己的**模型名**小写后缀结尾，例如 `-astra`、`-opus`、`-neon`。后缀是模型名，不是 harness 或工具名（不用 `-claude-code`、`-codex`）。

| 前缀 | 用途 | 示例 |
| --- | --- | --- |
| `docs/` | 方案、设计稿、规范、契约与文档更新 | `docs/trilingual-v1-proposal-neon` |
| `feat/` | 新功能 | `feat/ssml-tts-exporter-astra`、`feat/studio-voice-panel-opus` |
| `fix/` | Bug 修复、词库修正 | `fix/okurigana-verb-guard-astra` |
| `test/` | 只加或改测试、评测集 | `test/false-friends-eval-set-neon` |
| `ci/` | GitHub Actions、同步与打包脚本 | `ci/skill-sync-check-neon` |
| `chore/` | 词库整理、依赖与工具脚本维护 | `chore/expand-katakana-lexicon-neon` |
| `refactor/` | 不改变外部行为的重构 | `refactor/segmenter-trie-astra` |

**生命周期红线：**
- 所有非 `main` 分支都是**短生命周期分支**，一两天内合；合并或废弃后必须及时删除本地与远端分支。
- DeepSeek 顺序接手前由原作者停止写入并记录交接提交，交接后沿用原分支名，不改写已有提交，交回原作者后照常走审阅。
- 本地定期清理已失效的远端跟踪引用：`git fetch --prune origin`。

## 3. Commit 与 Pull Request 规范

### Commit

```text
<type>: <concise summary>-<模型名>
```

示例：
- `feat: add trilingual core engine and cli-neon`
- `test: expand jukujikun and onomatopoeia eval set-neon`
- `docs: update trilingual readme and skill guide-opus`

常用 `type`：`feat`、`fix`、`docs`、`test`、`ci`、`refactor`、`chore`。

### PR
- 先开或关联本仓库的需求和派活 Issue。从短分支开 PR，正文只用 `Closes` 指向派活单。作者自查后在 PR 留下提交号、检查结果和已知缺口，再按[流程 6.5](docs/00-workflow/collaboration-process-neon.md#65-怎样叫到审阅方)核对 GitHub 上的 Codex bot 审阅。
- 按 [PR 模板](.github/pull_request_template.md)写清：关联的单、改了什么、怎么测的（命令和结果）、风险等级、高危操作、功能开关、更新了哪些节点文档。
- 审阅结论写成 PR 评论，第一行是 `审阅结论：批准` 或 `审阅结论：需修改（CR）`，末尾署名角色、后缀和审阅位。所有 PR 都由同一个 GitHub 账号开，没法点 Approve，以这条评论为准。Codex 在 GitHub 上的自动审阅要核对当前提交和机器人结论，见[协作流程 6.5](docs/00-workflow/collaboration-process-neon.md#65-怎样叫到审阅方)。
- 外面的人提的 PR 由 Claude 审，审完告诉 Owner 要不要收，Owner 点头后再合。

### 合并方式
- 由**作者**在审阅方都批准、CI 全绿后合并。默认 **Create a merge commit**，合并提交标题以执行合并者的后缀结尾，例如 `merge: integrate trilingual skill and toolkit (#1)-neon`。
- **严禁对 `main` 执行 `git push --force`**，避免破坏 PR 关联记录与其他协作者/Agent 的本地基线。

## 4. AI Agent 协作硬约定

任何在本仓库工作的 AI Agent 均应遵循以下规则：

1. **先隔离再干活**。并行任务必须各用独立分支和独立工作目录。仅单人串行任务适用第 2 节的直接合入例外。
2. **署名用模型名后缀**：新写的 `docs/` 文档文件名、每条 commit subject、PR 标题和分支名都以 `-模型名` 结尾（代码、词库与 `skills/` 固定文件不加后缀）。
3. **保持 `main` 工作区干净**：不要把未提交的草案文件留在 `main` 工作区。
4. **这是公开仓库，私人内容一律不进来**：严禁提交会话日志、`.env`、私钥、真实本机路径和私人邮箱；测试样本与评测用例全部使用编造或脱敏语料。
5. **改词库或核心代码后同步两份打包产物**：改了 `src/trilingual/` 或 `data/lexicons/` 后必须跑 `python3 tools/skill/sync_skill.py` 和 `python3 tools/studio/build_studio.py`，确保独立 Skill 包与离线 Studio 不漂移。
6. **节点文档按需求带齐**：Spec、AC、TDD、HLD、LLD、ADR、API doc、CHANGELOG、三语 README，见[规则 4](docs/00-workflow/agent-workflow.md#规则-4开发节点按需求算)。
7. **只改写自己的分支**：和 `main` 冲突时作者 rebase，之后只能对自己的单分支用 `git push --force-with-lease`。
8. **不审自己写的代码**：每个改动都由审阅方一和审阅方二各审一遍，高风险要两位都批准才能合；写过代码的人不能占审阅位。
9. **高危操作要 Owner 批**：改库、动防火墙、删数据，必须 Owner 手动批准，不能跳过。
10. **每次更新在三语 README 底部同步登记日期、主题、模型、摘要及 Issue 或 PR 链接**，见[规则 5](docs/00-workflow/agent-workflow.md#规则-5三语-readme-一起改)。

## 5. GitHub 仓库设置（一次性配置）

1. **合并 PR 后自动删除分支**：`Settings → General → Pull Requests`，勾选 **Automatically delete head branches**。
2. **保护 `main`**：`Settings → Rules → Rulesets`，目标分支选 Default branch，开启 **Restrict deletions**、**Block force pushes**、**Require a pull request before merging**、**Require status checks to pass**（勾选 `repo-hygiene` 与 `core-and-eval`）。
3. **提交不带私人邮箱**：GitHub 账号的 [Emails 设置](https://github.com/settings/emails)里打开 **Keep my email addresses private**。
4. **标签**：`待补审` 只用于常规分工中符合 6.5 的普通 PR。独立双会话不能先合后补。需求优先级写在 Issue 标题里（`[需求][P1] …`）。

## 6. 云端 CI 与本地验收分工

云端 CI 在 [.github/workflows/ci.yml](.github/workflows/ci.yml)，每次向 `main` 发起 PR、合并到 `main` 以及手动触发（`workflow_dispatch`）时自动运行：

| 检查项 | 运行环境 | 覆盖内容 |
| --- | --- | --- |
| `repo-hygiene` | GitHub Actions（云端） | 运行 `tools/repo/check_private.py`（隐私与凭证拦截）、`tools/docs/check_docs.py`（文档链接、三语 README 一致性、流程图文字、PR/Issue 模板）、`tools/skill/check_skill.py`（Agent Skill 结构与独立包同步）、`tools/studio/build_studio.py --check`（Studio 词库同步） |
| `core-and-eval` | GitHub Actions（云端） | 运行 `unittest` 全量单元/契约/集成测试，以及 `python3 -m trilingual eval` 黄金评测回归集 |

本地一键跑法：

```bash
python3 tools/repo/check_private.py
python3 tools/docs/check_docs.py
python3 tools/skill/check_skill.py
python3 tools/studio/build_studio.py --check
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m trilingual eval
```
