"""Relink a separate r2 DNS test library from a trusted, read-only Siso build."""

from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

import offline_dns
import rebuild
from composer_inputs import verify

SRC = offline_dns.RESOLVER / "DnsProxyListener.cpp"
MODULE = rebuild.SOONG / offline_dns.RESOLVER / "libnetd_resolv"
OBJ = MODULE / "android_x86_64_static_cfi_apex31_sabi/obj" / SRC.with_suffix(".o")
SHARED = MODULE / "android_x86_64_shared_cfi_apex31"
LIB = SHARED / "unstripped/libnetd_resolv.so"
RESPONSE = LIB.with_suffix(".so.rsp")
HEADER = Path(__file__).resolve().with_name("dns_denial.h")


def build(parent):
    offline_dns.verify_sources(offline_dns.RESOLVER)
    data = offline_dns.denial_source(offline_dns.RESOLVER)
    verify(SHARED / LIB.name, offline_dns.LIB_SHA256)
    verify(OBJ, "a4410dd1103068b41a32a1b78121c9c7e72163edda02bc9661b014cf1258b0d6")
    verify(LIB, "a4dbc37e28ad4e8ae7c6b17f2694866f5c795e79a8fea7fd2cd61720afabcceb")
    verify(RESPONSE, "fe3c05aac9790fccb9e011b18a0db6621bed5a4bc79a0820d4c2fc0247655f6b")
    if not parent.is_absolute() or any(c.isspace() for c in str(parent.resolve())):
        raise ValueError("Use a dedicated absolute output directory without spaces")
    work = Path(tempfile.mkdtemp(prefix="dns-", dir=parent.resolve()))
    print(work, flush=True)
    (work / SRC.name).write_text(data)
    shutil.copyfile(HEADER, work / HEADER.name)
    graph = rebuild.OUT / "combined-cloudmobile_x86_64.ninja"
    raw = subprocess.check_output([rebuild.NINJA, "-f", graph, "-t", "commands", "-s", OBJ, LIB], text=True)
    (work / "actions").write_text(raw)
    compile_cmd, link_cmd = [shlex.split(line.removeprefix("PWD=/proc/self/cwd "))
                             for line in raw.splitlines()]
    for args, target in ((compile_cmd, OBJ), (link_cmd, LIB)):
        if (Path(args[0]).name != "clang++" or args.count("-o") != 1 or "&&" in args
                or args[args.index("-o") + 1] != str(target)
                or not {"-flto", "-fsanitize=cfi", "-fsanitize-cfi-cross-dso"}.issubset(args)):
            raise ValueError(f"Unexpected r2 action for {target}")
        args[args.index("-o") + 1] = str(work / target.name)
    if (compile_cmd[-1] != str(SRC) or compile_cmd.count("-MF") != 1
            or "@" + str(RESPONSE) not in link_cmd or "-Wl,-soname,libnetd_resolv.so" not in link_cmd):
        raise ValueError("Unexpected r2 source, response file or SONAME")
    compile_cmd[-1] = str(work / SRC.name)
    compile_cmd[compile_cmd.index("-MF") + 1] = str(work / "proxy.d")
    compile_cmd.extend(["-iquote", str(SRC.parent)])
    rebuild.relocate_response(link_cmd, work / "link.rsp", {OBJ: work / OBJ.name})
    for args in (compile_cmd, link_cmd):
        subprocess.run(args, check=True)
    verify(SHARED / LIB.name, offline_dns.LIB_SHA256)
    print(work / LIB.name, flush=True)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
