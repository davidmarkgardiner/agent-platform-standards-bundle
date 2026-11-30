"""Exercise the repository entry point and its reachability check."""

from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from check_start_here import missing


class StartHereTest(unittest.TestCase):
    def test_all_rules_skills_and_template_files_are_reachable(self):
        self.assertEqual(missing(ROOT), [])

    def test_an_unlinked_file_is_reported_even_if_its_directory_is_linked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "templates").mkdir()
            (root / "templates/README.md").write_text("# Templates\n")
            (root / "templates/new.yaml").write_text("# Unlinked template\n")
            (root / "AGENTS.md").write_text("[Templates](templates/)\n")
            self.assertEqual(missing(root), ["templates/new.yaml"])
