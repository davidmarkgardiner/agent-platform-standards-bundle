"""Offline checks for the chart-path RBAC verifier."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BindingsCheckTest(unittest.TestCase):
    def run_check(self, scenario):
        with tempfile.TemporaryDirectory() as sandbox:
            kubectl = Path(sandbox) / "kubectl"
            kubectl.write_text("""#!/usr/bin/env python3
import glob, json, os, sys
args = sys.argv[4:]
scenario = os.environ["BINDINGS_TEST_SCENARIO"]
if args[0] == "get":
    if scenario == "offline":
        sys.exit(1)
    if args[1] == "rolebindings":
        if scenario == "binding-api-error":
            sys.exit(1)
        items = [{"metadata": {"namespace": "uk8s-stack-proof"}, "roleRef": {"kind": "ClusterRole", "name": "uk8s-k8s-reader"}}]
        if scenario == "former-grant":
            items.append({"metadata": {"namespace": "uk8s-former"}, "roleRef": {"kind": "ClusterRole", "name": "uk8s-k8s-reader"}})
        if scenario == "former-challenge":
            items.append({"metadata": {"namespace": "uk8s-former"}, "roleRef": {"kind": "Role", "name": "uk8s-self-test-challenge-reader"}})
        print(json.dumps({"items": items}))
        sys.exit(0)
    if args[1] == "namespaces":
        if scenario == "namespace-api-error":
            sys.exit(1)
        items = [{"metadata": {"name": "uk8s-agent"}}]
        if scenario == "former-deny":
            items.append({"metadata": {"name": "uk8s-former"}})
        print(json.dumps({"items": items}))
        sys.exit(0)
    agent = {"metadata": {"name": "uk8s-agent"}, "spec": {"tools": []}}
    if scenario in ("granted", "missing-pods", "missing-events"):
        agent["spec"]["tools"] = [{"entry": "kubernetes-readonly"}]
    if scenario == "challenge":
        agent["spec"]["tools"] = [{"entry": "gitlab-readonly"}]
    examples = [{"metadata": json.load(open(file))["metadata"], "spec": {"tools": []}}
                for file in glob.glob(os.environ["BINDINGS_EXAMPLES"] + "/*.json")]
    print(json.dumps({"items": [] if scenario == "empty" else [agent] + examples}))
    sys.exit(0)
expected = {"system:authenticated", "system:serviceaccounts", "system:serviceaccounts:uk8s-tools-k8s"}
groups = {args[i + 1] for i, value in enumerate(args) if value == "--as-group"}
if groups != expected:
    sys.exit(3)
if args[0] == "create":
    check = json.load(sys.stdin)["spec"]["resourceAttributes"]
    allowed = scenario == "former-grant" and check == {
        "group": "", "resource": "pods", "subresource": "log", "verb": "get", "namespace": "uk8s-former",
    }
    if scenario in ("granted", "missing-pods", "missing-events"):
        allowed = check["namespace"] == "uk8s-agent"
        missing = {"missing-pods": "pods", "missing-events": "events"}.get(scenario)
        if check["group"] == "" and check["subresource"] == "" and check["verb"] == "list":
            allowed &= check["resource"] != missing
    if scenario in ("challenge", "former-challenge"):
        allowed = check["group"] == "" and check["resource"] == "configmaps" and check["verb"] == "list"
        allowed &= check["namespace"] == ("uk8s-agent" if scenario == "challenge" else "uk8s-former")
    if scenario == "active-residual":
        allowed = check["group"] == "apps" and check["resource"] == "deployments" and check["verb"] == "watch"
    print(json.dumps({"status": {"allowed": allowed}}))
    sys.exit(0)
if args[:3] == ["auth", "can-i", "create"] and args[3] not in ("pods",):
    sys.exit(3)
print("no - default: Azure does not have opinion for this user." if scenario == "azure-deny" else "no")
sys.exit(2 if scenario == "auth-error" else 1)
""")
            kubectl.chmod(0o700)
            env = dict(os.environ, PATH=f"{sandbox}:{os.environ['PATH']}",
                       BINDINGS_TEST_SCENARIO=scenario, BINDINGS_EXAMPLES=str(ROOT / "catalog/examples"))
            return subprocess.run(
                ["bash", str(ROOT / "scripts/stack/bindings-check.sh"), "--cluster", "fixture"],
                env=env, capture_output=True, text=True, check=False,
            )

    def test_expected_denials_pass(self):
        result = self.run_check("deny")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS uk8s-agent get secrets", result.stdout)

    def test_azure_denial_reason_preserves_the_denied_result(self):
        result = self.run_check("azure-deny")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_failed_or_empty_inventory_blocks_verification(self):
        for scenario in ("offline", "empty"):
            with self.subTest(scenario=scenario):
                result = self.run_check(scenario)
                self.assertEqual(result.returncode, 1)
                self.assertIn("cannot read a nonempty SecureAgent inventory", result.stdout)
                self.assertNotIn("PASS", result.stdout)

    def test_former_agent_permissions_must_be_denied(self):
        denied = self.run_check("former-deny")
        self.assertEqual(denied.returncode, 0, denied.stderr)
        self.assertIn("PASS uk8s-former get configmaps", denied.stdout)
        granted = self.run_check("former-grant")
        self.assertEqual(granted.returncode, 1, granted.stderr)
        self.assertIn("FAIL uk8s-former get pods/log", granted.stdout)

    def test_role_matrix_and_challenge_exception(self):
        granted = self.run_check("granted")
        self.assertEqual(granted.returncode, 0, granted.stdout + granted.stderr)
        self.assertEqual(granted.stdout.count(": true"), 24)
        challenge = self.run_check("challenge")
        self.assertEqual(challenge.returncode, 0, challenge.stdout + challenge.stderr)
        self.assertIn("PASS uk8s-agent list configmaps: true", challenge.stdout)
        self.assertEqual(challenge.stdout.count(": true"), 1)
        residual = self.run_check("active-residual")
        self.assertEqual(residual.returncode, 1, residual.stdout + residual.stderr)
        self.assertIn("FAIL uk8s-agent watch deployments.apps", residual.stdout)

    def test_missing_pod_and_event_listing_fail_independent_probes(self):
        for resource in ("pods", "events"):
            with self.subTest(resource=resource):
                result = self.run_check(f"missing-{resource}")
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(f"FAIL uk8s-agent list {resource} (expected allowed=true)", result.stdout)

    def test_unlabeled_former_challenge_binding_is_in_scope(self):
        result = self.run_check("former-challenge")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("FAIL uk8s-former list configmaps", result.stdout)

    def test_incomplete_namespace_or_binding_inventory_fails_closed(self):
        for scenario, error in (("namespace-api-error", "catalog namespaces"),
                                ("binding-api-error", "reader bindings")):
            with self.subTest(scenario=scenario):
                result = self.run_check(scenario)
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"could not verify {error}", result.stderr)

    def test_subject_access_review_error_is_not_a_denial(self):
        result = self.run_check("auth-error")
        self.assertEqual(result.returncode, 1)
        self.assertIn("exit 2; want no, exit 1", result.stdout)
