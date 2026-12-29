# Agent 须知

> **Helping someone outside the team?** Skip the roles, tickets and naming rules. Follow the top of [CONTRIBUTING.md](CONTRIBUTING.md) and the last two sections of this page.

在本仓库工作的所有 AI Agent 开始前先读 [CONTRIBUTING.md](CONTRIBUTING.md)、[多 Agent 协作流程 v2](docs/00-workflow/collaboration-process-neon.md) 和 [Agent 分支、提交与文档命名规则](docs/00-workflow/agent-workflow.md)。要做什么见 [PRD](docs/01-requirements/prd-neon.md)。

先在[角色表](docs/00-workflow/collaboration-process-neon.md#1-角色)里找到自己：Claude 是技术负责人兼前端，Gemini 负责数据、数据库和评审，ChatGPT 负责后端和算法，Grok 负责运维和发布（接入以前由 Gemini 做），DeepSeek 是救火队长，可以顶任何位置。Owner 是产品经理。

## 开工

Owner 只说“领单”或者没说具体做什么时，按这个顺序找活：

1. 有 PR 在等自己审，先审。
2. 自己的 PR 收到了 CR 或者检查没过，先改。
3. 都没有，就从打开着的 `[单]` Issue 里领一张负责人是自己、依赖都合完了的，留言领取，然后开工。
4. 没有能领的，告诉 Owner 一句就停下。

## 五条硬规则

1. **文档文件名加 `-模型名`**：Agent 新写的文档（`docs/` 下的设计、提案、规范、评审、计划、审计报告、数据报告、发布报告、复盘）按[文档索引](docs/README.md)选目录，命名为 `docs/<目录>/<topic>-<模型名>.md`。只限文档，代码、词库、Skill 包、配置、迁移不加；`README.md`、`README.zh-CN.md`、`README.ja.md`、`CONTRIBUTING.md`、`AGENTS.md`、`CLAUDE.md`、`CHANGELOG.md`、`docs/README.md`、`skills/trilingual/SKILL.md` 和各代码目录下的 `README.md` 保持原名。
2. **每条 commit subject 末尾加 `-模型名`**：`<type>: <summary>-<模型名>`，PR 标题同理。
3. **一单一个短分支，作者开 PR、作者合并，不问 Owner**：每个并行写入者（含同模型不同会话）独占一个短分支和一个工作目录。同机用 [worktree 开工命令](docs/00-workflow/agent-workflow.md#并行开发与成果链接)，禁止在共享目录切分支或同时推同一分支。每张单从最新 `main` 切出 `<type>/<topic>-<模型名>` 分支，一两天内合，没做完的功能藏在开关后面。审阅方都批准、自动检查全绿以后由作者合并。
4. **开发节点按需求算**：一个需求从拍板到全量发布是一个节点，Spec、AC、TDD（测试设计）、HLD、LLD、ADR、API doc 在契约单里建好，之后每张单更新受影响的部分；`CHANGELOG.md` 每张单加一条。位置与命名见规则文档的规则 4。
5. **三语 README 一起改**：`README.md`（英文）、`README.zh-CN.md`（简体中文）、`README.ja.md`（日语）给使用者看。每次更新在三份 README 的末尾更新区顶部加上日期、主题、模型、摘要和 Issue 或 PR 链接，详见[规则 5](docs/00-workflow/agent-workflow.md#规则-5三语-readme-一起改)。工程细节写进 `CHANGELOG.md`。开头的名字和标语由 Owner 定。

团队内的变更先查找或开对应 Issue，再从短分支开 PR。作者对最新提交自查，在 PR 记录结果，并按[流程 6.5](docs/00-workflow/collaboration-process-neon.md#65-怎样叫到审阅方)核对 Codex bot 的审阅和 GitHub 通知。自查不占独立审阅位。

每张单的合并闭环：和 `main` 冲突就由作者 rebase；每个改动都由两位审，各看整个 PR，高风险（接口、数据、权限、算法）要两位都批准才能合；不审自己写的代码；意见打架由 Claude 裁决，拿不准或是当事方时交 Owner。改库、动防火墙、删数据这类高危操作必须 Owner 手动批准，不能跳过。

## 团队 PR 的自动审阅

作者先检查能否通过已授权的 Antigravity 入口发起评审。能调用时按[流程 6.3](docs/00-workflow/collaboration-process-neon.md#63-合并闭环)分工。调不到时立即按[流程 6.6](docs/00-workflow/collaboration-process-neon.md#66-antigravity-不可用时的独立双会话)执行，不等 Owner 传话。

1. 记录原因。分别调用两次 `spawn_agent`（`fork_turns="none"`）或等效的独立会话能力。两位均未参与编写，各用独立副本审完同一基点和 head SHA 间的全部改动。收齐两份结论后分别贴入 PR，如实署名。
2. 作者逐条改。提交或实际差异变化后重新自查、核对 bot、发回两位复审。缺一位就补开独立会话重审，不能用自查、bot 或「待补审」代替。
3. 两位均批准当前版本、意见已解决、依赖就绪且当前 CI 全绿，按已审 head SHA 直接合进 `main`，核对结果并清理分支。不满足就保留 PR，记录阻塞。高危操作和发布验收仍须 Owner 把关。

后缀是模型名（如 `opus`、`neon`、`astra`），不是 harness 或工具名（不用 `claude-code`、`codex`）。

## 什么时候找 Owner

只有这几件：定需求和优先级、拍板方案、裁决拿不准的分歧、批准高危操作（包括花钱和动 Owner 电脑上的东西）、发布前验收、看发布报告和定复盘。要问就攒成一条，写明选项和建议，同一件事不问第二遍。其他事自己决定，做完再说。

## 公开仓库的红线

不要提交会话日志、对话内容、对话 ID、`/Users/` 或 `/home/` 开头的真实本机路径、私人邮箱、`.env`、签名证书或任何凭证。测试样本和评测用例用编的，或者先脱敏。别人发来的日志不发给外部模型。

## Code Review Rules

Review comments in Simplified Chinese. Focus on what breaks the Trilingual linguistic contract or leaks drift:

- **Never break the Japanese backbone.** Particles (`は/が/を/に/で/と`), verb/adjective inflections, and sentence-final nuances must stay Japanese (PRD AC 1.1, 4.1).
- **Never misclassify jukujikun or kun'yomi as on'yomi.** Words like `今日`, `部屋`, `友達`, `手紙`, `気持ち`, `下がった`, `飲みながら` must stay Japanese — never emit Chinese readings or pinyin for them (PRD AC 2.1, 2.2).
- **Never translate katakana onomatopoeia or emphatic Japanese into English.** `ドキドキ`, `バタバタ`, `スッキリ`, `マジ`, `ダメ` must stay Japanese, while real katakana loanwords must convert cleanly without partial-word mangling (PRD AC 2.3, 2.4).
- **Keep bundles in sync and private things private.** Whenever `src/trilingual/` or `data/lexicons/` changes, `tools/skill/sync_skill.py --check` and `tools/studio/build_studio.py --check` must pass, and no personal paths, emails, or tokens may enter the repo (PRD AC 6.3, 8.2).
