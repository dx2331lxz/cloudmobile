"""Exercise the pinned r2 resolver, native map initialization and service startup on a host."""

import errno
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from offline_dns import denial_source, verify, verify_sources


HERE = Path(__file__).resolve().parent
MAP_PATHS = ["/sys/fs/bpf/netd_shared/map_netd_" + name + "_map"
             for name in ("configuration", "uid_owner", "data_saver_enabled")]
ERRORS = (errno.ENOENT, errno.EACCES, errno.EPERM)
# r2 targets Linux x86_64. macOS does not define EUNATCH.
FATAL_CONTROLS = (errno.EINVAL, errno.EIO, errno.ENOMEM, errno.EBADF, errno.ENOEXEC,
                  getattr(errno, "EUNATCH", 49), 9999, -errno.ENOENT)


def section(source, start, end="\n}"):
    pos = source.index(start)
    return source[pos:source.index(end, pos) + len(end)] + "\n"


def stage_proxy(root, work):
    bpf = root.parent / "Connectivity/bpf"
    verify(root / "DnsResolver.h", "4295b988d85f8c7bf7821238b2c59b38c0ff2991d30b679957a695de3ffc4317")
    verify(root / "DnsProxyListener.cpp", "3a7956ca3d5162a6a051994f0d058425af3dad4b0a2d2bf0cc3195fec528f261")
    verify(bpf / "dns_helper/DnsHelper.cpp", "214ef2acb9e7e7757d47dc67941b8205e9e46354882cc25af063b01a33a729ed")
    verify(bpf / "dns_helper/DnsBpfHelper.cpp", "abc7143adddbe0cf217aca82f040ec799b32a19a57753006603d8c25cdd70ef0")
    verify(bpf / "progs/netd.h", "0433656599001871518b192ad903dd2844027b026c47ea740932b7db3e58ce7d")
    definitions = re.findall(r"^#define (?:BPF_NETD_PATH|CONFIGURATION_MAP_PATH|UID_OWNER_MAP_PATH|"
                             r"DATA_SAVER_ENABLED_MAP_PATH) .*$", (bpf / "progs/netd.h").read_text(), re.M)
    maps = (bpf / "dns_helper/DnsBpfHelper.cpp").read_text()
    (work / "dns_maps.inc").write_text(
        section(maps, "#define RETURN_IF_RESULT_NOT_OK", "while (0)") +
        "\n".join(definitions) + "\n" + section(maps, "base::Result<void> DnsBpfHelper::init()"))
    (work / "dns_helper.inc").write_text(section(
        (bpf / "dns_helper/DnsHelper.cpp").read_text(), "static android::net::DnsBpfHelper sDnsBpfHelper;"))
    (work / "dns_constructor.inc").write_text(section(
        (root / "DnsProxyListener.cpp").read_text(), "DnsProxyListener::DnsProxyListener()"))


def stage_denials(root, work):
    proxy = denial_source(root)
    stock = (root / "DnsProxyListener.cpp").read_text()
    (work / "dns_constructor.inc").write_text(section(proxy, "static bool cm17DenyQueries"))
    commands = [section(proxy, "static bool sendBE32("), section(proxy, "bool sendCodeAndBe32(")]
    for command in ("GetAddrInfoCmd", "GetHostByNameCmd", "GetHostByAddrCmd",
                    "ResNSendCommand", "GetDnsNetIdCommand"):
        start = f"int DnsProxyListener::{command}::runCommand(SocketClient* cli, int argc, char** argv) {{"
        body = section(proxy, start, "\n    }")[len(start):]
        if not body.startswith("\n    if (cm17DenyQueries) {"):
            raise ValueError(f"{command} can run before the offline check")
        # The host cannot run Android worker threads. Check the entire original
        # body before substituting the sentinel for the normal path.
        original = section(stock, start)
        if section(proxy, start) != start + body.rstrip("\n") + original[len(start):]:
            raise ValueError(f"{command} changed the original command body")
        commands.append(f"inline int {command}(SocketClient* cli) {{" + body + "    return 77;\n}\n")
    (work / "dns_commands.inc").write_text("\n".join(commands))


def run_case(binary, case, index=0, error=0, *, diagnostic=False, subsequent=(), identity="standalone"):
    errors = (error, *subsequent)
    returned = errors[-1]
    args = [binary, str(case), str(index), *map(str, errors)]
    if diagnostic:
        args.append(identity)
    p = subprocess.run(args, cwd=binary.parent, timeout=5, capture_output=True, text=True)
    # In r2 the error macro evaluates the failed expression for the check, log and return.
    opened = MAP_PATHS[:index - 1] + [MAP_PATHS[index - 1]] * 3 if index else MAP_PATHS
    if case == 34:
        if p.returncode or p.stdout != f"{-returned}\n" or p.stderr.splitlines() != opened:
            raise ValueError(f"Native DNS helper did not propagate errno for {index=}, {errors=}")
        return
    expected = {31: ["LISTEN", "PUBLISH", "POOL"], 32: ["LISTEN"], 33: ["LISTEN", "PUBLISH"]}
    if diagnostic and index:
        opened.append(f"ERROR CM17 offline ADnsHelper_init status={-returned}")
    aborted = index and (not diagnostic or returned not in ERRORS or identity != "standalone")
    events = opened + (["ABORT"] if aborted else expected.get(case, []))
    if p.returncode != (86 if aborted else 0) or p.stdout or p.stderr.splitlines() != events:
        raise ValueError(f"Unexpected r2 result for {case=}, {index=}, {errors=}, {identity=}: "
                         f"{p.returncode}, {p.stderr!r}")


def compare(root, work):
    verify_sources(root)
    stage_proxy(root, work)
    # Copy the translation unit to avoid picking up Android-only quoted headers.
    shutil.copyfile(root / "DnsResolver.cpp", work / "DnsResolver.cpp")
    (work / "android-base").mkdir()
    for header in ("DnsResolver.h", "DnsProxyListener.h", "DnsResolverService.h", "DnsTlsDispatcher.h",
                   "PrivateDnsConfiguration.h", "res_debug.h", "util.h", "android-base/strings.h",
                   "android-base/logging.h"):
        (work / header).touch()
    (work / "android-base/format.h").write_text("""
#include <cstdint>
#include <optional>
#include <string>
#include <sys/types.h>
namespace fmt { template<class... Ts> std::string format(Ts...) { return {}; } }
""")
    # Keep the real order and failure checks around the mocked Binder calls.
    service = (root / "DnsResolverService.cpp").read_text()
    start = service.index("binder_status_t DnsResolverService::start()")
    (work / "service_start.inc").write_text(service[start:service.index("\n}", start) + 2])
    name, = (line for line in (root / "DnsResolverService.h").read_text().splitlines()
             if "getServiceName()" in line)
    (work / "service_name.inc").write_text(name + "\n")
    flags = [os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
             "-DCM17_TEST_R2", "-I", work, "-I", root / "include"]
    for test in ("offline_dns_test", "offline_dns_reference"):
        binary = work / test
        subprocess.run([*flags, HERE / f"{test}.cpp", "-o", binary], check=True)
        if test == "offline_dns_test":
            result = subprocess.run([binary], check=True, cwd=work, capture_output=True)
            if result.stdout or result.stderr:
                raise ValueError("Unexpected callback output")
        else:
            for case in range(35):
                run_case(binary, case)
            for index in range(1, 4):
                for error in ERRORS:
                    run_case(binary, 34, index, error)
                    run_case(binary, 31, index, error)
    print("r2: 32 callback combinations, listener and publication failures, 9 native errors and aborts verified")
    stage_denials(root, work)
    binary = work / "offline_dns_diagnostic"
    subprocess.run([*flags, "-DCM17_TEST_DENIAL", HERE / "offline_dns_reference.cpp", "-o", binary], check=True)
    for case in range(34):
        run_case(binary, case, diagnostic=True)
        run_case(binary, case, 1, errno.ENOENT, diagnostic=True)
    for identity in ("missing-marker", "wrong-marker", "wrong-exe", "unreadable-exe", "wrong-uid", "wrong-parent"):
        run_case(binary, 31, diagnostic=True, identity=identity)
        for error in ERRORS:
            run_case(binary, 31, 1, error, diagnostic=True, identity=identity)
    for index in range(1, 4):
        for error in (*ERRORS, *FATAL_CONTROLS):
            run_case(binary, 31, index, error, diagnostic=True)
        # The r2 helper only exposes the third result. Test both directions
        # across the known/unknown error boundary and preserve the stock abort.
        for first, last in ((errno.EIO, errno.ENOENT), (errno.ENOENT, errno.EIO)):
            tail = (errno.EACCES, last)
            stock = work / "offline_dns_reference"
            run_case(stock, 34, index, first, subsequent=tail)
            run_case(stock, 31, index, first, subsequent=tail)
            run_case(binary, 31, index, first, subsequent=tail, diagnostic=True)
    print("diagnostic: 9 native errors, 5 command refusals, write failures and 24 fatal controls verified")
    print("diagnostic: 18 identity aborts, original command bodies and 6 varying errno sequences verified")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        compare(Path(sys.argv[1]).resolve(), Path(temp))
