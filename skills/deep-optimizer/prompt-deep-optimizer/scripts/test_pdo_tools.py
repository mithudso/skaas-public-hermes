"""Regression checks for primary-task example planning and verified CLEAN reports."""
import json
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import pdo_tools as pdo


class PromptGuardTests(unittest.TestCase):
    def test_clean_requires_acceptance(self):
        manifest = {'status': 'CLEAN', 'sections': list(range(1, 9)),
                    'final': {'critical': 0, 'high': 0, 'medium': 0},
                    'evidence': {'6a0': 'ISOLATED'}, 'active_passes': 16,
                    'profile': 'small', 'blocked_rows': 0, 'wrote_target': False}
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'run.json'
            target.write_text(json.dumps(manifest))
            result = subprocess.run([sys.executable, os.environ.get('PDO_TOOL_PATH', str(Path(pdo.__file__))), 'selfcheck',
                                     '--manifest', str(target)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn('acceptance', result.stdout)

    def test_actual_authoring_prompt_plans(self):
        data = json.loads((Path(pdo.__file__).parents[1] / 'evals/example-plans.json').read_text())
        self.assertEqual(hashlib.sha256(data['prompt'].encode()).hexdigest(), '762f1b88e72dbedb44e1b267c20f4ae050f41b0734bf71fb16bfbed969ab35fd')
        for case in data['cases']:
            with self.subTest(case=case['name']):
                self.assertEqual(not pdo.example_plan_errors(case['plan']), case['valid'])

    def test_duplicate_or_malformed_plan_fails(self):
        for value in [None, {}, {'task_kind':'authoring','examples':[]},
                      {'task_kind':'other','examples':[None]}]:
            self.assertTrue(pdo.example_plan_errors(value))
        row={'role':'primary','input_class':'same','summary':'primary'}
        self.assertTrue(pdo.example_plan_errors({'task_kind':'other','examples':[row,dict(row,role='edge')]}))

    def test_example_cli_reports_real_exit_codes(self):
        data = json.loads((Path(pdo.__file__).parents[1] / 'evals/example-plans.json').read_text())
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / 'plan.json'
            for case in data['cases']:
                plan.write_text(json.dumps(case['plan']))
                result = subprocess.run([sys.executable, str(Path(pdo.__file__)), 'examples', '--plan', str(plan)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0 if case['valid'] else 2, result.stdout)

    def test_historical_nonclean_manifest_stays_valid(self):
        manifest = {'status':'CAPPED','sections':list(range(1,9)), 'final':{'medium':1},
                    'evidence':{'6a0':'SIMULATED'},'active_passes':16,'profile':'small'}
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'run.json'; target.write_text(json.dumps(manifest))
            result=subprocess.run([sys.executable,str(Path(pdo.__file__)),'selfcheck','--manifest',str(target)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout)

    def test_clean_gate_uses_shared_compliance_fixture(self):
        common = Path(pdo.__file__).parent
        sys.path.insert(0, str(common))
        self.addCleanup(lambda: sys.path.remove(str(common)))
        from test_evidence_gate import AcceptanceTests
        fixture = AcceptanceTests('test_complete_acceptance')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        data = json.loads((Path(pdo.__file__).parents[1] / 'evals/example-plans.json').read_text())
        manifest = {'status':'CLEAN','sections':list(range(1,9)), 'final':{'critical':0,'high':0,'medium':0},
                    'evidence':{'6a0':'ISOLATED'},'active_passes':16,'profile':'small',
                    'example_plan':data['cases'][1]['plan'],'acceptance':fixture.report}
        target=fixture.base/'run.json'
        def check():
            target.write_text(json.dumps(manifest))
            return subprocess.run([sys.executable,str(Path(pdo.__file__)),'selfcheck','--manifest',str(target)],capture_output=True,text=True)
        self.assertEqual(check().returncode,0)
        manifest['status']='NO_CHANGE'; manifest['sections']=[1,2,3,5,6,7,8]
        self.assertEqual(check().returncode,0)
        manifest['status']='CLEAN'; manifest['sections']=list(range(1,9))
        manifest['acceptance']['review']['kind']='SIMULATED'
        result=check()
        self.assertEqual(result.returncode,2,result.stdout)
        self.assertIn('requires ISOLATED',result.stdout)

    def test_no_change_cannot_bypass_clean_gates(self):
        manifest = {'status':'NO_CHANGE','sections':[1,2,3,5,6,7,8],
                    'final':{'critical':0,'high':0,'medium':1},
                    'evidence':{'6a0':'SIMULATED'},'active_passes':16,'profile':'small'}
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'run.json'; path.write_text(json.dumps(manifest))
            result=subprocess.run([sys.executable,str(Path(pdo.__file__)),'selfcheck','--manifest',str(path)],capture_output=True,text=True)
        self.assertEqual(result.returncode,2,result.stdout)

    def test_clean_requires_explicit_final_counts(self):
        common=Path(pdo.__file__).parent
        sys.path.insert(0,str(common)); self.addCleanup(lambda:sys.path.remove(str(common)))
        from test_evidence_gate import AcceptanceTests
        fixture=AcceptanceTests('test_complete_acceptance'); fixture.setUp(); self.addCleanup(fixture.doCleanups)
        data=json.loads((Path(pdo.__file__).parents[1]/'evals/example-plans.json').read_text())
        manifest={'status':'CLEAN','sections':list(range(1,9)), 'evidence':{'6a0':'ISOLATED'},
                  'active_passes':16,'profile':'small','example_plan':data['cases'][1]['plan'],'acceptance':fixture.report}
        path=fixture.base/'run.json'; path.write_text(json.dumps(manifest))
        result=subprocess.run([sys.executable,str(Path(pdo.__file__)),'selfcheck','--manifest',str(path)],capture_output=True,text=True)
        self.assertEqual(result.returncode,2,result.stdout)


class MalformedInputTests(unittest.TestCase):
    """A malformed manifest or plan is reported with exit 2, never a traceback."""

    def run_tool(self, sub, flag, value):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'input.json'
            target.write_text(json.dumps(value))
            return subprocess.run([sys.executable, str(Path(pdo.__file__)), sub, flag, str(target)],
                                  capture_output=True, text=True)

    def test_missing_input_file_is_a_json_error_not_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = str(Path(tmp) / 'missing.md')
            for sub in ('tokens', 'scan'):
                with self.subTest(sub=sub):
                    result = subprocess.run([sys.executable, '-B', str(Path(pdo.__file__)), sub, missing],
                                            capture_output=True, text=True)
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertNotIn('Traceback', result.stderr)
                    self.assertIs(json.loads(result.stdout)['ok'], False)

    def test_selfcheck_reports_malformed_manifests(self):
        base = {'status': 'CAPPED', 'sections': list(range(1, 9)), 'final': {'medium': 1},
                'evidence': {'6a0': 'SIMULATED'}, 'active_passes': 16, 'profile': 'small'}
        cases = {
            'list manifest': [],
            'list status': dict(base, status=['CLEAN']),
            'list evidence': dict(base, evidence=['6a0']),
            'unhashable grade': dict(base, evidence={'6a0': ['ISOLATED']}),
            'list final': dict(base, final=[0]),
            'bool active_passes': dict(base, active_passes=True),
        }
        for name, manifest in cases.items():
            with self.subTest(case=name):
                result = self.run_tool('selfcheck', '--manifest', manifest)
                self.assertNotIn('Traceback', result.stderr)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_examples_reports_unhashable_fields(self):
        row = {'role': 'primary', 'input_class': 'a', 'summary': 's'}
        for name, plan in {'list task_kind': {'task_kind': ['other'], 'examples': [row]},
                           'list role': {'task_kind': 'other', 'examples': [dict(row, role=['primary'])]}}.items():
            with self.subTest(case=name):
                self.assertTrue(pdo.example_plan_errors(plan))
                result = self.run_tool('examples', '--plan', plan)
                self.assertNotIn('Traceback', result.stderr)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_levenshtein_trims_shared_affixes_without_changing_result(self):
        self.assertEqual(pdo._levenshtein('kitten', 'sitting'), 3)
        self.assertEqual(pdo._levenshtein('', 'abc'), 3)
        self.assertEqual(pdo._levenshtein('abc', ''), 3)
        self.assertEqual(pdo._levenshtein('abc', 'abc'), 0)
        head, tail = 'h' * 20000, 't' * 20000
        self.assertEqual(pdo._levenshtein(head + 'xyz' + tail, head + 'xqz' + tail), 1)
        self.assertEqual(pdo._levenshtein(head + tail, head + 'inserted' + tail), 8)

    def test_backup_restore_command_quotes_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'my prompt; echo x.txt'
            src.write_text('prompt')
            env = dict(os.environ, OPTIMIZER_STATE_DIR=str(Path(tmp) / 'state'))
            result = subprocess.run([sys.executable, str(Path(pdo.__file__)), 'backup', str(src), '--run-id', 'quote-test'],
                                    capture_output=True, text=True, env=env)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            command = json.loads(result.stdout)['restore_command']
            import shlex
            parts = shlex.split(command)
            self.assertEqual(parts[0], 'cp')
            self.assertEqual(len(parts), 3)
            self.assertEqual(parts[2], str(src.resolve()))


if __name__ == '__main__':
    unittest.main()
