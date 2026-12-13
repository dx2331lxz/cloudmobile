# 美团 12.71.202：ARM64 SHA-256 兼容补丁

适用环境：Android 16 ReDroid x86_64、Google APIs 36 r07 Native Bridge。本目录是对单个动态库的可选适配，不是镜像构建的一部分。不修改 APK、签名、系统翻译库或网络配置，不禁用 QUIC。仅在有权修改的测试设备和库文件上使用。

该版本的 `libmquic.so` 在网络线程执行 `sha256su0`（偏移 `0x8724c`）时触发 `SIGILL`。崩溃处理程序退出后，Android 的 `exit-info` 可能只显示 `EXIT_SELF status=1`。后台服务会重启进程，因此验收时要同时核对原进程号和前台 Activity。

`sha256.c` 使用普通 ARMv8-A 整数指令计算 SHA-256，保留原始初始化函数、上下文布局、错误返回值和结束后复用语义。`layout.ld` 固定更新和结束函数的入口。`patch.py` 校验原文件，替换这两个函数范围内的代码及常量，同时更新对应的两条栈回溯记录。它不会改写输入文件。

## 构建和测试

在已经下载该动态库的 Docker 主机上，进入项目根目录。备份和生成文件均留在 Git 忽略的 `results/` 下。不要上传应用库、APK、截图或用户数据。构建也可以在单独的开发机上进行；安装时只需 Python 3、Docker、`install.py` 和本地构建的库。

```bash
mkdir -p results/meituan
docker compose exec -T android /system/bin/cat \
  /data/data/com.sankuai.meituan/files/dynlib/arm64-v8a/libmquic.so \
  > results/meituan/input.so
```

已验证工具链：Clang 和 LLD 23.1.7、Python 3.11、pyelftools 0.33、Unicorn 2.1.4。测试只在开发机模拟执行相关 ARM64 函数，云手机继续使用 Native Bridge。将 `clang` 和 `ld.lld` 放在 PATH 中；macOS 也会查找 Homebrew 的 LLVM 和 LLD。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install pyelftools==0.33 unicorn==2.1.4
dir=nativebridge/compat/meituan
MEITUAN_ORIGINAL_LIBRARY="$PWD/results/meituan/input.so" \
  .venv/bin/python -m unittest discover -s "$dir" -v
.venv/bin/python "$dir/patch.py" results/meituan/input.so results/meituan/patched.so
```

要求六项测试通过且无跳过。对照原始函数和 Python `hashlib` 验证分块计算、填充边界、长度进位、重复使用、空参数、寄存器保护、地址重定位和栈回溯规则。原库或构建产物哈希不同则停止安装，不要通过改白名单强行适配。

## 安装或回滚

在 Docker 主机上执行。安装和回滚都会停止美团，请先结束正在进行的操作。工具校验版本、保留原文件的属主和权限并原子替换；既有备份不会被覆盖。默认容器名为 `cloudmobile-redroid-android-1`，可用 `--container` 指定。

```bash
python3 nativebridge/compat/meituan/install.py install results/meituan/original.so \
  --patched results/meituan/patched.so
```

回滚时执行：

```bash
python3 nativebridge/compat/meituan/install.py restore results/meituan/original.so
```

安装后从控制台重新打开美团。至少三次冷启动，每次观察 60 秒，再测试点击、搜索和滑动。补丁随 Android 数据卷保留；清除数据、重装应用或动态库更新都可能覆盖它。升级后先检查库哈希，不要自动重打补丁。该修复只针对上述崩溃，不保证服务端验证、登录或交易可用。
