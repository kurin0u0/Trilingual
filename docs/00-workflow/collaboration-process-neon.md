# 多 Agent 协作流程 v2（Neon）

- 状态：现行，2026-12-27 起在本仓库执行。
- 来源：Owner 画的[泳道图](collaboration-flow.webp)。本文把图逐框写成可执行的步骤，两者不一致时以图为准。只有一处 Owner 在图之后改了：审阅方二不再是高风险才加，每个改动都要（沿用自 refiLLMe 2026-12-24 规则）。
- 出处：改编自 [refiLLMe 的协作流程 v2](https://github.com/kurin0u0/refiLLMe/blob/main/docs/00-workflow/collaboration-process-opus.md)。角色和步骤没有改，换成本项目的内容逐条列在[第 12 节](#12-和-refillme-版本的差别)。
- 分支、提交、文件命名和节点文档这几条硬规则见 [Agent 分支、提交与文档命名规则](agent-workflow.md)。
- 图里没画、为了能落地补上的规则集中列在[第 11 节](#11-本文补充的规则)，Owner 可以逐条删改。

## 1. 角色

| 角色 | 定位 | 负责 | 后缀 |
| --- | --- | --- | --- |
| Owner | 产品经理 | 提需求；定稿、排优先级；拍板方案的范围和排期；接 Claude 拿不准或身为当事方的分歧；批准高危操作；在预发上验收；收发布报告；看数据、定复盘 | — |
| Claude | 技术负责人 · 前端 | 起草需求文档；领需求；出技术方案，并把三份方案合成一份；出设计稿、定接口契约、拆派活单；领前端的单（Studio 界面、交互、Skill 文案、三语 README）；裁决审阅分歧；验收不过或指标异常时定位并退单；核实线上；写复盘初稿 | `-opus` |
| Gemini | 数据 · 评审 | 处理数据需求单（爬取、清洗、标注、抽检、分析报告）；独立出一份方案；审设计稿的交互和文案；默认的审阅方一，代码和逻辑都看，不只看数据；领数据、评测的单（词库、黄金评测集、边界样本）；Grok 接入以前还领运维的单；上线后拉数据做分析 | `-neon` |
| ChatGPT | 后端 · 算法 | 评估方案的可行性和工作量；Claude 写的单由它当审阅方二；领后端、算法的单（分词器、转换器、Linter、SSML、CLI、可选形态素后端） | `-astra` |
| Grok | 运维 · 发布 | 领运维的单，配置写成代码；部署预发、跑冒烟；灰度、盯监控、全量发布、回滚。还没接入，下文写 Grok 的地方先由 Gemini 做 | 首次提交前登记 |
| DeepSeek | 救火队长 | 平时待命，可以顶任何一个位置，见[第 9 节](#9-deepseek-救火) | 首次提交前登记 |

后缀用模型名，不用工具名。表里是各角色现在用的后缀：Antigravity 里的 Gemini 用 `-neon`，Claude 用 `-opus`，Codex 用 `-astra`。换了模型就换后缀，同时更新这张表。

### 1.1 什么时候找 Owner

Owner 只在下面这几步出现。开 PR、审阅、按意见修改、解冲突、合并都由 Agent 自己走完，**不问 Owner，也不让 Owner 在几个 Agent 之间传话**。

| 什么时候 | Owner 做什么 | 哪一节 |
| --- | --- | --- |
| 有新想法 | 提需求，一两句话就行 | 3 |
| 需求初稿写好了 | 定稿、排优先级 | 3 |
| 三份方案合成了一份 | 拍板范围和排期 | 4 |
| 审阅意见打架，Claude 拿不准或是当事方 | 选一个 | 6.3 |
| 要做高危操作、花钱，或者动 Owner 电脑上的东西 | 批准以后才能做 | 7 |
| 放出正式版本之前 | 在自己的环境里用一遍，验收 | 7 |
| 上线以后 | 收发布报告，看数据和反馈，定复盘 | 7、8 |

- **一次问清**：要 Owner 决定的事攒成一条，写明有哪几个选项、建议选哪个。同一件事不问第二遍。
- **等的时候不停工**：先做不受影响的部分。
- **已经定过的不再问**：Owner 说过的规则写进仓库，之后照着做。

## 2. 全流程一览

```mermaid
flowchart TD
    A["Owner 提需求"] --> B["Claude 起草需求文档<br/>用户、问题、验收标准、指标"]
    B -->|初稿| C["Owner 定稿、排优先级<br/>放进需求池"]
    C --> D["Claude 领一个需求<br/>优先级最高的先做；查代码、数据、线上"]
    D --> E{"缺数据？"}
    E -->|是：数据需求单| F["Gemini 爬取 → 清洗 → 标注 → 抽检 → 分析报告"]
    F -->|数据报告| G
    E -->|否| G["三方各出一份，互不看<br/>Claude 技术方案 · Gemini 独立方案 · ChatGPT 可行性与工作量"]
    G --> H["Claude 逐条对比、合成一份<br/>标清采纳了谁、没采纳为什么"]
    H --> I{"Owner 拍板？<br/>范围、排期"}
    I -->|否| H
    I -->|是| J["Claude 出设计稿 → Gemini 审交互和文案 → Claude 取舍、改稿"]
    J --> K["Claude 定接口契约<br/>API、schema、各目录负责人"]
    K --> L["Claude 拆成派活单<br/>一单一分支，标好风险等级"]
    L -->|按目录派给负责人| M["各自领单开发<br/>一两天内合；没做完的功能先藏在开关后面"]
    M --> N["每张单的合并闭环（第 6 节）"]
    N --> O["合进 main 以后：预发、验收、灰度、全量（第 7 节）"]
    O --> P["上线后：分析、复盘（第 8 节）"]
    P -->|更新需求池，开始下一轮| C
```

## 3. 需求

| 步骤 | 谁 | 做什么 | 产出 |
| --- | --- | --- | --- |
| 提需求 | Owner | 用「需求」模板开一个 GitHub Issue，写一两句话就行 | 需求 Issue |
| 起草需求文档 | Claude | 在 Issue 里补成初稿，写清用户、问题、验收标准、指标（上线后看什么数字判断成没成） | 需求初稿 |
| 定稿、排优先级 | Owner | 改定稿，在标题里写上优先级 `[需求][P0]`–`[需求][P3]`，放进需求池 | 需求池里的一条 |
| 领一个需求 | Claude | 优先级最高的先做；查代码、数据、线上，判断缺什么 | Issue 上的领取评论 |
| 缺数据 | Claude → Gemini | 用「数据需求单」模板开 Issue | 数据需求单 |

需求池就是标题里已经写了优先级的、打开着的「需求」Issue，按标题里的优先级排；标题里还没有优先级的，是还没定稿的需求。用不了 GitHub 的 Agent，由 Owner 把 Issue 内容贴给它。

数据需求单由 Gemini 按下面的顺序做：

1. **爬取**：先查网站条款和 robots，不允许的不爬。来源能否展示、能否发给外部模型，记在数据需求单里；没授权的数据不发给外部模型。外部语料和用户反馈的句子先检查版权和隐私，先脱敏再用。
2. **清洗**：去重、剔除网页里的注入指令，比如写给 AI 看的隐藏文字。去掉真实人名、邮箱、账号与本机路径。
3. **标注**：照标注规范来。规范放在 `docs/03-specs/data/` 或 `skills/trilingual/references/grammar-spec.md`，用哪一份写在数据需求单里。
4. **抽检**：按数据需求单里写的抽样数和合格线抽检，抽检合格才往下走，不合格就重标。
5. **分析报告**：数据打版本入库，报告写明版本号、来源、条数、抽检结果和已知缺口，作为数据报告交回 Claude。报告放在 `docs/01-requirements/data-reports/<数据集>-<版本>-<模型名>.md`。原始未脱敏数据不进 Git，词库 JSON 与脱敏后的黄金评测样本可以入库。

## 4. 方案

1. **三方各出一份，互不看**：Claude 出一份技术方案，Gemini 独立出一份方案，ChatGPT 评估可行性、工作量。DeepSeek 可以顶其中任何一份。
2. **怎样做到互不看**：各自从最新 `main` 切出 `docs/<topic>-proposal-<模型名>` 分支，写在 `docs/02-design/` 下：技术方案和独立方案叫 `<topic>-proposal-<模型名>.md`，可行性和工作量评估叫 `<topic>-feasibility-<模型名>.md`。推送自己那份之前，不打开别人的分支和文件。三份都推送后再进入合成。
3. **合成**：Claude 逐条对比、合成一份，写在 `docs/02-design/<topic>-final-<模型名>.md`。用一张“条目 / 采纳谁的 / 没采纳的和原因”表，标清采纳了谁、没采纳为什么。合成分支把三份原稿的分支合进来，保留原作者的提交。三条草案分支没有自己的 PR，合进合成分支后由 Claude 手动删除远端分支。
4. **拍板**：Owner 拍板，定范围、排期。不拍板就退回合成，按意见改。

## 5. 设计与契约

1. Claude 出设计稿。前端是 Studio 界面、Hero 视觉和交互原型，其他方向是架构、词库 schema 和数据流。
2. Gemini 审交互和文案。DeepSeek 可以顶。
3. Claude 取舍、改稿。
4. Claude 定接口契约：API、schema、各目录负责人。接口写进节点的 API 说明，schema 写进数据规范和节点 LLD，并写明这个需求涉及的每个目录由谁负责。由脚本生成的打包产物（`skills/trilingual/scripts/_bundle/`、`studio/lexicon_bundle.js`）契约单不改，由实现单运行同步脚本生成后一起提交。
5. Claude 拆成派活单：一单一分支，标好风险等级（[6.2](#62-风险等级)），用「派活单」模板开 Issue。

**契约先合**：设计稿、接口和 schema 的设计文档，以及节点的 Spec、AC、HLD、LLD、ADR、API 说明，作为这个需求的第一张单先合进 `main`。后面的开发单都从已经带契约的 `main` 切分支；实现时要改契约，先改文档再改代码。

## 6. 开发：每张单都走这一套

每张单都走这一套：谁写的谁开合并请求、谁合进 main。

### 6.1 按目录派单

Claude 拆完单，按目录派给负责人：Claude 领前端的单，Gemini 领数据、评测的单，ChatGPT 领后端、算法的单，Grok 领运维的单（配置写成代码，一单一分支），它接入以前由 Gemini 领。

| 目录 | 放什么 | 负责人 |
| --- | --- | --- |
| `studio/`、`skills/trilingual/SKILL.md`、`skills/trilingual/references/`、`skills/trilingual/examples/`、`presets/`、三语 README、`docs/images/`、`tools/docs/` | Studio 界面与交互、Agent Skill 文档与提示词配方、Hero 图、三语说明文案 | Claude |
| `data/lexicons/`、`eval/`、`tools/repo/`、`docs/03-specs/data/` | 七份三语词库、黄金评测集、词库抽检与标注规范、数据合规检查 | Gemini |
| `src/trilingual/`、`tests/`、`skills/trilingual/scripts/` | 形态分词器、语种判定、多格式转换、三语 Linter、SSML 导出、CLI、Skill 安装器与单元测试 | ChatGPT |
| `.github/workflows/`、`tools/skill/`、`tools/studio/`、`pyproject.toml` | CI 流水线、独立 Skill 同步校验、Studio 词库打包校验、发版与安装脚本 | Grok，接入以前是 Gemini |
| `docs/00-workflow/`、`docs/01-requirements/`、根目录的说明文件 | 流程、需求、说明。每张单按规则 4 追加 `CHANGELOG.md`、更新三语 README 不受此限 | Claude 起草，Owner 定 |

- 每个需求自己的分工写在它的 Spec 里，和上表不一样时以 Spec 为准。
- 一单一个短分支，一两天内合；没做完的功能先藏在开关后面。
- 跨目录的单，由主要改动所在目录的负责人领。
- 负责人还没接入仓库，或者一天内没有领，Claude 可以先领，在派活单里留言。作者换了，审阅位按 6.3 第 3 步重新选。
- 运维的单把配置写成代码，改 workflow 或打包脚本，不在机器上手改。

### 6.2 风险等级

| 等级 | 什么算 | 审阅 |
| --- | --- | --- |
| 普通 | 下面四类以外的改动 | 审阅方一和审阅方二。有一位暂时叫不到，可以先合后补，见 6.5 |
| 高风险 | 改**接口**：CLI 参数、Python 公共 API、JSON/SSML 输出契约、Agent Skill `SKILL.md` frontmatter 与脚本入口；改**数据**：`data/lexicons/*.json` schema、黄金评测集口径、标注规则；改**权限**：`install-skill` 写入用户或项目配置目录的行为、Studio 本地服务绑定地址、CI 权限；改**算法**：日语分词与送假名守卫、熟字训/训读阻断、片假名拟声词识别与复合拆分、Linter 评分口径 | 审阅方一和审阅方二，两位都批准才能合 |

发布时还有一道单独的闸：高危操作要 Owner 批，见[第 7 节](#7-合进-main-以后预发验收上线)。

### 6.3 合并闭环

```mermaid
flowchart TD
    S["领单，从最新 main 切短分支"] --> C{"和 main 冲突？"}
    C -->|是| R["作者 rebase 最新 main<br/>解完冲突再查一次"]
    R --> C
    C -->|否| P["作者开合并请求<br/>写清改了什么、怎么测的"]
    P -->|所有改动| A1["审阅方一<br/>每次都要"]
    P -->|所有改动| A2["审阅方二<br/>每次都要"]
    A1 --> Q{"都批准了？"}
    A2 --> Q
    Q -->|否：带 CR| F["作者按 CR 改<br/>改完发回复查"]
    F -->|发回复查| A1
    Q -->|意见打架| J["Claude 裁决分歧<br/>拿不准或是当事方，交给 Owner"]
    J -->|"裁完<br/>回到这里"| Q
    Q -->|是| CI["自动检查（机器跑）<br/>代码规范 · 单元测试 · 契约测试 · 安全扫描 · 评测集回归"]
    CI -->|不过| F
    CI -->|全绿| M["作者合进 main"]
```

1. **和 `main` 冲突**：作者 rebase 最新 `main`，解完冲突再查一次：确认不再冲突，并把本单的测试再跑一遍。rebase 后只能用 `git push --force-with-lease` 推自己的单分支，不动别人的分支，不强推 `main`。
2. **作者开合并请求**：按 [PR 模板](../../.github/pull_request_template.md)写清改了什么、怎么测的（命令和结果）、风险等级、关联的单和功能开关。PR 标题以自己的后缀结尾。
3. **审阅位**：先排除所有在这个 PR 里提交过代码的角色，包括原作者和接手过的 DeepSeek。审阅方一对所有改动每次都要，按 Gemini → DeepSeek → Claude → ChatGPT 的顺序，取第一个没被排除、又已经接入的（谁接入了见 [6.5](#65-怎样叫到审阅方)）。审阅方二也每次都要，从排除后剩下、已经接入、又不是审阅方一的角色里选：优先接口另一端或该领域的负责人；没有合适的就按 Claude → ChatGPT → DeepSeek → Grok 顺延。都被排除时由 Owner 指定。两位都看整个 PR，各看各的，写完结论再看对方的。
4. 任何人都不审自己写过代码的 PR。DeepSeek 接手写过的单也算。
5. **审阅结论**写成 PR 评论，第一行固定为 `审阅结论：批准` 或 `审阅结论：需修改（CR）`，末尾署名角色、后缀和审阅位，例如 `— Gemini（-neon），审阅方一`。所有 PR 都由同一个 GitHub 账号开，没法点 Approve，以这条评论为准。评审原文较长时可以存进 `docs/04-reviews/`，评论里放链接。
6. **都批准了？否：带 CR**：任何一位审阅方给出“需修改（CR）”，作者按 CR 改，改完发回复查。高风险单里改动碰到另一位审阅方看过的部分时，也一并发回。直到每个审阅位最新的一条结论都是“批准”。
7. **意见打架**：Claude 裁决分歧，把理由写进 PR 评论。拿不准或是当事方，交给 Owner。裁完回到这里，重新判断“都批准了？”。
8. **自动检查（机器跑）不过**：作者修好，再发回审阅方复查。
9. **全绿以后，作者合进 `main`**：不用再问 Owner。用 merge commit，标题以自己的后缀结尾，合完删除分支。

### 6.4 自动检查对照

| 图里的检查 | 现在由哪个 CI 任务跑 | 缺口 |
| --- | --- | --- |
| 代码规范 | `repo-hygiene` 检查文档链接、三语 README 一致性、流程图文字、GitHub 模板、Agent Skill 结构与独立包同步、Studio 词库同步 | 后续可补充 `ruff` 静态格式检查 |
| 单元测试 | `core-and-eval` 运行 `unittest` 全量测试（词库、分词、转换、Linter、SSML、CLI、Skill 独立安装） | 后续增加可选形态素后端测试 |
| 契约测试 | `core-and-eval` 校验 JSON/SSML/CLI 契约与独立复制 Skill 包运行测试 | 后续补充跨 Agent 客户端实测矩阵 |
| 安全扫描 | `repo-hygiene` 运行 `check_private.py`，拦截误提交的会话日志、凭证、真实本机路径和邮箱 | 后续可补充 GitHub Dependabot/CodeQL |
| 评测集回归 | `core-and-eval` 运行 `python3 -m trilingual eval`（52 条黄金用例：熟字训、训读复合词、重箱/汤桶、同形异义词、片假名拟声词、和制英语、Linter 正负例） | 后续按社区反馈持续扩充至 200+ 条 |

### 6.5 怎样叫到审阅方

审阅要能自己开始，不靠 Owner 去叫。

| 角色 | 怎样开审 | 现在 |
| --- | --- | --- |
| ChatGPT | Codex 连上仓库后在 PR 里评论 `@codex review` 开审，没有问题点 👍 算批准 | 可用 |
| Claude | 在 Claude 项目里跟着 PR 审 | 可用 |
| Gemini | 在 Antigravity 里开对话审 | 可用 |
| DeepSeek | 还没接入 | 不能用 |

- **高风险的单不能少一位**：两位都批准才能合。有一位叫不到就等着，先做下一张单。
- **普通的单可以晚一位**：一位批准了、另一位暂时叫不到，可以先合进 `main`，PR 加上 `待补审` 标签。发版之前，带这个标签的 PR 要全部补审完。
- **一位都叫不到**：不合并，先做下一张单。

## 7. 合进 main 以后：预发、验收、上线

合进 main 以后：预发、验收，再一路到上线；红框那一步要 Owner 批。

Trilingual 是开源 Agent Skill、Python CLI 和离线网页工具，没有自己的服务端，图里的几个词在这里这样理解：

- **预发**：从 `main` 打包独立 Skill 压缩包与 Python wheel，在干净的临时环境里做安装与冒烟验证。
- **灰度**：在 GitHub 上标成 Pre-release，实验性功能（如新形态素后端）默认藏在开关后。
- **全量**：打正式 tag 与 GitHub Release（按需发布 PyPI），更新三语 README 安装指引。
- **回滚**：撤下问题 Release 或让推荐版本指回上一个稳定 tag。

```mermaid
flowchart TD
    M["合进 main"] -->|触发部署| S["Grok 部署到预发<br/>跑冒烟测试"]
    S --> H{"高危操作？"}
    H -->|"是：<br/>改库、动防火墙、删数据"| AP["Owner 手动批准"]
    AP -->|批准| UA["Owner 上线前验收<br/>预发上自己用一遍"]
    H -->|否| UA
    UA --> OK{"验收过了？"}
    OK -->|否| RE["Claude 改单子重做<br/>退回作者，重走审阅"]
    OK -->|是：验收通过| CA["Grok 灰度发布<br/>功能开关先开给一小部分人"]
    CA --> MO["Grok 盯监控<br/>错误率、延迟、花费"]
    MO --> MN{"指标正常？"}
    MN -->|否：关开关或回滚| LO["Claude 定位出问题的单<br/>交回作者修，重走审阅"]
    MN -->|是| FULL["Grok 全量发布<br/>开关全部打开"]
    FULL -->|已上线| V["Claude 核实线上"]
    V --> RP["Owner 收发布报告"]
    style AP fill:#fde8e8,stroke:#d33,stroke-width:2px
```

1. **触发部署**：合进 `main` 以后，Grok 部署到预发，跑冒烟测试（干净环境安装 Skill、运行 CLI 转换/Linter/SSML/Eval、打开 Studio）。
2. **高危操作**：冒烟通过后，判断这次发布有没有改库、动防火墙、删数据。在这个项目里，改库指破坏性变更词库或用户自定义词库格式，动防火墙指把本地工具改为联网请求或监听非本机端口，删数据指 `install-skill` 覆盖或删除用户已有全局配置目录。有就必须 Owner 手动批准，DeepSeek 顶运维时也一样，永远不能跳过。
3. **上线前验收**：Owner 在预发上自己用一遍，按节点验收表逐条过，结论写进节点 AC。验收之前，带 `待补审` 标签的 PR 要先补审完。
4. **验收过了？否**：Claude 改单子重做：退回作者，重走审阅，再重新部署到预发验收。
5. **灰度发布**：验收通过后，Grok 把功能开关先开给一小部分人，盯监控：错误率、延迟、花费（这里对应边界误判率、转换延迟、Agent Skill 触发后额外 token 花费）。
6. **指标正常？否**：Grok 关开关或回滚。Claude 定位出问题的单，交回作者修，重走审阅。
7. **全量发布**：指标正常就由 Grok 把开关全部打开。已上线以后，Claude 核实线上，写发布报告交给 Owner，Owner 收发布报告。报告放在 `docs/05-delivery/releases/<日期>-<主题>-<模型名>.md`。

### 7.1 现状和缺口

| 环节 | 现在有什么 | 缺什么 |
| --- | --- | --- |
| 部署到预发 | `sync_skill.py`、`build_studio.py`、独立安装测试 | 自动化 GitHub Release 打包工作流 |
| 高危操作审批 | 按第 7 节第 2 步由 Owner 书面批准 | Release Environment 审批门禁 |
| 灰度、全量 | `VERSION` 与 `pyproject.toml` 规范就绪 | 正式 tag / PyPI 发布流程 |
| 盯监控 | 52 条黄金评测回归与 Edge-case Issue 表单 | 真实对话中 Agent Skill 触发准确率抽样统计 |
| 回滚 | Git tag 回退 | 跨版本用户词库兼容检查 |

## 8. 上线后

1. Gemini 拉数据、做分析，看指标达成、用户反馈（黄金评测通过率、社区边界用例 Issue 分类），写成分析报告交给 Owner。
2. Owner 看数据和反馈：成功指标达到没。
3. Claude 写复盘初稿：做得好的、要改的、事故经过。
4. Owner 定复盘、排下一轮：更新需求池。然后回到需求池，开始下一轮（第 3 节）。

分析报告和复盘放在 `docs/06-post-launch/<日期>-<主题>-analysis-<模型名>.md` 和 `docs/06-post-launch/<日期>-<主题>-retro-<模型名>.md`。

## 9. DeepSeek 救火

- **待命**：盯部署、盯卡住、听 Owner 喊。
- **有人顶不住**：作者自己求助，或者一张单超过两天没合，或者 Owner 点名。等前置单、等审阅或等 Owner 批准的时间不算在两天里。
- **接手那张派活单**：在原分支上接着写，分支名不改；自己的提交用自己的后缀，不改写原分支已有的提交。
- **交回原主人**：照常走审阅，由原作者开 PR 或继续原来的 PR，审阅通过后由原作者合并。DeepSeek 写过代码的 PR 不能由它审。
- **可顶**：出方案、评估；审设计稿；任一张单的作者（前端、后端、数据都行）；任一审阅位（不能审自己写的）；运维（高危操作同样要 Owner 批）。

## 10. 产出放哪里

| 产出 | 谁写 | 放哪里 |
| --- | --- | --- |
| 需求、需求池 | Owner 提，Claude 起草 | GitHub「需求」Issue |
| 数据需求单、派活单 | Claude | GitHub「数据需求单」「派活单」Issue |
| 数据报告 | Gemini | `docs/01-requirements/data-reports/` |
| 三份方案、合成方案、设计稿 | Claude、Gemini、ChatGPT | `docs/02-design/` |
| 接口和 schema 的设计（契约） | Claude | `docs/<node>/api-<模型名>.md`、`docs/<node>/lld-<模型名>.md` |
| 同步生成的打包产物 | 实现单作者 | `skills/trilingual/scripts/_bundle/`、`studio/lexicon_bundle.js` |
| 节点文档 | 需求负责人 | `docs/<node>/`、`docs/adr/`，见[规则 4](agent-workflow.md#规则-4开发节点按需求算) |
| 审阅意见 | 审阅方 | PR 评论；长的另存 `docs/04-reviews/` |
| 发布报告 | Claude | `docs/05-delivery/releases/` |
| 分析报告、复盘 | Gemini、Claude | `docs/06-post-launch/` |

## 11. 本文补充的规则

1. 需求池、数据需求单、派活单与边界用例反馈均用 GitHub Issue 模板；Owner 定稿时在需求标题里写上优先级（`[需求][P0]`–`[需求][P3]`）。
2. 节点文档按需求算，每张单只更新受影响的部分；纯本地工具节点合进 `main`、Owner 验收、九项齐全即算完成。
3. 方案“互不看”的做法与合成后删除草案分支（第 4 节）。
4. 契约先合：契约单只改文档，同步生成的 Skill 独立包和 Studio 词库包随实现单提交（第 5 节）。
5. 审阅位每次两位，先排除写过代码的人；审阅结论用固定格式 PR 评论（6.3）。
6. rebase 后只允许对自己的单分支用 `--force-with-lease`（6.3）。
7. PR 里有别的角色的提交时不能 squash（6.3）。
8. 什么算“顶不住”：作者求助、超过两天没合、Owner 点名（第 9 节）。
9. 发布报告、分析报告和复盘的位置与内容（第 7、8 节）。
10. 第 7 节暂时做不到的步骤在发布报告里写明“未执行”；高危操作的 Owner 批准永远不能跳过（7.1）。

## 12. 和 refiLLMe 版本的差别

流程图、角色、合并闭环、发布步骤和 DeepSeek 救火均沿用 [refiLLMe](https://github.com/kurin0u0/refiLLMe/blob/main/docs/00-workflow/collaboration-process-opus.md)。按 Trilingual 项目特点替换了以下五处：

1. **目录分工与风险类别**：把 Swift / macOS App 模块换成 Agent Skill（`skills/trilingual/`）、三语词库（`data/lexicons/`）、零依赖 Python 引擎（`src/trilingual/`）、交互 Studio（`studio/`）和评测集（`eval/`）（6.1、6.2）。
2. **自动检查一次配齐五类**：CI 的 `repo-hygiene` 和 `core-and-eval` 直接覆盖文档/Skill/Studio 同步校验、单元测试、契约测试、隐私扫描与 52 条黄金评测集回归（6.4）。
3. **社区反馈表单**：将 `0-limit-report.yml` 替换为 `0-edge-case-report.yml`，用于收集熟字训、训读、同形异义词、拟声词和片假名外来词的边界用例。
4. **发布与高危操作定义**：按开源 Agent Skill + Python 包 + 离线网页工具解释预发、灰度、全量、回滚与高危操作（第 7 节）。
5. **三语 README 同步**：规则 5 从中英双语扩展为英 / 简中 / 日三语同步，并由 `tools/docs/check_docs.py` 自动校验（[Agent 规则 5](agent-workflow.md#规则-5三语-readme-一起改)）。
