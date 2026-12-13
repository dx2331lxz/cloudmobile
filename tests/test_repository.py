"""Check the public checkout and deployment defaults without Docker or network access."""

import ast
from pathlib import Path
import re
import subprocess
import unittest

import yaml


def git_paths(*args):
    output = subprocess.check_output(["git", "ls-files", "-z", *args])
    return [Path(name.decode()) for name in output.split(b"\0") if name]


class RepositoryTests(unittest.TestCase):
    def test_private_files_are_excluded(self):
        sentinels = [
            "README.private.md", ".env", "results/test.txt", "prebuilt17/state/disk",
            "prebuilt17/probe/debug.jks", "prebuilt17/probe/test.apk", "test.so",
            "nativebridge/nativebridge-overlay.tar.gz", "build/debug/CMakeCache.txt",
        ]
        for path in sentinels:
            with self.subTest(path=path):
                subprocess.run(["git", "check-ignore", "--no-index", "-q", "--", path], check=True)
        self.assertEqual(git_paths("--cached", "--ignored", "--exclude-standard"), [])

    def test_scripts_parse(self):
        for path in git_paths("--cached", "--others", "--exclude-standard", "--", "*.sh", "*.py"):
            with self.subTest(path=path):
                if path.suffix == ".sh":
                    subprocess.run(["bash", "-n", str(path)], check=True)
                else:
                    ast.parse(path.read_bytes(), filename=str(path))

    def test_document_links_resolve(self):
        for path in git_paths("--cached", "--others", "--exclude-standard", "--", "*.md"):
            for target in re.findall(r"\]\(([^\s)]+)\)", path.read_text(encoding="utf-8")):
                if target.startswith(("https://", "http://", "#", "mailto:")):
                    continue
                with self.subTest(path=path, target=target):
                    destination = (path.parent / target.split("#")[0]).resolve()
                    self.assertTrue(destination.is_relative_to(Path.cwd()))
                    self.assertTrue(destination.exists())

    def test_compose_isolation(self):
        phone = yaml.safe_load(Path("compose.yaml").read_text())
        emulator = yaml.safe_load(Path("prebuilt17/compose.yaml").read_text())
        self.assertNotEqual(phone["name"], emulator["name"])
        self.assertEqual(phone["services"]["console"]["ports"],
                         ["${CLOUDMOBILE_BIND:-127.0.0.1}:${CLOUDMOBILE_PORT:-8800}:8080"])
        self.assertNotIn("ports", phone["services"]["android"])
        self.assertEqual(emulator["services"]["android"]["ports"],
                         ["127.0.0.1:${ANDROID17_PORT:-8817}:8080"])
        self.assertNotIn("ports", emulator["services"]["console"])
        self.assertNotIn(phone["volumes"]["android-data"]["name"], str(emulator))
        self.assertNotIn("android-data:/data", emulator["services"]["android"]["volumes"])
