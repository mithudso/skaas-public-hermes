import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import security_check as check


class SecurityCheckTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.package = Path(check.__file__).resolve()
        self.evidence = self.root / "redacted-record.txt"
        self.source = self.root / "deployment-and-source.txt"
        self.source.write_text("first-party synthetic release 1\n")
        self.evidence.write_text("Synthetic evidence artifact, locator varies by assertion.\n")
        self.current = check.fingerprint([self.source])
        self.methods = check.catalog()
        self.catalog_sha = check.file_sha(check.CATALOG)
        self.plan = {
            "schema": 1, "target": "Synthetic source and deployment",
            "catalog_sha256": self.catalog_sha,
            "cells": {"sample": self.cell("Fixture service and approved policy at each method")},
            "methods": {ident: {"sample": None} for ident in self.methods},
        }
        self.plan_path = self.root / "plan.json"
        self.ledger_path = self.root / "ledger.json"
        self.plan_path.write_text(json.dumps(self.plan))
        self.plan_sha = check.file_sha(self.plan_path)
        self.report = {
            "schema": 1, "plan_sha256": self.plan_sha, "fingerprint": self.current,
            "status": "CLEAN", "reason": "complete synthetic sweep", "author": "operator",
            "no_edit_sweep": True,
            "passes": [
                {"method": ident, "cell": "sample", "state": "PASS", "note": "Fixture matched",
                 "evidence": [self.receipt(kind, ident) for kind in method["evidence"]]}
                for ident, method in self.methods.items()
            ],
            "findings": [],
            "review": {
                "reviewer": "independent reader", "verdict": "AGREE",
                "evidence": [self.receipt("O", "independent review record")],
            },
        }

    def cell(self, description, environment="local", layer="fixture"):
        return {"description": description, "environment": environment, "layer": layer}

    def receipt(self, kind, locator, cell="sample"):
        return {
            "kind": kind, "locator": locator, "path": self.evidence.name,
            "sha256": check.file_sha(self.evidence), "fingerprint": self.current, "cell": cell,
        }

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(self.package), *map(str, args)], capture_output=True, text=True,
        )

    def validate(self):
        self.ledger_path.write_text(json.dumps(self.report))
        return self.run_cli(
            "validate", self.ledger_path, "--plan", self.plan_path,
            "--plan-sha256", self.plan_sha, "--inputs", self.source,
        )

    def row(self, ident):
        return next(row for row in self.report["passes"] if row["method"] == ident)

    def freeze(self):
        self.plan_path.write_text(json.dumps(self.plan))
        result = self.run_cli("freeze", self.plan_path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.plan_sha = result.stdout.strip()
        self.report["plan_sha256"] = self.plan_sha

    def assert_rejected(self, message):
        result = self.validate()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(message, result.stderr)

    def finding(self, state):
        return {
            "id": "POLICY-1", "method": "AUTHZ03", "cell": "sample",
            "severity": "High", "state": state, "note": "Synthetic access policy mismatch",
            "evidence": [self.receipt("S", "fixture policy")],
        }

    def test_catalog_partitions_identity_and_access(self):
        result = self.run_cli("catalog", "--family", "AUTHZ", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        catalog = json.loads(result.stdout)
        self.assertEqual(catalog["catalog_sha256"], self.catalog_sha)
        self.assertEqual({row["family"] for row in catalog["methods"]}, {"AUTHZ"})
        self.assertEqual({row["id"] for row in catalog["methods"]}, {f"AUTHZ0{i}" for i in range(1, 6)})
        self.assertEqual(len(self.methods), 120)
        self.assertEqual(len({row["family"] for row in self.methods.values()}), 24)

    def test_freeze_rejects_omitted_method(self):
        del self.plan["methods"]["AUTHZ03"]
        self.plan_path.write_text(json.dumps(self.plan))
        result = self.run_cli("freeze", self.plan_path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("every catalog method", result.stderr)

    def test_complete_current_no_edit_sweep_passes(self):
        self.freeze()
        result = self.validate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CLEAN — 120/120", result.stdout)

    def test_clean_must_cover_each_planned_cell(self):
        self.plan["cells"]["another-tenant"] = self.cell("Separate tenant synthetic policy")
        self.plan["methods"]["AUTHZ03"]["another-tenant"] = None
        self.freeze()
        self.assert_rejected("complete frozen-scope sweep")

    def test_clean_rejects_unavailable_and_duplicate_pass(self):
        row = self.row("AUTHZ03")
        row.update(state="UNAVAILABLE", evidence=[])
        self.assert_rejected("unresolved pass in CLEAN")
        self.report["status"] = "NEEDS_EVIDENCE"
        self.report["passes"].append(copy.deepcopy(row))
        self.assert_rejected("unplanned or duplicate pass")

    def test_partial_can_checkpoint_and_preserve_planned_denominator(self):
        self.report.update(status="CAPPED", no_edit_sweep=False, passes=self.report["passes"][:2])
        result = self.validate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CAPPED — 2/120", result.stdout)

    def test_pass_rejects_layer_substitution(self):
        self.row("WEB01")["evidence"] = [self.receipt("S", "configuration source")]
        self.assert_rejected("missing evidence layer")

    def test_deployed_policy_does_not_inherit_fixture_evidence(self):
        self.plan["cells"]["prod"] = self.cell("Hosted invoice access", "production", "deployed")
        self.plan["methods"]["AUTHZ03"]["prod"] = None
        self.freeze()
        deployed = copy.deepcopy(self.row("AUTHZ03"))
        deployed["cell"] = "prod"
        self.report["passes"].append(deployed)
        self.assert_rejected("evidence belongs to another scope cell")
        for receipt in deployed["evidence"]:
            receipt["cell"] = "prod"
        self.assert_rejected("missing evidence layer")
        deployed["evidence"].append(self.receipt("D", "synthetic effective policy export", cell="prod"))
        result = self.validate()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_catalog_revision_and_plan_digest_prevent_scope_drift(self):
        self.plan["methods"]["AUTHZ03"]["sample"] = "New exclusion"
        self.plan_path.write_text(json.dumps(self.plan))
        self.assert_rejected("frozen plan digest mismatch")
        self.plan["catalog_sha256"] = "0" * 64
        self.plan_path.write_text(json.dumps(self.plan))
        result = self.run_cli("freeze", self.plan_path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("catalog digest", result.stderr)

    def test_stale_target_and_receipt_are_rejected(self):
        self.source.write_text("first-party synthetic release 2\n")
        self.assert_rejected("ledger fingerprint is stale")
        self.report["fingerprint"] = check.fingerprint([self.source])
        self.assert_rejected("stale evidence fingerprint")

    def test_tampered_evidence_is_rejected(self):
        self.evidence.write_text("new artifact contents\n")
        self.assert_rejected("artifact digest mismatch")

    def test_evidence_symlink_cannot_leave_run_directory(self):
        with tempfile.TemporaryDirectory() as outside:
            other = Path(outside) / "record.txt"
            other.write_bytes(self.evidence.read_bytes())
            self.evidence.unlink()
            self.evidence.symlink_to(other)
            self.assert_rejected("inside the run directory")

    def test_absence_and_exclusions_require_separate_proof(self):
        self.row("FED02").update(state="N_A", evidence=[self.receipt("D", "public page")])
        self.assert_rejected("feature absence needs source or operational evidence")
        self.row("FED02")["evidence"] = [self.receipt("S", "provider configuration")]
        self.row("AGT01").update(state="OUT_OF_SCOPE", evidence=[])
        self.assert_rejected("exclusion differs from plan")
        self.plan["methods"]["AGT01"]["sample"] = "Explicit scope boundary"
        self.freeze()
        result = self.validate()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_accepted_high_risk_and_review_conflict_prevent_clean(self):
        self.report["findings"] = [self.finding("ACCEPTED")]
        self.assert_rejected("unresolved Medium+ finding")
        self.report["findings"] = []
        self.report["review"]["reviewer"] = " Operator "
        self.assert_rejected("agreeing independent review")
        self.report["review"]["reviewer"] = "Another reviewer"
        self.report["review"]["verdict"] = "DISSENT"
        self.assert_rejected("agreeing independent review")

    def test_fixed_finding_requires_same_check_current_evidence_and_evaluated_pass(self):
        finding = self.finding("FIXED")
        finding["verification"] = {
            "check": "synthetic-policy-test",
            "before": dict(self.receipt("T", "baseline"), check="synthetic-policy-test"),
            "after": dict(self.receipt("T", "recheck"), check="different-test"),
        }
        self.report["findings"] = [finding]
        self.assert_rejected("before and after checks differ")
        finding["verification"]["after"]["check"] = "synthetic-policy-test"
        finding["verification"]["after"]["fingerprint"] = "0" * 64
        self.assert_rejected("stale evidence fingerprint")
        finding["verification"]["after"]["fingerprint"] = self.current
        finding["verification"]["after"]["locator"] = "baseline"
        self.assert_rejected("before and after need distinct observations")
        finding["verification"]["after"]["locator"] = "recheck"
        result = self.validate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.row("AUTHZ03").update(state="N_A", evidence=[self.receipt("S", "feature absent")])
        self.assert_rejected("finding needs in-scope passes")

    def test_failed_pass_needs_a_recorded_finding(self):
        self.report["status"] = "REPORT_ONLY"
        self.row("AUTHZ03")["state"] = "FAIL"
        self.assert_rejected("failed pass needs a linked unresolved finding")
        self.report["findings"] = [self.finding("OPEN")]
        result = self.validate()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_one_root_finding_can_cover_multiple_distinct_failed_cells(self):
        self.report["status"] = "REPORT_ONLY"
        self.row("AUTHZ03")["state"] = "FAIL"
        self.row("TEN02")["state"] = "FAIL"
        finding = self.finding("OPEN")
        self.report["findings"] = [finding]
        self.assert_rejected("failed pass needs a linked unresolved finding")
        finding["affected"] = [{"method": "TEN02", "cell": "sample"}]
        result = self.validate()
        self.assertEqual(result.returncode, 0, result.stderr)
        finding["affected"].append({"method": "AUTHZ03", "cell": "sample"})
        self.assert_rejected("duplicate affected pass")

    def test_core_scope_methods_cannot_be_excluded_or_marked_absent(self):
        self.plan["methods"]["SCP01"]["sample"] = "Pretend the census is out of scope"
        self.plan_path.write_text(json.dumps(self.plan))
        result = self.run_cli("freeze", self.plan_path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("core scope method cannot be excluded", result.stderr)
        self.plan["methods"]["SCP01"]["sample"] = None
        self.freeze()
        self.row("SCP01").update(state="N_A", evidence=[self.receipt("S", "claimed absence")])
        self.assert_rejected("feature absence needs source or operational evidence")

    def test_duplicate_json_keys_are_rejected(self):
        self.freeze()
        self.ledger_path.write_text('{"schema": 1, "schema": 1}')
        result = self.run_cli(
            "validate", self.ledger_path, "--plan", self.plan_path,
            "--plan-sha256", self.plan_sha, "--inputs", self.source,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("duplicate keys", result.stderr)

    def test_receipt_path_cannot_be_absolute_or_climb_out_of_run_directory(self):
        outside = self.root.parent / f"{self.root.name}-outside.txt"
        outside.write_bytes(self.evidence.read_bytes())
        self.addCleanup(outside.unlink)
        receipt = self.row("AUTHZ03")["evidence"][0]
        receipt["path"] = str(self.evidence)
        self.assert_rejected("inside the run directory")
        receipt["path"] = f"../{outside.name}"
        self.assert_rejected("inside the run directory")

    def test_report_only_run_cannot_record_a_fix(self):
        self.report["status"] = "REPORT_ONLY"
        finding = self.finding("FIXED")
        finding["verification"] = {
            "check": "synthetic-policy-test",
            "before": dict(self.receipt("T", "baseline"), check="synthetic-policy-test"),
            "after": dict(self.receipt("T", "recheck"), check="synthetic-policy-test"),
        }
        self.report["findings"] = [finding]
        self.assert_rejected("report-only run cannot record fixes")

    def test_status_and_sweep_flag_are_validated(self):
        self.report["status"] = "DONE"
        self.assert_rejected("valid outcome, reason and author")
        self.report["status"] = "CLEAN"
        self.report["no_edit_sweep"] = "yes"
        self.assert_rejected("no_edit_sweep must be a boolean")

    def test_failed_pass_without_evidence_is_rejected(self):
        self.report["status"] = "REPORT_ONLY"
        self.row("AUTHZ03").update(state="FAIL", evidence=[])
        self.report["findings"] = [self.finding("OPEN")]
        self.assert_rejected("failure needs evidence")

    def test_fingerprint_command_matches_library_and_rejects_duplicates(self):
        result = self.run_cli("fingerprint", self.source)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), self.current)
        result = self.run_cli("fingerprint", self.source, self.source)
        self.assertEqual(result.returncode, 1)
        self.assertIn("distinct fingerprint inputs", result.stderr)

    def test_unknown_catalog_family_is_rejected(self):
        result = self.run_cli("catalog", "--family", "NOPE")
        self.assertEqual(result.returncode, 1)
        self.assertIn("unknown catalog family", result.stderr)

    def test_malformed_records_name_the_missing_field_or_shape(self):
        del self.plan["cells"]["sample"]["layer"]
        self.plan_path.write_text(json.dumps(self.plan))
        result = self.run_cli("freeze", self.plan_path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing required field 'layer'", result.stderr)
        self.plan["cells"] = ["sample"]
        self.plan_path.write_text(json.dumps(self.plan))
        result = self.run_cli("freeze", self.plan_path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("wrong shape", result.stderr)


if __name__ == "__main__":
    unittest.main()
