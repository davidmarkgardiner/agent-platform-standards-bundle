"""Discovery only reads, never shows a credential, never turns "cannot read" into "nothing there", and sees what got worse."""

import contextlib
import copy
import io
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools" / "rebuild")]

import discover  # noqa: E402
import rebuild  # noqa: E402

NS = "uk8s-sentinel-investigator"
READY = {"conditions": [{"type": "Ready", "status": "True"}]}


def found():
    docs = rebuild.documents(ROOT / "examples/golden/kagent-1.0.1/sentinel.yaml.txt")
    kind = lambda name: [{**copy.deepcopy(d), "status": copy.deepcopy(READY)} for d in docs if d["kind"] == name]  # noqa: E731
    result = {name: [] for name in discover.KINDS}
    result.update(agents=kind("Agent"), harnesses=kind("Harness"), pools=kind("WorkerPool"), models=kind("ModelConfig"),
                  servers=kind("RemoteMCPServer"), routes=kind("HTTPRoute"), policies=kind("AgentgatewayPolicy"),
                  backends=kind("AgentgatewayBackend"), peerAuth=kind("PeerAuthentication"), authz=kind("AuthorizationPolicy"),
                  network=kind("NetworkPolicy"), secureAgents=[{"metadata": {"name": NS}, "status": READY}])
    result["deployments"] = [{"metadata": {"name": "w", "namespace": NS}, "status": {"availableReplicas": 2}}]
    result["pods"] = [{"metadata": {"name": "w-5f99744c6d-j2cmv", "namespace": NS},
                       "status": {"containerStatuses": [{"restartCount": 1}]}}]
    return result


class Inventory(unittest.TestCase):
    def test_the_golden_agent_has_no_findings_and_is_connected(self):
        agent, = discover.inventory(found(), [])["agents"]
        self.assertEqual(agent["findings"], [])
        self.assertTrue(agent["ready"])
        self.assertEqual(agent["model"], f"{NS}/{NS}-model")
        self.assertEqual([t["server"] for t in agent["tools"]], [f"{NS}/uk8s-k8s-reader-mcp"])
        self.assertEqual(agent["pool"], NS + "-workers")

    def test_each_weakness_is_found(self):
        cases = {
            "SUB-001": lambda f: f["pools"].clear(), "SUB-002 harness": lambda f: f["harnesses"][0]["spec"].update(claude={}),
            "SUB-002 not created": lambda f: f["secureAgents"].clear(),
            "SEC-002": lambda f: f["agents"][0]["spec"]["template"]["inline"]["tools"][0]["mcp"].pop("tools"),
            "MAP-002 a tool": lambda f: f["servers"].clear(), "MAP-002 its model": lambda f: f["models"].clear(),
            "SEC-005": lambda f: f["models"][0]["spec"].update(apiKeySecret={"name": "k"}),
            "SEC-008 no gateway": lambda f: f["routes"].clear(), "SEC-008 route": lambda f: f["policies"].clear(),
            "MSH-001": lambda f: f["peerAuth"][0]["spec"]["mtls"].update(mode="PERMISSIVE"),
            "SEC-006": lambda f: f["network"].clear(),
        }
        for rule, change in cases.items():
            with self.subTest(rule):
                data = found()
                change(data)
                findings = discover.inventory(data, [])["agents"][0]["findings"]
                self.assertTrue([x for x in findings if x.startswith(rule)], findings)

    def test_a_pre_1_0_agent_is_seen_with_its_connections(self):
        data = found()
        data["legacyAgents"] = [{"metadata": {"name": "old", "namespace": "team"}, "status": READY, "spec": {"declarative": {
            "modelConfig": "m", "tools": [{"mcpServer": {"name": "s", "toolNames": ["a"]}}, {"agent": {"name": "other"}}]}}}]
        data["legacyModels"] = [{"metadata": {"name": "m", "namespace": "team"}, "spec": {"provider": "OpenAI"}}]
        data["legacyServers"] = [{"metadata": {"name": "s", "namespace": "team"}, "spec": {"url": "https://s.example.test/mcp"}}]
        old = next(a for a in discover.inventory(data, [])["agents"] if a["id"] == "team/old")
        self.assertEqual((old["model"], old["tools"], old["subagents"]), ("team/m", [{"server": "team/s", "tools": ["a"]}], ["other"]))
        self.assertTrue(old["findings"][0].startswith("SUB-001 pre-1.0"))

    def test_no_prompt_or_credential_reaches_the_files_or_a_map_without_prompts(self):
        data = found()
        secret = "hunter" + "-two"
        data["agents"][0]["spec"]["template"]["inline"]["systemPrompt"] = secret
        data["agents"][0]["metadata"]["annotations"] = {"a": secret}
        data["models"][0]["spec"]["openAI"]["baseUrl"] = f"https://u:{secret}@h.example.test/v1?key={secret}#{secret}"
        data["servers"][0]["spec"].update(url=f"https://h.example.test/mcp?t={secret}", headersFrom=[{"value": secret}])
        result = discover.inventory(data, [])
        for text in (json.dumps(result), discover.catalog(result, "now"), discover.page(result, "now"),
                     json.dumps(discover.baseline(data, []))):
            self.assertNotIn(secret, text)
            self.assertNotIn("investigate one cluster", text)

    def test_the_prompt_is_in_the_map_only_and_credentials_in_it_are_hidden(self):
        data = found()
        inline = data["agents"][0]["spec"]["template"]["inline"]
        secrets = ["sk-" + "a1B2" * 6, "glpat-" + "x9" * 10, "ey" + "J" + "hbGciOiJI" + ".abcdef" * 2, "pass" + "word: hunter-two",
                   "Bearer " + "abcd1234" * 3, "https://" + "user:letmein@h.example.test", "Q7" + "xZ" * 20,
                   "-----BEGIN " + "PRIVATE KEY-----\nMIIabc"]
        for secret in secrets:
            with self.subTest(secret[:8]):
                inline["systemPrompt"] = f"Investigate politely. Use {secret}"
                shown = discover.prompts(data)[f"{NS}/{NS}-agent"]
                self.assertIn("Investigate politely.", shown["text"])
                self.assertGreater(shown["hidden"], 0)
                self.assertNotIn(secret.split("://")[-1].split("@")[0], shown["text"])
                self.assertIn("Investigate politely.", discover.page(discover.inventory(data, []), "now", discover.prompts(data)))
        inline["systemPrompt"] = "Never print a token or a password. Read uk8s-sentinel-investigator/uk8s-k8s-reader-mcp."
        shown = discover.prompts(data)[f"{NS}/{NS}-agent"]
        self.assertEqual((shown["text"], shown["hidden"]), (inline["systemPrompt"], 0))
        inline.pop("systemPrompt")
        self.assertTrue(discover.prompts(data)[f"{NS}/{NS}-agent"]["note"])

    def test_an_agent_that_points_at_a_template_shows_the_templates_settings(self):
        data = found()
        before, spec = discover.inventory(data, [])["agents"], data["agents"][0]["spec"]
        data["templates"] = [{"metadata": {"name": "t", "namespace": NS}, "spec": spec["template"]["inline"]}]
        spec["template"] = {"ref": {"name": "t"}}
        self.assertEqual(discover.inventory(data, [])["agents"], before)
        self.assertIn("investigate one cluster", discover.prompts(data)[f"{NS}/{NS}-agent"]["text"])
        self.assertEqual(len(discover.skill_sources(data)), 1)
        data["templates"] = []
        self.assertIn("MAP-002 the AgentTemplate it names was not found", discover.inventory(data, [])["agents"][0]["findings"])

    def test_skills_are_linked_without_their_address(self):
        data = found()
        row, = discover.skill_sources(data)
        self.assertEqual(row[:2], [f"{NS}/{NS}-agent", "uk8s-cluster-health-triage"])
        self.assertTrue(row[2].startswith("sha256:"))
        data["legacyAgents"] = [{"metadata": {"name": "old", "namespace": "team"},
                                 "spec": {"skills": {"refs": ["registry.example.test/skills/triage:1"]}}}]
        self.assertEqual(discover.skill_sources(data)[1], ["team/old", "triage:1", "not pinned to a digest or commit"])

    def test_names_from_the_cluster_cannot_run_in_the_page(self):
        data = found()
        data["agents"][0]["metadata"]["name"] = "</script><img src=x onerror=alert(1)>"
        data["agents"][0]["spec"]["template"]["inline"]["systemPrompt"] = "</script><img src=x>"
        page = discover.page(discover.inventory(data, []), "<b>", discover.prompts(data), [["a", "</script><img>", "x"]])
        self.assertEqual(page.count("</script>"), 2)
        self.assertNotIn("<img", page)
        self.assertNotIn("innerHTML", page)
        self.assertNotRegex(page, r"(src|href)=.https?:")

    def test_unreadable_is_unknown_not_empty(self):
        def run(context, *args):
            if args[0] == "api-resources":
                return 0, "agents.api.kagent.dev\npods\n", ""
            return (1, "", "Forbidden") if args[1] == "agents.api.kagent.dev" else (0, '{"items": []}', "")
        data, unknown = discover.collect("c", run)
        self.assertEqual(unknown, ["agents: Forbidden"])
        result = discover.inventory(data, unknown)
        self.assertIn("agents: Forbidden", discover.catalog(result, "now"))
        self.assertIn("incomplete", discover.page(result, "now"))

    def test_it_only_lists(self):
        calls = []

        def run(context, *args):
            calls.append(args)
            return 0, "\n".join(discover.KINDS.values()) if args[0] == "api-resources" else '{"items": []}', ""
        discover.collect("c", run)
        self.assertEqual({a[0] for a in calls}, {"api-resources", "get"})
        self.assertFalse([a for a in calls if "secret" in " ".join(a) or "configmap" in " ".join(a)])


class Baseline(unittest.TestCase):
    def test_nothing_changed(self):
        self.assertEqual(discover.worse(discover.baseline(found(), []), discover.baseline(found(), [])), [])

    def test_what_got_worse_is_seen(self):
        cases = (lambda f: f["agents"].clear(), lambda f: f["agents"][0]["status"].update(conditions=[]),
                 lambda f: f["deployments"][0]["status"].update(availableReplicas=1), lambda f: f["models"].clear(),
                 lambda f: f["pods"][0]["status"]["containerStatuses"][0].update(restartCount=2), lambda f: f["network"].pop(),
                 lambda f: f["servers"][0]["status"].update(conditions=[{"type": "Ready", "status": "False"}]))
        for change in cases:
            after = found()
            change(after)
            self.assertTrue(discover.worse(discover.baseline(found(), []), discover.baseline(after, [])))
        self.assertTrue(discover.worse(discover.baseline(found(), []), discover.baseline(found(), ["agents: Forbidden"])))

    def test_better_is_not_worse(self):
        before = found()
        before["deployments"][0]["status"]["availableReplicas"] = 1
        before["network"].pop()
        self.assertEqual(discover.worse(discover.baseline(before, []), discover.baseline(found(), [])), [])

    def test_the_command_fails_when_worse(self):
        import tempfile
        folder = pathlib.Path(tempfile.mkdtemp())
        after = found()
        after["agents"].clear()
        for name, data in (("a", found()), ("b", after)):
            (folder / name).write_text(json.dumps(discover.baseline(data, [])))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(discover.main(["compare", str(folder / "a"), str(folder / "b")]), 1)
            self.assertEqual(discover.main(["compare", str(folder / "a"), str(folder / "a")]), 0)


if __name__ == "__main__":
    unittest.main()
