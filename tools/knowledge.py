"""List scoped knowledge references without loading historical prose into the session."""

import argparse
import hashlib
from pathlib import Path
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "docs/knowledge/index.yml"
CURRENT = {"APPROVED", "VERIFIED"}
HISTORY = {"OBSERVED", "HYPOTHESIS", "DISPUTED", "INVALID", "SUPERSEDED"}


def validate(entries, root):
    if not isinstance(entries, list) or not entries:
        raise ValueError("Expected a nonempty list of knowledge records")
    root = root.resolve()
    ids = set()
    replacements = {}
    for item in entries:
        if not isinstance(item, dict):
            raise ValueError("Expected a mapping for each knowledge record")
        for key in ("id", "status", "topic", "scope", "source"):
            if not isinstance(item.get(key), str) or not item[key].strip():
                raise ValueError(f"Missing {key} in {item.get('id', 'unknown record')}")
        name, status = item["id"], item["status"]
        if name in ids or status not in CURRENT | HISTORY:
            raise ValueError(f"Duplicate identifier or unsupported status: {name} ({status})")
        ids.add(name)
        path = Path(item["source"])
        source = (root / path).resolve()
        if (path.is_absolute() or not source.is_relative_to(root) or not source.is_file()
                or path.name.endswith(".private.md") or source.name.endswith(".private.md")):
            raise ValueError(f"{name}: invalid source path")
        if status == "VERIFIED":
            # Only the indexed file identity can be verified automatically.
            if hashlib.sha256(source.read_bytes()).hexdigest() != item.get("sha256"):
                raise ValueError(f"{name}: source digest missing or changed, review evidence")
        if item["status"] == "SUPERSEDED":
            target = item.get("replaced_by")
            if not isinstance(target, str) or not target:
                raise ValueError(f"{name}: missing replacement")
            replacements[name] = target
        elif "replaced_by" in item:
            raise ValueError(f"{name}: only superseded records can have replacements")

    for start in replacements:
        seen = set()
        name = start
        while name in replacements:
            if name in seen:
                raise ValueError(f"{start}: circular replacement")
            seen.add(name)
            name = replacements[name]
        if name not in ids:
            raise ValueError(f"{start}: unknown replacement {name}")


def select(entries, query, *, history):
    allowed = HISTORY if history else CURRENT
    return [
        item for item in entries
        if item["status"] in allowed
        and any(query.casefold() in item[key].casefold()
                for key in ("id", "topic", "scope", "source"))
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?", default="", help="topic, scope, identifier or source")
    parser.add_argument("--history", action="store_true", help="show historical leads only")
    args = parser.parse_args()
    entries = yaml.safe_load(INDEX.read_text(encoding="utf-8"))
    validate(entries, ROOT)
    if args.history:
        print("历史线索，使用前必须重新核验。")
    matches = select(entries, args.query, history=args.history)
    if not matches:
        print("无匹配记录。")
    for entry in matches:
        print(f"[{entry['status']}] {entry['id']}  {entry['topic']}")
        print(f"  {entry['scope']}  ·  {entry['source']}")
        if entry.get("replaced_by"):
            print(f"  → {entry['replaced_by']}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, yaml.YAMLError) as error:
        sys.exit(str(error))
