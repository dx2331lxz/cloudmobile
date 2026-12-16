"""Build a private r2 libservice-connectivity, replacing just the CLAT object."""

from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

import rebuild
from composer_inputs import verify

SERVICE = Path("packages/modules/Connectivity/service")
PREFIX = "com_android_server_connectivity_ClatCoordinator"
SOURCE = SERVICE / "jni" / (PREFIX + ".cpp")
MODULE = rebuild.SOONG / SERVICE / "libservice-connectivity/android_x86_64_shared_apex31"
OBJECT = MODULE / "obj" / SOURCE.with_suffix(".o")
TARGET = MODULE / "unstripped/libservice-connectivity.so"
HEADER = Path(__file__).resolve().with_name("clat_offline.h")


def adapt(original):
    # Keep every stock check, the fatal flag, all other JNI registrations and the
    # entire stock table. The CLI checks the pinned source digest before this step.
    table = original.split("static const JNINativeMethod gMethods[] = {")[1].split("};")[0]
    methods = re.findall(r'"native_(\w+)"', table)
    functions = re.findall(r"\b" + PREFIX + r"_(\w+)\)", table)
    if methods != functions or len(set(methods)) != 11 or len(methods) != 11:
        raise ValueError("Unexpected r2 CLAT registration table")
    entries = "\n".join(f"            cm17::deny(gMethods[{i}], {PREFIX}_{method}),"
                        for i, method in enumerate(methods))
    changes = {
        "namespace android {": '''#include <sys/system_properties.h>
#include "clat_offline.h"

namespace android {

static bool offlineClat() {
    char debug[PROP_VALUE_MAX] = {};
    char offline[PROP_VALUE_MAX] = {};
    char bpf[PROP_VALUE_MAX] = {};
    __system_property_get("ro.debuggable", debug);
    __system_property_get("ro.cm17.offline_system_server", offline);
    __system_property_get("bpf.progs_loaded", bpf);
    return cm17::eligible(getuid(), getgid(), access("/.dockerenv", F_OK) == 0, debug, offline, bpf);
}''',
        "static void verifyClatPerms() {": "static void verifyClatPerms(bool offline) {",
        "    if (fatal) abort();": "    if (cm17::mustAbort(fatal, offline)) abort();",
        "    verifyClatPerms();": '''    const bool offline = offlineClat();
    verifyClatPerms(offline);
    if (offline) {
        const JNINativeMethod disabled[] = {
''' + entries + '''
        };
        static_assert(NELEM(disabled) == NELEM(gMethods));
        const int rc = jniRegisterNativeMethods(env,
                "android/net/connectivity/com/android/server/connectivity/ClatCoordinator",
                disabled, NELEM(disabled));
        if (rc == 0) {
            ALOGW("CM17 offline CLAT unavailable: validation %s, 11 methods disabled",
                  fatal ? "failed" : "passed");
        }
        return rc;
    }''',
    }
    for old, new in changes.items():
        if original.count(old) != 1:
            raise ValueError(f"Unexpected CLAT context {old}")
        original = original.replace(old, new)
    return original


def build(parent):
    verify(SOURCE, "e482c5ba251647eb0556b434382534f660e6d501b29ea3502d12efe443367428")
    verify(OBJECT, "a21720bd4d0f7665280152328a25996078bd5fce12473a91f905dc8ac8e8240d")
    verify(TARGET, "2237675f6629a3ca27f43e0e3545525ad7a1f336129bd4c940f00eb0949d868b")
    response = Path(str(TARGET) + ".rsp")
    verify(response, "97937323538692cabecbd83ee1ec0395b66fc6be0a82b6bf103b15845d719f1f")
    work = Path(tempfile.mkdtemp(prefix="clat-", dir=parent.resolve()))
    if any(c.isspace() for c in str(work)):
        raise ValueError("Use an output directory without spaces")
    src = work / SOURCE.name
    src.write_text(adapt(SOURCE.read_text()))
    shutil.copyfile(HEADER, work / HEADER.name)
    graph = rebuild.OUT / "combined-cloudmobile_x86_64.ninja"
    raw = subprocess.check_output([rebuild.NINJA, "-f", graph, "-t", "commands", "-s",
                                   OBJECT, TARGET], text=True)
    (work / "actions").write_text(raw)
    compile_cmd, link_cmd = [shlex.split(line.removeprefix("PWD=/proc/self/cwd "))
                             for line in raw.splitlines()]
    for cmd, target in ((compile_cmd, OBJECT), (link_cmd, TARGET)):
        if (Path(cmd[0]).name != "clang++" or cmd.count("-o") != 1
                or cmd[cmd.index("-o") + 1] != str(target) or "&&" in cmd):
            raise ValueError(f"Unexpected action for {target}")
        cmd[cmd.index("-o") + 1] = str(work / target.name)
    if compile_cmd[-1] != str(SOURCE) or compile_cmd.count("-MF") != 1 or "@" + str(response) not in link_cmd:
        raise ValueError("Unexpected CLAT source or response file")
    compile_cmd[-1] = str(src)
    compile_cmd[compile_cmd.index("-MF") + 1] = str(work / "clat.d")
    compile_cmd.extend(["-iquote", str(SOURCE.parent)])
    rebuild.relocate_response(link_cmd, work / "link.rsp", {OBJECT: work / OBJECT.name})
    for cmd in (compile_cmd, link_cmd):
        subprocess.run(cmd, check=True)
    print(work / TARGET.name)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
