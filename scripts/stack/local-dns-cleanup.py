#!/usr/bin/env python3
"""Revoke previously applied LocalDNS policies in one verified AKS stack scope."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


AGENT_NAMESPACE = re.compile(r"uk8s-[a-z0-9]+(?:-[a-z0-9]+)*")
TOOL_SCOPES = {
    "k8s-mcp": ("uk8s-tools-k8s", "uk8s-k8s-reader-mcp", "uk8s-stack"),
    "gitlab-mcp": ("uk8s-tools-gitlab", "uk8s-gitlab-reader-mcp", "uk8s-stack"),
    "skills": ("uk8s-platform-skills", "uk8s-skills-registry", "uk8s-skills"),
}


def expected(scope, namespace, name):
    """Expected ownership label, endpoint selector and field manager for a policy slot."""
    if scope in TOOL_SCOPES:
        wanted_namespace, workload, manager = TOOL_SCOPES[scope]
        if namespace == wanted_namespace and name == "uk8s-mcp-local-dns":
            return "uk8s-real-tools", {"app.kubernetes.io/name": workload}, manager
    elif name == "uk8s-worker-managed-mesh" and AGENT_NAMESPACE.fullmatch(namespace):
        return "uk8s-agent-stack", {"ate.dev/worker-pool": namespace + "-workers"}, "uk8s-aks-worker-network"
    elif namespace == "uk8s-stack-checks" and name.endswith("-local-dns"):
        agent = name.removesuffix("-local-dns")
        if AGENT_NAMESPACE.fullmatch(agent):
            return "uk8s-agent-stack", {"app.kubernetes.io/name": agent + "-test",
                                         "app.kubernetes.io/part-of": agent}, "uk8s-aks-worker-network"
    return None


def deletions(scope, document):
    if document.get("kind") not in {"List", "CiliumNetworkPolicyList"}:
        raise ValueError("expected a Cilium policy list")
    operations = []
    for item in document["items"]:
        meta = item["metadata"]
        namespace, name = meta["namespace"], meta["name"]
        match = expected(scope, namespace, name)
        if match is None:
            continue
        component, selector, manager = match
        spec = item.get("spec", {})
        owners = {field["manager"] for field in meta.get("managedFields", [])
                  if "f:egress" in field.get("fieldsV1", {}).get("f:spec", {})}
        identity = {field: meta.get(field) for field in ("uid", "resourceVersion")}
        if (item.get("apiVersion", "cilium.io/v2") != "cilium.io/v2"
                or item.get("kind", "CiliumNetworkPolicy") != "CiliumNetworkPolicy"
                or meta.get("labels", {}).get("app.kubernetes.io/part-of") != component
                or set(spec) != {"endpointSelector", "egress"} or item.get("specs")
                or spec["endpointSelector"] != {"matchLabels": selector}
                or owners != {manager} or not all(isinstance(v, str) and v for v in identity.values())):
            raise ValueError(f"cannot verify LocalDNS policy ownership for {namespace}/{name}")
        operations.append((namespace, name, identity))
    return operations


def run(args):
    if args.context.startswith("kind-") or args.context != os.environ.get("STACK_AKS_CONTEXT"):
        raise ValueError("cleanup requires the explicitly selected AKS context")
    preflight = Path(__file__).with_name("aks-preflight.py")
    subprocess.run([sys.executable, "-I", str(preflight), "--context", args.context, "--cluster", args.cluster,
                    "--subscription", os.environ["STACK_AKS_SUBSCRIPTION"],
                    "--resource-group", os.environ["STACK_AKS_RESOURCE_GROUP"],
                    "--revision", os.environ["STACK_AKS_ISTIO_REVISION"], "--require-owner"],
                   check=True, stdout=subprocess.DEVNULL)
    kubectl = ["kubectl", "--context", args.context, "--request-timeout=10s"]
    crd = subprocess.check_output([*kubectl, "get", "crd", "ciliumnetworkpolicies.cilium.io",
                                   "--ignore-not-found", "-o", "name"], text=True)
    if not crd.strip():
        return
    data = json.loads(subprocess.check_output([*kubectl, "get", "ciliumnetworkpolicies.cilium.io", "-A",
                                                "--show-managed-fields=true", "-o", "json"], text=True))
    for namespace, name, preconditions in deletions(args.scope, data):
        endpoint = f"/apis/cilium.io/v2/namespaces/{namespace}/ciliumnetworkpolicies/{name}"
        options = {"apiVersion": "v1", "kind": "DeleteOptions", "preconditions": preconditions}
        subprocess.run([*kubectl, "delete", "--raw", endpoint, "-f", "-"],
                       input=json.dumps(options), text=True, check=True, stdout=subprocess.DEVNULL)
        print(f"removed retired LocalDNS permissions in {namespace}/{name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True)
    parser.add_argument("--cluster", required=True)
    parser.add_argument("--scope", choices=("workers", *TOOL_SCOPES), required=True)
    try:
        run(parser.parse_args())
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"LocalDNS cleanup failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
