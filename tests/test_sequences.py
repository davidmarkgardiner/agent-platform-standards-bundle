"""The committed sequence diagrams match their source, and the crew pictures can ship."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools" / "site")]

import catalog_pages  # noqa: E402
import export_bundle  # noqa: E402
import sequences  # noqa: E402
import skill_guides  # noqa: E402


class Sequences(unittest.TestCase):
    def test_diagrams_are_current(self):
        self.assertEqual(sequences.main(["--check"]), 0)
        self.assertEqual({p.stem for p in sequences.OUT.glob("*.svg")}, set(sequences.DIAGRAMS))

    def test_every_explained_agent_has_a_diagram(self):
        agents = json.loads(catalog_pages.AGENT_OVERVIEWS.read_text(encoding="utf-8"))
        self.assertLessEqual(set(agents), set(sequences.DIAGRAMS))

    def test_a_tool_path_is_drawn_only_for_an_agent_with_tools(self):
        paths = sorted((ROOT / "catalog" / "examples").glob("*.json"))
        self.assertTrue(paths)
        for path in paths:
            request = json.loads(path.read_text(encoding="utf-8"))
            people = sequences.DIAGRAMS[request["metadata"]["name"]][1]
            self.assertEqual(sequences.TOOL_GW in people, bool(request["spec"].get("tools")), path.name)

    def test_every_crew_agent_has_a_workflow(self):
        for crew in catalog_pages.CREW.values():
            self.assertIn(f"flow-{crew}", sequences.DIAGRAMS)

    def test_every_team_skill_has_a_guide_and_a_stage(self):
        skills = {path.parent.name for path in (ROOT / "skills").glob("*/SKILL.md")}
        staged = [name for _, _, members in skill_guides.STAGES for name in members]
        self.assertEqual(skills, set(skill_guides.GUIDES))
        self.assertEqual(sorted(staged), sorted(skills))

    def test_agent_skills_match_the_catalog(self):
        listed = {name: who for name, who, _, _ in skill_guides.AGENT_SKILLS}
        self.assertEqual(set(listed), {path.parent.name for path in (ROOT / "examples/gitops/skills").glob("*/SKILL.md")})
        reviewed = set(json.loads((ROOT / "catalog" / "skills.json").read_text(encoding="utf-8")))
        self.assertEqual(reviewed, {name for name, who in listed.items() if "illustrative" not in who})
        for path in (ROOT / "catalog" / "examples").glob("*.json"):
            request = json.loads(path.read_text(encoding="utf-8"))
            for skill in request["spec"].get("skills", []):
                self.assertIn(request["spec"]["team"], listed[skill].lower(), path.name)

    def test_skill_pictures_are_listed_and_plain(self):
        paths = sorted((catalog_pages.IMAGES / "skills").glob("*"))
        self.assertEqual({path.stem for path in paths}, set(skill_guides.GUIDES) | {"skills"})
        for path in paths:
            self.assertIn(path.relative_to(ROOT).as_posix(), export_bundle.SCREENSHOTS)
            self.assertTrue(export_bundle.plain_png(path.read_bytes()), path.name)

    def test_crew_pictures_are_listed_and_plain(self):
        paths = sorted((catalog_pages.IMAGES / "crew").glob("*"))
        self.assertLessEqual(set(catalog_pages.CREW.values()), {path.stem for path in paths})
        for path in paths:
            self.assertIn(path.relative_to(ROOT).as_posix(), export_bundle.SCREENSHOTS)
            self.assertTrue(export_bundle.plain_png(path.read_bytes()), path.name)


if __name__ == "__main__":
    unittest.main()
