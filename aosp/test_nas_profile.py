"""M1-06 / M1-03 offline create arguments, checked without running Docker."""

from pathlib import Path
import subprocess
import sys
import unittest

from container17.diagnostic import nas_profile


SCRIPT = Path(__file__).resolve().parent / "container17" / "diagnostic" / "nas_profile.py"
VALID = ("0-1", "9-10", "12-13", "999-1000")
INVALID = (
    "", "0", "0-", "-1", "0,1", "0–1", "0-1-2", "0-1,2-3",
    "1-1", "2-1", "0-2", "00-1", "01-2", "1-02", "-1-0", "+0-1", "0-+1",
    "１-2", "1-٢", "1_2-13", " 0-1", "0-1 ", "0-\t1", "0-1\n",
    "--help", "0-1 --network=host", "0-1\n--privileged",
)


def run_cli(*args):
    return subprocess.run([sys.executable, "-B", SCRIPT, *args], stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=10)


class NasProfileTests(unittest.TestCase):
    def assert_profile(self, pair, argv, *, desktop=False):
        self.assertIsInstance(argv, list)
        for token in argv:
            self.assertIsInstance(token, str)
        # Compare whole options so reordering is harmless but swapped values and duplicates fail.
        tokens = iter(argv)
        options = [(key,) if key == "--read-only" else (key, next(tokens, None)) for key in tokens]
        self.assertCountEqual(options, [
            ("--pull", "never"),
            ("--network", "none"),
            ("--read-only",),
            ("--pids-limit", "504" if desktop else "512"),
            ("--cpus", "1.95" if desktop else "2"),
            ("--cpuset-cpus", pair),
            ("--memory", "1008m" if desktop else "1g"),
            ("--security-opt", "no-new-privileges"),
            ("--cap-drop", "NET_RAW"),
            ("--cap-drop", "MKNOD"),
            ("--cgroupns", "private"),
            ("--sysctl", "net.unix.max_dgram_qlen=2400"),
            ("--env", "CM17_SECOND_STAGE=1"),
            ("--tmpfs", "/data:nosuid,nodev,size=128m"),
            ("--tmpfs", "/metadata:nosuid,nodev,size=16m"),
            ("--tmpfs", "/mnt:nosuid,nodev,size=16m"),
            ("--tmpfs", "/dev/socket:nosuid,nodev,noexec,mode=0755,size=4m"),
            ("--tmpfs", "/linkerconfig:nosuid,nodev,noexec,mode=0755,size=16m"),
            ("--tmpfs", "/tmp:nosuid,nodev,noexec,mode=0771,uid=2000,gid=2000,size=16m"),
        ])

    def test_exact_create_arguments(self):
        for pair in VALID:
            with self.subTest(pair=pair):
                self.assert_profile(pair, nas_profile.docker_args(pair))

    def test_invalid_pairs_raise_value_error(self):
        for pair in (*INVALID, "0-1\0"):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                nas_profile.docker_args(pair)

    def test_cli_one_argument_per_line(self):
        for pair in VALID:
            with self.subTest(pair=pair):
                result = run_cli(pair)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(result.stdout.endswith(b"\n"))
                self.assert_profile(pair, result.stdout[:-1].decode("ascii").split("\n"))

    def test_cli_rejects_invalid_input_without_partial_output(self):
        for args in [(), ("0-1", "2-3"), ("0-1", "--privileged"), ("--desktop",), ("--desktop", "0-3"),
                     *((pair,) for pair in INVALID)]:
            with self.subTest(args=args):
                result = run_cli(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b"")

    def test_desktop_reserves_capacity_for_the_holder(self):
        result = run_cli("--desktop", "2-3")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_profile("2-3", result.stdout.decode("ascii").splitlines(), desktop=True)
