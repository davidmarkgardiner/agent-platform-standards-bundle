"""Offline verification of the reviewed OCI skills pins."""
import hashlib
import io
import ipaddress
from pathlib import Path
import runpy
import unittest

OCI = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/stack/skills-oci.py"))


class AksSkillsOciTest(unittest.TestCase):
    def setUp(self):
        self.payload = b'{"schemaVersion":2}'
        self.digest = "sha256:" + hashlib.sha256(self.payload).hexdigest()
        self.catalog = {"test-skill": {"reviewed": True, "source": {
            "oci": "<SKILLS_OCI_REPOSITORY>@" + self.digest}}}

    def test_verifies_manifest_at_the_exact_digest(self):
        def open_request(request, *, timeout):
            self.assertEqual(request.full_url, "https://registry.example.test/v2/team/skills/manifests/" + self.digest)
            self.assertGreater(timeout, 0)
            return io.BytesIO(self.payload)

        OCI["verify"]("registry.example.test/team/skills", self.catalog, open_request)

    def test_rejects_response_with_wrong_digest(self):
        with self.assertRaisesRegex(ValueError, "did not match"):
            OCI["verify"]("registry.example.test/team/skills", self.catalog, lambda *_, **__: io.BytesIO(b"wrong"))

    def test_rejects_unreviewed_config_and_unsafe_repository_syntax(self):
        self.catalog["test-skill"]["reviewed"] = False
        with self.assertRaisesRegex(ValueError, "reviewed"):
            OCI["pins"](self.catalog)
        for repo in ("http://registry.example.test/skills", "registry.example.test/../skills",
                     "user@registry.example.test/skills", "registry.example.test/skills:latest",
                     f"{ipaddress.IPv4Address(0xC0000201)}/skills", f"{0x7F:#x}.1/skills"):
            with self.subTest(repo=repo), self.assertRaises(ValueError):
                OCI["repository"](repo)
