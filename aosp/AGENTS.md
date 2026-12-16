# AOSP 参考构建

遵守[根目录规则](../AGENTS.md)。本目录的常规验证只运行清单、语法和启动属性测试。可单独运行 `python3 aosp/verify.py lock` 和 `python3 -m unittest discover -s aosp -v`。

- 同步、KVM 探测、系统构建及启动均使用指定的隔离工作区。启动耗时任务前核对目标、存储和资源授权，不能因主机测试通过就自行重启构建。
- Android 17 的 Docker 适配按[任务范围](../docs/development/agent-workflow.md#docker-适配的任务授权)执行。已授权的隔离副本可增量构建、调整内部权限并反复分阶段验证，按[台账流程](../docs/container17/progress.md)保留次数和证据。完整构建与完整冷启动分别核对其授权和前置条件。
- 更新锁定清单时按[参考构建说明](README.md)核对来源和导出结果，连同验证器、测试与相关知识记录一起复核。
- 分别记录同步、生成规则、完整编译和开机。出现 OOM 时区分容器限额与主机内存，记录相应日志和尝试次数。
