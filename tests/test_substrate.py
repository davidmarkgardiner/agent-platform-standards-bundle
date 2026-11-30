"""Everything runs on Substrate: the admission policies say so and verify sees anything that does not."""

import copy
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools" / "rebuild")]

import rebuild  # noqa: E402

NS = "uk8s-sentinel-investigator"
IMAGE = "r.example.test/w@sha256:" + "a" * 64
POLICIES = ("uk8s-substrate-only", "uk8s-substrate-pool", "uk8s-no-legacy-agents", "uk8s-agent-pod-shape", "uk8s-worker-provenance")


class Cluster:
    def __init__(self):
        docs = [d for d in rebuild.documents(ROOT / "examples/golden/kagent-1.0.1/sentinel.yaml.txt")]
        kind = lambda name: [copy.deepcopy(d) for d in docs if d["kind"] == name]  # noqa: E731
        self.lists = {"agents.api.kagent.dev": kind("Agent"), "harnesses.api.kagent.dev": kind("Harness"),
                      "workerpools.ate.dev": kind("WorkerPool"),
                      "deployments.apps": [{"metadata": {"name": NS + "-workers", "namespace": NS}}],
                      "validatingadmissionpolicybindings.admissionregistration.k8s.io":
                          [{"spec": {"policyName": n, "validationActions": ["Deny"]}} for n in POLICIES]}
        self.lists["workerpools.ate.dev"][0]["spec"]["workerImage"] = IMAGE
        self.pods = [{"metadata": {"name": "w", "labels": {"ate.dev/worker-pool": NS + "-workers"}},
                      "spec": {"containers": [{"name": "worker", "image": IMAGE}, {"name": "istio-proxy", "image": "p"}]}}]

    def items(self, resource, served, *args):
        found = self.lists.get(resource, [])
        return [i for i in found if i["metadata"]["namespace"] == args[1]] if args[:1] == ("-n",) else found

    def ok(self):
        rows = list(rebuild.substrate(self, None, NS, self.pods)) + list(rebuild.off_substrate(self, None, {"kagent"}))
        return all(p for _, p, _ in rows)


class Verify(unittest.TestCase):
    def test_the_golden_agent_passes(self):
        self.assertTrue(Cluster().ok())

    def test_anything_off_substrate_fails(self):
        def one(resource, change):
            return lambda c: change(c.lists[resource][0])

        def add(resource, name, namespace=NS):
            return lambda c: c.lists.setdefault(resource, []).append(
                {"metadata": {"name": name, "namespace": namespace}, "spec": {"harnessRef": {"name": namespace + "-harness"}}})
        agent, harness, pool = "agents.api.kagent.dev", "harnesses.api.kagent.dev", "workerpools.ate.dev"
        binding = "validatingadmissionpolicybindings.admissionregistration.k8s.io"
        cases = {
            "no agent": lambda c: c.lists[agent].clear(),
            "another harness": one(agent, lambda a: a["spec"]["harnessRef"].update(name="kagent-default")),
            "no harness": lambda c: c.lists[harness].clear(),
            "claude runtime": one(harness, lambda h: (h["spec"].pop("kagent"), h["spec"].update(claude={}))),
            "two runtimes": one(harness, lambda h: h["spec"].update(byo={})),
            "shared pool": one(harness, lambda h: h["spec"]["substrate"]["workerPoolRef"].update(name="kagent-default")),
            "no substrate": one(harness, lambda h: h["spec"].pop("substrate")),
            "extra harness": add(harness, "other"),
            "extra pool": add(pool, "other"),
            "other sandbox": one(pool, lambda p: p["spec"]["sandboxClasses"][0].update(name="runc")),
            "extra sandbox": one(pool, lambda p: p["spec"]["sandboxClasses"].append({"name": "microvm"})),
            "image by tag": one(pool, lambda p: p["spec"].update(workerImage="r.example.test/w:latest")),
            "no worker": lambda c: c.pods.clear(),
            "plain pod": lambda c: c.pods.append({"metadata": {"name": "x"}, "spec": {"containers": [{"name": "a", "image": "b"}]}}),
            "worker on another image": lambda c: c.pods[0]["spec"]["containers"][0].update(image="other"),
            "extra deployment": add("deployments.apps", "agent"), "cronjob": add("cronjobs.batch", "c"),
            "statefulset": add("statefulsets.apps", "s"), "sandbox": add("sandboxtemplates.api.kagent.dev", "s"),
            "shared template": add("agenttemplates.api.kagent.dev", "t"),
            "legacy agent": add("agents.kagent.dev", "old", "kagent"), "agent elsewhere": add(agent, "x", "team-x"),
            **{f"{n} only warns": (lambda c, n=n: [b["spec"].update(validationActions=["Warn", "Audit"])
                                                  for b in c.lists[binding] if b["spec"]["policyName"] == n]) for n in POLICIES},
            "policies missing": lambda c: c.lists[binding].clear(),
        }
        for name, change in cases.items():
            with self.subTest(name):
                cluster = Cluster()
                change(cluster)
                self.assertFalse(cluster.ok())

    def test_a_platform_default_is_reported_but_not_failed(self):
        cluster = Cluster()
        cluster.lists["agents.api.kagent.dev"].append({"metadata": {"name": "hello-substrate", "namespace": "kagent"}, "spec": {}})
        rows = {c: (p, d) for c, p, d in rebuild.off_substrate(cluster, None, {"kagent"})}
        passed, detail = rows["no agent outside the uk8s- namespaces"]
        self.assertTrue(passed)
        self.assertIn("kagent/hello-substrate", detail)


class Policies(unittest.TestCase):
    def test_they_fail_closed_and_start_as_warnings(self):
        docs = rebuild.documents(ROOT / "policies/admission/uk8s-substrate-only.yaml")
        policies = {d["metadata"]["name"]: d for d in docs if d["kind"] == "ValidatingAdmissionPolicy"}
        bindings = [d for d in docs if d["kind"] == "ValidatingAdmissionPolicyBinding"]
        self.assertEqual(set(policies), set(POLICIES[:3]))
        self.assertEqual({b["spec"]["policyName"] for b in bindings}, set(policies))
        for policy in policies.values():
            self.assertEqual(policy["spec"]["failurePolicy"], "Fail")
            self.assertEqual(policy["spec"]["matchConstraints"]["resourceRules"][0]["operations"], ["CREATE", "UPDATE"])
        for binding in bindings:
            self.assertEqual(binding["spec"]["validationActions"], ["Warn", "Audit"])
            self.assertNotIn("matchResources", binding["spec"])


if __name__ == "__main__":
    unittest.main()
