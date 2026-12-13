"""Tests for sweep.py. Run: python3 -m unittest test_sweep (from this dir)."""
import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import sweep as S

FILES = {
    "a.py": "x=1\n", "b.js": "1\n", "c.sh": "echo\n", "d.sql": "select 1;\n",
    "e/SKILL.md": "---\nname: e\n---\n", "notes.md": "# notes\n", "f.svg": "<svg/>\n",
    ".codex/agents/triage.toml": 'name = "triage"\n',
    "prompts/p.md": "you are\n", "agents/z.md": "---\nname: z\n---\n",
    "llms.txt": "# x\n", "data.bin": "\0\1", "page.html": "<p>\n",
}


def run(*argv, cwd=None):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = S.main(list(argv))
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for rel, text in FILES.items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        self.args = ["--folder", str(self.root)]

    def rows(self):
        return json.loads((self.root / ".sweep" / "ledger.json").read_text())["rows"]

    def test_one_row_per_file_with_the_right_member(self):
        self.assertEqual(run("plan", *self.args)[0], 0)
        rows = self.rows()
        self.assertEqual(len(rows), len(FILES))
        want = {"a.py": "code-deep-optimizer", "b.js": "code-deep-optimizer",
                "e/SKILL.md": "skill-optimizer", "d.sql": "deep-query-optimizer",
                "notes.md": "ddo", "f.svg": "design-deep-optimizer",
                ".codex/agents/triage.toml": "agent-deep-optimizer",
                "prompts/p.md": "prompt-deep-optimizer", "agents/z.md": "agent-deep-optimizer",
                "llms.txt": "llms-deep-optimizer", "page.html": "ui-deep-optimizer"}
        for rel, member in want.items():
            self.assertEqual(rows[rel]["member"], member, rel)
        self.assertEqual(rows["data.bin"]["status"], "skipped")

    def test_replan_after_changing_a_completed_route(self):
        self.assertEqual(run("plan", *self.args)[0], 0)
        self.assertEqual(run("done", "page.html", "--status", "done", *self.args)[0], 0)
        self.assertEqual(run("plan", "--map", ".html=code-deep-optimizer", *self.args)[0], 0)
        row = self.rows()["page.html"]
        self.assertEqual((row["status"], row["member"]), ("pending", "code-deep-optimizer"))

    def cli(self, *args, cwd=None):
        import sys
        return subprocess.run([sys.executable, str(Path(S.__file__)), *args],
                              cwd=cwd or self.root, capture_output=True, text=True)

    def test_folder_followups_find_planned_ledger_from_subdirectory(self):
        self.assertEqual(self.cli("plan", *self.args).returncode, 0)
        child = self.root / "e"
        pick = self.cli("next", "--n", "1", cwd=child)
        self.assertEqual(pick.returncode, 0, pick.stderr)
        path = json.loads(pick.stdout)["claimed"][0]["path"]
        self.assertEqual(self.cli("done", path, "--status", "done", cwd=child).returncode, 0)
        self.assertIn("done", self.cli("status", cwd=child).stdout)
        self.assertEqual(self.cli("reset", cwd=child).returncode, 0)

    def test_explicit_selector_when_folder_and_session_overlap(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.assertEqual(self.cli("plan", "--session").returncode, 0)
        self.assertEqual(self.cli("plan", *self.args).returncode, 0)
        self.assertNotEqual(self.cli("next", "--n", "1").returncode, 0)
        self.assertEqual(self.cli("next", "--session", "--n", "1").returncode, 0)
        self.assertTrue(all(row["status"] != "running" for row in self.rows().values()))

    def test_prose_findings_route_replaces_a_completed_repair(self):
        self.assertEqual(run("plan", *self.args)[0], 0)
        row = self.rows()["notes.md"]
        self.assertEqual((row["member"], row["alias"]), ("ddo", "/ddo"))
        run("done", "notes.md", "--status", "done", *self.args)
        self.assertEqual(run("plan", "--prose", "findings", *self.args)[0], 0)
        row = self.rows()["notes.md"]
        self.assertEqual((row["member"], row["alias"], row["status"]),
                         ("document-critique", "document-critique", "pending"))
        self.assertEqual(self.rows()["e/SKILL.md"]["member"], "skill-optimizer")
        self.assertEqual(self.rows()["prompts/p.md"]["member"], "prompt-deep-optimizer")

    def test_completion_uses_repaired_sha_and_later_edits_reopen(self):
        run("plan", *self.args)
        _, out, _ = run("next", "--n", "1", *self.args)
        rel = json.loads(out)["claimed"][0]["path"]
        target = self.root / rel
        previous = S.blob_sha(target)
        target.write_text("updated during verified repair")
        result = S.blob_sha(target)
        self.assertNotEqual(previous, result)
        self.assertEqual(run("done", rel, "--status", "done", *self.args)[0], 0)
        self.assertEqual(self.rows()[rel]["sha"], result)
        self.assertEqual(run("plan", *self.args)[0], 0)
        self.assertEqual(self.rows()[rel]["status"], "done")
        target.write_text("later independent edit")
        self.assertEqual(run("plan", *self.args)[0], 0)
        self.assertEqual(self.rows()[rel]["status"], "pending")

    def test_failed_rows_require_targeted_explicit_retry(self):
        run("plan", *self.args)
        run("done", "a.py", "--status", "failed", "--note", "blocked gate", *self.args)
        run("done", "b.js", "--status", "failed", *self.args)
        (self.root / "a.py").write_text("repair after failure")
        self.assertEqual(run("plan", *self.args)[0], 0)
        self.assertEqual(self.rows()["a.py"]["status"], "failed")
        self.assertEqual(self.rows()["a.py"]["note"], "blocked gate")
        self.assertEqual(run("retry", "a.py", *self.args)[0], 0)
        self.assertEqual(self.rows()["a.py"]["status"], "pending")
        self.assertEqual(self.rows()["a.py"]["sha"], S.blob_sha(self.root / "a.py"))
        self.assertEqual(self.rows()["b.js"]["status"], "failed")

    def test_reset_invalidates_old_claim_and_retains_new_receipt(self):
        run("plan", *self.args)
        def one():
            return json.loads(run("next", "--n", "1", *self.args)[1])["claimed"][0]
        first = one()
        run("reset", *self.args)
        run("plan", *self.args)
        second = one()
        self.assertEqual(first["path"], second["path"])
        done = ["done", first["path"], "--status", "done", *self.args]
        self.assertNotEqual(run(*done, "--claim", first["claim"])[0], 0)
        self.assertNotEqual(run(*done)[0], 0)
        reviewed = S.blob_sha(self.root / first["path"])
        self.assertNotEqual(run(*done, "--claim", second["claim"], "--verified-sha", "wrong")[0], 0)
        self.assertEqual(run(*done, "--claim", second["claim"], "--verified-sha", reviewed)[0], 0)

    def test_failed_route_changes_preserve_the_original_failure_for_retry(self):
        run("plan", *self.args)
        run("done", "notes.md", "--status", "failed", "--note", "missing input", *self.args)
        run("plan", "--prose", "findings", *self.args)
        row = self.rows()["notes.md"]
        self.assertEqual((row["status"], row["member"], row["failure_member"]),
                         ("failed", "document-critique", "ddo"))
        self.assertIn("missing input", run("status", *self.args)[1])
        run("retry", "notes.md", *self.args)
        run("plan", "--prose", "findings", *self.args)
        self.assertEqual(self.rows()["notes.md"]["last_failure"]["member"], "ddo")

    def test_unavailable_repaired_file_cannot_be_marked_done(self):
        run("plan", *self.args)
        (self.root / "a.py").unlink()
        self.assertNotEqual(run("done", "a.py", "--status", "done", *self.args)[0], 0)
        self.assertNotEqual(self.rows()["a.py"]["status"], "done")

    def test_interrupted_sweep_resumes_at_the_next_file(self):
        run("plan", *self.args)
        routable = sorted(r for r, v in self.rows().items() if v["status"] == "pending")
        for rel in routable[:6]:
            run("done", rel, "--status", "done", *self.args)
        run("next", "--n", "2", *self.args)  # two in flight when the "crash" happens
        run("reset", *self.args)
        run("plan", *self.args)  # the re-plan must keep finished rows
        rows = self.rows()
        self.assertTrue(all(rows[r]["status"] == "done" for r in routable[:6]))
        code, out, _ = run("next", "--n", "1", *self.args)
        self.assertEqual(json.loads(out)["claimed"][0]["path"], routable[6])

    def test_changed_file_goes_back_to_pending(self):
        run("plan", *self.args)
        run("done", "a.py", "--status", "done", *self.args)
        (self.root / "a.py").write_text("x=2\n")
        run("plan", *self.args)
        self.assertEqual(self.rows()["a.py"]["status"], "pending")

    def test_concurrency_cap_counts_rows_in_flight(self):
        run("plan", *self.args)
        _, out1, _ = run("next", "--n", "3", *self.args)
        _, out2, _ = run("next", "--n", "3", *self.args)
        self.assertEqual(len(json.loads(out1)["claimed"]), 3)
        self.assertEqual(json.loads(out2)["claimed"], [])

    def test_map_override_and_unknown_member(self):
        run("plan", "--map", ".py=skill-optimizer", *self.args)
        self.assertEqual(self.rows()["a.py"]["member"], "skill-optimizer")
        self.assertEqual(run("plan", "--map", ".py=nope", *self.args)[0], 1)

    def test_plan_requires_exactly_one_target_kind(self):
        self.assertEqual(run("plan")[0], 1)

    def test_scope_members_are_reachable_only_through_map(self):
        for member in ("application-deep-optimizer", "security-deep-optimizer",
                       "seo-deep-optimizer", "command-deep-optimizer",
                       "deep-mongodb-mql-query-optimizer"):
            self.assertEqual(run("plan", "--map", f".html={member}", *self.args)[0], 0, member)
            self.assertEqual(self.rows()["page.html"]["member"], member)
        run("plan", *self.args)
        self.assertEqual(self.rows()["page.html"]["member"], "ui-deep-optimizer")
        self.assertTrue(all(row["member"] not in S.SCOPE_MEMBERS for row in self.rows().values()))

    def test_llms_directory_match_needs_a_whole_directory_suffix(self):
        self.assertEqual(S.route("export.llms/index.md")[0], "llms-deep-optimizer")
        self.assertEqual(S.route("a./llms/notes.md")[0], "ddo")
        self.assertEqual(S.route("my.llms-old/notes.md")[0], "ddo")

    def test_symlinks_and_pipes_are_not_planned(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        secret = Path(outside.name, "secret.md")
        secret.write_text("outside the folder\n")
        (self.root / "link.md").symlink_to(secret)
        (self.root / "dangling.py").symlink_to(Path(outside.name, "missing.py"))
        (self.root / "linked-dir").symlink_to(outside.name, target_is_directory=True)
        os.mkfifo(self.root / "pipe.py")
        code, out, err = run("plan", *self.args)
        self.assertEqual(code, 0, err)
        rows = self.rows()
        for rel in ("link.md", "dangling.py", "linked-dir", "pipe.py", "linked-dir/secret.md"):
            self.assertNotIn(rel, rows)
        self.assertEqual(len(rows), len(FILES))
        self.assertIn("not planned: 4", out)

    def test_unreadable_target_is_an_error_not_a_traceback(self):
        target = self.root / "a.py"
        target.chmod(0)
        self.addCleanup(target.chmod, 0o644)
        if os.access(target, os.R_OK):
            self.skipTest("file permissions are not enforced for this user")
        code, _, err = run("plan", *self.args)
        self.assertEqual(code, 1)
        self.assertIn("cannot read a.py", err)


class Session(unittest.TestCase):
    def test_session_lists_dirty_and_branch_commits_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            g = lambda *a: subprocess.run(["git", *a], cwd=root, check=True, capture_output=True,
                                          env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                                               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
                                               "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"})
            g("init", "-q", "-b", "main")
            (root / "old.py").write_text("1\n")
            g("add", "."); g("commit", "-qm", "base")
            g("checkout", "-qb", "feature")
            (root / "new.py").write_text("2\n")
            g("add", "."); g("commit", "-qm", "feature file")
            (root / "old.py").write_text("changed\n")
            (root / "scratch.md").write_text("n\n")
            self.assertEqual(sorted(S.enumerate_session(root, None, None)),
                             ["new.py", "old.py", "scratch.md"])
            self.assertEqual(sorted(S.enumerate_session(root, "HEAD", None)),
                             ["old.py", "scratch.md"])
            (root / "link.py").symlink_to(root / "old.py")
            skipped = []
            self.assertNotIn("link.py", S.enumerate_session(root, None, None, skipped))
            self.assertEqual(skipped, ["link.py"])
            for bad in ("--output=" + str(root / "injected.txt"), "no-such-ref"):
                with self.assertRaises(SystemExit):
                    S.enumerate_session(root, bad, None)
            self.assertFalse((root / "injected.txt..HEAD").exists())
            self.assertFalse((root / "injected.txt").exists())


if __name__ == "__main__":
    unittest.main()
