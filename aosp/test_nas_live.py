"""Offline Docker liveness checks after the first confirmed Android 17 desktop."""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


LIVE = Path(__file__).resolve().parent / "container17/desktop/live.sh"
ORIGINAL = {
    "zygote": (201, 8101),
    "zygote64": (223, 8177),
    "system_server": (236, 8240),
    "com.android.systemui": (317, 8461),
    "com.android.launcher3": (401, 8709),
}
PIDS = "sys/fs/cgroup/pids.events"
MEMORY = "sys/fs/cgroup/memory.events"
# J52a saw memory limit events without an OOM or a task limit event.
MEMORY_OK = "low 0\nhigh 0\nmax 1129\noom 0\noom_kill 0\noom_group_kill 0"


def proc_stat(pid, comm, ticks):
    # Number the unused fields so an off-by-one read cannot return starttime (22).
    fields = [str(i) for i in range(1, 53)]
    fields[:3] = str(pid), f"({comm})", "S"
    fields[21] = str(ticks)
    return " ".join(fields)


def boot_snapshot():
    files = {
        "dev/cm17/ready": "",
        "getprop/sys.boot_completed": "1",
        "getprop/init.svc.bootanim": "stopped",
        "getprop/service.bootanim.exit": "1",
        "getprop/init.svc.adbd": "stopped",
        PIDS: "max 0",
        MEMORY: MEMORY_OK,
    }
    for name, (pid, ticks) in ORIGINAL.items():
        files[f"dev/cm17/{name}"] = f"{pid}:{ticks}"
        files[f"pidof/{name}"] = str(pid)
        files[f"proc/{pid}/stat"] = proc_stat(pid, name[:15], ticks)
    return files


class NasLiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Exercise one revision throughout. Relocate only paths, including the exported PATH.
        cls.source = re.sub(r"(?<![\w./])/(dev|proc|sys|system)/", r"./\1/", LIVE.read_text())

    def check_live(self, changes, *, healthy=False):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertNotRegex(self.source, r"(?<!\.)/(dev|proc|sys|system)\b")
            (root / "live.sh").write_text(self.source)
            commands = root / "system/bin"
            commands.mkdir(parents=True)
            for name in ("awk", "cat", "grep"):
                (commands / name).symlink_to(shutil.which(name, path="/usr/bin:/bin"))
            for name in ("getprop", "pidof", "dumpsys"):
                stub = commands / name
                stub.write_text(f'#!/bin/sh\n[ -f "{name}/$*" ] || exit 1\nexec cat "{name}/$*"\n')
                stub.chmod(0o700)
            # A missing reply makes the command fail. An empty reply succeeds.
            for relative, value in (boot_snapshot() | changes).items():
                if value is None:
                    continue
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(value + "\n" if value else "")

            result = subprocess.run(["/bin/sh", "./live.sh"], cwd=root, input="", text=True,
                                    env={"PATH": "./system/bin", "LC_ALL": "C"}, capture_output=True, timeout=8)
            self.assertNotIn(result.returncode, (126, 127), result.stderr)
            if healthy:
                self.assertEqual(result.returncode, 0, result.stderr)
            else:
                self.assertGreater(result.returncode, 0, f"Unexpectedly healthy after changing {list(changes)}")

    def test_liveness_survives_sleep_and_app_switch(self):
        self.check_live({}, healthy=True)
        for power, window in (("Asleep", "NotificationShade"), ("Awake", "com.android.settings/.Settings")):
            with self.subTest(power=power, window=window):
                self.check_live({
                    "dumpsys/power": f"  mWakefulness={power}",
                    "dumpsys/window": f"  mCurrentFocus=Window{{ace1 u0 {window}}}",
                }, healthy=True)

    def test_ready_marker_boot_and_animation_are_required(self):
        for path, value in (("dev/cm17/ready", None), ("getprop/sys.boot_completed", "0"),
                            ("getprop/init.svc.bootanim", "running"), ("getprop/service.bootanim.exit", "0")):
            with self.subTest(path=path):
                self.check_live({path: value})

    def test_adbd_must_be_inactive(self):
        # J52a checked both init's report and the absence of a live daemon.
        with self.subTest(service="never started"):
            self.check_live({"getprop/init.svc.adbd": ""}, healthy=True)
        with self.subTest(service="running"):
            self.check_live({"getprop/init.svc.adbd": "running"})
        with self.subTest(service="getprop failed"):
            self.check_live({"getprop/init.svc.adbd": None})
        with self.subTest(service="stopped", pid=509):
            self.check_live({"pidof/adbd": "509", "proc/509/stat": proc_stat(509, "adbd", 8999)})

    def test_task_limit_oom_and_kill_are_independent(self):
        for value in ("max 1", None):
            with self.subTest(pids=value):
                self.check_live({PIDS: value})
        for event in ("oom", "oom_kill"):
            for value in (f"{event} 1", ""):
                with self.subTest(event=event, value=value):
                    self.check_live({MEMORY: MEMORY_OK.replace(f"{event} 0", value)})

    def test_each_process_must_be_the_original_single_instance(self):
        for name, (pid, ticks) in ORIGINAL.items():
            query = f"pidof/{name}"
            # Give a replacement its own readable stat with the same start ticks.
            replacement = {"proc/509/stat": proc_stat(509, name[:15], ticks)}
            for case, changes in (
                ("absent", {query: None}),
                ("multiple", {query: f"{pid} 509", **replacement}),
                ("changed pid", {query: "509", **replacement}),
                ("reused pid", {f"proc/{pid}/stat": proc_stat(pid, name[:15], ticks + 1)}),
                ("missing original", {f"dev/cm17/{name}": None}),
            ):
                with self.subTest(process=name, case=case):
                    self.check_live(changes)

    def test_stat_handles_parentheses_and_requires_starttime(self):
        pid, ticks = ORIGINAL["system_server"]
        key = f"proc/{pid}/stat"
        self.check_live({key: proc_stat(pid, "sys) worker", ticks)}, healthy=True)
        for value in (None, f"{pid} (system_server) S 1 2"):
            with self.subTest(stat=value):
                self.check_live({key: value})


if __name__ == "__main__":
    unittest.main()
