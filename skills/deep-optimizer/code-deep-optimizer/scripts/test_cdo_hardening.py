"""Regressions for the ledger's concurrency, receipt and untrusted-repo handling.

Run from this directory: python3 -m unittest test_cdo_hardening
Every repository here is a temporary directory; nothing outside it is touched.
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cdo_ledger as L

HELPER = Path(L.__file__).resolve()


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = L.main(list(argv))
        except SystemExit as exc:  # SystemExit("message") prints it and exits 1
            code = exc.code
            if isinstance(code, str):
                err.write(code)
                code = 1
    return code, out.getvalue(), err.getvalue()


class TempRepo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name).resolve()
        (self.repo / "a.py").write_text("print('a')\n")


class ReceiptRemediation(TempRepo):
    def test_failed_receipt_leaves_the_run_open_so_a_recorded_reason_clears_it(self):
        run("begin", "--repo", str(self.repo))
        run("record", "--repo", str(self.repo), "--passes", "C1", "a.py")
        code, out, _ = run("receipt", "--repo", str(self.repo))
        self.assertEqual(code, 2)
        self.assertIn("Silently dropped", out)
        for pid in L.PASSES:
            if pid != "C1":
                run("pass", "--repo", str(self.repo), pid, "--state", "na", "--reason", "single small file")
        code, out, _ = run("receipt", "--repo", str(self.repo), "--status", "CLEAN")
        self.assertEqual(code, 0, out)
        self.assertNotIn("Silently dropped", out)
        self.assertIn("Files reviewed this run: 1", out)

    def test_clean_receipt_closes_the_run(self):
        run("begin", "--repo", str(self.repo))
        run("record", "--repo", str(self.repo), "--passes", ",".join(L.PASSES),
            "--verdict", "CLEAN", "a.py")
        self.assertEqual(run("receipt", "--repo", str(self.repo))[0], 0)
        self.assertIsNotNone(L.load(self.repo)["runs"][-1]["finished"])


class ConcurrentWriters(TempRepo):
    def test_parallel_records_all_land_and_the_ledger_stays_valid(self):
        names = [f"f{i}.py" for i in range(12)]
        for name in names:
            (self.repo / name).write_text(f"print({name!r})\n")
        run("begin", "--repo", str(self.repo))
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        procs = [
            subprocess.Popen(
                [sys.executable, "-B", str(HELPER), "record", "--repo", str(self.repo),
                 "--passes", "C1,C2", name],
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=env)
            for name in names
        ]
        errors = [p.communicate()[1].decode() for p in procs]
        self.assertEqual([p.returncode for p in procs], [0] * len(names), errors)
        data = json.loads((self.repo / ".cdo" / "ledger.json").read_text())
        self.assertEqual(set(names), set(data["files"]) - {"a.py"})
        self.assertEqual(data["runs"][-1]["reviewed"], len(names))
        self.assertEqual(data["runs"][-1]["passes"]["C1"]["files"], len(names))
        self.assertEqual(list((self.repo / ".cdo").iterdir()), [self.repo / ".cdo" / "ledger.json"])


class UntrustedRepo(TempRepo):
    def test_symlinked_ledger_directory_is_refused_and_nothing_is_written_outside(self):
        with tempfile.TemporaryDirectory() as outside:
            os.symlink(outside, self.repo / ".cdo")
            code, _, err = run("begin", "--repo", str(self.repo))
            self.assertEqual(code, 1)
            self.assertIn("symlink", err)
            self.assertEqual(os.listdir(outside), [])

    def test_symlinked_ledger_file_is_refused(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "other.json"
            target.write_text("{}")
            (self.repo / ".cdo").mkdir()
            os.symlink(target, self.repo / ".cdo" / "ledger.json")
            code, _, _ = run("plan", "--repo", str(self.repo))
            self.assertEqual(code, 1)

    def test_enumeration_does_not_run_the_repository_fsmonitor_hook(self):
        git = lambda *a: subprocess.run(["git", *a], cwd=self.repo, check=True, capture_output=True)
        git("init", "-q")
        marker = self.repo.parent / (self.repo.name + ".marker")
        hook = self.repo.parent / (self.repo.name + ".hook.sh")
        hook.write_text(f"#!/bin/sh\ntouch '{marker}'\nprintf '\\0'\n")
        hook.chmod(0o755)
        git("config", "core.fsmonitor", str(hook))
        try:
            self.assertEqual(L.enumerate_sources(self.repo), ["a.py"])
            self.assertFalse(marker.exists(), "git ran the target repository's fsmonitor command")
        finally:
            for path in (marker, hook):
                if path.exists():
                    path.unlink()


class TriggerProjectionWithoutCorpus(unittest.TestCase):
    def test_missing_corpus_exits_2_with_an_actionable_message(self):
        source = HELPER.parent.parent / "evals" / "project_triggers.py"
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "project_triggers.py"
            script.write_text(source.read_text())
            done = subprocess.run([sys.executable, "-B", str(script)], capture_output=True, text=True)
        self.assertEqual(done.returncode, 2)
        self.assertIn("trigger-corpus.jsonl", done.stderr)
        self.assertNotIn("Traceback", done.stderr)


if __name__ == "__main__":
    unittest.main()
