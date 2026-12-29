# Agent 分支、提交与文档命名规则

本仓库执行 [CONTRIBUTING.md](../../CONTRIBUTING.md) 的分支流程。谁在什么时候做什么，见[多 Agent 协作流程 v2](collaboration-process-neon.md)。所有 AI Agent 与人类协作者上传前都必须遵守下面五条规则。规则参考 [refiLLMe](https://github.com/kurin0u0/refiLLMe/blob/main/docs/00-workflow/agent-workflow.md)，规则 5 按本仓库的三语定位扩展为英/中/日三份 README。

## 后缀用的是模型名

后缀是**写这份文档或做这次提交的模型名**，统一小写，例如 `-opus`、`-neon`、`-astra`。不要用运行它的 harness 或工具名（如 `-claude-code`、`-codex`、`-cursor`），同一个 harness 里换了模型，后缀也要跟着换。禁止所有人共用同一个后缀。各角色现在用的后缀见[协作流程的角色表](collaboration-process-neon.md#1-角色)，Grok 和 DeepSeek 第一次提交前在那张表里登记。

## 规则 1：文档文件名加 `-模型名`

- 只适用于**文档**：设计草案、提案、规范、评审、计划书、审计报告、数据报告、发布报告、复盘等写在 `docs/` 下的 Markdown。按[文档索引](../README.md)选择目录，文件名格式为 `<topic>-<模型名>.md`，例如 `docs/01-requirements/prd-neon.md`。
- 代码、词库 JSON、Agent Skill 包（`skills/trilingual/`）、预设（`presets/`）、Studio 网页、测试、配置、脚本、图片、GitHub 模板等**非 `docs/` 文档文件不加后缀**。
- 仓库级固定入口文件保持原名：`README.md`、`README.zh-CN.md`、`README.ja.md`、`CONTRIBUTING.md`、`AGENTS.md`、`CLAUDE.md`、`CHANGELOG.md`、`docs/README.md` 以及各代码目录下的 `README.md`。
- 修改别人已有的文档时不改文件名，也不为补后缀重命名历史文档。

## 规则 2：每条 commit 末尾加 `-模型名`

格式为 `<type>: <summary>-<模型名>`，例如 `feat: add trilingual core engine and cli-neon`。合并、squash、修复、文档、CI 和自动生成的提交都适用。PR 标题同样以 `-<模型名>` 结尾。合并别人的分支时保留原作者和已有提交，合并提交使用执行合并的模型后缀。接手别人的单时，自己的提交用自己的后缀。不要为了补后缀改写历史。

## 规则 3：一单一个短分支，作者开 PR、作者合并

- 并行写入始终隔离分支和目录。仅单人串行任务可按 Owner 明确决定直接合入 `main`。通常每张派活单都从最新 `main` 切出自己的分支，一两天内合回。一两天做不完的功能先藏在功能开关后面。
- 分支名格式为 `<type>/<topic>-<模型名>`，topic 里可以带单号，例如 `feat/12-studio-voice-opus`、`fix/okurigana-guard-astra`。
- 云端工具自动生成的随机分支名不符合规则，提交前先切到符合规则的分支。平台锁定了分支名、切不了的可以沿用，PR 标题和 commit 照样带后缀，PR 合并或关闭后立刻删除分支。
- 和 `main` 冲突时，作者把分支 rebase 到最新 `main`，解完冲突再查一次：确认不再冲突，并把本单的测试再跑一遍。rebase 后只能对**自己的单分支**用 `git push --force-with-lease`。禁止强推 `main`，不改写别人的分支。
- DeepSeek 顺序接手别人的单时沿用原分支名，不改写已有提交。原作者先停写、推送并在单上交接提交号。双方还要同时改时，先拆单并各开分支。
- 公开仓库的提交里不留私人邮箱：本地提交用 noreply 地址；在 GitHub 上点合并前，账号要先打开 [Keep my email addresses private](https://github.com/settings/emails)。
- PR 由作者开；审阅方都批准、自动检查全绿以后，由作者自己合并并删除分支，不用问 Owner。审阅怎么配、结论怎么写，见[合并闭环](collaboration-process-neon.md#63-合并闭环)；怎样叫到审阅方，见[协作流程 6.5](collaboration-process-neon.md#65-怎样叫到审阅方)。高危操作和上线前验收由 Owner 把关，见[协作流程第 7 节](collaboration-process-neon.md#7-合进-main-以后预发验收上线)。

### 并行开发与成果链接

**一个写入者独占一条分支和一份工作目录。** 适用于多名开发者、同模型的并发会话和同时起草的各方。平台锁定的分支仅豁免命名，仍需隔离。分支隔离提交历史，worktree 隔离文件、暂存区和当前分支。同一仓库的引用和配置仍然共享。

1. **领单。** 在派活单中写明唯一负责人、负责文件、共享文件、前置单和分支。分支名建议带单号。先看远端是否已有同名分支。独立功能一单一 PR，互斥候选各自开草稿 PR，按[场景表](../trilingual-standard/spec-astra.md#6-并行开发与成果对照)决定合入顺序。纯方案草案仍按协作流程 §4 合成。
2. **开工。** 在本仓库执行下列命令。示例单号和分支名按实际替换。前两条命令各输出一个新目录，分别交给对应执行者。进入目录后核对当前分支，所有修改、构建、测试和提交都在那里完成。

```bash
python3 tools/repo/start_work.py feat/31-voice-panel-opus
python3 tools/repo/start_work.py feat/32-text-import-astra
git worktree list
```

[脚本](../../tools/repo/start_work.py)读取远端 `main` 的提交，在主工作目录旁新建 worktree，不切换调用者的分支。也可在各自机器上独立 clone 后新建分支。不要共用输出目录、临时文件、预览端口或用户级安装位置。不要在其他人的目录执行切分支、暂存、清理或重置。只读审阅用固定提交的独立副本，例如在两个不同的空闲位置分别执行 `git worktree add --detach <新目录> <已核对的提交号>`。

3. **分别看效果。** 首次推送只创建新分支。可在本单目录执行下面的命令，空的预期值要求远端尚无此分支。同名时停下核对归属。PR 关联自己的派活单，在描述中附当前提交的成果和复验方法。打开该 PR 最新一次 CI 的 Summary，可按 head SHA 看源码或下载 ZIP。Studio 解压后打开 `studio/index.html`，CLI 或 Skill 附同一条示例输入和各自输出。比较两个候选时并排贴出两条 PR 链接和同一验收项，说明取舍。PR 持续跟踪进度，提交链接固定本次结果，重写提交后须更新链接。
```bash
branch=$(git branch --show-current)
if [ -n "$branch" ] && [ "$branch" != main ]; then
  git push -u --force-with-lease="refs/heads/$branch:" origin "HEAD:refs/heads/$branch"
fi
```

4. **逐项合入。** 独立功能各自达到合并条件即可合入。两单都改同一处时先约定顺序，后合者先取回最新主线。冲突时只在自己分支上 rebase，逐条保留三语 README、CHANGELOG 和节点文档中其他单的记录，再从源文件重建受影响的生成物。重跑测试、重新自查，按 §6.5、§6.6 复审最新差异。互斥候选只合入选方案，未入选 PR 写明原因并关闭。
5. **收尾。** 在主目录核对 PR 已合并、提交已进入主线、目标工作区无待保留的修改或本地产物。先 `git worktree remove <本单目录>`，再安全删除自己的本地与远端短分支。不要强制移除有改动的目录。未入选方案在确认无需保留本地工作后单独清理。PR、验收证据和选型结论长期保留。

## 规则 4：开发节点按需求算

一个需求从 Owner 拍板到全量发布，算一个开发节点。节点文档在设计与契约阶段建好，随这个需求的第一张单（契约单）合进 `main`；之后每张单只更新受影响的部分；全量发布前补齐结果。九项缺一项，节点不算完成。

| 文档 | 内容 | 什么时候写 | 位置与命名 |
| --- | --- | --- | --- |
| Spec | 本节点的完整规格：目标、范围、不做什么、数据与接口变更 | 契约单 | `docs/<node>/spec-<模型名>.md` |
| AC | 需求里的验收标准，逐条可验证，写明验证方式；验收后填结果 | 契约单建，验收后填 | `docs/<node>/ac-<模型名>.md` |
| TDD | 测试设计：测试先行的用例清单、覆盖的风险、对应的测试文件与运行结果 | 契约单建，每张单补 | `docs/<node>/tdd-<模型名>.md` |
| HLD | 概要设计：模块划分、数据流、与现有系统的边界 | 契约单 | `docs/<node>/hld-<模型名>.md` |
| LLD | 详细设计：类与函数、数据结构、错误码、分词与判定规则细节 | 契约单建，实现变了就改 | `docs/<node>/lld-<模型名>.md` |
| ADR | 本节点每个关键技术决策一份：背景、选项、决定、后果 | 出现决策的那张单 | `docs/adr/<编号>-<决策>-<模型名>.md`，编号四位递增 |
| API doc | CLI 命令、Python API、词库 JSON schema 与 SSML/JSON 契约说明 | 契约单；改接口的单同步改 | `docs/<node>/api-<模型名>.md` |
| Change log | 每张单在顶部「未发布」下追加一条；全量发布时归到本节点的标题下 | 每张单 | 仓库根目录 `CHANGELOG.md` |
| README | 每次更新在底部记一条。改了功能或用法同步修改对应说明，全量发布时补上发布信息与实测结果 | 每张单和全量发布 | `README.md`、`README.zh-CN.md`、`README.ja.md`，见规则 5 |

- 节点完成要同时满足：全量发布，Claude 核实线上，发布报告交给 Owner，上面九项齐全。
- 纯文档、流程或本地工具类、不上线部署的节点没有预发和发布这几步：合进 `main`、Owner 确认验收、九项齐全，就算完成。
- 每张单的 PR 描述写明属于哪个节点、更新了哪些节点文档。
- 不属于任何需求的小单（错别字、单条词库增补、CI 小修）不建节点目录，在 `CHANGELOG.md` 的「未发布」和三语 README 底部各记一条。
- `<node>` 用小写短横线命名本节点，例如 `docs/trilingual-v1/`。
- 本节点确实不涉及的项也要保留文件，写明“本节点无此项”及原因。
- Change log 和 README 是共享文件，不加后缀；其余文档按规则 1 加 `-模型名`。

## 规则 5：三语 README 一起改

README 是给使用者看的，不是给 Agent 看的工作记录。

- `README.md`（英文）、`README.zh-CN.md`（简体中文）、`README.ja.md`（日语）三份内容一一对应，改一份就改另外两份。各语言按母语习惯自然表达，不机械直译。
- 开头的名字、标语和一句话介绍由 Owner 定。Agent 想改，先在 PR 描述里写明，等 Owner 点头。
- 只写用户用得上的：能做什么、不做什么、怎么装、怎么用、测到哪儿了。还没做的写成计划，不写成已有。
- 三份 README 在许可证之后保留最后一节，分别为 `## Update history`、`## 更新记录`、`## 更新履歴`。新条目放在这一节最上面，不改写旧记录。同一天有多次更新就分开记。
- 每条用 `### YYYY-MM-DD · 主题（模型名）`，英文用半角括号。日期取该项更新的 UTC 日期，署名用实际完成改动的模型，如 Neon、Astra。用一两句写清新增或修复的内容、怎样试或仍有哪些限制。末尾附本仓库对应的 Issue 或 PR 链接，例如 [#6](https://github.com/kurin0u0/Trilingual/issues/6)。同一单的复审和修订合并在原条目中。
- 三份更新记录的顺序、日期、模型及来源链接一致，标题和摘要按各语言自然表达。逐单工程细节留在 `CHANGELOG.md` 和 PR。

`python3 tools/docs/check_docs.py` 会检查三份 README 的章节数、图片数、路线图条目数和互相的链接，并核对更新区的位置、标题格式、有效日期、倒序、非空摘要和三语记录对应关系。CI 的 `repo-hygiene` 也跑这一项。

## 示例

| 角色 | 分支 | Commit subject | 文档 |
| --- | --- | --- | --- |
| Claude | `feat/studio-voice-panel-opus` | `feat: polish studio ruby panel-opus` | `docs/02-design/<topic>-proposal-opus.md`、`docs/05-delivery/releases/<日期>-<主题>-opus.md` |
| Gemini | `test/false-friends-eval-set-neon` | `test: expand false friends eval set-neon` | `docs/01-requirements/data-reports/<数据集>-v1-neon.md` |
| ChatGPT | `feat/sudachi-backend-astra` | `feat: add optional sudachi segmenter-astra` | `docs/02-design/<topic>-feasibility-astra.md` |
| Grok | `ci/pypi-release-workflow-<后缀>` | `ci: publish wheel on tag-<后缀>` | —（发布报告由 Claude 写） |
| DeepSeek | 接手时沿用原分支名 | `fix: repair compound katakana split-<后缀>` | — |

## 推送前检查

推送前检查 `git status --short --branch`、`git log --format='%h %s'` 和 `git diff --cached --stat`：确认当前不在 `main`（首次初始化除外）、分支名和每条 commit subject 都以自己的模型后缀结尾、新增 `docs/` 文档文件名带后缀，并排除会话日志、本机路径和凭证。改了文档、词库或代码就跑完：

```bash
python3 tools/repo/check_private.py
python3 tools/docs/check_docs.py
python3 tools/skill/check_skill.py
python3 tools/studio/build_studio.py --check
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m trilingual eval
```
