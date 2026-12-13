# 模块边界与运行方式

CloudMobile 维护两套可独立运行的 Android 参考环境，以及一套脱离设备的主机测试。以下连线只表示已有依赖。虚线表示将来接入前需要单独设计的接口。

```mermaid
flowchart TB
    client[浏览器] -->|HTTP / WebSocket| api[FastAPI 控制台]
    api -->|ADB| a16[Android 16 · ReDroid]
    api -->|ADB| a17[Android 17 · Emulator]
    a16 -->|共享内核| linux[Linux x86_64]
    a17 -->|KVM| linux
    a16 --> bridge[Google Native Bridge]
    a17 --> bridge
    probe[ARM64 JNI 探针] --> a17
    ref[AOSP 固定清单] --> build[独立参考构建]
    build -.-> next[未来的自定义系统镜像]
    next -.-> engine[规划中的自研桥接与翻译模块]
```

每个控制台实例只连接一个 ADB 地址。Android 16 和 17 各有自己的控制台、端口和数据。当前预编译模拟器直接使用 Google 镜像，AOSP 参考构建尚未产出可启动镜像。

## 代码归属

| 位置 | 职责 | 依赖和边界 |
|---|---|---|
| [compose.yaml](../../compose.yaml) | 启动 Android 16 及控制台 | 特权 Android 容器使用固定外部卷。重复部署前需显式更换卷名 |
| [console/](../../console/) | 设备状态、截图、输入和 Shell | HTTP 与 WebSocket 对外，ADB 对内。没有登录功能，只在可信网络使用 |
| [nativebridge/](../../nativebridge/) | Android 16 覆盖包集成、memfd 适配 | 外部提供翻译库。应用兼容实验独立保存，默认镜像不安装实验补丁 |
| [aosp/](../../aosp/) | 锁定源码、同步、构建和开机核验 | 依赖独立 Linux 工作区。仓库只保存清单、脚本和验收逻辑 |
| [prebuilt17/](../../prebuilt17/) | Android 17 模拟器、工具下载清单与 JNI 探针 | 使用专用 SDK 和状态目录。编译探针需要已同步的工具链 |
| [tests/](../../tests/) | 主机契约和跨目录检查 | 读取公开文件，模拟 ADB。模块内部测试就近放置 |
| [tools/](../../tools/) | 开发验证入口、测试依赖 | 不启动 Docker、ADB 或远程任务 |

## 变更如何传播

- 控制台 API 变化要同时更新前端和模拟请求测试，分别核对两套设备的配置。
- Android 镜像变化要同步核对 ABI、完整 SDK、补丁级别、图形后端和桥接库。预编译与源码构建的结果分别归档。
- 第三方组件升级要记录上游来源、版本、校验值、许可证及本地修改。应用库与覆盖包保存在授权的私有环境中。
- 未来翻译模块以独立主机测试作为第一层验收。Android 生命周期、ADB 和镜像装配留在集成层。新增模块时再创建源码与基准测试目录。

## 两种验证方式

[公开主机验证](../testing/README.md)从 Git 检出构建，失败时优先查看 CTest 和 unittest 中的具体用例。涉及设备的变更另外在独立数据目录复现，保留构建指纹、测试输入摘要和退出原因。公开报告只包含脱敏摘要。

架构变化请先查看[技术决策](../adr/README.md)与[研发路线](../roadmap.md)。
