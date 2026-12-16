"""Check r2 memory accounting when an isolated NAS does not expose /proc/config.gz."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from container17.diagnostic import build_zygote_runtime as runtime, nas_vmap


GPU = """static jlong android_os_Debug_getGpuTotalUsageKb(JNIEnv* env, jobject clazz) {
    jlong sizeKb = -1;
    uint64_t size;

    if (meminfo::ReadGpuTotalUsageKb(&size)) {
        sizeKb = size;
    }
    return sizeKb;
}"""


class VmapTests(unittest.TestCase):
    def test_gpu_unavailable_keeps_native_read_and_error_value(self):
        original = GPU
        changed = runtime.gpu_memory(original)
        self.assertIn("map_gpuMem_gpu_mem_total_map", changed)
        self.assertIn("errno == ENOENT", changed)
        self.assertIn("return sizeKb;", changed.split("if (meminfo::")[0])
        self.assertTrue(changed.endswith(original[original.index("    if (meminfo::"):]))
        for bad in (original * 2, changed, original.replace("-1", "0"), original.replace("Total", "Private")):
            with self.assertRaises(ValueError):
                runtime.gpu_memory(bad)

    def test_unique_kernel_setting(self):
        on = "CONFIG_VMAP_STACK=y\n"
        off = "# CONFIG_VMAP_STACK is not set\n"
        self.assertEqual(nas_vmap.setting("CONFIG_VMAP_STACK_EXTRA=y\n" + off), "n")
        self.assertEqual(nas_vmap.setting(on), "y")
        for bad in ("", on + off, off * 2, on * 2, "CONFIG_VMAP_STACK=m", on + "CONFIG_VMAP_STACK=x"):
            with self.assertRaises(ValueError):
                nas_vmap.setting(bad)

    def test_missing_config_only_in_offline_system_server(self):
        original = """        const status_t result = android::kernelconfigs::LoadKernelConfigs(&configs);
        CHECK(result == OK) << "Kernel configs could not be fetched. b/151092221";"""
        edited = runtime.vmap_stack(original)
        self.assertTrue(edited.endswith(original.splitlines()[-1]))
        for bad in (original * 2, edited, original.replace("OK", "0")):
            with self.assertRaises(ValueError):
                runtime.vmap_stack(bad)
        code = r'''
#include <cassert>
#include <cerrno>
#include <map>
#include <stdint.h>
#include <string>
using status_t = int;
static int status, uid = 1000;
static bool isolated = true;
static std::map<std::string, std::string> props;
static bool nativeEnabled = false;
namespace android {
namespace kernelconfigs {
int LoadKernelConfigs(std::map<std::string,std::string>* out) {
    if (!status && nativeEnabled) (*out)["CONFIG_VMAP_STACK"] = "y";
    return status;
}
}
namespace base {
std::string GetProperty(const std::string& name, const std::string&) { return props[name]; }
}
}
struct Failure { void operator<<(const char*) { throw 1; } };
#define CHECK(cond) if (!(cond)) Failure()
#define ALOGW(...) ((void)0)
#define getuid() uid
#define F_OK 0
static int mapError = ENOENT;
static int access(const std::string& path, int) {
    if (path == "/.dockerenv") return isolated ? 0 : -1;
    assert(path == "/sys/fs/bpf/map_gpuMem_gpu_mem_total_map");
    errno = mapError;
    return mapError == 0 ? 0 : -1;
}
using jlong = long;
using JNIEnv = void;
using jobject = void*;
static int reads;
namespace meminfo {
bool ReadGpuTotalUsageKb(uint64_t* out) {
    reads++;
    *out = 81;
    return true;
}
}
''' + runtime.gpu_memory(GPU) + r'''
static constexpr int OK = 0;
static bool readStack() {
    enum { CONFIG_UNKNOWN, CONFIG_SET, CONFIG_UNSET } cfg_state = CONFIG_UNKNOWN;
    std::map<std::string, std::string> configs;
''' + edited + r'''
    return configs["CONFIG_VMAP_STACK"] == "y";
}
static bool refused() {
    try { readStack(); } catch (int) { return true; }
    return false;
}
int main() {
    props = {{"ro.cm17.vmap_stack","y"}, {"ro.cm17.offline_system_server","1"},
             {"ro.product.name","cloudmobile_x86_64"}, {"ro.build.type","userdebug"},
             {"ro.debuggable","1"}};
    assert(!readStack());
    nativeEnabled = true;
    props["ro.cm17.vmap_stack"] = "n";
    assert(readStack());
    status = -ENOENT;
    assert(!readStack());
    props["ro.cm17.vmap_stack"] = "y";
    assert(readStack());
    for (auto& [key, value] : props) {
        auto saved = value;
        value = "";
        assert(refused());
        value = "other";
        assert(refused());
        value = saved;
    }
    uid = 10001;
    assert(refused());
    uid = 1000;
    isolated = false;
    assert(refused());
    isolated = true;
    for (auto e : {-EPERM, -EACCES, -EIO, -EINVAL}) {
        status = e;
        assert(refused());
    }
    auto readGpu = [] { return android_os_Debug_getGpuTotalUsageKb(nullptr, nullptr); };
    props["ro.hardware.vulkan"] = "pastel";
    assert(readGpu() == -1 && reads == 0);
    mapError = 0;
    assert(readGpu() == 81 && reads == 1);
    mapError = EACCES;
    assert(readGpu() == 81 && reads == 2);
    mapError = ENOENT;
    uid = 10001;
    assert(readGpu() == 81 && reads == 3);
    uid = 1000;
    props["ro.hardware.vulkan"] = "other";
    assert(readGpu() == 81 && reads == 4);
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "vmap"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Werror",
                            "-x", "c++", "-", "-o", exe], text=True, input=code, check=True)
            subprocess.run([exe], check=True)
