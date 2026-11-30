"""Offline checks of the controller sidecar and catalog mTLS policy."""
from pathlib import Path
import runpy
import unittest

MESH = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/stack/controller-mesh.py"))


class ControllerMeshTest(unittest.TestCase):
    def test_patch_limits_interception_to_a2a_port(self):
        patch = MESH["deployment_patch"]("asm-1-31")["spec"]["template"]["metadata"]
        self.assertEqual(patch["labels"], {"istio.io/rev": "asm-1-31"})
        self.assertEqual(patch["annotations"]["traffic.sidecar.istio.io/includeInboundPorts"], "8083")
        self.assertEqual(patch["annotations"]["traffic.sidecar.istio.io/includeOutboundIPRanges"], "")
        with self.assertRaises(ValueError):
            MESH["deployment_patch"]("default")

    def test_catalog_a2a_deny_requires_the_application_gateway_mesh_identity(self):
        policy = MESH["authorization"]()
        self.assertEqual(policy["metadata"]["namespace"], "kagent")
        self.assertEqual(policy["spec"]["action"], "DENY")
        (rule,) = policy["spec"]["rules"]
        self.assertEqual(rule["from"][0]["source"]["notPrincipals"],
                         ["cluster.local/ns/uk8s-stack-app/sa/uk8s-stack-app"])
        self.assertEqual(rule["to"][0]["operation"], {"ports": ["8083"], "paths": ["/agents/uk8s-*"]})
