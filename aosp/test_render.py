"""Host-side checks for the offline GLES readback. No device or GPU access."""

import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

from container17.diagnostic.render_check import check_frames, check_device


class RenderTests(unittest.TestCase):
    @staticmethod
    def sample():
        # RGBA values in glReadPixels order. Use a scalar oracle distinct from the row builder.
        data = bytearray()
        for frame in range(2):
            for y in range(13):
                for x in range(23):
                    r = x >= (15 if frame else 7)
                    g = y >= (9 if frame else 5)
                    data.extend((255 * r, 255 * g, 255 * (r ^ g ^ frame), 255))
        return bytes(data)

    def test_exact_two_frames(self):
        data = self.sample()
        self.assertEqual(len(set(check_frames(data))), 2)
        cut = len(data) // 2
        for bad in (data[:-1], data + b"\0", bytes(len(data)), data[:cut] * 2,
                    data[cut:] + data[:cut], data[::-1]):
            with self.assertRaises(ValueError):
                check_frames(bad)
        for index in (0, 3, cut - 1, cut, len(data) - 1):
            changed = bytearray(data)
            changed[index] ^= 1
            with self.assertRaises(ValueError):
                check_frames(changed)

    def test_renderer_and_vulkan_identity_both_required(self):
        sample = ("Vulkan CPU SwiftShader Device (LLVM 16.0.0)\n"
                  "GL renderer ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device), SwiftShader driver)\n"
                  "readback pid=142\n")
        self.assertEqual(check_device(sample), 142)
        for bad in ("", sample.replace("CPU", "GPU"), sample.replace("SwiftShader", "GPU", 1),
                    sample.replace("ANGLE", "Hardware"), sample.replace("Vulkan 1", "OpenGL 1"),
                    sample.replace("142", "0"), sample * 2):
            with self.assertRaises(ValueError):
                check_device(bad)

    def test_probe_dispatch_before_and_after_boot(self):
        source = (Path(__file__).parent / "container17/diagnostic/render_probe.cpp").read_text()
        entry = source[source.index("int main(int argc, char** argv) {"):]
        program = r'''
#include <cassert>
#include <cstdio>
#include <map>
#include <set>
#include <string>
#include <string_view>
#ifndef F_OK
#define F_OK 0
#endif
namespace android::base {
std::map<std::string, std::string> props;
std::string GetProperty(const std::string& key, const std::string& fallback) {
    return props.contains(key) ? props.at(key) : fallback;
}
}
namespace fixture {
int uid = 1000, gid = 1000, status;
std::set<std::string> files{"/.dockerenv"};
const char* vkms = nullptr;
std::string calls;
int getuid() { return uid; }
int getgid() { return gid; }
int getpid() { return 142; }
void alarm(unsigned) {}
int access(const char* path, int) { return files.contains(path) ? 0 : -1; }
const char* getenv(std::string_view key) { assert(key == "CM17_VKMS_NODE"); return vkms; }
bool expectedDrm() { return vkms || !files.contains("/dev/dri"); }
int checkComposer() { calls += 'C'; return status; }
int render() { calls += 'D'; return status; }
unsigned eglGetError() { return 0; }
''' + entry.replace("int main(", "int probe(", 1) + r'''
void verify() {
    using android::base::props;
    const std::map<std::string, std::string> ready{
        {"sys.boot_completed", "1"}, {"dev.bootcomplete", "1"}, {"ro.cm17.offline_system_server", "1"},
        {"ro.cm17.blank_ce", "1"}, {"init.svc.bootanim", "stopped"}, {"service.bootanim.exit", "1"}};
    for (std::string mode : {"draw", "composer", "composer-after-boot"}) {
        const bool late = mode == "composer-after-boot";
        const auto target = mode == "draw" ? "D" : "C";
        props = {{"ro.product.name", "cloudmobile_x86_64"}, {"ro.build.type", "userdebug"},
                 {"ro.hardware.egl", "angle"}, {"ro.hardware.vulkan", "pastel"}};
        auto check = [&](std::string_view expected = "", int argc = 2) {
            char name[] = "probe", extra[] = "extra";
            char* argv[] = {name, mode.data(), extra, nullptr};
            argv[argc] = nullptr;
            for (int code : {0, 11, 36, 42}) {
                calls.clear();
                status = code;
                assert(probe(argc, argv) == (expected.empty() ? 2 : code));
                assert(calls == expected);
            }
        };
        if (late) {
            check();
            props.insert(ready.begin(), ready.end());
        }
        check(target);
        check("", 1);
        check("", 3);
        for (auto& [key, value] : props) {
            const auto saved = value;
            for (auto bad : {"", "0", "invalid"}) { value = bad; check(); }
            value = saved;
        }
        uid = 0; check(); uid = 1000;
        gid = 0; check(); gid = 1000;
        files.clear(); check(); files.insert("/.dockerenv");
        for (auto node : {"/dev/kvm", "/dev/fb0", "/dev/graphics", "/dev/dri"}) {
            files.insert(node); check(); files.erase(node);
        }
        vkms = "/dev/dri/card0"; check(late ? "" : target); vkms = nullptr;
        mode.push_back('x'); check(); mode.pop_back();
        if (!late) {
            props["sys.boot_completed"] = "0"; check();
            props["sys.boot_completed"] = "1"; check();
            props.insert(ready.begin(), ready.end()); check();
        }
    }
}
}
int main() { fixture::verify(); }
'''
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "probe"
            subprocess.run([*shlex.split(os.environ.get("CXX", "c++")), "-std=c++20", "-UNDEBUG",
                            "-Wall", "-Wextra", "-Werror", "-x", "c++", "-", "-o", binary],
                           input=program, text=True, check=True)
            result = subprocess.run([binary], cwd=tmp, stderr=subprocess.PIPE, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
