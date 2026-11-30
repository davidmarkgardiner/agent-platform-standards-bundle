#!/usr/bin/env python3
"""Check that AGENTS.md reaches every rule, canonical skill and template file."""

from collections import deque
from pathlib import Path
import posixpath
import sys
from urllib.parse import unquote, urlsplit

import check_bundle


def markdown_targets(path, record):
    for _, target in check_bundle.link_targets(record.lines):
        parts = urlsplit(target)
        if parts.scheme or parts.netloc or not parts.path or parts.path.startswith("/"):
            continue
        yield posixpath.normpath(posixpath.join(posixpath.dirname(path), unquote(parts.path)))


def missing(root):
    records = {record.path: record for record in check_bundle.walk(root)[1]}
    required = {
        path for path in records if
        (path.startswith("rules/") and path.endswith(".md"))
        or path == "naming/CONVENTION.md"
        or check_bundle.SKILL_PATH.fullmatch(path)
        or path.startswith("templates/")
    }
    pending = deque(["AGENTS.md"])
    reachable = set()
    while pending:
        path = pending.popleft()
        # A directory link can lead to its README. The README must link to the
        # individual templates so a newly added file cannot pass silently.
        if path not in records:
            path = posixpath.join(path, "README.md")
        if path in reachable or path not in records:
            continue
        reachable.add(path)
        if path.endswith(".md"):
            pending.extend(markdown_targets(path, records[path]))
    return sorted(required - reachable)


def main():
    root = Path(__file__).resolve().parents[1]
    absent = missing(root)
    for path in absent:
        print(f"start-here: {path} is unreachable from AGENTS.md", file=sys.stderr)
    if not absent:
        print("start-here: all rules, canonical skills and templates are reachable")
    return bool(absent)


if __name__ == "__main__":
    sys.exit(main())
