"""Verify the offline Zygote launch policy on the host, without starting Android."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

DESKTOP = Path(__file__).resolve().parent / "container17/desktop"
STUB = r"""
#include <stdarg.h>
#include <string.h>
#include <stdlib.h>
#include <stdio.h>
#include <sys/prctl.h>
#include <unistd.h>
int prctl(int op, ...) {
    va_list ap;
    va_start(ap, op);
    unsigned long value = va_arg(ap, unsigned long);
    printf("prctl %d %lu\n", op, value);
    for (int i=0; i<3; i++) if (va_arg(ap, unsigned long) != 0) abort();
    va_end(ap);
    return atoi(getenv(op == PR_SET_THP_DISABLE ? "SET" : "GET"));
}
int execv(const char *path, char *const args[]) {
    if (strcmp(path, args[0])) abort();
    for (int i=0; args[i]; i++) puts(args[i]);
    return -1;
}
"""


class ZygotePageTests(unittest.TestCase):
    def test_disable_and_read_back_before_exec(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sys").mkdir()
            (root / "sys/prctl.h").write_text(
                "#define PR_SET_THP_DISABLE 41\n#define PR_GET_THP_DISABLE 42\nint prctl(int, ...);\n")
            (root / "stub.c").write_text(STUB)
            subprocess.run([shutil.which("cc") or "clang", "-I.", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(DESKTOP / "zygote_pages.c"), "stub.c", "-o", "check"], cwd=root, check=True)
            for abi, flags in (("64", ["--start-system-server", "--socket-name=zygote"]),
                               ("32", ["--socket-name=zygote_secondary", "--enable-lazy-preload"])):
                argv = ["/system/bin/app_process" + abi, "-Xzygote", "/system/bin", "--zygote", *flags]
                calls = ["prctl 41 1", "prctl 42 0"]
                for args, write, read, code, expected in (
                        (argv, 0, 1, 4, calls + argv), (argv, -1, 1, 3, calls[:1]),
                        (argv, 0, 0, 3, calls), (argv, 0, -1, 3, calls), (argv, 0, 3, 3, calls),
                        (argv[:-1], 0, 1, 2, []), (argv + ["extra"], 0, 1, 2, []),
                        (["/system/bin/sh", *argv[1:]], 0, 1, 2, []), (argv[:-1] + ["bad"], 0, 1, 2, [])):
                    with self.subTest(args=args, write=write, read=read):
                        result = subprocess.run(["./check", *args], cwd=root, capture_output=True, text=True,
                                                env={"SET": str(write), "GET": str(read)}, timeout=4)
                        self.assertEqual(result.returncode, code, result.stderr)
                        self.assertEqual(result.stdout.splitlines(), expected)
