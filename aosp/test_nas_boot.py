"""Exercise the desktop boot helpers without running Android init or the boot sequence."""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


BOOT = Path(__file__).resolve().parent / "container17/desktop/boot.sh"
# Each pidof observation supplies exit status, stdout and /proc stat field 22.
ORIGINAL = (0, "241", 8101)
ABSENT = (1, "", 0)

STUBS = r"""
state=state
SECONDS=0
sleep() { SECONDS=$((SECONDS + 1)); }
getprop() {
    printf '%s\n' "$*" >> calls
    printf '%s' "$REPLY"
    return "$STATUS"
}
pidof() {
    local status ticks pids id
    printf '%s\n' "$*" >> calls
    # Each command substitution consumes one row from the same input pipe.
    read -r status ticks pids || return 2
    for id in $pids; do
        [ -d "proc/$id" ] || continue
        printf '%s (zygote) S 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 %s 23 24\n' \
            "$id" "$ticks" > "proc/$id/stat"
    done
    if [ -n "$pids" ]; then printf '%s\n' "$pids"; fi
    return "$status"
}
"""


class NasBootTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = BOOT.read_text()
        # Support both single-line and multiline definitions. Never source boot.sh.
        functions = re.findall(r"^(?:prop|remember)\(\) \{(?:[^\n]*\}|\n.*?^\})$",
                               source, re.MULTILINE | re.DOTALL)
        if len(functions) != 2:
            raise AssertionError("Expected prop and remember in boot.sh")
        cls.helpers = "\n".join(functions).replace("/proc/", "./proc/")

    def invoke(self, command, *, samples=(), **env):
        self.assertNotRegex(self.helpers, r"(?<!\.)/(proc|dev|sys)\b")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for directory in ("state", "proc/241", "proc/622", "bin"):
                (root / directory).mkdir(parents=True)
            (root / "bin/awk").symlink_to(shutil.which("awk", path="/usr/bin:/bin"))
            rows = "".join(f"{status} {ticks} {pids}\n" for status, pids, ticks in samples)
            result = subprocess.run(["/bin/bash", "-eu", "-c", STUBS + self.helpers + "\n" + command],
                                    cwd=root, env={"PATH": "./bin", "LC_ALL": "C", **env},
                                    input=rows, text=True, capture_output=True, timeout=3)
            self.assertNotIn(result.returncode, (126, 127), result.stderr)
            record = root / "state/zygote"
            calls = (root / "calls").read_text().splitlines()
            return result, calls, record.read_text() if record.exists() else None

    def test_prop_requires_success_and_exact_value(self):
        # In a condition (as in wait_for), errexit cannot enforce getprop's status.
        for status, reply, expected, accepted in (
            (0, "1", "1", True), (0, "", "", True), (0, "0", "1", False),
            (1, "1", "1", False), (1, "", "", False), (1, "", "1", False), (2, "1", "", False),
        ):
            with self.subTest(status=status, reply=reply, expected=expected):
                result, calls, _ = self.invoke(
                    'if prop sys.boot_completed "$EXPECTED"; then exit 0; else exit 1; fi',
                    STATUS=str(status), REPLY=reply, EXPECTED=expected)
                self.assertEqual(calls, ["sys.boot_completed"])
                self.assertEqual(result.returncode, 0 if accepted else 1, result.stderr)

    def check_remember(self, *samples, expected=None):
        result, calls, record = self.invoke("remember zygote 45", samples=samples)
        if expected is not None:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(record, expected + "\n")
        else:
            self.assertGreater(result.returncode, 0, result.stdout)
            self.assertIsNone(record, "Unconfirmed identity was published")
        self.assertEqual(calls, ["zygote"] * len(samples))

    def test_remember_confirms_first_success_with_or_without_initial_miss(self):
        with self.subTest(initial="present"):
            self.check_remember(ORIGINAL, ORIGINAL, expected="241:8101")
        with self.subTest(initial="absent"):
            found = (0, "622", 9275)
            self.check_remember(ABSENT, found, found, expected="622:9275")

    def test_remember_rejects_invalid_first_lookup_without_retry(self):
        for first in ((0, "241 622", 8101), (1, "241", 8101), (2, "", 0), (0, "", 0), (0, "0", 0)):
            with self.subTest(first=first):
                self.check_remember(first)

    def test_remember_never_adopts_a_replacement(self):
        for second in ((0, "622", 8101), (0, "241", 8102), (0, "241 622", 8101),
                       (1, "241", 8101), ABSENT):
            with self.subTest(second=second):
                self.check_remember(ORIGINAL, second)


if __name__ == "__main__":
    unittest.main()
