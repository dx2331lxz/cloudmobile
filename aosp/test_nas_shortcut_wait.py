"""Verify the source adaptation is confined to the pinned shortcut bitmap wait."""

import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from container17.diagnostic import nas_shortcut_wait


ORIGINAL = """package com.android.server.pm;
class ShortcutBitmapSaver {
    @GuardedBy("mPendingItems")
    private final Deque<PendingItem> mPendingItems = new LinkedBlockingDeque<>();

    public boolean waitForAllSavesLocked() {
        final CountDownLatch latch = new CountDownLatch(1);
        mExecutor.execute(() -> latch.countDown());
        return await(latch);
    }

    public void saveBitmapLocked() {
        final PendingItem item = new PendingItem(shortcut, bytes);
        synchronized (mPendingItems) {
            mPendingItems.add(item);
        }
        mExecutor.execute(mRunnable);
    }
}
"""


class ShortcutWaitTests(unittest.TestCase):
    def test_original_barrier_is_retained_after_the_guard(self):
        candidate = nas_shortcut_wait.edit(ORIGINAL)
        self.assertIn(ORIGINAL[ORIGINAL.index("        final CountDownLatch"):ORIGINAL.index(
            "    public void saveBitmapLocked")], candidate)
        self.assertIn("!Thread.currentThread().isInterrupted()", candidate)
        self.assertIn("if (!mCm17BitmapQueued) {\n                    return true;", candidate)
        self.assertIn("mPendingItems.add(item);\n            mCm17BitmapQueued = true;", candidate)
        self.assertIn("mExecutor.execute(mRunnable);", candidate)
        self.assertNotIn("mPendingItems.isEmpty()", candidate)

    def test_rejects_unknown_edit_boundaries_and_repeat(self):
        candidate = nas_shortcut_wait.edit(ORIGINAL)
        for other in (candidate, ORIGINAL * 2, "", ORIGINAL.replace("add(item)", "push(item)")):
            with self.subTest(other=other[:36]), self.assertRaises(ValueError):
                nas_shortcut_wait.edit(other)

    def test_pin_and_new_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "ShortcutBitmapSaver.java"
            source.write_text(ORIGINAL)
            work = root / "output"
            alias = root / "alias.java"
            alias.symlink_to(source)
            with self.assertRaises(ValueError):
                nas_shortcut_wait.stage(source, work)
            self.assertFalse(work.exists())
            with patch.object(nas_shortcut_wait, "SOURCE", hashlib.sha256(source.read_bytes()).hexdigest()):
                with self.assertRaises(ValueError):
                    nas_shortcut_wait.stage(alias, work)
                output = nas_shortcut_wait.stage(source, work)
                self.assertEqual(output.read_text(), nas_shortcut_wait.edit(ORIGINAL))
                with self.assertRaises(FileExistsError):
                    nas_shortcut_wait.stage(source, work)
            self.assertEqual(source.read_text(), ORIGINAL)
