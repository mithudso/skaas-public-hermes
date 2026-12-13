"""The trigger projection helper must explain a missing corpus and still derive 10/10 from one."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HELPER = Path(__file__).resolve().parents[1] / "evals" / "project_triggers.py"
spec = importlib.util.spec_from_file_location("project_triggers", HELPER)
triggers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(triggers)


def corpus_rows():
    rows = [{"query": f"positive query {i}", "should_trigger": True} for i in range(12)]
    rows += [{"query": f"negative query {i}", "should_trigger": False} for i in range(11)]
    rows.append({"query": "positive query 0", "should_trigger": True, "retired": True})
    return rows


class TriggerProjection(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)

    def run_main(self, *argv):
        with patch.object(triggers, "__file__", str(self.directory / "project_triggers.py")), \
                patch("sys.argv", ["project_triggers.py", *argv]):
            triggers.main()

    def test_projection_is_ten_and_ten_and_skips_retired_queries(self):
        (self.directory / "trigger-corpus.jsonl").write_text(
            "\n".join(json.dumps(row) for row in corpus_rows()) + "\n")
        rows = json.loads(triggers.project(self.directory))
        self.assertEqual(sum(row["should_trigger"] for row in rows), 10)
        self.assertEqual(sum(not row["should_trigger"] for row in rows), 10)
        self.assertNotIn("positive query 0", {row["query"] for row in rows})

    def test_missing_corpus_exits_2_with_a_message_and_writes_nothing(self):
        for argv in ((), ("--check",)):
            with self.subTest(argv=argv):
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
                    self.run_main(*argv)
                self.assertEqual(raised.exception.code, 2)
                self.assertIn("trigger-corpus.jsonl", stderr.getvalue())
                self.assertFalse((self.directory / "trigger-eval.json").exists())


if __name__ == "__main__":
    unittest.main()
