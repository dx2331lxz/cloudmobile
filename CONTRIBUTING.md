# 贡献指南

从[开发环境](docs/development/README.md)、[系统架构](docs/architecture/README.md)和[测试矩阵](docs/testing/README.md)开始。项目使用单仓库、短期分支和 PR。主分支应始终可以通过公开验证。

按[协作流程](docs/development/agent-workflow.md)分别评定决策等级和测试等级。任务中断时，按[交接模板](docs/development/handoff.md)保留证据、受限操作的累计次数和待确认的权限。主 Agent 在项目看板维护进度，PR 最新提交变化时重新进入审查。

## 从任务到 PR

1. L2、L3 目标明确即可自主开发，无需先建 Issue，可直接在 PR 说明目标、范围和验收条件。需要 Issue 时使用[任务](.github/ISSUE_TEMPLATE/task.yml)或[故障](.github/ISSUE_TEMPLATE/bug.yml)模板，关联目标里程碑。
2. L4 架构、技术路线、重要依赖或跨模块契约变化先讨论并取得负责人确认。涉及模块边界、公共接口、依赖策略或测试环境的决策先补[技术决策记录](docs/adr/README.md)。新增、引用或纠正技术结论时遵循[知识分级与纠错规范](docs/knowledge/README.md)。
3. 从最新 main 创建短期分支。常用前缀包括 `feat/`、`fix/`、`refactor/`、`docs/`、`experiment/`。Codex 使用 `codex/`。
4. 保持每个提交目标单一。故障修复先复现，再补回归用例。不要混入无关格式化、生成文件及个人配置。
5. 执行下列检查，按变更范围补充设备验收。检查暂存内容后推送分支，使用[PR 模板](.github/pull_request_template.md)关联已有 Issue（如有）。
6. 检查最终提交的 CI 结果和差异，安排独立 Agent 审查。向项目负责人报告 PR、提交 SHA、变更、验证、审查结论和风险。所有进入 `main` 的变更都须经负责人对该版本最终确认。若提交变化，重新验证、审查并确认。

```bash
git switch main
git pull --ff-only
git switch -c docs/testing-guide
# 完成修改后，使用有明确路径的 git add 命令暂存文件
build/venv/bin/python tools/check.py --lint
git diff --cached --check
git diff --cached --stat
git diff --cached
```

## 代码与提交

提交标题使用 Conventional Commits，例如 `test(console): cover display overrides`。常见类型有 `feat`、`fix`、`test`、`docs`、`build`、`ci`、`refactor`、`chore`。正文解释原因、限制和迁移影响。

- C++20 使用仓库的 clang-format 和 clang-tidy 配置。给新目标补充构建规则和测试注册。
- Python 用标准库 unittest。跨目录测试放在 `tests/`，模块测试就近放置，并接入 [tools/check.py](tools/check.py)。
- 修改脚本时说明目标系统、权限、输出、资源上限和失败后的恢复路径。使用显式的设备与工作目录。
- 引入第三方组件要记录来源、用途、版本、许可证与校验办法。不要提交 APK、私有库、签名材料、设备数据或原始日志。发现敏感内容时勿将原文贴入公开 Issue。

## 版本和回退

版本采用 `vMAJOR.MINOR.PATCH`。发布前核对 CMake 工程版本、[变更记录](CHANGELOG.md)、[路线图](docs/roadmap.md)和里程碑验收范围。主分支验证通过后，在该提交上创建附注标签，再核对远程标签指向和工作流结果。已发布的标签保留原指向。

代码回退通过单独的还原 PR 进行。部署回退另需核对镜像和数据快照。合并或打标签不会自动部署。
