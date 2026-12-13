"""Regression tests for the convergence verdict helper; counts are supplied by the caller."""
import contextlib
import difflib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import convergence_check as cc

HELPER = Path(cc.__file__).resolve()


@contextlib.contextmanager
def count_character_cells():
    """Count len(a) * len(b) for every character-level comparison the helper starts."""
    cells = [0]
    real = difflib.SequenceMatcher

    def counting(isjunk, a, b, autojunk=True):
        if isinstance(a, str):
            cells[0] += len(a) * len(b)
        return real(isjunk, a, b, autojunk=autojunk)

    with mock.patch.object(cc.difflib, 'SequenceMatcher', counting):
        yield cells


def plain_character_ratio(prev, curr):
    matcher = difflib.SequenceMatcher(None, prev, curr, autojunk=False)
    changed = sum(max(i2 - i1, j2 - j1)
                  for tag, i1, i2, j1, j2 in matcher.get_opcodes() if tag != 'equal')
    return changed / max(len(prev), len(curr))


class VerdictTests(unittest.TestCase):
    def call(self, prev, curr, *flags):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp, 'prev.txt'), Path(tmp, 'curr.txt')
            a.write_text(prev, encoding='utf-8')
            b.write_text(curr, encoding='utf-8')
            return subprocess.run([sys.executable, '-I', str(HELPER), str(a), str(b), *flags],
                                  capture_output=True, text=True)

    def run_check(self, prev, curr, *flags):
        done = self.call(prev, curr, *flags)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.splitlines()[0]

    def test_zero_medium_is_clean_even_when_text_is_identical(self):
        self.assertEqual(self.run_check('SELECT 1', 'SELECT 1', '--prev-medium', '2', '--curr-medium', '0'),
                         'verdict: CLEAN')

    def test_tiny_edit_with_findings_is_stable_rewrite(self):
        text = 'SELECT id FROM orders WHERE ' + 'a = 1 AND ' * 50 + 'b = 2'
        verdict = self.run_check(text, text + ' ', '--prev-medium', '3', '--curr-medium', '2')
        self.assertEqual(verdict, 'verdict: STABLE-REWRITE')

    def test_introducing_as_many_as_closed_is_instability(self):
        verdict = self.run_check('SELECT * FROM a', 'SELECT id FROM a JOIN b ON 1 = 1',
                                 '--prev-medium', '4', '--curr-medium', '3',
                                 '--introduced', '2', '--closed', '2')
        self.assertEqual(verdict, 'verdict: INSTABILITY')

    def test_unchanged_count_without_instability_is_no_progress(self):
        verdict = self.run_check('SELECT * FROM a', 'SELECT id, name FROM a',
                                 '--prev-medium', '2', '--curr-medium', '2')
        self.assertEqual(verdict, 'verdict: NO-PROGRESS')

    def test_fewer_findings_with_real_edit_continues(self):
        verdict = self.run_check('SELECT * FROM a', 'SELECT id, name FROM a',
                                 '--prev-medium', '3', '--curr-medium', '1')
        self.assertEqual(verdict, 'verdict: CONTINUE')

    def test_missing_file_exits_2_and_names_the_file_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            present = Path(tmp, 'present.txt')
            present.write_text('text', encoding='utf-8')
            absent = Path(tmp, 'absent.txt')
            done = subprocess.run([sys.executable, '-I', str(HELPER), str(present), str(absent),
                                   '--prev-medium', '1', '--curr-medium', '1'],
                                  capture_output=True, text=True)
        self.assertEqual(done.returncode, 2)
        self.assertIn('cannot read', done.stderr)
        self.assertIn('absent.txt', done.stderr)
        self.assertNotIn('Traceback', done.stderr)
        self.assertEqual(done.stdout, '')

    def test_undecodable_file_exits_2_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            good, bad = Path(tmp, 'good.txt'), Path(tmp, 'bad.txt')
            good.write_text('text', encoding='utf-8')
            bad.write_bytes(b'\xff\xfe\xfd')
            done = subprocess.run([sys.executable, '-I', str(HELPER), str(good), str(bad),
                                   '--prev-medium', '1', '--curr-medium', '1'],
                                  capture_output=True, text=True)
        self.assertEqual(done.returncode, 2)
        self.assertIn('bad.txt', done.stderr)
        self.assertNotIn('Traceback', done.stderr)

    def test_negative_count_is_rejected(self):
        done = self.call('a', 'b', '--prev-medium', '-1', '--curr-medium', '1')
        self.assertEqual(done.returncode, 2)
        self.assertIn('zero or greater', done.stderr)

    def test_threshold_outside_its_range_is_rejected(self):
        for value in ('0', '1.5', 'nan'):
            with self.subTest(threshold=value):
                done = self.call('a', 'b', '--prev-medium', '1', '--curr-medium', '1',
                                 '--threshold', value)
                self.assertEqual(done.returncode, 2)
                self.assertIn('--threshold', done.stderr)


class EditRatioTests(unittest.TestCase):
    def test_edit_ratio_counts_the_longer_side(self):
        self.assertEqual(cc.edit_ratio('', ''), 0.0)
        self.assertEqual(cc.edit_ratio('abcd', 'abcd'), 0.0)
        self.assertEqual(cc.edit_ratio('', 'abcd'), 1.0)
        self.assertAlmostEqual(cc.edit_ratio('abcd', 'abXd'), 0.25)

    def test_pair_within_the_budget_equals_plain_character_matching(self):
        prev = 'alpha beta gamma\n' * 60
        curr = prev.replace('gamma', 'delta', 3) + 'tail\n'
        self.assertLessEqual(len(prev) * len(curr), cc.CHAR_CELL_BUDGET)
        self.assertEqual(cc.edit_ratio(prev, curr), plain_character_ratio(prev, curr))

    def test_large_pair_with_one_edit_stays_within_the_budget_and_is_exact(self):
        prev = ''.join(f'line {n}: the quick brown fox jumps over the lazy dog {n * 7}\n'
                       for n in range(1600))
        curr = prev.replace('line 800:', 'line 800!', 1)
        self.assertGreater(len(prev) * len(curr), cc.CHAR_CELL_BUDGET)
        with count_character_cells() as cells:
            ratio = cc.edit_ratio(prev, curr)
        self.assertLessEqual(cells[0], cc.CHAR_CELL_BUDGET)
        self.assertEqual(ratio, 1 / len(prev))

    def test_large_rewritten_pair_stays_within_the_budget_and_reads_as_rewritten(self):
        prev = ''.join(f'row {n} alpha {n * 3} beta\n' for n in range(4000))
        curr = ''.join(f'entry {n} gamma {n * 5} delta\n' for n in range(4000))
        self.assertGreater(len(prev) * len(curr), cc.CHAR_CELL_BUDGET)
        with count_character_cells() as cells:
            ratio = cc.edit_ratio(prev, curr)
        self.assertLessEqual(cells[0], cc.CHAR_CELL_BUDGET)
        self.assertGreater(ratio, 0.3)

    def test_one_edit_in_a_single_long_line_is_a_small_ratio(self):
        prev = ' '.join(f'token{n}' for n in range(12000))
        curr = prev.replace('token6000 ', 'token6000x ', 1)
        self.assertNotIn('\n', prev)
        self.assertGreater(len(prev) * len(curr), cc.CHAR_CELL_BUDGET)
        with count_character_cells() as cells:
            ratio = cc.edit_ratio(prev, curr)
        self.assertLessEqual(cells[0], cc.CHAR_CELL_BUDGET)
        self.assertEqual(ratio, 1 / len(curr))

    def test_unsplittable_text_is_trimmed_to_the_changed_middle(self):
        blob = 'ab' * 6000
        prev, curr = blob + 'Q' + blob, blob + 'ZZ' + blob
        self.assertGreater(len(prev) * len(curr), cc.CHAR_CELL_BUDGET)
        self.assertEqual(cc.edit_ratio(prev, curr), 2 / len(curr))

    def test_ratio_never_falls_below_the_true_edit_distance(self):
        # Two substitutions far apart in a pair too large for direct character matching.
        prev = ''.join(f'paragraph {n} keeps its wording across both versions\n' for n in range(2000))
        curr = prev.replace('paragraph 10 ', 'paragraph 1O ', 1).replace('paragraph 1990 ', 'paragraph I990 ', 1)
        self.assertGreater(len(prev) * len(curr), cc.CHAR_CELL_BUDGET)
        self.assertGreaterEqual(cc.edit_ratio(prev, curr), 2 / len(prev))
        self.assertLess(cc.edit_ratio(prev, curr), 0.02)


if __name__ == '__main__':
    unittest.main()
