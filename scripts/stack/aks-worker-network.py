#!/usr/bin/env python3
"""Render only the managed Istio and LocalDNS egress needed by one catalog worker pool."""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cluster" / "lib"))
from helpers import local_dns_egress


def render(namespace, revision, local_dns=None):
    if not re.fullmatch(r"uk8s-[a-z0-9]+(?:-[a-z0-9]+)*", namespace) or len(namespace) > 55:
        raise ValueError("expected a catalog agent namespace")
    if not re.fullmatch(r"asm-\d+-\d+", revision):
        raise ValueError("expected a managed Istio revision")
    name = "uk8s-worker-managed-mesh"
    labels = {"app.kubernetes.io/part-of": "uk8s-agent-stack"}
    worker = {"matchLabels": {"ate.dev/worker-pool": namespace + "-workers"}}
    metadata = {"name": name, "namespace": namespace, "labels": labels}
    items = [{
        "apiVersion": "networking.k8s.io/v1",
        "kind": "NetworkPolicy",
        "metadata": metadata,
        "spec": {
            "podSelector": worker, "policyTypes": ["Egress"],
            "egress": [{"to": [{
                "namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "aks-istio-system"}},
                "podSelector": {"matchLabels": {"app": "istiod", "istio.io/rev": revision}},
            }], "ports": [{"port": 15012, "protocol": "TCP"}]}],
        },
    }]
    if local_dns is not None:
        egress = local_dns_egress(local_dns)
        items.extend([
            {"apiVersion": "cilium.io/v2", "kind": "CiliumNetworkPolicy", "metadata": metadata,
             "spec": {"endpointSelector": worker, "egress": egress}},
            {"apiVersion": "cilium.io/v2", "kind": "CiliumNetworkPolicy",
             "metadata": {"name": namespace + "-local-dns", "namespace": "uk8s-stack-checks", "labels": labels},
             "spec": {"endpointSelector": {"matchLabels": {
                 "app.kubernetes.io/name": namespace + "-test", "app.kubernetes.io/part-of": namespace,
             }}, "egress": egress}},
        ])
    return {"apiVersion": "v1", "kind": "List", "items": items}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--namespace", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--local-dns", dest="resolvers", metavar="RESOLVER,RESOLVER")
    args = parser.parse_args()
    try:
        print(json.dumps(render(args.namespace, args.revision, args.resolvers)))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
