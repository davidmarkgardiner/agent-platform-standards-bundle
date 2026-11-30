#!/usr/bin/env python3
"""Render the disposable AKS controller sidecar patch and catalog ingress policy."""
import argparse
import json
import re


def deployment_patch(revision):
    if not re.fullmatch(r"asm-\d+-\d+", revision):
        raise ValueError("expected a managed Istio revision")
    return {"spec": {"template": {"metadata": {
        "labels": {"istio.io/rev": revision},
        "annotations": {
            "traffic.sidecar.istio.io/includeInboundPorts": "8083",
            "traffic.sidecar.istio.io/includeOutboundIPRanges": "",
            "proxy.istio.io/config": '{"holdApplicationUntilProxyStarts":true}',
        },
    }}}}


def authorization():
    return {
        "apiVersion": "security.istio.io/v1", "kind": "AuthorizationPolicy",
        "metadata": {"name": "uk8s-catalog-controller-mtls", "namespace": "kagent",
                     "labels": {"app.kubernetes.io/part-of": "uk8s-agent-stack"}},
        "spec": {
            "selector": {"matchLabels": {"app.kubernetes.io/name": "kagent",
                                         "app.kubernetes.io/component": "controller",
                                         "app.kubernetes.io/instance": "substrate"}},
            "action": "DENY",
            "rules": [{"from": [{"source": {"notPrincipals": [
                "cluster.local/ns/uk8s-stack-app/sa/uk8s-stack-app",
            ]}}], "to": [{"operation": {"ports": ["8083"], "paths": ["/agents/uk8s-*"]}}]}],
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("patch", "authorization"))
    parser.add_argument("--revision")
    args = parser.parse_args()
    try:
        print(json.dumps(deployment_patch(args.revision or "") if args.mode == "patch" else authorization()))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
