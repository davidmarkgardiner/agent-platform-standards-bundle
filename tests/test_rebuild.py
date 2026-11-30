"""The rebuild guard refuses everything it cannot prove safe, and the rollout tests cannot pass by accident."""

import contextlib
import copy
import datetime as dt
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools" / "rebuild")]

import golden  # noqa: E402
import install_rules  # noqa: E402
import rebuild  # noqa: E402
import rollout_test  # noqa: E402

TARGET, FIRST = ("-".join(c * n for n in (8, 4, 4, 4, 12)) for c in "12")


def ns(name, uid=None, **labels):
    return {"metadata": {"name": name, "uid": uid or f"uid-{name}", "labels": {k.replace("__", "/"): v for k, v in labels.items()}}}


class Fake:
    """A cluster held in memory. Anything asked for that it does not know is an error, as with a real kubectl."""

    def __init__(self):
        self.context = "second"
        self.marker = {"clusterUid": TARGET, "purpose": "second-engineering",
                       "expires": (rebuild.now() + dt.timedelta(days=1)).isoformat()}
        self.can_write = "no"
        self.lists = {
            "namespaces": [ns("kube-system", TARGET), ns("kagent"), ns("dice"), ns("uk8s-old-agent"), ns("uk8s-agent-b")],
            "deployments.apps": [{"metadata": {"name": "controller", "namespace": "kagent"}, "status": {"availableReplicas": 2}}],
        }
        self.deleted, self.after_delete = [], None

    def served(self):
        return set(self.lists)

    def items(self, resource, served, *args):
        return self.lists[resource] if resource in served else []

    def get(self, *args):
        if args[0] == "namespaces":
            return {"items": self.lists["namespaces"]}
        if args[:2] == ("namespace", "kube-system"):
            return ns("kube-system", self.uid())
        if args[0] == "configmap":
            return {"data": self.marker}
        raise AssertionError(args)

    def uid(self):
        return next(i for i in self.lists["namespaces"] if i["metadata"]["name"] == "kube-system")["metadata"]["uid"]

    def run(self, *args, stdin=None, ok=(0,)):
        if args[:2] == ("auth", "can-i"):
            return SimpleNamespace(returncode=0, stdout=self.can_write + "\n", stderr="")
        name = args[2].rsplit("/", 1)[1]
        found = [i for i in self.lists["namespaces"] if i["metadata"]["name"] == name]
        if args[0] == "delete":
            if found and json.loads(stdin)["preconditions"]["uid"] != found[0]["metadata"]["uid"]:
                return SimpleNamespace(returncode=1, stdout="", stderr="Conflict: precondition failed")
            self.lists["namespaces"] = [i for i in self.lists["namespaces"] if i not in found]
            self.deleted.append(name)
            if self.after_delete:
                self.after_delete(self)
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        return SimpleNamespace(returncode=0 if found else 1, stdout="", stderr="" if found else "NotFound")


class Guard(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        subprocess.run(["git", "init", "-q", "-b", "rebuild/second", str(self.repo)], check=True)
        self.data = {"context": "second", "clusterUid": TARGET, "forbiddenClusterUids": [FIRST],
                     "branch": "rebuild/second", "protectedBranches": ["engineering"], "keepNamespaces": ["dice"],
                     "deleteNamespaces": ["uk8s-old-agent", "uk8s-agent-b"], "dataLossApproved": [],
                     "sharedApprovalAcceptedBy": ""}
        self.fake = Fake()
        patch = mock.patch.object(rebuild, "Cluster", lambda context: self.fake)
        patch.start()
        self.addCleanup(patch.stop)

    def contract(self, **changes):
        path = self.tmp / "contract.json"
        path.write_text(json.dumps({**self.data, **changes}), encoding="utf-8")
        return rebuild.load_contract(path, self.repo)

    def refuses(self, reason, call, *args, **kwargs):
        with self.assertRaisesRegex(rebuild.Refused, reason):
            call(*args, **kwargs)
        self.assertEqual(self.fake.deleted, [])

    def plan(self, **changes):
        return {**rebuild.make_plan(self.fake, self.contract(**changes)), "created": rebuild.now().isoformat()}

    def execute(self, plan, approve=True, **changes):
        if approve:
            self.fake.marker.update(approvedPlan=rebuild.digest(plan), approvedBy="a person")
        contract = self.contract(**changes)
        cluster, marker = rebuild.check(contract, self.repo)
        with contextlib.redirect_stdout(io.StringIO()):
            rebuild.delete(cluster, marker, contract, plan, True, wait=1)

    def test_the_example_contract_is_never_usable(self):
        path = self.tmp / "example.json"
        path.write_text((ROOT / "tools/rebuild/contract.example.json").read_text(), encoding="utf-8")
        self.refuses("UID", rebuild.load_contract, path, self.repo)

    def test_contract_refusals(self):
        for reason, change in (
                ("forbidden cluster", {"clusterUid": FIRST}), ("list the UID of the first", {"forbiddenClusterUids": []}),
                ("protected", {"branch": "engineering"}), ("protected", {"branch": "main"}),
                ("list the branches", {"protectedBranches": []}), ("exact namespace", {"deleteNamespaces": ["uk8s-*"]}),
                ("both keep and delete", {"deleteNamespaces": ["dice"]}), ("keys must be exactly", {"extra": 1})):
            with self.subTest(change=change):
                self.refuses(reason, self.contract, **change)

    def test_platform_namespaces_are_never_deletable(self):
        for name in sorted(rebuild.PROTECTED) + ["kube-anything", "aks-anything", "istio-anything"]:
            with self.subTest(name=name):
                self.refuses("is protected", self.contract, deleteNamespaces=[name])

    def test_contract_inside_a_repository_is_refused(self):
        path = self.repo / "contract.json"
        path.write_text(json.dumps(self.data), encoding="utf-8")
        self.refuses("outside both", rebuild.load_contract, path, self.repo)

    def test_wrong_cluster_marker_branch_or_approver(self):
        rebuild.check(self.contract(), self.repo)
        base = copy.deepcopy(self.fake.marker)
        for reason, change in (("does not mark", {"purpose": "other"}), ("does not mark", {"clusterUid": FIRST}),
                               ("expired", {"expires": "2020-01-01T00:00:00Z"}), ("ISO time", {"expires": ""}),
                               ("needs a zone", {"expires": "2099-01-01T00:00:00"})):
            with self.subTest(change=change):
                self.fake.marker = {**base, **change}
                self.refuses(reason, rebuild.check, self.contract(), self.repo)
        self.fake.marker = base
        self.fake.can_write = "yes"
        self.refuses("its own approval", rebuild.check, self.contract(), self.repo)
        rebuild.check(self.contract(sharedApprovalAcceptedBy="a person"), self.repo)
        self.fake.can_write = "no"
        for uid, reason in ((FIRST, "forbidden"), ("3" * 8, "not the cluster")):
            self.fake.lists["namespaces"][0] = ns("kube-system", uid)
            self.refuses("STOP.*" + reason, rebuild.check, self.contract(), self.repo)
        self.fake.lists["namespaces"][0] = ns("kube-system", TARGET)
        subprocess.run(["git", "-C", str(self.repo), "symbolic-ref", "HEAD", "refs/heads/engineering"], check=True)
        self.refuses("not on rebuild/second", rebuild.check, self.contract(), self.repo)

    def test_an_undecided_namespace_stops_everything(self):
        self.fake.lists["namespaces"].append(ns("somebody-elses-app"))
        self.refuses("undecided.*somebody-elses-app", rebuild.make_plan, self.fake, self.contract())

    def test_a_namespace_the_platform_calls_is_refused(self):
        hook = {"webhooks": [{"clientConfig": {"service": {"namespace": "uk8s-old-agent", "name": "x"}}}]}
        conversion = {"spec": {"conversion": {"webhook": {"clientConfig": {"service": {"namespace": "uk8s-old-agent"}}}}}}
        for kind, item in (("validatingwebhookconfigurations.admissionregistration.k8s.io", hook),
                           ("mutatingwebhookconfigurations.admissionregistration.k8s.io", hook),
                           ("apiservices.apiregistration.k8s.io", {"spec": {"service": {"namespace": "uk8s-old-agent"}}}),
                           ("customresourcedefinitions.apiextensions.k8s.io", conversion)):
            with self.subTest(kind=kind):
                self.fake.lists[kind] = [item]
                self.refuses("webhook or API", rebuild.make_plan, self.fake, self.contract())
                del self.fake.lists[kind]

    def test_stored_data_needs_a_person(self):
        self.fake.lists["persistentvolumeclaims"] = [{"metadata": {"name": "d", "namespace": "uk8s-agent-b"}}]
        self.refuses("stored data", rebuild.make_plan, self.fake, self.contract())
        self.plan(dataLossApproved=["uk8s-agent-b"])

    def test_running_gitops_is_refused(self):
        self.fake.lists["namespaces"][3] = ns("uk8s-old-agent", kustomize__x="", **{
            "kustomize.toolkit.fluxcd.io__name": "agents", "kustomize.toolkit.fluxcd.io__namespace": "flux-system"})
        self.refuses("not suspended", rebuild.make_plan, self.fake, self.contract())
        item = {"metadata": {"name": "agents", "namespace": "flux-system"}, "spec": {"suspend": True}}
        self.fake.lists["kustomizations.kustomize.toolkit.fluxcd.io"] = [item]
        self.plan()
        self.fake.lists["applications.argoproj.io"] = [{"metadata": {"name": "a"}, "spec": {
            "destination": {"namespace": "uk8s-agent-b"}, "syncPolicy": {"automated": {}}}}]
        self.refuses("still syncs", rebuild.make_plan, self.fake, self.contract())

    def test_nothing_is_deleted_without_this_exact_approval(self):
        plan = self.plan()
        self.refuses("must approve", self.execute, plan, approve=False)
        self.fake.marker.update(approvedPlan="0" * 64, approvedBy="a person")
        self.refuses("must approve", self.execute, plan, approve=False)
        self.fake.marker.update(approvedPlan=rebuild.digest(plan), approvedBy="")
        self.refuses("must approve", self.execute, plan, approve=False)

    def test_dry_run_is_the_default(self):
        plan = self.plan()
        self.fake.marker.update(approvedPlan=rebuild.digest(plan), approvedBy="a person")
        with contextlib.redirect_stdout(io.StringIO()):
            rebuild.delete(self.fake, self.fake.marker, self.contract(), plan, False)
        self.assertEqual(self.fake.deleted, [])

    def test_a_changed_cluster_or_an_old_plan_is_refused(self):
        plan = self.plan()
        self.fake.lists["namespaces"][3] = ns("uk8s-old-agent", "a-new-uid")
        self.refuses("cluster changed", self.execute, plan)
        plan = {**self.plan(), "created": (rebuild.now() - dt.timedelta(hours=25)).isoformat()}
        self.refuses("older than 24", self.execute, plan)

    def test_an_approved_plan_deletes_only_its_namespaces(self):
        self.execute(self.plan())
        self.assertEqual(self.fake.deleted, ["uk8s-agent-b", "uk8s-old-agent"])
        self.assertEqual([i["metadata"]["name"] for i in self.fake.lists["namespaces"]], ["kube-system", "kagent", "dice"])

    def test_a_cluster_swap_midway_stops(self):
        def swap(fake):
            fake.lists["namespaces"][0] = ns("kube-system", FIRST)
        self.fake.after_delete = swap
        with self.assertRaisesRegex(rebuild.Refused, "STOP"):
            self.execute(self.plan())
        self.assertEqual(len(self.fake.deleted), 1)

    def test_platform_damage_is_reported(self):
        def lose(fake):
            fake.lists["namespaces"] = [i for i in fake.lists["namespaces"] if i["metadata"]["name"] != "dice"]
        self.fake.after_delete = lose
        with self.assertRaisesRegex(rebuild.Refused, "PLATFORM DAMAGE.*dice"):
            self.execute(self.plan())

    def test_lost_replicas_are_reported(self):
        def shrink(fake):
            fake.lists["deployments.apps"][0]["status"]["availableReplicas"] = 1
        self.fake.after_delete = shrink
        with self.assertRaisesRegex(rebuild.Refused, "fewer ready replicas"):
            self.execute(self.plan())

    def test_an_unreadable_cluster_is_a_refusal_not_an_empty_one(self):
        real = RealCluster("x")
        with mock.patch.object(rebuild.subprocess, "run", return_value=SimpleNamespace(returncode=1, stdout="", stderr="Forbidden")):
            with self.assertRaisesRegex(rebuild.Refused, "Forbidden"):
                real.items("namespaces", {"namespaces"})

    def test_the_tool_never_removes_finalizers_or_forces(self):
        text = (ROOT / "tools/rebuild/rebuild.py").read_text(encoding="utf-8")
        for word in ("--force", "--grace-period", "/finalize", '"finalizers":', '"apply"', '"replace"', 'run("patch"', 'run("edit"'):
            self.assertNotIn(word, text)


RealCluster = rebuild.Cluster


class Compare(unittest.TestCase):
    def test_golden_files_are_current(self):
        self.assertEqual(golden.main(["--check"]), 0)

    def rows(self, change=lambda docs: docs):
        source = ROOT / "examples/golden/kagent-1.0.1/sentinel.yaml.txt"
        docs = change(rebuild.documents(source))
        with mock.patch.object(rebuild, "documents", side_effect=[docs, rebuild.documents(source)]):
            return {r["object"]: r for r in rebuild.compare("ours", "golden")}

    def test_identical_matches(self):
        self.assertEqual({r["result"] for r in self.rows().values()}, {"matches"})

    def test_every_golden_object_is_required(self):
        count = len(rebuild.documents(ROOT / "examples/golden/kagent-1.0.1/sentinel.yaml.txt"))
        for i in range(1, count):
            rows = self.rows(lambda docs: docs[:i] + docs[i + 1:])
            self.assertEqual([r["result"] for r in rows.values() if r["result"] != "matches"], ["missing"], i)

    def test_weakened_controls_are_reported(self):
        def edit(kind, apply):
            def change(docs):
                docs = copy.deepcopy(docs)
                apply(next(d for d in docs if d["kind"] == kind and (kind != "AgentgatewayPolicy" or "traffic" in d["spec"])))
                return docs
            return change
        cases = {
            "permissive mTLS": edit("PeerAuthentication", lambda d: d["spec"]["mtls"].update(mode="PERMISSIVE")),
            "optional JWT": edit("AgentgatewayPolicy", lambda d: d["spec"]["traffic"]["jwtAuthentication"].update(mode="Optional")),
            "no rate limit": edit("AgentgatewayPolicy", lambda d: d["spec"]["traffic"].pop("rateLimit")),
            "extra tool": edit("Agent", lambda d: d["spec"]["template"]["inline"]["tools"][0]["mcp"]["tools"].append("k8s_delete_resource")),
            "extra expression": edit("AgentgatewayPolicy", lambda d: d["spec"]["traffic"]["authorization"]["policy"]["matchExpressions"].append("true")),
            "open network": edit("NetworkPolicy", lambda d: d["spec"].update(policyTypes=["Ingress"])),
            "ingress added to deny all": edit("NetworkPolicy", lambda d: d["spec"].update(ingress=[{}])),
            "allow nothing made to allow": edit("AuthorizationPolicy", lambda d: d["spec"].update(rules=[{}])),
            "port exception": edit("PeerAuthentication", lambda d: d["spec"].update(portLevelMtls={"80": {"mode": "DISABLE"}})),
            "second action": edit("AgentgatewayPolicy", lambda d: d["spec"]["traffic"].update(extAuth={})),
            "mesh label": edit("Namespace", lambda d: d["metadata"]["labels"].pop("istio.io/rev")),
        }
        for name, change in cases.items():
            with self.subTest(name):
                self.assertIn("differs", {r["result"] for r in self.rows(change).values()})

    def test_subset_is_strict_only_about_what_can_open_a_control(self):
        self.assertEqual(rebuild.subset({"a": 1}, {"a": 1, "b": 2}), [])
        self.assertTrue(rebuild.subset({"a": 1}, {"a": 1, "b": 2}, strict=True))
        self.assertEqual(rebuild.subset({"port": 53}, {"port": 53, "protocol": "TCP"}, strict=True), [])
        self.assertTrue(rebuild.subset({"port": 53}, {"port": 53, "protocol": "UDP"}, strict=True))
        self.assertTrue(rebuild.subset({"spec": {}}, {"spec": {"rules": [{}]}}))
        self.assertEqual(rebuild.subset({}, {"spec": {"finalizers": ["kubernetes"]}}), [])
        self.assertTrue(rebuild.subset({"x": ["a"]}, {"x": ["a", "b"]}))

    def test_the_reference_explains_every_security_object(self):
        text = (ROOT / "examples/golden/REFERENCE.md").read_text(encoding="utf-8")
        docs = rebuild.documents(ROOT / "examples/golden/kagent-1.0.1/sentinel.yaml.txt")
        for doc in docs:
            if "test" in doc["metadata"]["name"] or doc["kind"] in ("ServiceAccount", "RoleBinding", "Role", "Job", "ConfigMap"):
                continue
            if doc["kind"] == "HTTPRoute" and not doc["metadata"]["name"].endswith("-agent-route"):
                continue
            if doc["kind"] == "AgentgatewayBackend" and doc["metadata"]["name"].endswith("-agent"):
                continue
            self.assertRegex(text, f"kind: {doc['kind']}\\nmetadata:\\n  name: {doc['metadata']['name']}\\n")

    def test_every_request_renders_and_has_a_result(self):
        folder = ROOT / "examples/golden"
        names = lambda p: {f.name for f in (folder / p).iterdir()}  # noqa: E731
        self.assertEqual(names("kro/requests"), names("kagent-1.0.1"))

    def test_golden_agents_carry_every_layer(self):
        for path in sorted((ROOT / "examples/golden/kagent-1.0.1").glob("*")):
            kinds = {d["kind"] for d in rebuild.documents(path)}
            self.assertLessEqual({"Namespace", "ServiceAccount", "ModelConfig", "WorkerPool", "Harness", "Agent", "HTTPRoute",
                                  "AgentgatewayPolicy", "PeerAuthentication", "AuthorizationPolicy", "NetworkPolicy"}, kinds, path.name)


class Install(unittest.TestCase):
    def setUp(self):
        self.repo = pathlib.Path(tempfile.mkdtemp()).resolve() / "work"
        self.git("init", "-q", "-b", "rebuild/second", cwd=False)
        (self.repo / "AGENTS.md").write_text("# Ours\n\nKeep this.\n")
        self.commit()

    def git(self, *args, cwd=True):
        subprocess.run(["git", *(["-C", str(self.repo)] if cwd else []), *args, *([] if cwd else [str(self.repo)])], check=True,
                       capture_output=True)

    def commit(self):
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.test", "commit", "-qm", "x")

    def run_tool(self, *args, branch="rebuild/second"):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = install_rules.main([str(self.repo), "--branch", branch, *args])
        return code, out.getvalue()

    def test_dry_run_writes_nothing(self):
        self.assertEqual(self.run_tool()[0], 0)
        self.assertEqual(sorted(p.name for p in self.repo.iterdir()), [".git", "AGENTS.md"])

    def test_install_and_again(self):
        self.assertEqual(self.run_tool("--write")[0], 0)
        text = (self.repo / "AGENTS.md").read_text()
        self.assertTrue(text.startswith("# Ours\n\nKeep this.\n"))
        self.assertEqual(text.count(install_rules.START), 1)
        self.assertIn(install_rules.START, (self.repo / "CLAUDE.md").read_text())
        for home in (".claude", ".agents"):
            self.assertTrue((self.repo / home / "skills/align-v2-cluster/SKILL.md").is_file())
        for path in ("rules/rebuild.md", "tools/rebuild/rebuild.py", "examples/golden/kagent-1.0.1/sentinel.yaml.txt"):
            self.assertTrue((self.repo / install_rules.VENDOR / path).is_file(), path)
        self.commit()
        self.assertEqual(self.run_tool("--write")[0], 0)
        self.assertEqual((self.repo / "AGENTS.md").read_text(), text)

    def test_the_installed_copy_works(self):
        self.run_tool("--write")
        vendor = self.repo / install_rules.VENDOR
        done = subprocess.run([sys.executable, "-B", "tools/rebuild/golden.py", "--check"], cwd=vendor, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        sample = "examples/golden/kagent-1.0.1/sentinel.yaml.txt"
        done = subprocess.run([sys.executable, "-B", "tools/rebuild/rebuild.py", "compare", sample, sample], cwd=vendor)
        self.assertEqual(done.returncode, 0)

    def test_refusals(self):
        self.assertEqual(self.run_tool("--write", branch="other")[0], 1)
        (self.repo / "dirty").write_text("x")
        self.assertIn("uncommitted", self.run_tool("--write")[1])
        self.commit()
        mine = self.repo / ".claude/skills/naming/SKILL.md"
        mine.parent.mkdir(parents=True)
        mine.write_text("ours")
        self.commit()
        self.assertIn("not written by this tool", self.run_tool("--write")[1])
        self.assertEqual(mine.read_text(), "ours")
        self.assertFalse((self.repo / install_rules.VENDOR).exists())

    def test_the_role_names_every_limit(self):
        for text in (install_rules.BLOCK, (ROOT / "AGENTS.md").read_text(encoding="utf-8")):
            for words in ("rebuild.py check", "discover.py", "baseline", "not an empty environment", "live V2 cluster", "first engineering cluster", "DICE platform layer", "protected branch",
                          "rebuild.py delete", "finalizer", "weaken a control", "Agent Substrate", "PASS receipt", "guess", "Secret"):
                self.assertIn(words, " ".join(text.split()), words)


class Rollout(unittest.TestCase):
    OK = {"result": {"task": {"status": {"state": "TASK_STATE_COMPLETED"}, "artifacts": [{"parts": [{"text": "ABC"}]}]}}}

    def test_http_200_is_not_enough(self):
        self.assertTrue(rollout_test.completed(self.OK, "ABC"))
        failed = copy.deepcopy(self.OK)
        failed["result"]["task"]["status"]["state"] = "TASK_STATE_FAILED"
        for body in (None, [], {}, {"error": {}, **self.OK}, failed):
            self.assertFalse(rollout_test.completed(body, "ABC"))
        self.assertFalse(rollout_test.completed(self.OK, "OTHER"))

    def run_role(self, role, answers):
        """answers: token -> (status, body) or an exception; 'http' for plain HTTP."""
        def call(url, token, text, ca, timeout=0):
            answer = answers["http" if url.startswith("http:") else token]
            if isinstance(answer, Exception):
                raise answer
            if answer == "good":
                body = copy.deepcopy(self.OK)
                body["result"]["task"]["artifacts"][0]["parts"][0]["text"] = text.rsplit(" ", 1)[1].upper()
                return 200, body
            return answer, None
        fn = rollout_test.allowed if role == "allowed" else rollout_test.stranger
        args = ("https://h/a", "a.b.c", "other", "ca", 0.05) if role == "allowed" else ("https://h/a", "a.b.c", "ca", 0.05)
        with mock.patch.object(rollout_test, "call", call), mock.patch.object(rollout_test.time, "sleep"), \
                contextlib.redirect_stdout(io.StringIO()):
            results = list(fn(*args))
        return len(results) == (5 if role == "allowed" else 2) and all(r[1] for r in results)

    GOOD = {"a.b.c": "good", None: 401, "a.b.Ac": 401, "a.b.A": 401, "other": 403, "http": OSError()}

    def test_allowed(self):
        self.assertTrue(self.run_role("allowed", self.GOOD))
        for key, value in (("a.b.c", 200), ("a.b.c", 403), (None, "good"), (None, OSError()), ("a.b.A", "good"),
                           ("a.b.A", 500), ("other", "good"), ("other", TimeoutError()), ("http", "good"), ("http", 301),
                           ("http", 401)):
            with self.subTest(key=key, value=value):
                self.assertFalse(self.run_role("allowed", {**self.GOOD, key: value}))

    def test_stranger(self):
        self.assertTrue(self.run_role("stranger", {None: 401, "a.b.c": 403}))
        for answers in ({None: 401, "a.b.c": "good"}, {None: 401, "a.b.c": 401}, {None: 401, "a.b.c": OSError()},
                        {None: OSError(), "a.b.c": 403}, {None: 403, "a.b.c": 403}, {None: "good", "a.b.c": 403}):
            with self.subTest(answers=answers):
                self.assertFalse(self.run_role("stranger", answers))

    def test_the_jobs_use_two_identities_and_never_retry(self):
        text = (ROOT / "examples/golden/rollout-tests/rollout.yaml.txt").read_text(encoding="utf-8")
        self.assertEqual(text.count("serviceAccountName: uk8s-rollout-"), 2)
        self.assertEqual(text.count("backoffLimit: 0"), 2)
        self.assertNotIn("kind: Secret", text)


if __name__ == "__main__":
    unittest.main()
