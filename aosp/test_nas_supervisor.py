"""Run the real foreground wait and cleanup paths against a temporary Docker stub."""

from pathlib import Path
import subprocess
import tempfile
import unittest


RUN = Path(__file__).resolve().parent / "container17/desktop/run.sh"
STUB = r"""
set -Eeuo pipefail
tag=localtest
label=cloudmobile.run=$tag
ct=$(printf 'a%.0s' {1..64})
hold=$(printf 'b%.0s' {1..64})
work=work
mode=--run
ready=yes
root= holder_root= sink=
hostq=2400
mkdir "$work"
touch "$work/kmsg" "$work/stream" "$work/audit" volume
docker() {
    case "$1" in
        wait) echo "$RESULT"; return 0 ;;
        ps)
            case "$*" in
                *name=*holder*) echo "$hold" ;;
                *name=*) echo "$ct" ;;
                *id=*) if [[ $FAIL == still-present ]]; then echo "$ct"; fi ;;
            esac ;;
        inspect)
            echo "$tag"
            if [[ $FAIL == inspect ]]; then return 1; fi ;;
        rm)
            if [[ $3 == "$ct" ]]; then name=android
            elif [[ $3 == "$hold" ]]; then name=holder
            else return 63; fi
            echo "$name" >> actions
            if [[ $FAIL == "$name" ]]; then return 1; fi ;;
        volume)
            case "$2" in
                ls) if [[ -f volume ]]; then echo "$tag-binder"; fi ;;
                rm) echo volume >> actions; rm volume ;;
                *) return 64 ;;
            esac ;;
        *) return 65 ;;
    esac
}
"""


class SupervisorTests(unittest.TestCase):
    def simulate(self, fail="", status="0"):
        source = RUN.read_text()
        cleanup = source[source.index("check_limits() {"):source.index("trap cleanup EXIT")]
        cleanup = cleanup.replace("$(cat /proc/sys/net/unix/max_dgram_qlen)", "2400")
        foreground = source[source.index('    docker wait "$ct"'):].rsplit("\nfi", 1)[0]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            calls = root / "actions"
            calls.touch()
            script = STUB + cleanup + "\ntrap cleanup EXIT\n" + foreground
            result = subprocess.run(["/bin/bash", "-c", script], cwd=root, capture_output=True,
                                    env={"PATH": "/usr/bin:/bin", "FAIL": fail, "RESULT": status},
                                    text=True, timeout=5)
            if fail:
                self.assertIn("Cleanup incomplete", result.stderr)
                for file in ("volume", "work/stream", "work/kmsg", "work/audit"):
                    self.assertTrue((root / file).exists(), file)
            else:
                self.assertFalse((root / "work").exists(), result.stderr)
                self.assertFalse((root / "volume").exists())
            return result.returncode, calls.read_text().splitlines()

    def test_uncertain_removal_preserves_dependencies(self):
        for fault, expected in (("inspect", []), ("android", ["android"]), ("still-present", ["android"]),
                                ("holder", ["android", "holder"])):
            with self.subTest(fault=fault):
                self.assertEqual(self.simulate(fault), (1, expected))

    def test_foreground_propagates_exit_after_ordered_cleanup(self):
        for status in ("0", "37", "137", "255", "", "256", "bad"):
            with self.subTest(status=status):
                expected = int(status) if status.isdecimal() and int(status) < 256 else 1
                self.assertEqual(self.simulate(status=status), (expected, ["android", "holder", "volume"]))
