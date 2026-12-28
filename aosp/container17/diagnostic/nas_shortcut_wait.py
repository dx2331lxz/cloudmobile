"""Stage the pinned r2 shortcut bitmap saver for a blank offline desktop fixture."""

import argparse
from pathlib import Path

try:
    from .nas_alarm import checked_source
except ImportError:
    from nas_alarm import checked_source


SOURCE = "65b37145fafbc109bafda940238ed0eaec841bde5a00babf556473ef900ded65"
PENDING = '    @GuardedBy("mPendingItems")\n    private final Deque<PendingItem> mPendingItems = new LinkedBlockingDeque<>();\n'
WAIT = "    public boolean waitForAllSavesLocked() {\n        final CountDownLatch latch = new CountDownLatch(1);\n"
ENQUEUE = "        synchronized (mPendingItems) {\n            mPendingItems.add(item);\n        }\n"


def edit(text):
    if (any(text.count(anchor) != 1 for anchor in (PENDING, WAIT, ENQUEUE))
            or "mCm17BitmapQueued" in text):
        raise ValueError("Unexpected r2 shortcut bitmap saver")
    field = """
    @GuardedBy("mPendingItems")
    private boolean mCm17BitmapQueued;

    private static boolean isCm17BlankOffline() {
        return android.os.Process.myUid() == android.os.Process.SYSTEM_UID
                && "userdebug".equals(android.os.SystemProperties.get("ro.build.type"))
                && "cloudmobile_x86_64".equals(android.os.SystemProperties.get("ro.product.name"))
                && "1".equals(android.os.SystemProperties.get("ro.init.mnt_ns.count"))
                && "1".equals(android.os.SystemProperties.get("ro.cm17.offline_system_server"))
                && "1".equals(android.os.SystemProperties.get("ro.cm17.blank_ce"));
    }
"""
    fast_path = """        if (!Thread.currentThread().isInterrupted() && isCm17BlankOffline()) {
            synchronized (mPendingItems) {
                // A worker can dequeue a bitmap before writing it. Keep the original barrier
                // after the first enqueue, including when that worker has emptied the queue.
                if (!mCm17BitmapQueued) {
                    return true;
                }
            }
        }
"""
    wait = WAIT.replace("        final CountDownLatch", fast_path + "        final CountDownLatch")
    enqueue = ENQUEUE.replace("            mPendingItems.add(item);\n",
                              "            mPendingItems.add(item);\n            mCm17BitmapQueued = true;\n")
    return text.replace(PENDING, PENDING + field).replace(WAIT, wait).replace(ENQUEUE, enqueue)


def stage(source, work):
    text = edit(checked_source(source, SOURCE))
    work.mkdir(mode=0o700)
    output = work / "ShortcutBitmapSaver.java"
    with output.open("x", encoding="utf-8") as stream:
        stream.write(text)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    print(stage(args.source, args.work))
