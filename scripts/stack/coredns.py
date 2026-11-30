#!/usr/bin/env python3
"""Add (or replace) one CoreDNS hosts entry: coredns.py HOST IP [EXTRA_HOST...] < configmap.json > configmap.json (proof
clusters only). Extra hosts (the per-server tool hosts, STACK-14) resolve to the same address."""
import ipaddress
import json
from pathlib import Path
import re
import sys

MARK = "# uk8s-stack-app-host"


def patch(corefile, host, ip, extra=()):
    ipaddress.ip_address(ip)
    for name in (host, *extra):
        if not re.fullmatch(r"[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?", name):
            raise SystemExit("coredns.py: bad host")
    lines = [line for line in corefile.splitlines() if MARK not in line]
    names = " ".join((host, *extra))
    block = [f"    hosts {{ {MARK}", f"      {ip} {names} {MARK}", f"      fallthrough {MARK}", f"    }} {MARK}"]
    for index, line in enumerate(lines):
        if line.strip().startswith(".:53"):
            return "\n".join(lines[:index + 1] + block + lines[index + 1:]) + "\n"
    raise SystemExit("coredns.py: no .:53 server block")


def aks_config(host, extra):
    names = sorted(set((host, *extra)))
    if len("*." + host) > 253:
        raise SystemExit("coredns.py: invalid AKS listener wildcard hostname")
    for value in names:
        if len(value) > 253 or not all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in value.split(".")
        ):
            raise SystemExit("coredns.py: invalid AKS listener hostname")
        if value != host and not value.endswith("." + host):
            raise SystemExit("coredns.py: tool hostname is outside the listener domain")
    target = "uk8s-stack-app.uk8s-stack-app.svc.cluster.local"
    rules = "".join(f"rewrite stop name exact {value} {target} answer auto\n" for value in names)
    return {"apiVersion": "v1", "kind": "ConfigMap",
            "metadata": {"name": "coredns-custom", "namespace": "kube-system"},
            "data": {"uk8s-stack-listener.override": rules}}


def aks_catalog(label, host, catalog):
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,56}[a-z0-9])?", label):
        raise SystemExit("coredns.py: invalid STACK_AKS_ENV_LABEL")
    if not host.startswith(f"uk8s-{label}."):
        raise SystemExit(f"coredns.py: STACK_APP_HOST must start with uk8s-{label}.")
    entries = json.loads(Path(catalog).read_text(encoding="utf-8"))
    return aks_config(host, [f'{entry["server"]}.{host}' for entry in entries.values()])


def main(argv):
    if argv and argv[0] == "--aks-catalog":
        _, label, host, catalog = argv
        json.dump(aks_catalog(label, host, catalog), sys.stdout)
        return 0
    if argv and argv[0] == "--aks-config":
        _, host, *extra = argv
        json.dump(aks_config(host, extra), sys.stdout)
        return 0
    host, ip, *extra = argv
    config = json.load(sys.stdin)
    config["data"]["Corefile"] = patch(config["data"]["Corefile"], host, ip, extra)
    for key in ("resourceVersion", "uid", "creationTimestamp", "managedFields"):
        config["metadata"].pop(key, None)
    json.dump(config, sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
