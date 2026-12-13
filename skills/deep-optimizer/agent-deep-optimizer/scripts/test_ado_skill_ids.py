"""A `skills:` id is data from the audited definition; it must never leave the skills roots."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ado_tools as ado


class SkillIdBoundary(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.home = root / "home"
        self.project = root / "project"
        (self.home / ".claude" / "skills" / "real-skill").mkdir(parents=True)
        (self.home / ".claude" / "skills" / "real-skill" / "SKILL.md").write_text("---\nname: real-skill\n---\n")
        outside = root / "elsewhere"
        outside.mkdir()
        (outside / "SKILL.md").write_text("outside the skills roots\n")
        self.project.mkdir()
        patcher = patch.object(ado, "HOME", self.home)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_plain_id_resolves(self):
        self.assertEqual(ado.skill_path("real-skill", self.project),
                         self.home / ".claude" / "skills" / "real-skill" / "SKILL.md")

    def test_traversal_and_glob_ids_do_not_resolve(self):
        for sid in ("../../../elsewhere", "real-skill/../../../../elsewhere", "/abs/path", "real-*", "", "..", "a\\b"):
            with self.subTest(sid=sid):
                self.assertIsNone(ado.skill_path(sid, self.project))


if __name__ == "__main__":
    unittest.main()
