"""Verify managed AKS worker networking stays scoped to the intended pool."""
from ipaddress import IPv4Address
import json
from pathlib import Path
import runpy
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
RENDER = runpy.run_path(str(ROOT / "scripts/stack/aks-worker-network.py"))["render"]
RESOLVERS = [str(IPv4Address(value)) for value in (0xA9FE0A0A, 0xA9FE0A0B)]
DNS_EGRESS = [{"toCIDR": [resolver + "/32" for resolver in RESOLVERS],
               "toPorts": [{"ports": [{"port": "53", "protocol": protocol} for protocol in ("UDP", "TCP")]}]}]


class AksWorkerNetworkTest(unittest.TestCase):
    def test_scopes_managed_istio_and_local_dns_to_the_worker_pool(self):
        network, dns, test_dns = RENDER("uk8s-lookout-review", "asm-1-31", ",".join(RESOLVERS))["items"]
        self.assertEqual(network["spec"]["podSelector"]["matchLabels"],
                         {"ate.dev/worker-pool": "uk8s-lookout-review-workers"})
        self.assertEqual(network["spec"]["egress"][0]["ports"], [{"port": 15012, "protocol": "TCP"}])
        self.assertEqual(dns["spec"]["endpointSelector"], network["spec"]["podSelector"])
        self.assertEqual(dns["spec"]["egress"], DNS_EGRESS)
        self.assertEqual(test_dns["spec"]["egress"], DNS_EGRESS)
        self.assertEqual(test_dns["metadata"]["namespace"], "uk8s-stack-checks")
        self.assertEqual(test_dns["spec"]["endpointSelector"]["matchLabels"],
                         {"app.kubernetes.io/name": "uk8s-lookout-review-test",
                          "app.kubernetes.io/part-of": "uk8s-lookout-review"})
        self.assertEqual(len(RENDER("uk8s-lookout-review", "asm-1-31")["items"]), 1)

    def test_requires_managed_revision_and_catalog_namespace(self):
        for values in (("kube-system", "asm-1-31"), ("uk8s-agent", "latest")):
            with self.subTest(values=values), self.assertRaises(ValueError):
                RENDER(*values, ",".join(RESOLVERS))

    def test_rejects_missing_duplicate_or_non_local_resolvers(self):
        for resolvers in ("", RESOLVERS[0], ",".join([RESOLVERS[0]] * 2),
                          ",".join([RESOLVERS[0], "192.0.2.12"])):
            with self.subTest(resolvers=resolvers), self.assertRaisesRegex(ValueError, "link-local"):
                RENDER("uk8s-agent", "asm-1-31", resolvers)

    def test_skills_renderer_includes_only_the_supplied_link_local_resolvers(self):
        command = [sys.executable, "-I", str(ROOT / "scripts/real-tools/render.py"), "aks-local-dns",
                   "uk8s-platform-skills", "uk8s-skills-registry"]
        result = subprocess.run([*command, ",".join(RESOLVERS)], check=True, text=True, capture_output=True)
        policy, = json.loads(result.stdout)["items"]
        self.assertEqual(policy["spec"]["egress"], DNS_EGRESS)
        for invalid in ("", "192.0.2.1,192.0.2.2"):
            failed = subprocess.run([*command, invalid], text=True, capture_output=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("link-local", failed.stderr)
            self.assertEqual(failed.stdout, "")
