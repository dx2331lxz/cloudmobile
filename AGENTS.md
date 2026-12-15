# CloudMobile 协作约定

## 接手任务

先核对当前任务、授权和 `git status --short --branch`，保留已有修改。提问先解释，负责人可随时在提出需求、审核技术方向、共同设计和协同编码间切换。路线图不自动启动后续工作。

按需查看[模块边界](docs/architecture/README.md)、[有效决策](docs/adr/README.md)和目标目录内的 AGENTS.md。只加载与当前步骤相关的工作流程。

| 当前步骤 | 仓库内 Skill |
|---|---|
| 梳理需求、分级和选择方案 | [cloudmobile-plan](.agents/skills/cloudmobile-plan/SKILL.md) |
| 按目标实现功能或修复缺陷 | [cloudmobile-develop](.agents/skills/cloudmobile-develop/SKILL.md) |
| 独立审查变更 | [cloudmobile-review](.agents/skills/cloudmobile-review/SKILL.md) |
| 提交 PR、核验审批与交付 | [cloudmobile-deliver](.agents/skills/cloudmobile-deliver/SKILL.md) |
| 中断或恢复任务 | [cloudmobile-handoff](.agents/skills/cloudmobile-handoff/SKILL.md) |

## 行动权限和停止条件

- L1 只读调查和常规验证可自主推进。
- 开发目标明确后，Agent 在目标和约束内自主选择方案、实施和验证，无需先建 Issue 或逐项请示。这包括 L2 实现功能、修复缺陷和补测，也包括 L3 在模块内选择算法、调整内部接口和重构。
- L4 涉及架构、技术路线、重要依赖或跨模块契约变化，先讨论并取得负责人确认。只暂停依赖该决定的工作，已有确认覆盖的内容无需重问。
- L5 生产变更、删除重要数据、改变权限、重写历史、打标签和发布须针对具体动作另获明确授权。不能借其他任务、工具或子 Agent 扩大权限。
- 纯主机任务不访问设备。已授权的排障任务可检查健康、版本、资源及相关截图和脱敏日志。可能接触用户数据时，在采集或读取前确认。原始日志和用户数据不得写入公开任务。
- 设备任务先核实指定目标和恢复路径。实验使用独立测试数据，不让多个实例共用可写数据卷。
- 普通本地调试不限次数。有新的可验证思路就继续，只有无新思路或触及授权边界时才暂停该问题，说明已排除的原因和需要讨论的事项。
- 其他排障按同一问题累计，五次未解决就停止，逐次报告方法、结果和证据，列出备选方案，等待讨论。设备操作和高成本操作即使在本机执行也受此限制。切换 Agent、任务名称、工具、机器或会话不重置次数。具体授权更窄时按授权执行。
- 主 Agent 负责统一沟通、任务状态和验证，按需委派。子 Agent 继承同一授权、停止条件和适用的累计次数。无关工作可以继续。

## 核验项目知识

> 项目文档中的技术结论允许被质疑和重新验证。任何历史结论都必须在其证据和适用范围内使用。发现历史错误时，Agent 有责任主动指出并追踪影响范围。

按[知识规范](docs/knowledge/README.md)核对原始证据、版本与范围。可运行 `build/venv/bin/python tools/knowledge.py 关键词` 定位来源。相同来源的摘要只算一份证据，决策获批不证明技术前提。先报告冲突，暂缓依赖争议结论的判断，追踪下游引用。修改已批准的决策和长期规则前须与负责人确认。

## 验证与交付

- 按[任务分级](docs/development/agent-workflow.md)选择 T1–T4，记录验收证据。修复先复现，避免硬编码、放宽摘要或隐藏失败。运行 `build/venv/bin/python tools/check.py --lint`，原生变更再按[开发指南](docs/development/README.md)运行 sanitizers 预设。
- 采用短期 `codex/` 分支和 Conventional Commits。按[贡献流程](CONTRIBUTING.md)检查公开范围，排除私有地址、密钥、应用二进制和原始运行数据。按[测试矩阵](docs/testing/README.md)区分历史记录、本次实测和未覆盖项。
- 所有进入 `main` 的变更（含文档和配置）均须由独立于实现者的 Agent 审查，并由项目负责人明确确认最终提交 SHA。提交变化，重新验证、审查并确认。不得直接推送到 `main` 或启用自动合并。看板状态和 CI 成功都不能替代本人确认。
