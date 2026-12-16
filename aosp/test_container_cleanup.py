"""Run the Linux fixtures' exit traps without Docker, root privileges or mounts."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parent / "container17"
SCRIPTS = {
    "test-pack.sh": "container_id",
    "test-binder.sh": "holder",
    "test-binder-ipc.sh": "container",
    "smoke.sh": "container",
}


class ContainerCleanupTests(unittest.TestCase):
    def run_trap(self, name, commands, expected_status):
        source = (HERE / name).read_text()
        start = source.index("work=$(mktemp -d)")
        end = source.index("trap cleanup EXIT", start) + len("trap cleanup EXIT")
        stub = """
            set -euo pipefail
            offline=false
            log=
            mountpoint() { return 1; }
            docker() { echo "$*" >&2; }
            wait() { echo "wait $*" >&2; }
        """
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(PATH=os.environ["PATH"], TMPDIR=tmp, container="external",
                       container_id="external", holder="external", tag="external-image", stream_pid="123")
            result = subprocess.run(["bash", "-c", stub + source[start:end] + "\n" + commands],
                                    cwd=tmp, env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, expected_status, result.stderr)
            self.assertEqual(list(Path(tmp).iterdir()), [])
            return result.stderr.splitlines()

    def test_no_docker_cleanup_before_creation(self):
        for name in SCRIPTS:
            with self.subTest(name=name):
                self.assertEqual(self.run_trap(name, "exit 37", 37), [])
        self.assertEqual(self.run_trap("test-pack.sh", "exit 0", 0), [])

    def test_only_remove_resources_from_this_run(self):
        for name, variable in SCRIPTS.items():
            with self.subTest(name=name):
                # The AIDL comparison and boot diagnostic use a caller-owned image.
                setup = f"{variable}=created\n"
                expected = ["rm -f created"]
                if name in ("test-pack.sh", "test-binder.sh"):
                    setup += "tag=created-image\n"
                    expected.append("image rm created-image")
                self.assertEqual(self.run_trap(name, setup + "exit 0", 0), expected)

    def test_failed_build_and_run_do_not_claim_partial_results(self):
        source = (HERE / "test-pack.sh").read_text()
        start = source.index("    if [[ $1 == --dockerfile ]]")
        end = source.index("    pid=$(docker inspect", start)
        setup = """
            set -- --dockerfile
            cd "$work"
            here=$work
            touch rootfs.tar
            docker() {
                case "$1" in
                    build) return "$build_status" ;;
                    run) echo partial; return 41 ;;
                    image) [[ $2 == rm && $3 == "cloudmobile/pack-test:${work##*/}" ]] && echo owned >&2 ;;
                    *) echo "unexpected $*" >&2 ;;
                esac
            }
        """
        for status, expected in ((40, []), (0, ["owned"])):
            with self.subTest(build_status=status):
                commands = f"build_status={status}\n" + setup + source[start:end]
                self.assertEqual(self.run_trap("test-pack.sh", commands, status or 41), expected)
