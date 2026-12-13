"""Regression checks of packaged optimizer paths with a fresh home."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class PortabilityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.env = {**os.environ, "HOME": str(self.home), "PATH": str(self.home)}
        self.env.pop("XDG_STATE_HOME", None)
        self.env.pop("OPTIMIZER_STATE_DIR", None)

    def call(self, helper, *args):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / helper), *map(str, args)],
            cwd=self.home, env=self.env, check=False, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertIsNone(shutil.which("claude", path=self.env["PATH"]))
        self.assertFalse((self.home / ".claude").exists())
        return result.stdout

    def test_prompt_and_agent_backup_without_claude(self):
        target = self.home / "example.md"
        target.write_text("Keep this source.\n", encoding="utf-8")
        for folder, helper in (
            ("prompt-deep-optimizer", "pdo_tools.py"),
            ("agent-deep-optimizer", "ado_tools.py"),
        ):
            with self.subTest(optimizer=folder):
                self.call(f"{folder}/scripts/{helper}", "backup", target, "--run-id", "portable")
        snapshots = list((self.home / ".local/state/optimizer/backups").rglob("example.md"))
        self.assertEqual(len(snapshots), 2)
        for snapshot in snapshots:
            self.assertEqual(snapshot.read_bytes(), target.read_bytes())

    def test_skill_pre_lint_runs_from_the_packaged_directory(self):
        target = self.home / "SKILL.md"
        target.write_text(
            "---\nname: test\ndescription: 'TRIGGER: test'\n---\n\n# Test\n",
            encoding="utf-8",
        )
        self.assertIn('"findings"', self.call(
            "skill-optimizer/scripts/skill_optimizer_offline.py", target, "--json",
        ))

    def test_document_optimizer_ships_its_local_engine(self):
        required = [
            "document-critique.md", "kill-the-AI-ism.md", "fast-paths.md",
            "write-and-output-protocol.md", "shared/evidence_gate.py",
            "shared/convergence_check.py", "shared/cross-model-gate.md",
        ]
        for name in required:
            with self.subTest(resource=name):
                self.assertTrue((ROOT / "ddo" / "references" / name).is_file())
        doc = self.home / "example.md"
        doc.write_text("Keep this source.\n", encoding="utf-8")
        self.assertIn("verdict: CLEAN", self.call(
            "ddo/references/shared/convergence_check.py", doc, doc,
            "--prev-medium", 1, "--curr-medium", 0,
        ))
