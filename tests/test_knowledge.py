"""Knowledge retrieval must fail closed on ambiguous or unsupported records."""

import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools import knowledge


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory)
        self.source = self.root / "guide.md"
        self.source.write_text("Original record", encoding="utf-8")
        self.entry = dict(id="CASE-1", topic="Android", status="APPROVED",
                          source="guide.md", scope="Test configuration")

    def check(self, entries):
        knowledge.validate(entries, self.root)

    def test_default_does_not_treat_history_as_current(self):
        entries = [{**self.entry, "id": f"CASE-{i}", "status": status}
                   for i, status in enumerate(["OBSERVED", "HYPOTHESIS", "DISPUTED",
                                                "INVALID", "SUPERSEDED"])]
        self.assertEqual(knowledge.select(entries, "", history=False), [])
        self.assertEqual(knowledge.select(entries + [self.entry], "android", history=True), entries)
        self.assertEqual(knowledge.select([self.entry], "unrelated", history=False), [])

    def test_verified_evidence_must_match(self):
        digest = hashlib.sha256(self.source.read_bytes()).hexdigest()
        fact = dict(self.entry, status="VERIFIED", sha256=digest)
        self.check([fact])
        self.assertEqual(knowledge.select([fact], "CASE-1", history=False), [fact])
        self.source.write_text("Changed record", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.check([fact])

    def test_bad_status_incomplete_records_and_duplicate_ids(self):
        old = dict(self.entry, id="OLD", status="SUPERSEDED", replaced_by="CASE-1")
        self.check([old, self.entry])
        for entries in ([], [self.entry, self.entry], [dict(self.entry, status="DRAFT")],
                        [dict(self.entry, status="VERIFIED")], [dict(self.entry, scope="")],
                        [dict(self.entry, status="SUPERSEDED")],
                        [old, dict(self.entry, status="SUPERSEDED", replaced_by="OLD")],
                        [old, dict(self.entry, replaced_by="OLD")]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                self.check(entries)

    def test_sources_must_resolve_inside_checkout(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "external.md"
            target.write_text("outside")
            (self.root / "link").symlink_to(target)
            (self.root / "draft.private.md").touch()
            (self.root / "alias").symlink_to(self.root / "draft.private.md")
            for path in ("missing.md", "link", "../guide.md", str(self.source),
                         "draft.private.md", "alias"):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    self.check([dict(self.entry, source=path)])

    def test_checkout_index_and_history_are_separate(self):
        def query(*args):
            return subprocess.check_output([sys.executable, "tools/knowledge.py", *args], text=True)

        current = query()
        self.assertIn("APPROVED", current)
        self.assertNotIn("AOSP-OBS-001", current)
        history = query("--history", "AOSP-OBS-001")
        self.assertIn("OBSERVED", history)
        self.assertNotIn("APPROVED", history)
        self.assertNotIn("AOSP-OBS-001", query("AOSP-OBS-001"))
