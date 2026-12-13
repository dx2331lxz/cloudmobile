# 淘宝 10.70.10 的 ARM64 图形兼容实验

**淘宝仍会发生原生崩溃。此目录只修复一个能独立复现的 EGL 转发问题。** 项目默认镜像和 Compose 不会应用该补丁。它影响加载该代理的所有 ARM64 程序，仅建议在可丢弃的测试容器中使用。

## 复现和结论

2026-12-13 在 Android 16 x86_64 ReDroid、Google APIs 36 r07 翻译库、ANGLE 和 SwiftShader 上复测。淘宝版本号为 871，APK 未修改。冷启动时同时核对前台 Activity、原始主进程的崩溃日志和进程内映射的 `libndk_translation.so`、`libtnet.so`、`libsgmainso-6.8.261102.so`。单看 `am start -W` 会误判。一次启动测试显示首页，但缺少 ARM64 库且有 `UnsatisfiedLinkError`，已排除。

- 系统在 ARM64 和 x86_64 上都声明了 `GL_CHROMIUM_bind_uniform_location`。原版 r07 的 ARM64 `eglGetProcAddress` 无法返回 `glBindUniformLocationCHROMIUM`。纯解释模式下两次在 `libunicorn.so` 的 `rt.raster` 线程出现 `Check failed: gr_context`，随后访问 `0xbbadbeef`。
- 修复只在驱动返回有效函数地址时，为这个名称选择与 `glBindAttribLocation` 相同的参数传递方式。传给翻译器的仍是原来的函数名和驱动返回的地址。独立测试中，ARM64 和 x86_64 都能在位置 7 绑定颜色，读回 RGBA `(255, 0, 255, 255)`，GL 错误码为 0。
- 修复后三次纯解释模式冷启动均再次出现 `SIGSEGV`，线程为 `ubw_thread`，约在启动后 10 秒。来宾栈包含 `libtbreakpad.so` 的信号处理函数和 `libsgmainso-6.8.261102.so`。默认模式下另有 `DaemonThread-6` 的 `SIGSEGV`。崩溃栈不足以确定最初的错误由哪一方产生。仅替换为 Google APIs 36.1 r04 翻译核心、保留 36.0 运行库并复测两种模式，仍然失败。没有修改淘宝的安全组件。

## 构建

在项目根目录运行。需要 Python 3、Clang 和 LLD。源文件与构建结果均校验 SHA-256，输出文件必须尚不存在。构建不会修改设备。请勿提交本地库、APK、截图或崩溃日志。

```sh
set -eu
dir=nativebridge/compat/taobao
out=results/taobao-egl
mkdir -p "$out"
proxy=/system/lib64/libndk_translation_proxy_libEGL.so
docker compose exec -T android cat "$proxy" > "$out/original.so"
EGL_PROXY_ORIGINAL="$out/original.so" python3 -m unittest discover -s "$dir" -v
python3 "$dir/egl.py" "$out/original.so" "$out/fixed.so"
```

## 隔离验证

准备一个使用原版 r07 镜像和独立数据卷的临时容器。在测试容器内提供与该镜像配套的 `/system/bin/ndk_translation_program_runner_binfmt_misc_arm64`。项目默认覆盖包未打包此程序。直接调用它即可，无需修改宿主机的 binfmt 注册。使用 `TEST_CONTAINER` 指定临时容器，以下操作会替换该容器的 EGL 代理。不要与主设备共用 `/data`。

```sh
(
set -eu
: "${TEST_CONTAINER:?Specify the isolated test container}"
dir=nativebridge/compat/taobao
out=results/taobao-egl
proxy=/system/lib64/libndk_translation_proxy_libEGL.so
runner=/system/bin/ndk_translation_program_runner_binfmt_misc_arm64
probe=/data/local/tmp/egl-probe
docker exec "$TEST_CONTAINER" test -x "$runner"
docker exec "$TEST_CONTAINER" cat "$proxy" | cmp - "$out/original.so"
for arch in x86_64 aarch64; do
    libs=/system/lib64
    if [ "$arch" = aarch64 ]; then libs=$libs/arm64; fi
    mkdir -p "$out/$arch"
    for lib in libEGL.so libGLESv2.so libc.so; do
        docker exec "$TEST_CONTAINER" cat "$libs/$lib" > "$out/$arch/$lib"
    done
    clang --target="$arch-linux-android36" -ffreestanding -fno-stack-protector -O2 \
        -Wall -Wextra -Werror -c "$dir/probe.c" -o "$out/$arch/probe.o"
    ld.lld -pie -dynamic-linker /system/bin/linker64 -o "$out/$arch/probe" \
        "$out/$arch/probe.o" -L"$out/$arch" -lEGL -lGLESv2 -lc
    docker cp "$out/$arch/probe" "$TEST_CONTAINER:$probe-$arch"
    docker exec "$TEST_CONTAINER" chmod 755 "$probe-$arch"
done
docker exec "$TEST_CONTAINER" "$probe-x86_64"
status=0
docker exec "$TEST_CONTAINER" "$runner" "$probe-aarch64" "$probe-aarch64" || status=$?
test "$status" = 2
replace_proxy() {
    docker exec -i "$TEST_CONTAINER" sh -ec '
        temp=$(mktemp "$1.XXXXXX")
        cat > "$temp"
        chmod 0644 "$temp"
        mv -f "$temp" "$1"
    ' sh "$proxy" < "$1"
}
trap 'replace_proxy "$out/original.so"' EXIT
replace_proxy "$out/fixed.so"
docker exec "$TEST_CONTAINER" "$runner" "$probe-aarch64" "$probe-aarch64"
)
```

测试子 shell 退出时会恢复原代理。若测试容器意外中断，可直接丢弃其可写层。不要从实验容器制作生产镜像。
