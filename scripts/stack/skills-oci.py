#!/usr/bin/env python3
"""Verify the exact reviewed skills manifest against a read-only HTTPS OCI registry."""
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPOSITORY = re.compile(r"(?P<host>[a-z0-9-]+(?:\.[a-z0-9-]+)+)/(?P<path>[a-z0-9._-]+(?:/[a-z0-9._-]+)*)")
PIN = re.compile(r"<SKILLS_OCI_REPOSITORY>@(?P<digest>sha256:[0-9a-f]{64})")
MAX_MANIFEST = 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def repository(value):
    match = REPOSITORY.fullmatch(value)
    if not match or any(part in (".", "..") for part in match["path"].split("/")):
        raise ValueError("expected registry.example.com/path without scheme, credentials, tag, or digest")
    if all(re.fullmatch(r"(?:[0-9]+|0x[a-f0-9]+)", label) for label in match["host"].split(".")):
        raise ValueError("external skills registry requires a DNS hostname")
    return match.group("host", "path")


def pins(catalog):
    digests = set()
    for skill in catalog.values():
        match = PIN.fullmatch(skill["source"]["oci"])
        if not match or skill.get("reviewed") is not True:
            raise ValueError("catalog skills must have reviewed SHA-256 pins")
        digests.add(match["digest"])
    if not digests:
        raise ValueError("catalog contains no skills")
    return digests


def verify(repo, catalog, open_request):
    host, path = repository(repo)
    for digest in sorted(pins(catalog)):
        request = Request(f"https://{host}/v2/{path}/manifests/{digest}", headers={
            "Accept": "application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json",
        })
        with open_request(request, timeout=15) as response:
            payload = response.read(MAX_MANIFEST + 1)
        if len(payload) > MAX_MANIFEST or "sha256:" + hashlib.sha256(payload).hexdigest() != digest:
            raise ValueError("registry response did not match the reviewed skills manifest digest")


def main(argv):
    try:
        if len(argv) == 2 and argv[0] == "--validate-repository":
            repository(argv[1])
        elif len(argv) == 2:
            verify(argv[0], json.loads(Path(argv[1]).read_text()), build_opener(NoRedirect()).open)
        else:
            raise ValueError("usage: skills-oci.py REPOSITORY CATALOG | --validate-repository REPOSITORY")
    except (KeyError, OSError, ValueError) as error:
        print(f"skills-oci: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
