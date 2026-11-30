"""Offline tests for the uk8s admission policies (policies/admission/uk8s-admission.yaml), scripts/admission and their
fixtures. No cluster is contacted: CEL is compiled and type-checked by the API server in the real run
(evidence/hardening2.md); here the files must parse, the bindings must stay inside uk8s-* namespaces, every fixture
must be listed with an expected outcome that names a real policy message, and up.sh must render without placeholders.
"""

import json
import re
import os
import pathlib
import runpy
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "kro"))
import render  # noqa: E402  (the bundle's own stdlib YAML loader)

POLICY_FILE = ROOT / "policies" / "admission" / "uk8s-admission.yaml"
FIXTURES = ROOT / "tests" / "fixtures" / "admission"
ADMISSION = ROOT / "scripts" / "admission"
PROTECTED = {"default", "kagent", "ate-system", "agentgateway-system", "podcertificate-controller-system",
             "local-path-storage", "kube-system"}
POLICIES = {"uk8s-agent-pod-shape", "uk8s-pod-baseline", "uk8s-image-digest", "uk8s-mesh-authorization",
            "uk8s-mesh-peer-authentication", "uk8s-agent-namespace-guard", "uk8s-worker-provenance",
            "uk8s-agent-pod-connect"}
DIGEST = "@sha256:" + "0" * 64
SETTINGS = textwrap.dedent("""\
    KRO_CONTEXT=kind-test
    WORKER_IMAGE=registry.example:5000/substrate/ateworker-gvisor:v1.0.1@sha256:0000000000000000000000000000000000000000000000000000000000000000
    TRUST_DOMAIN=cluster.local
    GATEWAY_NAMESPACE=uk8s-platform-gateway
    GATEWAY_SERVICE_ACCOUNT=uk8s-platform-gateway
""")


def documents():
    return render.load_documents(str(POLICY_FILE))


class PolicyFile(unittest.TestCase):
    def setUp(self):
        self.docs = documents()
        self.policies = {d["metadata"]["name"]: d for d in self.docs if d["kind"] == "ValidatingAdmissionPolicy"}
        self.bindings = {d["metadata"]["name"]: d for d in self.docs if d["kind"] == "ValidatingAdmissionPolicyBinding"}

    def test_one_binding_per_policy_and_all_labelled(self):
        self.assertEqual(set(self.policies), POLICIES)
        self.assertEqual({b["spec"]["policyName"] for b in self.bindings.values()}, POLICIES)
        for doc in self.docs:
            self.assertEqual(doc["apiVersion"], "admissionregistration.k8s.io/v1")
            self.assertEqual(doc["metadata"]["labels"]["app.kubernetes.io/part-of"], "uk8s-admission")

    def test_policies_fail_closed_and_match_only_uk8s_namespaces(self):
        for name, policy in self.policies.items():
            self.assertEqual(policy["spec"]["failurePolicy"], "Fail", name)
            conditions = [c["expression"] for c in policy["spec"]["matchConditions"]]
            self.assertEqual(len(conditions), 1, name)
            allowed = "request.namespace.startsWith('uk8s-')"
            if name in ("uk8s-mesh-authorization", "uk8s-mesh-peer-authentication"):
                allowed += " || request.namespace == '<MESH_ROOT_NAMESPACE>'"
            elif name == "uk8s-agent-namespace-guard":
                allowed = "object.metadata.name.startsWith('uk8s-')"
            self.assertEqual(conditions[0], allowed, name)
            for validation in policy["spec"]["validations"]:
                self.assertTrue(validation["message"].startswith(name + ":"), validation["message"])

    def test_bindings_exclude_every_protected_namespace(self):
        for name, binding in self.bindings.items():
            exprs = binding["spec"]["matchResources"]["namespaceSelector"]["matchExpressions"]
            excluded = next(e for e in exprs if e["key"] == "kubernetes.io/metadata.name")
            self.assertEqual(excluded["operator"], "NotIn")
            self.assertLessEqual(PROTECTED, set(excluded["values"]), name)
            # Finding (GLM, Kimi): no binding may exempt any uk8s-* namespace.
            self.assertFalse([v for v in excluded["values"] if v.startswith("uk8s-")], name)

    def test_digest_policy_only_warns_and_every_other_binding_is_deny_as_written(self):
        self.assertEqual(self.bindings["uk8s-image-digest"]["spec"]["validationActions"], ["Warn", "Audit"])
        for name in POLICIES - {"uk8s-image-digest"}:
            self.assertEqual(self.bindings[name]["spec"]["validationActions"], ["Deny"], name)
        self.assertNotIn("<VALIDATION_ACTIONS>", POLICY_FILE.read_text(encoding="utf-8"))

    def test_agent_and_baseline_bindings_split_on_the_agent_label(self):
        def selector(name):
            return {e["key"]: e for e in self.bindings[name]["spec"]["matchResources"]["namespaceSelector"]["matchExpressions"]}
        self.assertEqual(selector("uk8s-agent-pod-shape")["uk8s.io/secure-agent"]["operator"], "In")
        self.assertEqual(selector("uk8s-pod-baseline")["uk8s.io/secure-agent"]["operator"], "NotIn")

    def test_worker_exception_is_exact(self):
        text = POLICY_FILE.read_text(encoding="utf-8")
        for cap in ("NET_ADMIN", "SYS_ADMIN", "SETUID", "SETGID", "DAC_OVERRIDE", "FOWNER", "CHOWN", "NET_RAW", "SETFCAP"):
            self.assertIn("'%s'" % cap, text)
        self.assertNotIn("SYS_PTRACE", text)
        self.assertIn("v.hostPath.path == '/var/lib/ate'", text)
        self.assertIn("size(variables.hostPaths) <= 1", text)
        self.assertIn("m.mountPath == '/var/lib/ate' && !has(m.subPath)", text)

    def test_worker_provenance_is_the_authenticated_controller_not_pod_fields(self):
        """Finding A1: the worker pod must come from the replicaset-controller, its ReplicaSet from the
        deployment-controller, its Deployment from ate-controller and its WorkerPool from kro."""
        shape = self.policies["uk8s-agent-pod-shape"]["spec"]
        first = shape["validations"][0]["expression"]
        self.assertIn("variables.fromReplicaSetController", first)
        variables = {v["name"]: v["expression"] for v in shape["variables"]}
        self.assertIn("request.userInfo.username == 'system:serviceaccount:kube-system:replicaset-controller'",
                      variables["fromReplicaSetController"])
        self.assertIn("o.kind == 'ReplicaSet'", variables["fromReplicaSetController"])
        prov = " ".join(v["expression"] for v in self.policies["uk8s-worker-provenance"]["spec"]["validations"])
        for who in ("'<KRO_USERNAME>'", "'<ATE_CONTROLLER_USERNAME>'",
                    "'system:serviceaccount:kube-system:deployment-controller'"):
            self.assertIn("variables.user == " + who, prov)
        rules = self.policies["uk8s-worker-provenance"]["spec"]["matchConstraints"]["resourceRules"]
        self.assertEqual(sorted(r for rule in rules for r in rule["resources"]), ["deployments", "replicasets", "workerpools"])
        self.assertEqual(self.bindings["uk8s-worker-provenance"]["spec"]["matchResources"]["namespaceSelector"]
                         ["matchExpressions"][0], {"key": "uk8s.io/secure-agent", "operator": "In", "values": ["true"]})

    def test_worker_image_and_entrypoint_are_exact(self):
        text = POLICY_FILE.read_text(encoding="utf-8")
        self.assertNotIn("startsWith('<", text)
        self.assertIn("c.image == '<WORKER_IMAGE>'", text)
        self.assertIn("c.image in [<PROXY_IMAGES>]", text)
        self.assertIn("!has(c.command) && !has(c.workingDir) && has(c.args) && c.args == variables.workerArgs", text)

    def test_mesh_policies_guard_delete_and_the_mesh_root(self):
        """Finding A2: baseline mesh policies cannot be deleted or weakened, and the mesh root is covered."""
        for name in ("uk8s-mesh-authorization", "uk8s-mesh-peer-authentication"):
            spec = self.policies[name]["spec"]
            ops = spec["matchConstraints"]["resourceRules"][0]["operations"]
            self.assertEqual(ops, ["CREATE", "UPDATE", "DELETE"], name)
            self.assertIn("variables.cleanup", spec["validations"][0]["expression"], name)
            # Every validation that reads object must short-circuit on DELETE, where object is null.
            for v in spec["validations"][1:]:
                self.assertTrue(v["expression"].startswith(("variables.deleting ||", "!variables.allow",
                                                           "request.operation != 'UPDATE' ||")), v["expression"])
        authz = " ".join(v["expression"] for v in self.policies["uk8s-mesh-authorization"]["spec"]["validations"])
        self.assertIn("!has(f.source.namespaces) && !has(f.source.notPrincipals)", authz)
        self.assertIn("request.namespace != '<MESH_ROOT_NAMESPACE>'", authz)
        self.assertIn("object.metadata.name != 'uk8s-allow-nothing'", authz)

    def test_mesh_updates_cannot_loosen_protected_policies_and_cleanup_is_scoped(self):
        """Second review A2: no in-place loosening of allow-nothing, DENY, CUSTOM or AUDIT; ALLOW operations are
        validated; cleanup identities only in a terminating namespace, or kro on what it generated."""
        authz = self.policies["uk8s-mesh-authorization"]["spec"]
        exprs = [v["expression"] for v in authz["validations"]]
        update = next(e for e in exprs if e.startswith("request.operation != 'UPDATE'"))
        self.assertIn("object.spec == oldObject.spec", update)
        self.assertIn("variables.oldAllowWithRules", update)
        ops = next(e for e in exprs if "notPorts" in e)
        for field in ("!has(t.operation.notPorts)", "!has(t.operation.notPaths)", "!has(t.operation.notMethods)",
                      "!has(t.operation.notHosts)", "p.matches('^[0-9]{1,5}$')", "p != '*'", "h != '*'",
                      "!has(w.notValues)"):
            self.assertIn(field, ops)
        for name in ("uk8s-mesh-authorization", "uk8s-mesh-peer-authentication"):
            variables = {v["name"]: v["expression"] for v in self.policies[name]["spec"]["variables"]}
            self.assertEqual(variables["terminating"], "has(namespaceObject.metadata.deletionTimestamp)")
            cleanup = variables["cleanup"]
            self.assertIn("&& variables.terminating)", cleanup)
            self.assertIn("'kro.run/owned'", cleanup)
            # kro is not a free cleanup identity any more.
            self.assertNotIn("in ['<KRO_USERNAME>'", cleanup)

    def test_exec_attach_and_port_forward_are_refused_in_agent_namespaces(self):
        """Second review Kimi 2."""
        spec = self.policies["uk8s-agent-pod-connect"]["spec"]
        rule = spec["matchConstraints"]["resourceRules"][0]
        self.assertEqual(rule["operations"], ["CONNECT"])
        self.assertEqual(sorted(rule["resources"]), ["pods/attach", "pods/exec", "pods/portforward"])
        variables = {v["name"]: v["expression"] for v in spec["variables"]}
        self.assertIn("'<BREAK_GLASS_GROUP>' in request.userInfo.groups", variables["breakGlass"])
        self.assertIn("object.command == ['pilot-agent', 'request', 'GET', 'stats']", variables["proxyStats"])
        self.assertEqual(spec["validations"][0]["expression"], "variables.breakGlass || variables.proxyStats")
        binding = self.bindings["uk8s-agent-pod-connect"]["spec"]
        self.assertEqual(binding["validationActions"], ["Deny"])
        self.assertEqual(binding["matchResources"]["namespaceSelector"]["matchExpressions"][0],
                         {"key": "uk8s.io/secure-agent", "operator": "In", "values": ["true"]})

    def test_header_states_the_impersonation_trust_assumption(self):
        """Second review GLM 3: provenance trusts request.userInfo, so impersonate RBAC can pass it."""
        text = POLICY_FILE.read_text(encoding="utf-8")
        self.assertIn("Trust assumption", text)
        self.assertIn("impersonate", text)
        self.assertTrue((ADMISSION / "who-can-impersonate.py").is_file())

    def test_namespace_guard_requires_the_labels(self):
        guard = self.policies["uk8s-agent-namespace-guard"]["spec"]
        first = guard["validations"][0]["expression"]
        for label in ("uk8s.io/mesh", "pod-security.kubernetes.io/warn", "pod-security.kubernetes.io/audit"):
            self.assertIn("'%s' in variables.newLabels" % label, first)


class Fixtures(unittest.TestCase):
    def setUp(self):
        self.cases = json.loads((FIXTURES / "cases.json").read_text(encoding="utf-8"))["cases"]
        self.messages = {}
        for doc in documents():
            if doc["kind"] == "ValidatingAdmissionPolicy":
                self.messages[doc["metadata"]["name"]] = [
                    v["message"].replace("<MESH_ROOT_NAMESPACE>", "istio-system") for v in doc["spec"]["validations"]
                ]

    def test_every_fixture_is_listed_once(self):
        on_disk = sorted(str(p.relative_to(FIXTURES)) for p in FIXTURES.rglob("*.yaml"))
        listed = sorted({c["file"] for c in self.cases})
        self.assertEqual(on_disk, listed)

    def test_bad_cases_name_a_real_policy_message_and_good_cases_are_good(self):
        for case in self.cases:
            folder = case["file"].split("/")[0]
            if case["expect"] == "refused":
                self.assertEqual(folder, "bad", case)
                self.assertIn(case["policy"], self.messages, case)
                self.assertTrue(any(case["message"] in m for m in self.messages[case["policy"]]), case)
            else:
                self.assertEqual((folder, case["expect"]), ("good", "accepted"), case)

    def test_fixtures_parse_and_stay_in_uk8s_namespaces(self):
        for case in self.cases:
            docs = render.load_documents(str(FIXTURES / case["file"]))
            self.assertEqual(len(docs), 1, case)
            meta = docs[0]["metadata"]
            self.assertTrue(meta["name"].startswith("uk8s-adm-"), case)
            ns = meta.get("namespace", meta["name"])
            self.assertTrue(ns.startswith("uk8s-") or ns == "istio-system", case)

    def test_live_cases_are_dry_runs_on_named_objects(self):
        live = json.loads((FIXTURES / "cases.json").read_text(encoding="utf-8"))["live"]
        verbs = {(c["verb"], c["expect"]) for c in live}
        self.assertIn(("delete", "refused"), verbs)
        self.assertIn(("patch", "refused"), verbs)
        for case in live:
            self.assertIn(case["verb"], ("delete", "patch"), case)
            ns = case.get("namespace", case["target"].split("/", 1)[1])
            self.assertTrue(ns.startswith("uk8s-"), case)
            if case["expect"] == "refused":
                self.assertTrue(any(case["message"] in m for m in self.messages[case["policy"]]), case)

    def test_forged_worker_is_the_accepted_worker_from_another_identity(self):
        """The negative provenance fixture differs from the accepted one only in its name: the identity decides."""
        good = (FIXTURES / "good" / "agent-worker-shape.yaml").read_text(encoding="utf-8").splitlines()[1:]
        bad = (FIXTURES / "bad" / "agent-worker-forged.yaml").read_text(encoding="utf-8").splitlines()[1:]
        self.assertEqual([l for l in good if "name: uk8s-adm-" not in l], [l for l in bad if "name: uk8s-adm-" not in l])
        by_file = {}
        for case in self.cases:
            by_file.setdefault(case["file"], []).append(case.get("as"))
        self.assertEqual(by_file["good/agent-worker-shape.yaml"], ["system:serviceaccount:kube-system:replicaset-controller"])
        self.assertNotIn("system:serviceaccount:kube-system:replicaset-controller", by_file["bad/agent-worker-forged.yaml"])

    def test_every_policy_with_deny_has_a_negative_fixture(self):
        refused = {c["policy"] for c in self.cases if c["expect"] == "refused"}
        # CONNECT (exec, attach, port-forward) has no server dry run: uk8s-agent-pod-connect is tested live by the
        # attack case PS-02 (tests/attack) and its receipt (evidence/review-fix-admission-receipts.md).
        self.assertEqual(refused, POLICIES - {"uk8s-image-digest", "uk8s-agent-pod-connect"})


MANAGED_KUBECTL = r'''#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys

args = sys.argv[1:]
assert args[:2] == ["--context", "aks-example"]
args = [arg for arg in args[2:] if not arg.startswith("--request-timeout=")]
revision = "asm-1-31"
if args[:2] == ["config", "view"]:
    value = {"clusters": [{"cluster": {"server": "https://api.example.test"}}]}
elif args[:4] == ["-n", "aks-istio-system", "get", "deployment"]:
    assert args[4] == "istiod-" + revision
    value = {"metadata": {"generation": 1}, "spec": {"replicas": 1},
             "status": {"observedGeneration": 1, "replicas": 1, "availableReplicas": 1, "updatedReplicas": 1}}
elif args[:3] == ["get", "--raw", "/apis/certificates.k8s.io/v1"]:
    value = {"groupVersion": "certificates.k8s.io/v1", "resources": [
        {"name": name, "verbs": ["create", "get", "list", "watch"]}
        for name in ("podcertificaterequests", "clustertrustbundles")
    ]}
elif args[:4] == ["-n", "uk8s-stack-system", "get", "configmap"]:
    assert args[4] == "uk8s-stack-owner"
    value = {"data": {"profile": "aks", "createdBy": "scripts/stack/up.sh"}}
elif args[:3] == ["get", "namespace", "uk8s-tools-k8s"]:
    value = {"metadata": {"labels": {"istio.io/rev": revision}}}
elif args[:2] == ["get", "mutatingwebhookconfigurations"]:
    assert "istio.io/rev=" + revision in args
    value = {"items": [{"webhooks": [{"clientConfig": {"service": {
        "name": "istiod-" + revision, "namespace": "aks-istio-system",
    }}}]}]}
elif args[:3] == ["-n", "uk8s-tools-k8s", "create"]:
    assert "--dry-run=server" in args
    pod = json.load(sys.stdin)
    assert pod["metadata"]["labels"]["sidecar.istio.io/inject"] == "true"
    proxy, init = os.environ["INJECTED_IMAGES"].split(",")
    value = {"metadata": {"annotations": {"sidecar.istio.io/status": json.dumps({
        "revision": revision, "containers": ["istio-proxy"], "initContainers": ["istio-init"],
    })}}, "spec": {"containers": [{"name": "istio-proxy", "image": proxy}],
                   "initContainers": [{"name": "istio-init", "image": init}]}}
elif args[:1] == ["api-resources"]:
    print("validatingadmissionpolicies.admissionregistration.k8s.io")
    sys.exit(0)
elif args[:2] in (["get", "--raw=/readyz"], ["get", "crd"]):
    sys.exit(0)
elif args[:2] == ["apply", "-f"]:
    Path(os.environ["APPLIED_POLICY"]).write_text(sys.stdin.read())
    assert args[-2:] == ["-o", "name"]
    for name in ("first", "second"):
        print("validatingadmissionpolicy.admissionregistration.k8s.io/" + name)
    sys.exit(0)
elif args[:2] == ["get", "validatingadmissionpolicies"]:
    value = {"items": json.loads(os.environ["POLICY_STATUS"])}
elif args[:2] == ["get", "validatingadmissionpolicybindings"]:
    value = {"items": []}
else:
    sys.exit("unexpected mock Kubernetes command")
print(json.dumps(value))
'''


class Scripts(unittest.TestCase):
    def run_up(self, *args, context="kind-test"):
        with tempfile.TemporaryDirectory() as tmp:
            settings = pathlib.Path(tmp, "kro-settings.env")
            settings.write_text(SETTINGS)
            env = dict(os.environ, KRO_SETTINGS=str(settings), ADMISSION_CONTEXT=context)
            return subprocess.run(["bash", str(ADMISSION / "up.sh"), *args], capture_output=True, text=True, env=env,
                                  timeout=60)

    def test_render_fills_every_placeholder(self):
        for mode, actions in (("deny", "[Deny]"), ("audit", "[Warn, Audit]")):
            result = self.run_up("--render", "--mode", mode)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotRegex(result.stdout, r"<[A-Z_]+>")
            self.assertEqual(result.stdout.count("validationActions: " + actions), 8 if mode == "audit" else 7)
            self.assertIn("'uk8s:break-glass' in request.userInfo.groups", result.stdout)
            self.assertIn("c.image == 'registry.example:5000/substrate/ateworker-gvisor:v1.0.1%s'" % DIGEST, result.stdout)
            self.assertIn("system:serviceaccount:ate-system:ate-controller", result.stdout)
            self.assertIn("spiffe://cluster.local/ns/ate-system/sa/atenet-router", result.stdout)
            self.assertIn("cluster.local/ns/uk8s-platform-gateway/sa/uk8s-platform-gateway", result.stdout)
            self.assertIn("system:serviceaccount:kro-system:kro", result.stdout)

    def test_render_keeps_both_mesh_policies_in_the_selected_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            settings = base / "settings"
            settings.write_text(SETTINGS)
            cmd = ["bash", "-euo", "pipefail", "-c",
                   'source "$1"; load_settings; MESH_ROOT_NAMESPACE=$2; render_policies deny', "bash",
                   str(ADMISSION / "lib.sh")]
            for mesh_root in ("istio-system", "aks-istio-system"):
                with self.subTest(mesh_root=mesh_root):
                    result = subprocess.run([*cmd, mesh_root], env={**os.environ, "KRO_SETTINGS": str(settings)},
                                            check=True, capture_output=True, text=True)
                    rendered = base / "rendered.yaml"
                    rendered.write_text(result.stdout)
                    policies = {doc["metadata"]["name"]: doc["spec"] for doc in render.load_documents(str(rendered))
                                if doc["kind"] == "ValidatingAdmissionPolicy"}
                    for name in ("uk8s-mesh-authorization", "uk8s-mesh-peer-authentication"):
                        condition, = policies[name]["matchConditions"]
                        self.assertEqual(condition["expression"],
                                         f"request.namespace.startsWith('uk8s-') || request.namespace == '{mesh_root}'")
                    self.assertIn(f"!variables.allow || request.namespace != '{mesh_root}'", [
                        item["expression"] for item in policies["uk8s-mesh-authorization"]["validations"]])

    def test_refuses_a_worker_image_without_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = pathlib.Path(tmp, "kro-settings.env")
            settings.write_text(SETTINGS.replace(DIGEST, ""))
            env = dict(os.environ, KRO_SETTINGS=str(settings), ADMISSION_CONTEXT="kind-test")
            result = subprocess.run(["bash", str(ADMISSION / "up.sh"), "--render"], capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, 2)
        self.assertIn("must be pinned by digest", result.stderr)

    def test_refuses_unverified_managed_proxy_references_in_a_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = pathlib.Path(tmp, "kro-settings.env")
            env = dict(os.environ, KRO_SETTINGS=str(settings), ADMISSION_CONTEXT="kind-test")
            reference = "mcr.microsoft.com/oss/istio/proxyv2:managed-example"
            settings.write_text(SETTINGS + "\nPROXY_IMAGE_REFS=" + reference + "\n")
            command = ["bash", str(ADMISSION / "up.sh"), "--render"]
            result = subprocess.run(command, capture_output=True, text=True, env=env)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("require verified AKS", result.stderr)
            self.assertEqual(result.stdout, "")
            settings.write_text(SETTINGS + "\nPROXY_IMAGE_REFS=mcr.microsoft.com/oss/istio/*\n")
            result = subprocess.run(command, capture_output=True, text=True, env=env)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")

    def test_renders_only_explicit_managed_proxy_references(self):
        proxy = "mcr.microsoft.com/oss/istio/proxyv2:managed-example"
        init = "mcr.microsoft.com/oss/istio/install-cni:managed-example"
        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp)
            settings = folder / "settings"
            settings.write_text(f"{SETTINGS}\nPROXY_IMAGE_REFS={proxy},{init}\n")
            candidate = folder / "applied.yaml"
            az = json.dumps({"provisioningState": "Succeeded", "fqdn": "api.example.test",
                             "serviceMeshProfile": {"mode": "Istio", "istio": {"revisions": ["asm-1-31"]}}})
            stubs = {"kubectl": MANAGED_KUBECTL, "az": "#!/bin/sh\n" + f"printf '%s\\n' '{az}'\n",
                     "sleep": "#!/bin/sh\nexit 0\n",
                     "free": "#!/bin/sh\nprintf '%s\\n' 'Mem: 32 8 0 0 0 20'\n"}
            for command, script in stubs.items():
                path = folder / command
                path.write_text(script)
                path.chmod(0o755)
            env = dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"], KRO_SETTINGS=str(settings),
                       ADMISSION_CONTEXT="aks-example", STACK_AKS_CONTEXT="aks-example",
                       STACK_AKS_SUBSCRIPTION="example", STACK_AKS_RESOURCE_GROUP="example",
                       STACK_AKS_CLUSTER="example", STACK_AKS_ISTIO_REVISION="asm-1-31",
                       APPLIED_POLICY=str(candidate), INJECTED_IMAGES=f"{proxy},{init}")
            command = ["bash", str(ADMISSION / "up.sh")]
            audit = subprocess.run([*command, "--mode", "audit"], env=env, capture_output=True, text=True, timeout=10)
            self.assertNotEqual(audit.returncode, 0)
            self.assertIn("requires Deny mode", audit.stderr)
            self.assertFalse(candidate.exists())
            mismatch = subprocess.run(command, env={**env, "INJECTED_IMAGES": f"{proxy},{init}-other"},
                                      capture_output=True, text=True, timeout=10)
            self.assertNotEqual(mismatch.returncode, 0)
            self.assertIn("exact references injected", mismatch.stderr)
            self.assertFalse(candidate.exists())
            first = {"metadata": {"name": "first", "generation": 2},
                     "status": {"observedGeneration": 2, "typeChecking": {"expressionWarnings": []}}}
            second = {"metadata": {"name": "second", "generation": 2},
                      "status": {"observedGeneration": 2}}
            stale = {**second, "status": {"observedGeneration": 1}}
            retained_stale = {"metadata": {"name": "retained", "generation": 2},
                              "status": {"observedGeneration": 1}}
            warned = {**second, "status": {"observedGeneration": 2, "typeChecking": {
                "expressionWarnings": [{"warning": "unexpected expression"}]}}}
            for inventory, expected_error in (
                ([], "expected admission policies"),
                ([first], "expected admission policies"),
                ([first, stale], "expected admission policies"),
                ([first, second, retained_stale], "expected admission policies"),
                ([first, warned], "type-check warnings: second:"),
                ([first, second], ""),
            ):
                with self.subTest(inventory=inventory):
                    result = subprocess.run(command, env={**env, "POLICY_STATUS": json.dumps(inventory)},
                                            capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, int(bool(expected_error)), result.stdout + result.stderr)
                    self.assertIn(expected_error, result.stderr)
            applied = candidate.read_text()
            self.assertIn(f"c.image in ['{proxy}', '{init}']", applied)
            self.assertNotIn("docker.io/istio/proxyv2", applied)
            self.assertEqual(applied.count("validationActions: [Deny]"), 7)

    def test_bad_usage_and_missing_settings(self):
        self.assertEqual(self.run_up("--mode", "loose").returncode, 2)
        env = dict(os.environ, KRO_SETTINGS="/nonexistent/settings.env", ADMISSION_CONTEXT="kind-test")
        result = subprocess.run(["bash", str(ADMISSION / "up.sh"), "--render"], capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, 2)

    def test_refuses_a_context_that_is_not_kind(self):
        result = self.run_up("--mode", "audit", context="prod-cluster")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not a kind context", result.stderr)
        check = subprocess.run([sys.executable, str(ADMISSION / "check.py"), "--context", "prod-cluster"],
                               capture_output=True, text=True)
        self.assertEqual(check.returncode, 2)

    def test_down_removes_only_its_labelled_policies(self):
        text = (ADMISSION / "down.sh").read_text(encoding="utf-8")
        deletes = [line for line in text.splitlines() if " delete " in line]
        self.assertEqual(len(deletes), 2)
        for line in deletes:
            self.assertIn('-l "$OWNER_LABEL"', line)
            self.assertRegex(line, r"validatingadmissionpolic(y|ies)")
        self.assertIn("OWNER_LABEL=app.kubernetes.io/part-of=uk8s-admission", (ADMISSION / "lib.sh").read_text())

    def test_worker_repository_strips_tag_and_digest(self):
        script = 'source "%s"; for r in "$@"; do worker_repository "$r"; echo; done' % (ADMISSION / "lib.sh")
        out = subprocess.run(["bash", "-c", script, "x", "ghcr.io/a/b:v1", "reg:5000/a/b@sha256:00", "reg:5000/a/b:v1@sha256:00",
                              "a/b"], capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(out, ["ghcr.io/a/b", "reg:5000/a/b", "reg:5000/a/b", "a/b"])

    def test_check_only_dry_runs(self):
        text = (ADMISSION / "check.py").read_text(encoding="utf-8")
        self.assertIn('"create", "--dry-run=server"', text)
        self.assertNotIn('"apply"', text)
        self.assertIn('["delete", "--dry-run=server"', text)
        self.assertIn('["patch", "--dry-run=server"', text)
        # The only kubectl delete or patch calls carry --dry-run=server.
        for line in text.splitlines():
            if re.search(r'"(?:delete|patch)",', line):
                self.assertIn('"--dry-run=server"', line)


GATE_STUB = r'''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
body = sys.stdin.read() if "-" in args else ""
mode = os.environ["GATE_MODE"]
names = ["uk8s-agent-pod-shape", "uk8s-worker-provenance", "uk8s-pod-baseline", "uk8s-agent-namespace-guard",
         "uk8s-mesh-authorization", "uk8s-mesh-peer-authentication", "uk8s-agent-pod-connect"]
if "validatingadmissionpolicybindings,validatingadmissionpolicies" in args:
    items = []
    for n in names:
        if mode == "binding-missing" and n == "uk8s-agent-pod-shape":
            continue
        actions = ["Warn", "Audit"] if mode == "warn" and n == "uk8s-worker-provenance" else ["Deny"]
        items.append(dict(kind="ValidatingAdmissionPolicyBinding", metadata=dict(name=n), spec=dict(policyName=n, validationActions=actions)))
        items.append(dict(kind="ValidatingAdmissionPolicy", metadata=dict(name=n, generation=2), spec=dict(failurePolicy="Fail"), status=dict(observedGeneration=2)))
    print(json.dumps(dict(items=items)))
elif "namespaces" in args:
    print(json.dumps(dict(items=[] if mode == "no-agent-ns" else [dict(metadata=dict(name="uk8s-a-b"))])))
elif "--dry-run=server" in args:
    kind = json.loads(body)["kind"]
    if kind in ("AuthorizationPolicy", "PeerAuthentication"):
        if mode == "mesh-admitted":
            print("policy/x created (server dry run)")
            sys.exit(0)
        root = json.loads(body)["metadata"]["namespace"]
        assert root == "istio-system"
        p, m = ("uk8s-mesh-authorization", f"mesh root namespace {root}") if kind == "AuthorizationPolicy" else (
            "uk8s-mesh-peer-authentication", "mTLS must be STRICT")
        print("ValidatingAdmissionPolicy '%s' with binding '%s' denied request: %s: %s" % (p, p, p, m))
        sys.exit(1)
    owner = any(a.startswith("--as=") for a in args)
    pod = '"Pod"' in body
    if owner and not (mode == "owner-refused" and pod):
        print("pod/x created (server dry run)")
    elif not owner and mode == "caller-admitted" and pod:
        print("pod/x created (server dry run)")
    else:
        p, m = ("uk8s-agent-pod-shape", "admitted only from the replicaset-controller") if pod else ("uk8s-agent-namespace-guard", "only kro")
        print("ValidatingAdmissionPolicy '%s' with binding '%s' denied request: %s: %s" % (p, p, p, m))
        sys.exit(1)
'''


class Gate(unittest.TestCase):
    """Second review A1: scripts/admission/gate.py, with kubectl replaced by a stub cluster."""

    def gate(self, mode, *extra):
        with tempfile.TemporaryDirectory() as tmp:
            stub = pathlib.Path(tmp, "kubectl")
            stub.write_text(GATE_STUB)
            stub.chmod(0o755)
            env = dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"], GATE_MODE=mode)
            return subprocess.run([sys.executable, "-I", str(ADMISSION / "gate.py"), "--context", "kind-test",
                                   "--worker-image", "r/w" + DIGEST, "--trust-domain", "cluster.local", *extra],
                                  capture_output=True, text=True, env=env, timeout=60)

    def test_passes_on_an_enforcing_cluster(self):
        result = self.gate("ok")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("worker pair in uk8s-a-b ok", result.stdout)

    def test_fails_closed(self):
        for mode, text in (("binding-missing", "binding uk8s-agent-pod-shape is missing"),
                           ("warn", "binding uk8s-worker-provenance enforces ['Warn', 'Audit'], not [Deny]"),
                           ("mesh-admitted", "not refused by uk8s-mesh-authorization"),
                           ("caller-admitted", "not refused by uk8s-agent-pod-shape for the caller"),
                           ("owner-refused", "not admitted as system:serviceaccount:kube-system:replicaset-controller")):
            with self.subTest(mode=mode):
                result = self.gate(mode)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn(text, result.stderr)

    def test_no_agent_namespace_is_said_and_can_be_required(self):
        result = self.gate("no-agent-ns")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("worker pair not run: no agent namespace exists yet", result.stdout)
        self.assertEqual(self.gate("no-agent-ns", "--require-worker-pair").returncode, 1)

    def test_refuses_non_kind_context_and_undigested_image(self):
        bad = subprocess.run([sys.executable, "-I", str(ADMISSION / "gate.py"), "--context", "prod", "--worker-image",
                              "r/w" + DIGEST, "--trust-domain", "x"], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)
        bad = subprocess.run([sys.executable, "-I", str(ADMISSION / "gate.py"), "--context", "kind-x", "--worker-image",
                              "r/w:v1", "--trust-domain", "x"], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)

    def test_verified_managed_context_checks_the_managed_mesh_root(self):
        gate = runpy.run_path(str(ADMISSION / "gate.py"))["main"]
        context = "aks-example"
        environment = {"STACK_AKS_CONTEXT": context, "STACK_AKS_SUBSCRIPTION": "example",
                       "STACK_AKS_RESOURCE_GROUP": "example", "STACK_AKS_CLUSTER": "example",
                       "STACK_AKS_ISTIO_REVISION": "asm-1-31"}
        seen = []

        def admit(_context, manifest):
            if manifest["metadata"]["namespace"] != "aks-istio-system":
                return 0, "created (server dry run)"
            kind = manifest["kind"]
            policy, message = {
                "AuthorizationPolicy": ("uk8s-mesh-authorization", "mesh root namespace aks-istio-system"),
                "PeerAuthentication": ("uk8s-mesh-peer-authentication", "mTLS must be STRICT"),
            }[kind]
            seen.append(kind)
            return 1, f"ValidatingAdmissionPolicy '{policy}' with binding '{policy}' denied request: {message}"

        stubs = {"dry_run": admit, "bindings": lambda _context: [], "pair": lambda *_args: [],
                 "agent_namespaces": lambda _context: []}
        with patch.dict(os.environ, environment), patch.dict(gate.__globals__, stubs), \
                patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0)):
            self.assertEqual(gate(["--context", context, "--worker-image", "r/w" + DIGEST,
                                   "--trust-domain", "cluster.local"]), 0)
        self.assertEqual(seen, ["AuthorizationPolicy", "PeerAuthentication"])


class Identity(unittest.TestCase):
    """Second review A3: the two SecureAgent kinds get disjoint names, hence disjoint namespaces and audiences."""

    def test_cross_kind_names_are_disjoint(self):
        docs = render.load_documents(str(ROOT / "policies" / "kro" / "uk8s-secure-agent-identity.yaml"))
        policy = next(d for d in docs if d["kind"] == "ValidatingAdmissionPolicy")
        exprs = [v["expression"] for v in policy["spec"]["validations"]]
        self.assertIn("request.resource.resource == 'classicsecureagents' ? object.metadata.name.endsWith('-classic')"
                      " : !object.metadata.name.endsWith('-classic')", exprs)
        self.assertEqual(sorted(policy["spec"]["matchConstraints"]["resourceRules"][0]["resources"]),
                         ["classicsecureagents", "secureagents"])
        binding = next(d for d in docs if d["kind"] == "ValidatingAdmissionPolicyBinding")
        self.assertNotIn("matchResources", binding["spec"])  # every instance of either kind, cluster-wide


class Producers(unittest.TestCase):
    """What creates uk8s namespaces and worker images must satisfy the policies (a namespace or worker refused at
    rebuild time would otherwise only show on the cluster)."""

    def test_pki_namespace_carries_the_required_labels(self):
        text = (ROOT / "scripts" / "replica" / "tls.sh").read_text(encoding="utf-8")
        start = text.index('create namespace "$PKI_NAMESPACE"')
        block = text[start:text.index("apply -f -", start)]
        for label in ("uk8s.io/mesh=enabled", "pod-security.kubernetes.io/warn=restricted",
                      "pod-security.kubernetes.io/audit=restricted"):
            self.assertIn(label, block)

    def test_rebuild_default_worker_image_is_digest_pinned(self):
        text = (ROOT / "cluster" / "rebuild.sh").read_text(encoding="utf-8")
        start = text.index("printf 'WORKER_IMAGE=")
        self.assertIn("@%s\\n' \"$(substrate_version)\" \"$worker_digest\"", text[start:start + 200])
        self.assertIn("worker_digest=$(pin substrate worker_image_digest)", text)
        lock = json.loads((ROOT / "versions.lock.json").read_text(encoding="utf-8"))
        self.assertRegex(lock["components"]["substrate"]["worker_image_digest"], r"^sha256:[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
