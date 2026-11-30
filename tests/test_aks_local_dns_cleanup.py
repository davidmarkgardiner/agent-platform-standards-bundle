"""Exercise retirement of owned AKS LocalDNS grants without a cluster."""
import argparse
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout


CLEANUP = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/stack/local-dns-cleanup.py"))
SUBPROCESS = CLEANUP["subprocess"]
ENV = {
    "STACK_AKS_CONTEXT": "aks-example", "STACK_AKS_SUBSCRIPTION": "example",
    "STACK_AKS_RESOURCE_GROUP": "example", "STACK_AKS_ISTIO_REVISION": "asm-1-31",
}


def policy(namespace, name, labels, component, manager):
    return {
        "metadata": {
            "namespace": namespace, "name": name, "labels": {"app.kubernetes.io/part-of": component},
            "uid": "policy-" + namespace + "-" + name, "resourceVersion": "2",
            "managedFields": [{"manager": manager, "fieldsV1": {"f:spec": {"f:egress": {}}}}],
        },
        "spec": {"endpointSelector": {"matchLabels": labels}, "egress": [{"toEntities": ["host"]}]},
    }


class AksLocalDnsCleanupTest(unittest.TestCase):
    def setUp(self):
        self.policies = [
            policy("uk8s-example", "uk8s-worker-managed-mesh", {"ate.dev/worker-pool": "uk8s-example-workers"},
                   "uk8s-agent-stack", "uk8s-aks-worker-network"),
            policy("uk8s-stack-checks", "uk8s-example-local-dns",
                   {"app.kubernetes.io/name": "uk8s-example-test", "app.kubernetes.io/part-of": "uk8s-example"},
                   "uk8s-agent-stack", "uk8s-aks-worker-network"),
        ]
        for namespace, workload, manager in (
            ("uk8s-tools-k8s", "uk8s-k8s-reader-mcp", "uk8s-stack"),
            ("uk8s-tools-gitlab", "uk8s-gitlab-reader-mcp", "uk8s-stack"),
            ("uk8s-platform-skills", "uk8s-skills-registry", "uk8s-skills"),
            ("uk8s-tools-other", "uk8s-unrelated", "uk8s-stack"),
        ):
            self.policies.append(policy(namespace, "uk8s-mcp-local-dns", {"app.kubernetes.io/name": workload},
                                        "uk8s-real-tools", manager))

    def run_cleanup(self, scope, has_cilium=True):
        def kubectl_reads(argv, **_):
            if "crd" in argv:
                return "customresourcedefinition.apiextensions.k8s.io/ciliumnetworkpolicies.cilium.io" if has_cilium else ""
            self.assertIn("--show-managed-fields=true", argv)
            return json.dumps({"kind": "CiliumNetworkPolicyList", "items": self.policies})

        def mutate(argv, **kwargs):
            if argv[1] == "-I":
                self.assertIn("--require-owner", argv)
                self.assertEqual(argv[argv.index("--context") + 1], "aks-example")
                return
            self.assertEqual(argv[1:3], ["--context", "aks-example"])
            self.assertEqual(argv[-2:], ["-f", "-"])
            endpoint = argv[argv.index("--raw") + 1].split("/")
            self.assertEqual(endpoint[:5], ["", "apis", "cilium.io", "v2", "namespaces"])
            item = next(item for item in self.policies
                        if (item["metadata"]["namespace"], item["metadata"]["name"]) == (endpoint[5], endpoint[7]))
            self.assertEqual(json.loads(kwargs["input"]), {
                "apiVersion": "v1", "kind": "DeleteOptions", "preconditions": {
                    "uid": item["metadata"]["uid"], "resourceVersion": item["metadata"]["resourceVersion"],
                },
            })
            self.policies.remove(item)

        with (patch.dict(os.environ, ENV), patch.object(SUBPROCESS, "check_output", side_effect=kubectl_reads),
              patch.object(SUBPROCESS, "run", side_effect=mutate), redirect_stdout(io.StringIO())):
            CLEANUP["run"](argparse.Namespace(context="aks-example", cluster="example", scope=scope))

    def test_disable_removes_only_the_legacy_grants_in_each_scope(self):
        for scope, expected_removed in (("workers", 2), ("k8s-mcp", 1), ("gitlab-mcp", 1), ("skills", 1)):
            with self.subTest(scope=scope):
                count = len(self.policies)
                self.run_cleanup(scope)
                self.assertEqual(len(self.policies), count - expected_removed)
                self.run_cleanup(scope)
                self.assertEqual(len(self.policies), count - expected_removed)
        self.assertEqual(self.policies[0]["metadata"]["namespace"], "uk8s-tools-other")

    def test_foreign_ownership_or_additional_rules_stop_before_any_deletes(self):
        for field in ("manager", "rule"):
            with self.subTest(field=field):
                original = deepcopy(self.policies)
                if field == "manager":
                    self.policies[1]["metadata"]["managedFields"][0]["manager"] = "different-controller"
                else:
                    self.policies[1]["spec"]["egressDeny"] = [{}]
                expected = deepcopy(self.policies)
                with self.assertRaisesRegex(ValueError, "cannot verify LocalDNS policy ownership"):
                    self.run_cleanup("workers")
                self.assertEqual(self.policies, expected)
                self.policies = original

    def test_cluster_without_cilium_leaves_policies_alone(self):
        original = deepcopy(self.policies)
        self.run_cleanup("workers", has_cilium=False)
        self.assertEqual(self.policies, original)
