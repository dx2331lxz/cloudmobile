"""Probe two mount views on Linux with Python 3.12+. Run as an ordinary user, never with sudo."""

from contextlib import ExitStack
import ctypes
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile


ADMIN = 1 << 21


def validate(rows):
    host, parent, first, second = rows
    if (any(len({r[key] for r in rows}) != 4 for key in ("pid", "mnt"))
            or len({r["pidns"] for r in rows}) != 1
            or parent["user"] == host["user"]
            or any(r["user"] != parent["user"] for r in (first, second))
            or [r["effective"] for r in rows] != [0, ADMIN, 0, 0]
            or [r["files"] for r in rows] != [[], [], ["one"], ["two"]]):
        raise ValueError("Unexpected identities, capabilities or visibility")


def observe(path):
    def ns(name):
        return Path("/proc/self/ns", name).stat().st_ino

    status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines())
    effective = int(status["CapEff"], 16)
    if int(status["CapPrm"], 16) != effective or any(int(status[k], 16) for k in ("CapAmb", "CapInh")):
        raise ValueError("Unexpected permitted, ambient or inheritable capabilities")
    return dict(pid=os.getpid(), user=ns("user"), mnt=ns("mnt"), pidns=ns("pid"),
                files=sorted(os.listdir(path)), effective=effective)


def checked(result, operation):
    if result:
        code = ctypes.get_errno()
        raise OSError(code, f"{operation}: {os.strerror(code)}")


def mount_marker(path, name):
    # The launcher has already provided a private mount tree in the child user namespace.
    libc = ctypes.CDLL(None, use_errno=True)
    os.unshare(os.CLONE_NEWNS)
    flags = 2 | 4 | 8  # MS_NOSUID | MS_NODEV | MS_NOEXEC
    checked(libc.mount(b"tmpfs", os.fsencode(path), b"tmpfs", ctypes.c_ulong(flags),
                       b"size=64k,mode=0700"), "mount temporary view")
    # Drop effective and permitted capabilities before exercising visibility.
    header = (ctypes.c_uint32 * 2)(0x20080522, 0)  # _LINUX_CAPABILITY_VERSION_3, self
    checked(libc.capset(header, (ctypes.c_uint32 * 6)()), "drop capabilities")
    (path / name).touch(exist_ok=False)


def start_view(stack, path, name):
    control, peer = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    pid = os.fork()
    if pid == 0:
        control.close()
        signal.alarm(8)
        try:
            mount_marker(path, name)
            peer.send(b"ready")
            if peer.recv(16) != b"inspect":
                os._exit(2)
            peer.send(json.dumps(observe(path)).encode())
            os._exit(0 if peer.recv(16) == b"exit" else 2)
        except Exception as error:
            print(f"{name}: {error}", file=sys.stderr, flush=True)
            os._exit(1)
    peer.close()

    def finish():
        control.close()
        if os.waitpid(pid, 0)[1]:
            raise RuntimeError(f"{name} did not exit cleanly")

    stack.callback(finish)
    control.settimeout(5)
    if control.recv(16) != b"ready":
        raise RuntimeError(f"{name} did not mount its view")
    return control


def inner(path, host):
    # Never mount anything unless both namespace identities and single-ID maps are verified.
    parent = observe(path)
    if (os.getuid() or os.getgid() or parent["user"] == host["user"] or parent["mnt"] == host["mnt"]
            or parent["effective"] != ADMIN or parent["files"] or not path.is_dir() or path.is_symlink()):
        raise ValueError("Expected new, bounded user and mount namespaces")
    for key in ("uid", "gid"):
        if host[key] <= 0 or Path(f"/proc/self/{key}_map").read_text().split() != ["0", str(host[key]), "1"]:
            raise ValueError("Expected a single non-root host identity")
    if any("shared:" in line.split(" - ")[0] for line in Path("/proc/self/mountinfo").read_text().splitlines()):
        raise ValueError("Mount propagation is not private")
    with ExitStack() as stack:
        children = [start_view(stack, path, name) for name in ("one", "two")]
        for child in children:
            child.send(b"inspect")
        reports = [json.loads(child.recv(1024)) for child in children]
        print(json.dumps([observe(path), *reports]), flush=True)
        if sys.stdin.readline() != "exit\n":
            raise RuntimeError("Host verification failed")
        for child in children:
            child.send(b"exit")


def run():
    if os.getuid() == 0 or os.getgid() == 0 or not hasattr(os, "unshare"):
        raise RuntimeError("Use an unprivileged Linux login and Python 3.12+")
    with tempfile.TemporaryDirectory(dir=".", prefix="views-") as temporary:
        path = Path(temporary).resolve()
        before = observe(path)
        if before["effective"] or before["files"]:
            raise ValueError("Expected empty host directory and no capabilities")
        origin = dict(before, uid=os.getuid(), gid=os.getgid())
        command = ["/usr/bin/unshare", "--user", "--map-root-user", "--mount", "--propagation",
                   "private", "--", "/usr/bin/setpriv", "--bounding-set=-all,+sys_admin",
                   "--no-new-privs", "--", sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                   str(path), json.dumps(origin)]
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as child:
            line = child.stdout.readline()
            if not line:
                raise RuntimeError(f"Namespace setup failed, exit={child.wait()}")
            rows = [observe(path), *json.loads(line)]
            validate(rows)
            if rows[0] != before or rows[1]["pid"] != child.pid:
                raise ValueError("Host view or launcher identity changed")
            child.stdin.write("exit\n")
            child.stdin.flush()
            if child.wait(timeout=10) or observe(path) != before:
                raise RuntimeError("Cleanup failed")
            print(json.dumps(rows))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    else:
        inner(Path(sys.argv[1]), json.loads(sys.argv[2]))
