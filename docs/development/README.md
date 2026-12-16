# 从全新检出到第一次测试

在 Linux x86_64 或 macOS 上从仓库根目录执行。日常主机检查需要 Git、Bash、Python 3.11 或 3.12、CMake 3.25 以上、Ninja、支持 C++20 的编译器，以及能生成 Android 目标文件的 Clang 和 LLD。首次配置会联网获取测试依赖。无需 Android SDK、设备、Docker 或特权权限。

Android 17 的 [DropBox 对照](../../aosp/test_nas_dropbox.py)使用 JDK 17 或更新版本。可通过 `JAVA_HOME` 指向已安装的 JDK。缺少 JDK 时单独运行这组测试会报告跳过，统一检查会将此视为意外跳过并返回失败。

## 1. 准备工具

Ubuntu 24.04 可使用以下软件包。

```bash
sudo apt-get update
sudo apt-get install git cmake ninja-build python3-venv clang-18 lld-18 clang-format-18 clang-tidy-18 openjdk-17-jdk-headless
export PATH="/usr/lib/llvm-18/bin:$PATH"
export CC=clang-18 CXX=clang++-18
```

macOS 使用已配置的 Command Line Tools 和 Homebrew LLVM。显式选择同一工具链的 C 和 C++ 编译器。默认 Apple Clang 找不到标准头文件时也可采用这组配置。

```bash
brew install cmake ninja llvm lld openjdk@17
export JAVA_HOME="$(brew --prefix openjdk@17)"
export PATH="$(brew --prefix llvm)/bin:$(brew --prefix lld)/bin:$PATH"
export CC="$(brew --prefix llvm)/bin/clang"
export CXX="$(brew --prefix llvm)/bin/clang++"
```

## 2. 运行公开检查

```bash
python3 -m venv build/venv
build/venv/bin/python -m pip install -r tools/requirements-test.txt
build/venv/bin/python -m pip check
build/venv/bin/python tools/check.py --lint
```

[统一入口](../../tools/check.py)依次配置、构建、运行 CTest、执行可选的格式与静态检查，再运行 Python 测试。省略 `--lint` 可在本地快速复测。测试依赖与控制台生产依赖分开安装，构建产物和虚拟环境位于 Git 忽略的 `build/` 下。

## 3. 单独运行原生测试

```bash
cmake --preset debug
cmake --build --preset debug
ctest --preset debug

cmake --preset sanitizers
cmake --build --preset sanitizers
ctest --preset sanitizers
```

切换编译器后执行 `cmake --fresh --preset debug`，另一个预设同理。两个预设使用独立构建目录。GoogleTest 优先使用本地精确匹配的 1.17.0 配置包，缺少时按 [CMakeLists.txt](../../CMakeLists.txt) 的固定 SHA-256 下载并校验源码。离线环境可以在首次配置时设置 `-DFETCHCONTENT_SOURCE_DIR_GOOGLETEST=/path/to/verified/googletest`，使用已核验的同版源码。

## 4. 常见故障

| 现象 | 检查方法 |
|---|---|
| `cstddef` 或 `cstdio` 缺失 | 检查编译器、SDK 与 CMake 缓存。macOS 可使用上面的 Homebrew LLVM 环境，再重新配置 |
| 找不到 `ld.lld` | 检查 `command -v ld.lld` 和 PATH。主机链接器与 Android 交叉编译使用的链接器可能不同 |
| 兼容实验报告原文件或产物摘要不符 | 先比对应用、库与编译器版本，保留校验。详见[美团实验](../../nativebridge/compat/meituan/README.md)和[淘宝实验](../../nativebridge/compat/taobao/README.md) |
| 公开检查出现跳过 | 对照[测试矩阵](../testing/README.md)。完整模式需要两个本地授权输入 |
| CI 通过但设备不可用 | 检查设备自身健康状态、日志和版本。公开 CI 不启动 Android |

设备运行分别参见 [Android 16](../../README.md)、[Android 17 预编译环境](../../prebuilt17/README.md)和 [AOSP 参考构建](../../aosp/README.md)。
