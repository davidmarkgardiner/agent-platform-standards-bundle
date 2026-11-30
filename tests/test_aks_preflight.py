"""Offline tests for AKS context and service mesh validation."""
import io
import json
import runpy
from pathlib import Path
import unittest
from unittest.mock import patch

PREFLIGHT = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/stack/aks-preflight.py"))
VERIFY = PREFLIGHT["verify"]


class AksPreflightTest(unittest.TestCase):
    def setUp(self):
        self.aks = {"provisioningState": "Succeeded", "fqdn": "public.example.test",
                    "privateFqdn": "private.example.test",
                    "serviceMeshProfile": {"mode": "Istio", "istio": {"revisions": ["asm-1-30"]}}}
        self.api = {"server": "https://private.example.test:443"}
        self.config = {"clusters": [{"cluster": self.api}]}

    def test_private_and_public_endpoints(self):
        VERIFY(self.aks, self.config, "asm-1-30")
        self.api["server"] = "https://public.example.test"
        VERIFY(self.aks, self.config, "asm-1-30")

    def test_wrong_context_and_unverified_tls_are_rejected(self):
        self.api["server"] = "https://wrong.example.test"
        with self.assertRaisesRegex(ValueError, "not bound"):
            VERIFY(self.aks, self.config, "asm-1-30")
        self.api.update(server="https://public.example.test", **{"insecure-skip-tls-verify": True})
        with self.assertRaisesRegex(ValueError, "verified HTTPS"):
            VERIFY(self.aks, self.config, "asm-1-30")

    def test_unavailable_revision_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "revision"):
            VERIFY(self.aks, self.config, "asm-1-31")

    def test_substrate_apis_must_both_serve_required_v1_operations(self):
        verify_apis = PREFLIGHT["verify_certificate_apis"]
        discovery = {"groupVersion": "certificates.k8s.io/v1", "resources": []}
        with self.assertRaisesRegex(ValueError, "clustertrustbundles.*podcertificaterequests"):
            verify_apis(discovery)
        discovery["resources"] = [
            {"name": name, "verbs": ["create", "get", "list", "watch"]}
            for name in ("clustertrustbundles", "podcertificaterequests")
        ]
        verify_apis(discovery)
        discovery["resources"][1]["verbs"].remove("watch")
        with self.assertRaisesRegex(ValueError, "podcertificaterequests"):
            verify_apis(discovery)

    def test_only_exact_images_from_the_selected_injector_are_accepted(self):
        verify = PREFLIGHT["verify_injected_images"]
        image = "mcr.microsoft.com/oss/istio/proxyv2:managed-example"
        status = {"revision": "asm-1-31", "containers": ["istio-proxy"], "initContainers": ["istio-init"]}
        annotations = {"sidecar.istio.io/status": json.dumps(status)}
        pod = {"metadata": {"annotations": annotations}, "spec": {
            "containers": [{"name": "istio-proxy", "image": image}],
            "initContainers": [{"name": "istio-init", "image": image}]}}
        verify(pod, "asm-1-31", image)
        for unexpected in (image + ",registry.example.test/app:other", "mcr.microsoft.com/oss/istio/*", ""):
            with self.subTest(unexpected=unexpected), self.assertRaisesRegex(ValueError, "exact references"):
                verify(pod, "asm-1-31", unexpected)
        with self.assertRaisesRegex(ValueError, "selected|select"):
            verify(pod, "asm-1-30", image)
        pod["spec"]["initContainers"] = []
        with self.assertRaisesRegex(ValueError, "status does not match"):
            verify(pod, "asm-1-31", image)

    def test_fresh_catalog_refuses_previous_namespace_request_and_job(self):
        verify = PREFLIGHT["verify_fresh_catalog"]
        name = "uk8s-platform-hello"
        for stale, message in (("", ""), ("graph", "previous catalog graph"), ("namespace", "agent namespaces"),
                               ("request", "SecureAgent inventory"), ("job", "self-test Jobs")):
            with self.subTest(stale=stale):
                namespaces = [name if stale == "namespace" else "uk8s-stack-checks"]
                fixtures = [{"items": [{"metadata": {"name": item}} for item in namespaces]},
                            {"items": [{}] if stale == "request" else []},
                            {"items": [{"metadata": {"name": name + "-test"}}] if stale == "job" else []}]
                resources = {
                    ("crd", "resourcegraphdefinitions.kro.run"): "resourcegraphdefinitions.kro.run\n",
                    ("resourcegraphdefinitions.kro.run", "uk8s-secure-agent"): "uk8s-secure-agent\n" if stale == "graph" else "",
                    ("crd", "secureagents.kro.run"): "secureagents.kro.run\n",
                }
                with patch.dict(verify.__globals__, {"read_json": lambda *_args: fixtures.pop(0)}), \
                        patch("subprocess.check_output", side_effect=lambda argv, **_: resources[tuple(argv[2:4])]):
                    if stale:
                        with self.assertRaisesRegex(ValueError, message):
                            verify(["kubectl"], {name})
                    else:
                        verify(["kubectl"], {name})
                        self.assertEqual(fixtures, [])

    def test_discovery_requires_exact_issuer_and_same_https_origin(self):
        discover = PREFLIGHT["issuer_discovery"]
        issuer = "https://issuer.example.test/aks/"
        uri = issuer + "openid/v1/jwks"
        def reader(discovery):
            return lambda *_args, **_kwargs: io.BytesIO(json.dumps(discovery).encode())

        self.assertEqual(discover(issuer, reader({"issuer": issuer, "jwks_uri": uri})), uri)
        for invalid in ({"issuer": issuer + "other", "jwks_uri": uri},
                        {"issuer": issuer, "jwks_uri": "https://unrelated.example.test/jwks"}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                discover(issuer, reader(invalid))

    def test_proxy_tls_override_and_nonstandard_endpoints_are_rejected(self):
        for extra in ({"proxy-url": "https://proxy.example.test"},
                      {"tls-server-name": "other.example.test"},
                      {"server": "https://public.example.test:8443"},
                      {"server": "https://public.example.test/alternate"}):
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "standard Kubernetes"):
                VERIFY(self.aks, {"clusters": [{"cluster": dict(self.api, **extra)}]}, "asm-1-30")

    def test_azure_and_kubernetes_token_issuers_must_match(self):
        verify_issuer = PREFLIGHT["verify_issuer"]
        verify_issuer("https://issuer.example.test/aks/", "https://issuer.example.test/aks")
        with self.assertRaisesRegex(ValueError, "issuer does not match"):
            verify_issuer("https://issuer.example.test/aks/", "https://unrelated.example.test/aks/")
