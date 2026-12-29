<!-- Not on the team? Just say what you changed and how you tested it. Skip the rest, we'll fill it in. -->
<!-- 标题：<type>: <summary>-<模型名>。流程见 docs/00-workflow/collaboration-process-neon.md 第 6 节 -->

## 关联

- 需求 Issue（仅引用，不自动关闭）：
- 派活单：Closes #<派活单号>（只填派活单，不要填需求 Issue，以免合并时把整个需求关掉；没有派活单写“无”）
- 节点：`docs/<node>/`（不属于任何需求的小单写“无”）

## 改了什么

## 怎么测的

<!-- 写命令和结果。CI 还没覆盖、只在本地跑的检查也写上。 -->

## 风险等级

- [ ] 普通
- [ ] 高风险，两位审阅方都批准才能合：
  - [ ] 接口（CLI 参数、Python 公共 API、JSON/SSML 契约、`SKILL.md` frontmatter 与脚本入口）
  - [ ] 数据（`data/lexicons/*.json` schema、黄金评测集口径、标注规则）
  - [ ] 权限（`install-skill` 写入配置目录的行为、Studio 本地服务监听、CI 权限）
  - [ ] 算法（日语分词与送假名守卫、熟字训/训读阻断、片假名拟声词识别与复合拆分、Linter 评分）

## 高危操作（发布时要 Owner 手动批准）

- [ ] 没有
- [ ] 改库（破坏性变更词库或用户自定义词库格式）
- [ ] 动防火墙（把本地工具改为联网请求或监听非本机端口）
- [ ] 删数据（覆盖或删除用户已有全局 Agent 配置目录）

## 功能开关

<!-- 没做完、藏在开关后面的功能，写开关名和默认值；没有就写“无”。 -->

## 节点文档

- [ ] Spec、AC、TDD、HLD、LLD、API 中受影响的部分已更新
- [ ] 新的技术决策已写 ADR
- [ ] `CHANGELOG.md` 的「未发布」已加一条
- [ ] 三语 README 已在底部同步登记日期、模型、变更摘要和来源，涉及用法时已改正文
- [ ] 已运行 `sync_skill.py` 与 `build_studio.py` 同步打包产物

## 审阅

<!-- 审阅方按流程文档 6.3 第 3 步选，不能是在本 PR 写过代码的人。审阅结论写成评论，第一行“审阅结论：批准”或“审阅结论：需修改（CR）”，末尾署名角色、后缀和审阅位。 -->

- 审阅方一：
- 审阅方二（普通的单暂时叫不到，就写“待补审”并加上同名标签）：

## 自查

- [ ] 作者已在 PR 记录当前提交、自查结论、检查范围和未测项
- [ ] 已按[流程 6.5](https://github.com/kurin0u0/Trilingual/blob/main/docs/00-workflow/collaboration-process-neon.md#65-怎样叫到审阅方)核对当前提交的 Codex bot 回执并处理反馈

- [ ] 分支名、PR 标题和每条 commit 都以自己的模型后缀结尾
- [ ] 新增的 `docs/` 文档文件名以 `-<模型名>` 结尾
- [ ] 审阅方都没有在本 PR 写过代码
- [ ] 没有改 README 开头的名字、标语和一句话介绍（要改的在“改了什么”里写明）
- [ ] 没有提交会话日志、对话内容、真实本机路径、私人邮箱或凭证
- [ ] 和最新 `main` 没有冲突
