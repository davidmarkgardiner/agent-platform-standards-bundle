"""AKS CoreDNS override scope tests."""
import runpy
from pathlib import Path
import unittest

RENDER = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/stack/coredns.py"))["aks_config"]


class AksPrivateDnsTest(unittest.TestCase):
    def test_only_the_names_of_the_application_and_its_tools_are_rewritten(self):
        host = "uk8s-lab.stack.example.test"
        tool = "k8s-reader." + host
        config = RENDER(host, [tool, tool])
        self.assertEqual(config["metadata"], {"name": "coredns-custom", "namespace": "kube-system"})
        self.assertEqual(set(config["data"]), {"uk8s-stack-listener.override"})
        rules = config["data"]["uk8s-stack-listener.override"].splitlines()
        self.assertEqual({rule.split()[4] for rule in rules}, {host, tool})
        self.assertTrue(all(rule.split()[5] == "uk8s-stack-app.uk8s-stack-app.svc.cluster.local" for rule in rules))

    def test_refuses_names_outside_the_listener_domain(self):
        with self.assertRaises(SystemExit):
            RENDER("uk8s-lab.stack.example.test", ["unrelated.example.test"])
