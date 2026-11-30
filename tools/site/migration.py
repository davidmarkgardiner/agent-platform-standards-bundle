"""Check coverage of the frozen work-bundle file inventory."""

from collections import Counter
import json
from pathlib import PurePosixPath
import re


ROW = re.compile(r"^\| `([^`]+)` \| ([^|]+) \| (.+) \|$")
DESTINATION = re.compile(r"^\[[^\]]+\]\(\.\./([^()]+)\)\. ")


def check(root):
    inventory = root / "docs" / "work-bundle-inventory.json"
    table = root / "docs" / "MIGRATION-FROM-WORK-BUNDLE.md"
    names = json.loads(inventory.read_text(encoding="utf-8"))
    if not names or len(names) != len(set(names)):
        raise ValueError("migration inventory must contain unique files")
    rows = Counter()
    for line in table.read_text(encoding="utf-8").splitlines():
        if not (match := ROW.fullmatch(line)):
            continue
        name, disposition, detail = match.groups()
        rows[name] += 1
        if disposition.startswith("Brought in"):
            destination = DESTINATION.match(detail)
            if destination is None:
                raise ValueError(f"migration destination is missing for {name}")
            path = PurePosixPath(destination[1])
            if path.is_absolute() or ".." in path.parts or not (root / path).is_file():
                raise ValueError(f"migration destination does not exist for {name}")
        elif disposition != "Held back" or not detail.strip():
            raise ValueError(f"migration reason is missing for {name}")
    expected = Counter(names)
    if rows != expected:
        missing = sorted((expected - rows).keys())
        extra = sorted((rows - expected).keys())
        raise ValueError(f"migration rows differ from inventory (missing={missing}, extra or duplicated={extra})")
