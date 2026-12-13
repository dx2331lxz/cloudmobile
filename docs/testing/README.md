# 测试矩阵与验收

[开发指南](../development/README.md)包含工具安装和构建命令。测试结果按运行环境分别报告，不能用主机检查的成功推断应用兼容性。

## 当前分支的主机检查

| 范围 | 公开通过 | 需私有输入 | 覆盖内容 |
|---|---:|---:|---|
| [C++ 主机测试](../../tests/host/) | 2 | 0 | SDK 下载清单格式、组件与缓存唯一性 |
| [控制台](../../tests/test_console.py) | 4 | 0 | 设备状态、分辨率覆盖、跨域与非法输入，模拟 ADB |
| [仓库](../../tests/test_repository.py) | 4 | 0 | 忽略文件、脚本语法、文档路径与 Compose 默认隔离 |
| [知识检索](../../tests/test_knowledge.py) | 7 | 0 | 状态隔离、摘要变更、重复记录与字段、私有来源拦截、路径边界和实际检索 |
| [协作流程](../../tests/test_agent_workflows.py) | 2 | 0 | 技能目录和入口、Issue 表单中的决策等级与测试等级 |
| [AOSP](../../aosp/test_verify.py) | 7 | 0 | 锁定清单、异常导出、启动属性和指纹校验逻辑 |
| [美团](../../nativebridge/compat/meituan/test_sha256.py) | 4 | 2 | 算法、ABI、重定位和输入校验。完整模式增加原库对照、回溯表和补丁产物检查 |
| [淘宝](../../nativebridge/compat/taobao/test_egl.py) | 2 | 1 | 代理查址和输入校验。完整模式增加原库构建校验 |
| **合计** | **32** | **3** | 在相同测试集上重复运行不同编译器时不重复计数 |

### 公开模式

```bash
build/venv/bin/python tools/check.py --lint
```

公开模式忽略两个私有输入环境变量。只有列出的三个可选用例允许跳过。Python 优化模式会关闭现有的 ABI 断言，入口会拒绝这种运行方式。

### 本地完整模式

只使用已授权且已核实来源的文件。示例路径应指向本地已有的原始输入。该命令在本机临时目录构建和测试，不安装补丁。

```bash
MEITUAN_ORIGINAL_LIBRARY="$PWD/results/meituan/input.so" \
EGL_PROXY_ORIGINAL="$PWD/results/taobao-egl/original.so" \
build/venv/bin/python tools/check.py --private --lint
```

完整模式要求两个输入都存在，所有 35 项通过且无跳过。原库与构建产物按模块内的固定摘要检查。私有输入不得上传到 GitHub 或作为公开 CI 的缓存与产物。

## 持续集成与人工验收

[CI](../../.github/workflows/ci.yml)在面向 main 的 PR、main 更新、版本标签和手动触发时运行。三项作业分别覆盖公开检查与 Compose 配置、GCC 调试构建、Clang 的 ASan 和 UBSan 构建。CI 使用 GitHub 托管主机，仅解析 Compose 配置，不拉取 Android 镜像或启动实例。

| 额外范围 | 何时执行 | 通过条件 |
|---|---|---|
| AOSP 参考系统 | 构建清单、工具链或产品变化 | 两个独立工作区完成构建和启动，核对清单、指纹和摘要 |
| 模拟器与 JNI | SDK、运行时或探针变化 | 核对版本和 ABI，记录进程映射及 JNI 结果 |
| 设备与应用 | 部署、控制台或应用兼容性变化 | 分别记录冷启动、原 PID、交互、前台状态、退出原因和对照结果 |
| 性能和稳定性 | 宣称性能改善或候选发布 | 固定负载、设备、样本数和版本，报告耗时分布、资源峰值及异常 |

记录模板建议包含提交、主机架构、工具版本、镜像摘要、测试输入摘要、执行命令、预期和实际结果、通过及跳过数量、已知限制和恢复情况。脱敏摘要可附在 PR，原始证据保存在独立工作区。

真机差分、长期稳定性和自研引擎指标尚未自动化。后续计划见[路线图](../roadmap.md)。
