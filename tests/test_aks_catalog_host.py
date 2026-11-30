"""Exercise AKS hostname validation before the installer contacts Azure."""
import base64
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SERVERS = [entry["server"] for entry in json.loads((ROOT / "catalog/tools.json").read_text()).values()]
MAX_APP_LENGTH = 253 - max(len(server) + 1 for server in SERVERS)


def app_host(length):
    prefix = "uk8s-proof-east"
    return ".".join((prefix, "a" * 63, "b" * 63, "c" * 63, "d" * (length - len(prefix) - 193)))


class AksCatalogHostTest(unittest.TestCase):
    def test_proof_registry_requires_disposable_approval_before_independent_stages(self):
        with tempfile.TemporaryDirectory() as directory:
            python = Path(directory) / "python3"
            python.write_text(
                "#!/bin/sh\n"
                "case \"$2\" in\n"
                "  */aks-preflight.py) printf '%s\\n' \"$@\" >&2; exit 1 ;;\n"
                "esac\n"
                f'exec {shlex.quote(sys.executable)} "$@"\n'
            )
            python.chmod(0o755)
            env = dict(os.environ, PATH=f"{directory}:{os.environ['PATH']}",
                       STACK_APP_HOST="uk8s-lab.example.test", STACK_AKS_ENV_LABEL="lab",
                       STACK_AKS_CONTEXT="aks-example", STACK_AKS_SUBSCRIPTION="example",
                       STACK_AKS_RESOURCE_GROUP="example", STACK_AKS_ISTIO_REVISION="asm-1-31",
                       STACK_AKS_SKILLS_REPOSITORY="",
                       STACK_AKS_PROOF_SKILLS_IP=str(ipaddress.IPv4Address(0x0A000001)))
            for stage in ("settings", "skills", "catalog", "agent"):
                with self.subTest(stage=stage):
                    result = subprocess.run(
                        ["bash", "scripts/stack/catalog-up.sh", "--cluster", "example", "--only", stage],
                        cwd=ROOT, env=env, capture_output=True, text=True, timeout=10,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("--require-disposable", result.stderr.splitlines())
                    self.assertIn("--require-owner", result.stderr.splitlines())

    def test_aks_hostname_matches_the_configured_environment(self):
        cases = (
            ("proof-east", "uk8s-proof-east.example.test", "preflight reached"),
            ("a" * 58, f"uk8s-{'a' * 58}.example.test", "preflight reached"),
            (None, "uk8s-lab.example.test", "preflight reached"),
            ("proof-east", app_host(MAX_APP_LENGTH), "preflight reached"),
            ("proof-east", app_host(MAX_APP_LENGTH + 1), "invalid STACK_APP_HOST"),
            ("proof-east", "uk8s-lab.example.test", "must start with uk8s-proof-east."),
            ("proof-east", "uk8s-proof-east.-example.test", "invalid STACK_APP_HOST"),
            ("proof-east", f"uk8s-proof-east.{'a' * 64}.test", "invalid STACK_APP_HOST"),
            ("proof-east", "uk8s-proof-east." + ".".join(["a" * 63] * 4), "invalid STACK_APP_HOST"),
            ("-proof", "uk8s--proof.example.test", "invalid STACK_AKS_ENV_LABEL"),
            ("a" * 59, "uk8s-lab.example.test", "invalid STACK_AKS_ENV_LABEL"),
        )
        with tempfile.TemporaryDirectory() as directory:
            python = Path(directory) / "python3"
            python.write_text(
                "#!/bin/sh\n"
                "case \"$2\" in\n"
                "  */aks-preflight.py) echo 'preflight reached' >&2; exit 1 ;;\n"
                "esac\n"
                f'exec {shlex.quote(sys.executable)} "$@"\n'
            )
            python.chmod(0o755)
            env = dict(os.environ, PATH=f"{directory}:{os.environ['PATH']}",
                       STACK_AKS_CONTEXT="aks-example", STACK_AKS_SUBSCRIPTION="example",
                       STACK_AKS_RESOURCE_GROUP="example", STACK_AKS_ISTIO_REVISION="asm-1-31")
            for label, host, expected in cases:
                with self.subTest(label=label, host=host):
                    if label is None:
                        env.pop("STACK_AKS_ENV_LABEL", None)
                    else:
                        env["STACK_AKS_ENV_LABEL"] = label
                    result = subprocess.run(
                        ["bash", "scripts/stack/catalog-up.sh", "--cluster", "example",
                         "--only", "settings"],
                        cwd=ROOT, env=dict(env, STACK_APP_HOST=host), capture_output=True,
                        text=True, timeout=10,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(expected, result.stderr)
                    if expected != "preflight reached":
                        self.assertNotIn("preflight reached", result.stderr)

    @unittest.skipUnless(importlib.util.find_spec("cryptography"), "cryptography is not installed here")
    def test_longest_app_name_generates_a_cert_covering_the_listener_and_tool_hosts(self):
        from cryptography import x509
        host = app_host(MAX_APP_LENGTH)
        self.assertEqual(len(host), MAX_APP_LENGTH)
        self.assertEqual(max(len(f"{server}.{host}") for server in SERVERS), 253)
        result = subprocess.run([sys.executable, "-I", "scripts/stack/prereqs.py", "app-tls", host],
                                cwd=ROOT, capture_output=True, text=True, check=True, timeout=10)
        app_cert = next(item for item in json.loads(result.stdout)["items"] if item["kind"] == "Secret")
        certificate = x509.load_pem_x509_certificate(base64.b64decode(app_cert["data"]["tls.crt"]))
        san = certificate.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        self.assertEqual(san.get_values_for_type(x509.DNSName), [host, "*." + host])
