# CloudMobile 协作约定

## 开始工作

- 先看 `git status --short --branch`、[项目说明](README.md)、[模块边界](docs/architecture/README.md)和相关[决策](docs/adr/README.md)。保留工作区已有修改。
- 针对当前任务写清验收目标、影响目录和不涉及的范围。路线图是规划，后续里程碑要按用户安排启动。
- 优先使用已有入口和依赖。重要接口、工具链或依赖决策同步更新 ADR。跨模块改动说明对 Android 16 和 17 的各自影响。

## 实施与验证

- 最小化修改范围，修复问题先保留可复现用例。避免为通过测试硬编码结果、放宽摘要或隐藏错误。
- 按[开发指南](docs/development/README.md)准备环境，运行 `build/venv/bin/python tools/check.py --lint`。原生变更再运行 `cmake --preset sanitizers`、`cmake --build --preset sanitizers`、`ctest --preset sanitizers`。
- 测试结果按[矩阵](docs/testing/README.md)分开说明。缺少设备或授权样本时标为未测。文档里的历史结果与本次实测分开写。
- 纯主机任务不操作已部署设备。设备任务使用指定目标和独立数据，先核对恢复路径。避免多个实例共用可写卷。

## 提交与交接

- 采用短期 `codex/` 分支和 Conventional Commits，遵守[贡献流程](CONTRIBUTING.md)。公开前逐项检查暂存文件及完整提交范围，排除私有地址、密钥、应用二进制和原始运行数据。
- 报告关键修改、运行的命令、通过与跳过的测试、未解决的风险。推送、合并、发布和部署按用户授权的范围执行。
