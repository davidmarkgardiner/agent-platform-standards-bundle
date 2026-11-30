import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("aks_crds", ROOT / "scripts/stack/aks-crds.py")
aks_crds = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aks_crds)


class TestAksCrds(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.existing = self.definition("first.example.test")
        self.missing = self.definition("second.example.test")
        (self.directory / "definitions.yaml").write_text(
            json.dumps(self.missing) + "\n---\n" + json.dumps(self.existing), encoding="utf-8",
        )

    def definition(self, name):
        return {
            "apiVersion": "apiextensions.k8s.io/v1",
            "kind": "CustomResourceDefinition",
            "metadata": {"name": name},
            "spec": {"scope": "Namespaced"},
        }

    def run_stage(self, *, create=False, mismatch=False, create_conflict=False):
        values = {
            "get": lambda args: None if args[2] == self.missing["metadata"]["name"] else self.existing,
            "replace": lambda args: {"spec": {"scope": "Cluster"}} if mismatch else self.existing,
        }

        def kubectl(context, *args, body=None):
            self.assertEqual(context, "example")
            if args[0] == "replace":
                self.assertIn("--dry-run=server", args)
            if args[0] == "create":
                self.assertEqual(body, self.missing)
                if create_conflict and "--dry-run=server" not in args:
                    raise subprocess.CalledProcessError(1, "kubectl create")
                return self.missing
            return values[args[0]](args)

        argv = ["aks-crds.py", "--context", "example", str(self.directory)]
        if create:
            argv.append("--create-missing")
        with patch.object(sys, "argv", argv), patch.object(aks_crds, "kubectl", side_effect=kubectl) as api:
            status = aks_crds.main()
        writes = [call.args[1] for call in api.call_args_list
                  if call.args[1] in {"create", "replace"} and "--dry-run=server" not in call.args]
        return status, writes

    def test_preflight_checks_missing_and_existing_without_writes(self):
        self.assertEqual(self.run_stage(), (0, []))

    def test_release_creates_only_missing_definitions(self):
        self.assertEqual(self.run_stage(create=True), (0, ["create"]))

    def test_mismatch_blocks_before_creating_any_definitions(self):
        self.assertEqual(self.run_stage(create=True, mismatch=True), (1, []))

    def test_concurrent_create_fails_without_replacing_the_definition(self):
        self.assertEqual(self.run_stage(create=True, create_conflict=True), (1, ["create"]))
