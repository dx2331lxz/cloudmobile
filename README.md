# CloudMobile

CloudMobile 在 x86_64 Linux 上运行 Android 参考环境，通过浏览器操作设备，并记录 ARM64 应用与真机之间的行为差异。

**最近发布的版本为 [v0.0.1](https://github.com/dx2331lxz/cloudmobile/tree/v0.0.1)**　[变更记录](CHANGELOG.md) · [研发路线](docs/roadmap.md) · [项目待办与后续优化](docs/roadmap.md#项目待办与后续优化) · [CI 记录](https://github.com/dx2331lxz/cloudmobile/actions/workflows/ci.yml)

| 入口 | 当前能力 |
|---|---|
| [Android 16 ReDroid](compose.yaml) | 共享 Linux 内核，Web 控制台支持画面、输入和 Shell。部署步骤见下文 |
| [Android 17 预编译环境](prebuilt17/README.md) | KVM 模拟器使用 Google Native Bridge，ARM64 JNI 探针已返回 42 |
| [Android 17 QPR2 Cuttlefish 参考构建](aosp/README.md) | 已锁定 1,086 个项目，完整构建因内存不足暂停 |
| [Android 17 QPR2 独立容器](docs/container17/README.md) | [NAS 离线集成镜像](aosp/container17/desktop/README.md)已从空白数据自动启动至 Launcher3，核验桌面焦点、截屏和原进程。联网、持久化与完整控制台交互待验收 |
| [主机测试](docs/testing/README.md) | C++20 和 Python 公开测试可独立运行，无需设备或应用二进制 |

自研翻译引擎尚未开发。预编译环境和源码基线的构建号及安全补丁存在差异，应用兼容性按具体版本单独报告。

## 开发与验证

先按[开发指南](docs/development/README.md)准备 Python 3.11 或 3.12、JDK 17 或更新版本、CMake、Ninja、Clang、LLD 与检查工具，再在仓库根目录执行以下命令。

```bash
python3 -m venv build/venv
build/venv/bin/python -m pip install -r tools/requirements-test.txt
build/venv/bin/python tools/check.py --lint
```

首次构建会获取并校验 GoogleTest。公开模式下，基础检查应通过 318 项（316 项 Python、2 项 C++），另有 3 项因缺少私有输入而跳过。指定已核实的 r2 网络管理源码后，另跑 11 项 JVM 差分。完整模式与设备验收请查看[测试矩阵](docs/testing/README.md)。

开发前请阅读[模块边界](docs/architecture/README.md)、[技术决策](docs/adr/README.md)、[贡献流程](CONTRIBUTING.md)和 [AI 协作约定](AGENTS.md)。项目尚未指定统一的开源许可证。第三方依赖与系统镜像保留各自的许可条件。

接手任务时按[协作流程](docs/development/agent-workflow.md)核对权限和测试范围，使用[交接模板](docs/development/handoff.md)保留阻塞记录。可用 `build/venv/bin/python tools/knowledge.py 关键词` 搜索[知识索引](docs/knowledge/README.md)。

## Android 16 对照环境

在 AMD64 Linux 上通过 Docker 启动 Android 16 x86_64 ReDroid 和 Web 控制台。Native Bridge 加载应用的 ARM64 原生库。默认分辨率 720×1280、320 dpi，使用软件渲染。

### 部署前必读

- 控制台支持截图、点击、滑动、按键和 Android Shell，**没有登录认证**。默认只监听 `127.0.0.1:8800`。请勿将控制台或 ADB 直接暴露到公网。ADB 仅在 Docker 内部网络使用 `android:5555`。
- Android 容器需要特权模式。请在可信的 Linux 主机上运行，并核实镜像与覆盖包来源。
- 仓库不包含 Google Native Bridge 二进制文件、预构建镜像或应用 APK。Compose 不会自动拉取 Android 镜像。没有本地镜像时，须自行准备有权使用的匹配覆盖包，放在 `nativebridge/nativebridge-overlay.tar.gz`。

### 构建与启动

需要 x86_64 Linux、Docker Compose、支持 Binder 和共享内存的内核。使用已验证的本地镜像 `cloudmobile/redroid-nativebridge:android16-api36-r07`，或用匹配的私有覆盖包构建。ReDroid 构建号为 `BP2A.250605.031.A3`（SDK 36.0）。覆盖包取自 Google APIs x86_64 `x86_64-36_r07.zip`（SHA-1 `c6bf44bdcd885bb902b4ba752d111a073ad7a817`），包含 `libnb.so`、`libndk_translation.so`、代理库、ARM64 运行库和链接器配置。r07 是来源镜像的修订号，不是翻译库的独立版本号。

测试宿主机没有 `/dev/ashmem`，其 memfd 也不支持旧版 `ASHMEM_GET_SIZE` ioctl。原版 Android 16 在该机上会因图形缓冲区分配失败而反复重启 SurfaceFlinger。`nativebridge/memfd.py` 在构建时校验并修改 system/vendor 中的四份 x86 和 x86_64 `libcutils.so`，保留 memfd 创建、调整大小和封印检查，不再要求旧 ioctl 成功。宿主机内核、翻译库和 APK 均未打补丁。基础镜像变化导致哈希不匹配时构建会中止，需要重新核对兼容性。

```bash
docker volume create cloudmobile-nb-android16-data
docker compose build console
# 仅当本机没有已验证镜像时，在具备覆盖包的情况下执行以下两条命令：
echo 'c2e0f92c9a4b44b3f5f298f26c189e0111563709444911ae313ef82dcfac9b9c  nativebridge/nativebridge-overlay.tar.gz' | sha256sum -c -
docker build --platform linux/amd64 -t cloudmobile/redroid-nativebridge:android16-api36-r07 nativebridge
docker compose up -d --wait --wait-timeout 180
```

`nativebridge/Dockerfile` 支持用 `--build-arg REDROID_BASE=...` 指定兼容的 Android 16 基础镜像。已验证的 `16.0.0-latest` 摘要为 `sha256:d89f520484bd16aac244e9832a150f72a8b9296f0b4439f3667c8181d1f3b77f`。新部署默认监听 `127.0.0.1:8800`；可通过 `.env` 的 `CLOUDMOBILE_BIND`、`CLOUDMOBILE_PORT` 修改监听地址和端口。

Android 数据保存在外部卷 `cloudmobile-nb-android16-data`。升级前先停机备份，切勿让两个容器同时写入同一个数据卷。

### 验收

```bash
docker compose ps
curl -fsS http://127.0.0.1:8800/api/device
docker compose exec -T console adb connect android:5555
docker compose exec -T console adb -s android:5555 shell getprop ro.product.cpu.abilist
docker compose exec -T android /system/bin/sh -c 'grep -m1 libndk_translation.so /proc/$(pidof zygote64)/maps'
```

健康检查要求开机完成、SDK 为 36、主 ABI 为 `x86_64`、64 位 ABI 列表包含 `arm64-v8a` 且 Zygote 已加载翻译库。在控制台打开设置，点击一个二级页面再返回，确认画面和前台页面同步变化。应用兼容性须按具体版本另测；系统健康不代表所有 ARM 应用都能稳定运行。

控制台接口：`GET /api/device`、`GET /api/screenshot?format=png`、`POST /api/tap`、`POST /api/swipe`、`POST /api/keyevent`、`POST /api/shell` 和 `WS /ws/screen`。参数见控制台 `/docs`。

## 2026-12-13 应用复测

沿用升级前的 APK 和应用数据，各做四轮冷启动。两款应用均使用 `arm64-v8a`，进程映射中能看到翻译库和应用 ARM64 库。以下是短时观察，不是长期成功率。未登录、下单或支付。

| 应用 | 实测结果 |
| --- | --- |
| 美团 12.71.202 | 第 1 轮进入首页后自行退出（`EXIT_SELF status=1`）；第 2、3 轮各停留约 7 秒，未退出；第 4 轮点击进入搜索页，约 29 秒时仍在前台。 |
| 淘宝 10.70.10 | 第 1 轮首页停留约 15 秒；第 2 轮可滑动浏览，约 34 秒时仍在前台；第 3、4 轮主进程均发生 `SIGSEGV` 原生崩溃，未能验证搜索。 |

退出原因可用 `dumpsys activity exit-info` 按包名核对，测试间主动执行的 `FORCE STOP` 不计入异常退出。

### 美团启动修复（可选）

后续连续复测中，原版美团 12.71.202 三次冷启动均退出。崩溃记录指向 ARM64 动态库 `libmquic.so` 的 SHA-256 指令（`SIGILL`）。对该库应用[版本限定的兼容补丁](nativebridge/compat/meituan/README.md)后，三次冷启动均在首页保持原进程 60 秒，系统报告启动耗时分别为 909、983、995 毫秒。第三轮继续操作超过 6 分钟，首页滑动、进入搜索和返回正常。提交搜索、点击团购卡片均跳转登录页；取消登录后搜索显示空结果，尚未验证登录后的结果列表、商品详情或交易。

此补丁仅随应用数据保留，不随基础镜像安装。应用更新或重新下载动态库后需要重新核对版本。

后续重启测试中，美团又加载了下载的 `mtwebview` 组件 `13800128`，在 `libmtwebview_plat_support.so` 初始化时报 `Bad JNI_OnLoad`。单独备份移出该版本的下载目录后，美团改为加载系统 `com.android.webview`，两次冷启动各保持首页 60 秒。原有 `libmquic.so` 补丁未变。应用重新下载组件后仍可能复发。

### 淘宝兼容性复测

淘宝 10.70.10 在当前设备仍会闪退。已独立复现并修复 ARM64 EGL 代理缺失的一个 OpenGL 扩展转发，但三次应用复测仍在另一原生线程发生 `SIGSEGV`。主设备已恢复 r07 原库。详见[图形测试、可选补丁及剩余问题](nativebridge/compat/taobao/README.md)。
