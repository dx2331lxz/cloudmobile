"""List scoped knowledge references without loading historical prose into the session."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
INDEX = "docs/knowledge/index.yml"
CURRENT = {"APPROVED", "VERIFIED"}
HISTORY = {"OBSERVED", "HYPOTHESIS", "DISPUTED", "INVALID", "SUPERSEDED"}


class IndexLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        self.flatten_mapping(node)
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str):
                raise ValueError("Expected text keys in the knowledge index")
            if key in seen:
                raise ValueError(f"Duplicate key on line {key_node.start_mark.line + 1}")
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def parse_index(text):
    return yaml.load(text, Loader=IndexLoader)


def public_source(root, name):
    # Check the exact path in the index before reading any content. The literal
    # pathspec prevents a record from selecting additional files with a wildcard.
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or path.name.endswith(".private.md"):
        raise ValueError("Invalid knowledge source")
    source = root / path
    args = ["git", "--literal-pathspecs", "ls-files", "-z"]
    tracked = subprocess.check_output([*args, "--stage", "--", name], cwd=root)
    if not tracked.startswith((b"100644 ", b"100755 ")) or not tracked.endswith(
            b" 0\t" + os.fsencode(name) + b"\0"):
        raise ValueError("Knowledge source must be a tracked regular file")
    ignored = subprocess.check_output(
        [*args, "--cached", "--ignored", "--exclude-standard", "--", name], cwd=root)
    if ignored or source.resolve() != source or not source.is_file():
        raise ValueError("Ignored, linked or missing knowledge source")
    return source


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
        source = public_source(root, item["source"])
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
    entries = parse_index(public_source(ROOT, INDEX).read_text(encoding="utf-8"))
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
    except (ValueError, OSError, subprocess.CalledProcessError, yaml.YAMLError) as error:
        sys.exit(str(error))
