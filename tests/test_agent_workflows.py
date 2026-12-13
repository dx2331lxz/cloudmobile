"""Check the discoverable workflows and the fields maintainers receive on GitHub."""

from pathlib import Path
import unittest

import yaml


class AgentWorkflowTests(unittest.TestCase):
    def test_project_skills_are_discoverable(self):
        root = Path(".agents/skills")
        instructions = Path("AGENTS.md").read_text(encoding="utf-8")
        names = {"cloudmobile-plan", "cloudmobile-develop", "cloudmobile-review",
                 "cloudmobile-deliver", "cloudmobile-handoff"}
        skills = list(root.glob("*/SKILL.md"))
        self.assertTrue(names.issubset({p.parent.name for p in skills}))
        for path in skills:
            with self.subTest(skill=path.parent.name):
                prefix, header, body = path.read_text(encoding="utf-8").split("---", 2)
                self.assertFalse(prefix)
                meta = yaml.safe_load(header)
                self.assertEqual(meta["name"], path.parent.name)
                self.assertTrue(meta["description"].strip())
                self.assertTrue(body.strip())
                self.assertIn(path.as_posix(), instructions)

    def test_intake_forms_cover_both_classifications(self):
        for name in ("bug", "task"):
            path = Path(".github/ISSUE_TEMPLATE") / (name + ".yml")
            items = yaml.safe_load(path.read_text(encoding="utf-8"))["body"]
            fields = {item["id"]: item for item in items if "id" in item}
            self.assertEqual(len(fields), sum("id" in item for item in items))
            for key, prefix, count in (("decision", "L", 5), ("testing", "T", 4)):
                values = fields[key]["attributes"]["options"]
                self.assertEqual([value.split()[0] for value in values],
                                 [prefix + str(i) for i in range(1, count + 1)])
            for key in ("dependencies", "acceptance"):
                self.assertIn(key, fields)
