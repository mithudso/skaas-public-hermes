"""Projection fixtures on disposable corpora; no shipped corpus and no model calls."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECTOR = Path(__file__).with_name('project_triggers.py')


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('projector_under_test', PROJECTOR)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.rows = [{'query': f'{label}-{number}', 'should_trigger': label}
                     for label in (True, False) for number in range(10)]

    def write(self, rows):
        (self.root / 'trigger-corpus.jsonl').write_text(
            ''.join(json.dumps(row) + '\n' for row in rows), encoding='utf-8')

    def test_balanced_corpus_projects_unchanged(self):
        self.write(self.rows)
        self.assertEqual(json.loads(self.module.project(self.root)), self.rows)

    def test_retired_query_is_replaced_and_history_kept(self):
        self.write(self.rows + [{'query': 'True-0', 'retired': '2026-12-10'},
                                {'query': 'fresh', 'should_trigger': True}])
        queries = [row['query'] for row in json.loads(self.module.project(self.root))]
        self.assertNotIn('True-0', queries)
        self.assertIn('fresh', queries)

    def test_missing_class_and_bad_rows_fail_with_value_error(self):
        for rows in (self.rows[1:], self.rows + [{'query': 'bad', 'should_trigger': 'yes'}],
                     self.rows + [{'query': 'no-label'}]):
            with self.subTest(rows=len(rows)):
                self.write(rows)
                with self.assertRaises(ValueError):
                    self.module.project(self.root)

    def test_line_separator_inside_a_query_does_not_split_the_row(self):
        rows = [dict(row) for row in self.rows]
        rows[0]['query'] = 'first part\u2028second part'
        (self.root / 'trigger-corpus.jsonl').write_text(
            ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows), encoding='utf-8')
        projected = json.loads(self.module.project(self.root))
        self.assertEqual(len(projected), 20)
        self.assertEqual(projected[0]['query'], 'first part\u2028second part')

    def test_invalid_row_names_its_line(self):
        self.write(self.rows)
        with (self.root / 'trigger-corpus.jsonl').open('a', encoding='utf-8') as corpus:
            corpus.write('{not json}\n')
        with self.assertRaises(ValueError) as caught:
            self.module.project(self.root)
        self.assertIn('line 21', str(caught.exception))

    def test_missing_corpus_is_reported_not_a_traceback(self):
        with self.assertRaises(FileNotFoundError) as caught:
            self.module.project(self.root)
        self.assertIn('trigger-corpus.jsonl', str(caught.exception))
        script = self.root / 'project_triggers.py'
        script.write_bytes(PROJECTOR.read_bytes())
        run = subprocess.run([sys.executable, '-B', str(script), '--check'],
                             capture_output=True, text=True, check=False)
        self.assertEqual(run.returncode, 2)
        self.assertNotIn('Traceback', run.stderr)
        self.assertIn('trigger-corpus.jsonl', run.stderr)


if __name__ == '__main__':
    unittest.main()
