"""Constrain the ordinary r2 ART service and verify first-boot dexopt progress."""

from collections import Counter
from pathlib import Path
import re
import sys


def reduce_caps(data):
    rows = data.splitlines(keepends=True)
    starts = [i for i, row in enumerate(rows) if row.split()[:2] == [b"service", b"artd"]]
    if len(starts) != 1:
        raise ValueError("Expected one artd service")
    start, = starts
    header = [b"service artd /apex/com.android.art/bin/artd", b"interface aidl artd",
              b"disabled", b"oneshot", b"class core", b"user artd", b"group artd"]
    cap = start + len(header)
    if ([r.partition(b"#")[0].strip() for r in rows[start:cap]] != header
            or rows[cap:cap + 1] != [b"    capabilities DAC_OVERRIDE DAC_READ_SEARCH FOWNER CHOWN\n"]):
        raise ValueError("Unexpected r2 artd declaration")
    for row in rows[cap + 1:]:
        words = row.partition(b"#")[0].split()
        if words[:1] in ([b"service"], [b"on"], [b"import"]):
            break
        if words:
            raise ValueError("Extra artd directives")
    rows[cap] = rows[cap].replace(b" DAC_READ_SEARCH", b"")
    return b"".join(rows)


def progress(pid, log):
    """Prove forward progress only. A package can have zero or multiple file/ABI results."""
    main = rf"^\S+\s+\S+\s+{pid}\s+{pid}\s+"
    timing = main + r"[VDI] SystemServerTiming:\s+"
    events = (timing + "UpdatePackagesIfNeeded", main + "I PackageManager: Starting boot dexopt for reason first-boot",
              main + r"I ArtService: Dexopting ([1-9]\d*) packages with reason=first-boot",
              timing + r"UpdatePackagesIfNeeded took to complete: \d+ms", timing + "UpdateMetricsIfNeeded",
              timing + r"UpdateMetricsIfNeeded took to complete: \d+ms", timing + "PerformFstrimIfNeeded")
    if pid <= 1 or "BOOT FAILURE update packages" in log or "FATAL EXCEPTION IN SYSTEM PROCESS" in log:
        raise ValueError("SystemServer update failed")
    found = []
    for event in events:
        matches = list(re.finditer(event + "$", log, re.M))
        if len(matches) != 1 or (found and matches[0].start() <= found[-1].end()):
            raise ValueError(f"Missing, duplicate or out-of-order event {event}")
        found.append(matches[0])
    batch = log[found[2].end():found[3].start()]
    prefix = rf"^\S+\s+\S+\s+{pid}\s+\d+\s+"
    results = re.findall(prefix + r"I ArtService: Dexopt result: \[packageName = (\S+)\] "
                         r"DexContainerFileDexoptResult\{.*?\bstatus=([A-Z]+),", batch, re.M)
    counts = Counter(status for _, status in results)
    planned = int(found[2][1])
    represented = len({name for name, _ in results})
    if (planned != represented or set(counts) - {"SKIPPED", "PERFORMED"}
            or batch.count("Dexopt result:") != len(results)):
        raise ValueError(f"Incomplete or failed ART file results {dict(counts)}")
    if re.search(prefix + r"[EF] ArtService:", batch, re.M):
        failures = batch.count("Failed to determine the location of the artifacts")
        raise ValueError(f"ART errors despite {represented} packages and {dict(counts)}, location failures={failures}")
    return planned, represented, dict(counts)


if __name__ == "__main__":
    mode, first, second = sys.argv[1:]
    if mode == "--prepare":
        source, target = Path(first), Path(second)
        if source.is_symlink() or not source.is_file():
            raise ValueError("Expected regular ART init.rc")
        payload = reduce_caps(source.read_bytes())
        with target.open("xb") as out:
            out.write(payload)
        target.chmod(0o644)
    elif mode == "--progress":
        planned, represented, counts = progress(int(first), Path(second).read_text(errors="replace"))
        print(f"First-boot plan={planned} packages_with_file_results={represented} file_results={counts}")
    else:
        raise ValueError("Unknown mode")
