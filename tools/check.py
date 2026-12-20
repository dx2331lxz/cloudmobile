"""Run the host checks from a Git checkout. Never open an Android device."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SUITES = ("tests", "aosp", "nativebridge/compat/meituan", "nativebridge/compat/taobao")
PRIVATE_INPUTS = ("MEITUAN_ORIGINAL_LIBRARY", "EGL_PROXY_ORIGINAL")
OPTIONAL = {
    "test_sha256.SHA256Tests.test_original_differential",
    "test_sha256.SHA256Tests.test_unwind_tables",
    "test_egl.TestEgl.test_full_build",
}
OPTIONAL_R2_SOURCE = "setUpClass (test_nas_network_ready_runtime.NasNetworkReadyRuntimeTests)"


def run(*args):
    print("+", *args, flush=True)
    subprocess.run(args, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", action="store_true", help="require both local library inputs")
    parser.add_argument("--lint", action="store_true", help="also run clang-format and clang-tidy")
    args = parser.parse_args()
    if not __debug__:
        parser.error("run without Python optimization to keep the ABI assertions enabled")
    for name in PRIVATE_INPUTS:
        if args.private:
            path = Path(os.environ.get(name, ""))
            if not path.is_file():
                parser.error(f"--private requires {name} to name an existing file")
            os.environ[name] = str(path.resolve())
        else:
            os.environ.pop(name, None)

    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    run("cmake", "--preset", "debug")
    run("cmake", "--build", "--preset", "debug")
    run("ctest", "--preset", "debug")
    if args.lint:
        sources = sorted(str(p) for p in Path("tests/host").rglob("*.cpp"))
        run(os.environ.get("CLANG_FORMAT", "clang-format"), "--dry-run", "--Werror", *sources)
        run(os.environ.get("CLANG_TIDY", "clang-tidy"), "-p", "build/debug", *sources)

    suite = unittest.TestSuite()
    for directory in SUITES:
        tests = unittest.TestLoader().discover(directory)
        if not tests.countTestCases():
            raise SystemExit(f"No tests found in {directory}")
        suite.addTests(tests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    unexpected = {test.id() for test, _ in result.skipped}
    if not args.private:
        unexpected -= OPTIONAL
    if not os.environ.get("CM17_NETWORK_READY_SOURCE"):
        unexpected.discard(OPTIONAL_R2_SOURCE)
    if unexpected:
        raise SystemExit(f"Unexpected skips: {sorted(unexpected)}")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
