"""Offline regression tests for AKS stack health checks."""
import runpy
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
health = runpy.run_path(str(ROOT / "scripts/stack/aks-health.py"))


class AksStackHealthTest(unittest.TestCase):
    def test_rollout_requires_current_generation_and_all_replicas(self):
        deployment = {"kind": "Deployment", "metadata": {"generation": 3}, "spec": {"replicas": 2},
                      "status": {"observedGeneration": 3, "replicas": 2, "availableReplicas": 2, "updatedReplicas": 2}}
        ready = health["rollout_ready"]
        self.assertTrue(ready(deployment))
        deployment["status"]["observedGeneration"] = 2
        self.assertFalse(ready(deployment))
        deployment["status"].update(observedGeneration=3, updatedReplicas=1)
        self.assertFalse(ready(deployment))

        deployment["status"].update(updatedReplicas=2, replicas=3)
        self.assertFalse(ready(deployment))

    def test_gateway_requires_a_matching_listener_and_current_programmed_condition(self):
        gateway = {"metadata": {"generation": 2},
                   "spec": {"listeners": [{"name": "https", "protocol": "HTTPS", "hostname": "gateway.example.test"}]},
                   "status": {"conditions": [{"type": "Programmed", "status": "True", "observedGeneration": 2}],
                              "listeners": [{"name": "https", "attachedRoutes": 1, "conditions": [
                                  {"type": kind, "status": "True", "observedGeneration": 2}
                                  for kind in ("Accepted", "Programmed", "ResolvedRefs")]}]}}
        ready = health["gateway_ready"]
        self.assertTrue(ready(gateway, "gateway.example.test"))
        self.assertFalse(ready(gateway, "elsewhere.example.test"))
        gateway["metadata"]["generation"] = 3
        self.assertFalse(ready(gateway, "gateway.example.test"))

    def test_route_requires_the_selected_gateway_and_current_parent_conditions(self):
        ready = health["route_ready"]
        host, path = "gateway.example.test", "/agents/uk8s-fixture/uk8s-fixture-agent/"
        parent = {"parentRef": {"name": "uk8s-stack-app", "namespace": "uk8s-stack-app", "sectionName": "https"},
                  "conditions": [{"type": kind, "status": "True", "observedGeneration": 2}
                                 for kind in ("Accepted", "ResolvedRefs")]}
        route = {"metadata": {"generation": 2}, "spec": {"hostnames": [host],
                "rules": [{"matches": [{"path": {"type": "PathPrefix", "value": path}}]}]},
                 "status": {"parents": [parent]}}
        self.assertTrue(ready(route, host, path))
        self.assertFalse(ready(route, host, "/another-path"))
        parent["parentRef"]["namespace"] = "another-gateway"
        self.assertFalse(ready(route, host, path))

    def test_workers_require_ready_native_or_traditional_proxy(self):
        ready = health["workers_ready"]
        pod = {"status": {"conditions": [{"type": "Ready", "status": "True"}],
                          "initContainerStatuses": [{"name": "istio-proxy", "ready": True}]}}
        self.assertFalse(ready([]))
        self.assertTrue(ready([pod]))
        pod["status"]["initContainerStatuses"][0]["ready"] = False
        self.assertFalse(ready([pod]))

    def test_daemonset_uses_the_number_of_scheduled_nodes(self):
        daemonset = {"kind": "DaemonSet", "metadata": {"generation": 1},
                     "status": {"observedGeneration": 1, "desiredNumberScheduled": 3,
                                "numberReady": 2, "updatedNumberScheduled": 3}}
        ready = health["rollout_ready"]
        self.assertFalse(ready(daemonset))
        daemonset["status"]["numberReady"] = 3
        self.assertTrue(ready(daemonset))

    def test_readiness_job_requires_an_unambiguous_completion(self):
        passed = health["readiness_job_passed"]
        self.assertFalse(passed({"status": {"active": 1}}))
        job = {"status": {"conditions": [{"type": "Complete", "status": "True"}]}}
        self.assertTrue(passed(job))
        job["status"]["conditions"].append({"type": "FailureTarget", "status": "True"})
        self.assertFalse(passed(job))

    def test_gateway_probe_reports_authentication_response_and_does_not_follow_redirects(self):
        probe = health["gateway_status"]
        with patch.dict(probe.__globals__, {"build_opener": unittest.mock.Mock()}) as scope:
            client = scope["build_opener"].return_value
            client.open.side_effect = HTTPError("https://gateway.example.test/agent", 403, "Forbidden", {}, None)
            self.assertEqual(probe("https://gateway.example.test/agent", None), 403)
            self.assertEqual(client.open.call_args.args[0].method, "GET")
        self.assertIsNone(health["NoRedirect"]().redirect_request(None, None, 302, "", None, "https://elsewhere.test"))
