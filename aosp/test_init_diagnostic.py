"""Host-only checks for early Android init failure reporting in the service fixture."""

from contextlib import redirect_stderr
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent / "container17"
REPORT = HERE / "diagnostic/init_report.py"
EARLY = b"""<6>init: PropertyInit complete, product cloudmobile_x86_64
<6>init: Using the container mount namespace
<6>init: Container uses Docker cgroup limits and POSIX process groups
<6>init: processing action (SetMmapRndBits) from (<Builtin Action>:0)
<3>init: Unexpected current value of /proc/sys/vm/mmap_rnd_bits, expected 32
<2>init: Unable to set adequate mmap entropy value!
<3>init: Fatal signal 6
"""


class InitDiagnostics(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.log = self.root / "private"
        self.log.touch(mode=0o600)
        self.log.write_bytes(EARLY)
        st = self.log.stat()
        self.identity = f"{st.st_dev}:{st.st_ino}"

    def cleanup_run(self, state="false 0 false", result=1, remove=0, probe=137):
        # Exercise the actual EXIT trap, without the privileged setup, Docker or mounts.
        script = (HERE / "test-keystore.sh").read_text()
        block = script[script.index("cleanup() {"):script.index("trap cleanup EXIT")]
        stub = """
            set -euo pipefail
            here=$1 log=$2 log_identity=$3 state_fixture=$4 result_fixture=$5 remove=$6 probe=$7
            work=$(mktemp -d "$TMPDIR/work.XXXXXXXX")
            container=fake mode=vold-odsign-empty-rc variant=zygote-pair
            joint_display=true pair_power_install=true artd=true joint_netd=true
            mountpoint() { return 1; }
            joint_snapshot() { echo "snapshot=${1:-true}"; }
            composer_log() { echo exec_attempt; }
            allocator_log() { echo exec_attempt; }
            keystore_log() { echo exec_attempt; }
            inside() { echo exec_attempt >&2; return 137; }
            timeout() { echo exec_attempt >&2; return 137; }
            docker() {
                case "$1" in
                    inspect) echo "$state_fixture" ;;
                    rm) echo removed >&2; return "$remove" ;;
                    *) return 99 ;;
                esac
            }
        """
        run = """
            trap cleanup EXIT
            exit "$result_fixture"
        """
        return subprocess.run(["bash", "-c", stub + block + run, "test", str(HERE),
                               str(self.log), self.identity, state, str(result), str(remove), str(probe)],
                              env={**os.environ, "TMPDIR": str(self.root)}, capture_output=True, text=True)

    def test_exit_zero_and_dead_ready_probe_still_fail(self):
        result = self.cleanup_run(result=0)
        self.assertNotEqual(result.returncode, 0)
        output = result.stdout + result.stderr
        self.assertIn("running=false exit=0 oom=false probe=137", output)
        self.assertIn("last=cgroups", output)
        self.assertIn("fatal=mmap_entropy line=6 detail=mmap_rnd_bits", output)
        self.assertIn("removed", output)
        self.assertNotIn("exec_attempt", output)
        self.assertIn("snapshot=false", output)
        self.assertEqual(self.log.read_bytes(), EARLY)

    def test_cleanup_failure_does_not_replace_original_result(self):
        result = self.cleanup_run("false 137 true", result=42, remove=1, probe="untried")
        self.assertEqual(result.returncode, 42)
        output = result.stdout + result.stderr
        self.assertIn("running=false exit=137 oom=true probe=untried", output)
        self.assertIn("cleanup_failed", output)
        self.assertIn("fatal=mmap_entropy", output)
        self.assertNotEqual(self.cleanup_run("true 0 false", result=0, remove=1).returncode, 0)

    def test_live_cleanup_preserves_snapshots_and_unknown_state_fails(self):
        live = self.cleanup_run("true 0 false", result=0, probe=0)
        self.assertEqual(live.returncode, 0, live.stderr)
        self.assertIn("snapshot=true", live.stdout)
        self.assertIn("exec_attempt", live.stdout)
        unknown = self.cleanup_run("bad_private_value", result=0)
        self.assertNotEqual(unknown.returncode, 0)
        self.assertNotIn("bad_private_value", unknown.stdout + unknown.stderr)

    def test_manager_requires_success_and_exact_ready_value(self):
        script = (HERE / "test-keystore.sh").read_text()
        block = script[script.index("manager_ready() {"):script.index("require_empty() {")]
        for value, code, ready in (("true", 0, "yes"), ("true", 137, "no"), ("", 0, "no"),
                                   ("false", 0, "no"), ("trueX", 0, "no"), ("", 124, "no")):
            stub = """
                answer=$1 status=$2
                inside() {
                    [[ $* == 'getprop servicemanager.ready' ]] || return 99
                    echo "$answer"
                    return "$status"
                }
                if manager_ready; then echo "yes $probe"; else echo "no $probe"; fi
            """
            result = subprocess.run(["bash", "-eu", "-c", block + stub, "test", value, str(code)],
                                    text=True, capture_output=True, check=True)
            self.assertEqual(result.stdout.strip(), f"{ready} {code}")

    def report(self):
        return subprocess.run([sys.executable, "-I", "-B", str(REPORT), str(self.log), self.identity],
                              text=True, capture_output=True)

    def test_first_fatal_only_and_no_log_text(self):
        self.log.write_bytes(b"<2>other: injected_token\n<6>init: Verified read-only /proc/sys/vm/mmap_rnd_bits=32\n"
                             b"<3>init: Unexpected current value of /proc/sys/vm/mmap_rnd_compat_bits, expected 16\n"
                             b"<2>init: Unable to set adequate mmap entropy value!\n"
                             b"<2>init: unexpected_secret\n" + EARLY)
        result = self.report()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("last=mmap_rnd_bits fatal=mmap_entropy line=4 detail=mmap_rnd_compat_bits", result.stdout)
        self.assertNotIn("secret", result.stdout)
        self.assertNotIn("injected", result.stdout)
        self.assertNotIn("/proc", result.stdout)

    def test_unrelated_errors_do_not_imply_mmap_failure(self):
        self.log.write_bytes(b"<6>init: prefix <2>init: Unable to set adequate mmap entropy value!\n"
                             b"<2>init: Check failed: CheckContainerEnvironment() Unexpected container environment\n"
                             + EARLY)
        self.assertIn("last=none fatal=environment line=2 detail=none", self.report().stdout)
        self.log.write_bytes(b"<3>init: Unexpected current value of /proc/sys/vm/mmap_rnd_bits, expected 32\n")
        self.assertIn("fatal=none", self.report().stdout)

    def test_missing_truncated_oversized_and_replaced_logs(self):
        for data in (b"", b"bad_token\n", EARLY[:30], b"<6>init: bad_token\x00\n",
                     b"<6>init: " + b"a" * 10000 + b"\n"):
            self.log.write_bytes(data)
            result = self.report()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("evidence=", result.stdout)
            self.assertNotIn("bad_token", result.stdout + result.stderr)
        old = self.log.rename(self.root / "old")
        old.write_bytes(EARLY)
        self.log.symlink_to(old)
        self.assertNotEqual(self.report().returncode, 0)
        self.log.unlink()
        self.log.touch(mode=0o600)
        self.log.write_bytes(EARLY)
        self.assertNotEqual(self.report().returncode, 0)

    def test_mmap_preflight_is_strict_and_read_only(self):
        from container17.diagnostic.init_report import check_entropy
        native, compat = (self.root / name for name in ("mmap_rnd_bits", "mmap_rnd_compat_bits"))
        for path, target in ((native, 32), (compat, 16)):
            native.write_bytes(b"32\n")
            compat.write_bytes(b"16\n")
            self.assertTrue(check_entropy(self.root))
            for data in (f"{target - 1}\n".encode(), f"{target + 1}\n".encode(), b"", b"bad_token",
                         f"{target}\n1\n".encode()):
                path.write_bytes(data)
                with redirect_stderr(StringIO()) as errors:
                    self.assertFalse(check_entropy(self.root))
                self.assertIn(path.name + "=", errors.getvalue())
                self.assertNotIn("bad_token", errors.getvalue())
                self.assertEqual(path.read_bytes(), data)
            path.unlink()
            with redirect_stderr(StringIO()):
                self.assertFalse(check_entropy(self.root))
