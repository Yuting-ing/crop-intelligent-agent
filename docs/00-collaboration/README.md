# 协作底座与仓库规则

## 1. 当前仓库基线

- 默认分支：`main`
- 协作功能：Issues、Projects 开启；Wiki、Discussions 暂不开启；初始问题、风险和任务已建立为 GitHub Issues（#2～#35）
- 合并策略：仅允许 Squash merge；关闭 Merge commit 和 Rebase merge
- 分支清理：合并后自动删除源分支；允许更新 PR 分支
- 标签：阶段、类型、优先级、阻塞、风险、问题、决策、评审
- 任务看板：[仓库内任务看板](./TASK_BOARD.md)（GitHub Projects 云端看板待取得 project 权限后迁移）
- 当前默认负责人：@Yuting-ing
- 里程碑：M1～M6
- 分支保护：当前私有仓库方案暂不支持服务端保护，升级 GitHub Pro/Team 后立即启用
- 当前阶段规则：所有修改通过 PR，禁止直接推送、强推或删除 `main`

## 2. 角色与负责人

团队尚未最终确定。当前所有角色默认负责人为 `@Yuting-ing`；后续新增成员后，请按实际分工更新下表，并同步更新 `README.md`、`.github/CODEOWNERS` 和仓库协作者权限。

| 角色 | 负责人 | 备份负责人 | 主要职责 |
|---|---|---|---|
| 项目负责人/产品 | @Yuting-ing | 待定 | 需求、范围、进度、沟通、验收、演示 |
| 遥感与算法 | @Yuting-ing | 待定 | 数据处理、标注规范、分割模型、面积算法、模型评测 |
| 知识图谱与数据 | @Yuting-ing | 待定 | 本体设计、知识整理、图谱构建、查询与验证 |
| 智能体/后端 | @Yuting-ing | 待定 | 工具封装、调度程序、大模型接入、API、任务管理 |
| 前端 | @Yuting-ing | 待定 | 上传、地图、图表、报告、交互和部署 |
| 测试与运维 | @Yuting-ing | 待定 | 测试用例、端到端测试、部署、文档、备份 |

仓库权限按最小权限原则分配：Admin 仅限项目负责人和仓库维护者；开发人员使用 Write；只读成员使用 Read；需要管理 Issue 的外部成员可使用 Triage。

## 3. 任务看板

当前可用入口：[仓库内任务看板](./TASK_BOARD.md) 与 [GitHub Issues](https://github.com/Yuting-ing/crop-intelligent-agent/issues)。

看板状态列：

1. Inbox / 待确认
2. Backlog
3. To Do
4. In Progress
5. In Review
6. Blocked
7. Done

建议添加字段：负责人、截止时间、阶段、优先级、工作流、风险等级。

所有任务应满足：

- 有明确负责人（当前默认 @Yuting-ing）；
- 有截止时间；
- 有可验证的交付物和验收标准；
- 关联一个里程碑或阶段标签；
- 存在阻塞时添加 `status:blocked` 标签并写明阻塞原因。

## 4. Issue、标签和里程碑

使用 `.github/ISSUE_TEMPLATE/` 中的模板创建任务、待确认问题、风险和决策记录。

- 阶段标签：`stage:1` ～ `stage:6`
- 类型标签：`type:requirement`、`type:data`、`type:architecture`、`type:implementation`、`type:test`、`type:doc`
- 优先级：`priority:P0`、`priority:P1`、`priority:P2`
- 状态：`status:blocked`
- 治理：`risk`、`question`、`decision`、`needs-review`

里程碑 M1～M6 已建立，日期与项目总体计划一致。已建立初始 Issue：待确认问题 #2～#16、风险 #17～#28、阶段一任务 #29～#35，均指派给 @Yuting-ing 并关联相应里程碑。

## 5. 分支与评审

- 从最新 `main` 创建分支，命名格式见 `CONTRIBUTING.md`。
- 所有更改通过 PR；PR 关联 Issue，并填写验证记录。
- 涉及需求、接口、架构、数据格式和验收指标的变更必须同步更新文档。
- 合并时仅使用 Squash merge，合并后自动删除源分支。

## 6. 冻结与变更

- 阶段一评审通过后创建标签 `stage-1-frozen`，并记录对应提交。
- 冻结后的新增需求不直接纳入首版，先写入变更清单，由项目负责人评审。
- 重要决策形成 ADR，记录在 `docs/06-decisions/`。

## 7. 团队加入后的待办

- [ ] 添加 GitHub Collaborators 并分配最小权限
- [x] 填写角色负责人表（当前默认 @Yuting-ing），更新 `CODEOWNERS`
- [x] 建立仓库内任务看板
- [ ] 创建并配置 GitHub Projects 云端看板（当前凭据需要 project 权限）
- [x] 将待确认问题、风险和阶段一任务转为 Issue，并指定负责人和截止时间
- [ ] 升级仓库方案并在 `main` 上启用分支保护
- [ ] 开启并验证 Secret scanning、Push protection 和 Dependabot（按方案可用功能）
