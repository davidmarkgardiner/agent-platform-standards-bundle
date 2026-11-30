#!/usr/bin/env python3
"""Check the staged CRDs and create only definitions missing from the AKS target."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import yaml


def kubectl(context, *args, body=None):
    result = subprocess.run(
        ["kubectl", "--context", context, *args],
        input=json.dumps(body) if body is not None else None,
        text=True,
        stdout=subprocess.PIPE,
        check=True,
    )
    return json.loads(result.stdout) if result.stdout.strip() else None


def missing_definitions(context, directory):
    missing = []
    seen = set()
    for path in sorted(directory.glob("*.yaml")):
        for definition in yaml.safe_load_all(path.read_text(encoding="utf-8")):
            if definition["kind"] != "CustomResourceDefinition":
                raise ValueError("expected a staged CustomResourceDefinition")
            name = definition["metadata"]["name"]
            if name in seen:
                raise ValueError(f"duplicate staged CRD {name}")
            seen.add(name)
            live = kubectl(context, "get", "crd", name, "--ignore-not-found", "-o", "json")
            if live is None:
                kubectl(context, "create", "--dry-run=server", "-f", "-", "-o", "json", body=definition)
                missing.append(definition)
                continue
            # Ask the API to default the candidate spec and validate stored versions.
            # The replacement is dry-run only. Keep the live definition untouched.
            candidate = {
                **live,
                "spec": definition["spec"],
            }
            checked = kubectl(context, "replace", "--dry-run=server", "-f", "-", "-o", "json", body=candidate)
            if live["spec"] != checked["spec"]:
                raise ValueError(f"existing CRD {name} differs from the staged definition; obtain an explicit CRD migration")
    if not seen:
        raise ValueError("no staged CRDs")
    return missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True)
    parser.add_argument("--create-missing", action="store_true")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        missing = missing_definitions(args.context, args.directory)
        if args.create_missing:
            for definition in missing:
                # A concurrent create fails safely with AlreadyExists.
                kubectl(args.context, "create", "-f", "-", "-o", "json", body=definition)
    except (AttributeError, KeyError, OSError, ValueError, subprocess.CalledProcessError, yaml.YAMLError) as error:
        print(f"AKS CRDs: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
