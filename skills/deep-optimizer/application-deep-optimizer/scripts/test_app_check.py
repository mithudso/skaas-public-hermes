"""Evidence-gate regressions using synthetic ledgers, not actual application audits."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import app_check as gate


class EvidenceGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        for name, value in [("source.txt", "current fixture"), ("baseline.txt", "old fixture"),
                            ("proof.txt", "Synthetic evidence fixture, not a real observation"),
                            ("regression.py", "assert actual_result == expected_result")]:
            (self.base / name).write_text(value)
        _, self.methods = gate.catalogue()
        self.artifacts = [{"id": "app", "path": "source.txt", "sha256": gate.sha(self.base / "source.txt")}]
        self.current = gate.binding(self.artifacts, self.base)
        self.plan = {
            "target": "synthetic-fixture", "outcomes": ["fixture coverage"], "runtime_required": True,
            "invariants": ["preserve recorded results"],
            "catalog_sha256": gate.sha(gate.ROOT / "references/evaluation-catalog.json"),
            "matrix": [{"id": "job", "surface": "CLI", "role": "owner", "journey": "export", "state": "success"}],
            "methods": {key: {"selected": method["selection"] == "core", "reason": "Fixture selection",
                              "cells": ["job"] if method["selection"] == "core" else []}
                        for key, method in self.methods.items()}}
        self.plan_hash = gate.digest(self.plan)
        passes = [{"id": key, "status": "PASS" if self.plan["methods"][key]["selected"] else "OUT_OF_SCOPE",
                   "reason": "Synthetic applicability", "checked_cells": ["job"],
                   "evidence": [self.receipt("EXPERT")]} for key in self.methods]
        self.report = {"schema_version": 1, "version": "1.0.0", "delta": "Synthetic initial ledger",
                       "mode": "REPAIR", "status": "CLEAN", "target_edits": 0,
                       "artifacts": self.artifacts, "artifact_sha256": self.current,
                       "plan": self.plan, "plan_sha256": self.plan_hash, "passes": passes,
                       "findings": [], "checks": [self.receipt()],
                       "final_sweep": {"completed": True, "edits": 0, "artifact_sha256": self.current,
                                       "plan_sha256": self.plan_hash},
                       "review": dict(self.receipt("ISOLATED"), reviewer="synthetic-reviewer", verdict="PASS"),
                       "runtime": {"required": True, "identity": "fixture-build", "loaded_artifact_sha256": self.current,
                                   "observation": self.receipt("OBSERVED"), "entrypoint": self.receipt()}}

    def receipt(self, kind="EXECUTED", revision=None, code=0):
        result = {"kind": kind, "completed": True, "artifact_sha256": revision or self.current,
                  "plan_sha256": self.plan_hash,
                  "proof": {"path": "proof.txt", "sha256": gate.sha(self.base / "proof.txt")}}
        if kind == "EXECUTED":
            result.update(command="python regression.py", exit_code=code)
        return result

    def errors(self, previous=None):
        return gate.validate(self.report, self.base, previous)

    def test_complete_synthetic_ledger(self):
        self.assertEqual(self.errors(), [])

    def test_catalog_has_240_unique_operational_methods(self):
        data, methods = gate.catalogue()
        self.assertEqual(len(data["families"]), 30)
        self.assertEqual(len(methods), 240)
        self.assertTrue(all(m["family"]["medium_trigger"] and m["verify"] for m in methods.values()))
        self.assertTrue(all(m["selection"] != "core" for m in methods.values()
                            if m["approach"] in {"study", "experiment"}))

    def test_catalog_markdown_is_current_and_cli_is_bounded(self):
        generated = subprocess.run([sys.executable, str(gate.ROOT / "scripts/app_check.py"), "catalog", "--markdown"],
                                   check=False, text=True, capture_output=True)
        self.assertEqual(generated.returncode, 0, generated.stderr)
        self.assertEqual(generated.stdout, (gate.ROOT / "references/evaluation-catalog.md").read_text())
        family = subprocess.run([sys.executable, str(gate.ROOT / "scripts/app_check.py"), "catalog", "--family", "F23"],
                                check=False, text=True, capture_output=True)
        self.assertEqual(family.returncode, 0)
        self.assertEqual([f["id"] for f in json.loads(family.stdout)["families"]], ["F23"])

    def test_current_source_and_proof_hashes(self):
        (self.base / "source.txt").write_text("unreviewed change")
        self.assertTrue(any("stale artifact" in e for e in self.errors()))
        (self.base / "source.txt").write_text("current fixture")
        (self.base / "proof.txt").write_text("tampered capture")
        self.assertTrue(any("proof hash mismatch" in e for e in self.errors()))

    def test_missing_proof_cannot_pass(self):
        (self.base / "proof.txt").unlink()
        self.assertTrue(any("missing proof" in e for e in self.errors()))

    def test_failed_unfinished_boolean_and_stale_checks(self):
        for change in [{"exit_code": 1}, {"exit_code": False}, {"completed": False},
                       {"artifact_sha256": "0" * 64}, {"plan_sha256": "0" * 64}]:
            with self.subTest(change=change):
                saved = copy.deepcopy(self.report["checks"][0])
                self.report["checks"][0].update(change)
                self.assertTrue(self.errors())
                self.report["checks"][0] = saved

    def test_tool_check_needs_real_success_not_fabricated_exit(self):
        row = self.report["checks"][0]
        row.pop("command")
        row.pop("exit_code")
        row["tool"] = "fixture-tool"
        self.assertTrue(self.errors())
        row["success"] = True
        self.assertEqual(self.errors(), [])

    def test_initial_finding_evidence_accepts_tool_receipts_with_either_outcome(self):
        finding = self.finding()
        finding.update(status="FIXED", verification=[self.receipt("OBSERVED")])
        row = self.receipt()
        row.pop("command")
        row.pop("exit_code")
        row["tool"] = "fixture-tool"
        finding["evidence"] = [row]
        self.report["findings"] = [finding]
        self.assertTrue(any("tool success absent" in e for e in self.errors()))
        for outcome in (True, False):
            with self.subTest(success=outcome):
                row["success"] = outcome
                self.assertEqual(self.errors(), [])
        row["success"] = "yes"
        self.assertTrue(any("tool success absent" in e for e in self.errors()))
        # Current verification still requires a successful tool run.
        row["success"] = True
        finding["verification"] = [dict(row)]
        finding["verification"][0].update(artifact_sha256=self.current, plan_sha256=self.plan_hash, success=False)
        self.assertTrue(any("tool success absent" in e for e in self.errors()))

    def test_command_line_exit_codes_and_fingerprint_match_the_run_contract(self):
        script = str(gate.ROOT / "scripts/app_check.py")
        ledger = self.base / "ledger.json"
        ledger.write_text(json.dumps(self.report))

        def run(*args):
            return subprocess.run([sys.executable, script, *args], check=False, text=True, capture_output=True)

        valid = run("validate", str(ledger))
        self.assertEqual(valid.returncode, 0, valid.stdout)
        self.assertTrue(json.loads(valid.stdout)["valid"])
        bindings = json.loads(run("fingerprint", str(ledger)).stdout)
        self.assertEqual(bindings["artifact_sha256"], self.current)
        self.assertEqual(bindings["plan_sha256"], self.plan_hash)
        self.assertEqual(bindings["catalog_sha256"], self.plan["catalog_sha256"])
        (self.base / "source.txt").write_text("unreviewed change")
        self.assertEqual(run("validate", str(ledger)).returncode, 1)
        (self.base / "source.txt").write_text("current fixture")
        self.assertEqual(run("validate", str(ledger), "--previous", str(ledger)).returncode, 0)
        ledger.write_text("{not json")
        self.assertEqual(run("validate", str(ledger)).returncode, 2)
        self.assertEqual(run("validate", str(self.base / "missing.json")).returncode, 2)

    def test_predicted_or_author_review_cannot_replace_independent_review(self):
        for kind in ["SIMULATED", "EXPERT", "EXECUTED"]:
            with self.subTest(kind=kind):
                self.report["review"]["kind"] = kind
                self.assertTrue(self.errors())

    def test_dissent_and_missing_reviewer_prevent_clean(self):
        self.report["review"]["verdict"] = "DISSENT"
        self.assertTrue(self.errors())
        self.report["review"].update(verdict="PASS", reviewer="")
        self.assertTrue(self.errors())

    def test_current_runtime_and_actual_entrypoint_required(self):
        for location, change in [("runtime", {"loaded_artifact_sha256": "0" * 64}),
                                 ("entrypoint", {"completed": False}),
                                 ("observation", {"kind": "EXPERT"})]:
            with self.subTest(location=location):
                saved = copy.deepcopy(self.report["runtime"])
                target = self.report["runtime"] if location == "runtime" else self.report["runtime"][location]
                target.update(change)
                self.assertTrue(self.errors())
                self.report["runtime"] = saved

    def test_runtime_cannot_be_disabled_after_freezing_plan(self):
        self.report["runtime"] = {"required": False, "reason": "cannot start runtime"}
        self.assertTrue(self.errors())

    def test_genuinely_source_only_scope_discloses_limitation(self):
        self.plan["runtime_required"] = False
        self.rebind_plan()
        self.report["runtime"] = {"required": False, "reason": "Explicitly commissioned source-only scope"}
        self.assertEqual(self.errors(), [])
        self.report["runtime"].pop("reason")
        self.assertTrue(self.errors())

    def test_no_edit_sweep_must_be_complete_and_current(self):
        for change in [{"edits": 1}, {"edits": False}, {"completed": False},
                       {"artifact_sha256": "old"}, {"plan_sha256": "old"}]:
            with self.subTest(change=change):
                saved = copy.deepcopy(self.report["final_sweep"])
                self.report["final_sweep"].update(change)
                self.assertTrue(self.errors())
                self.report["final_sweep"] = saved

    def test_missing_rows_core_methods_and_cells_fail(self):
        row = self.report["passes"].pop()
        self.assertTrue(self.errors())
        self.report["passes"].append(row)
        first = self.report["passes"][0]
        first["checked_cells"] = []
        self.assertTrue(self.errors())
        first["checked_cells"] = ["job"]
        self.plan["methods"][first["id"]]["selected"] = False
        self.rebind_plan()
        self.assertTrue(self.errors())

    def test_selected_unavailable_partial_and_simulated_never_clean(self):
        row = self.report["passes"][0]
        for state in ["UNAVAILABLE", "PARTIAL", "OUT_OF_SCOPE"]:
            row["status"] = state
            self.assertTrue(self.errors())
        row["status"] = "PASS"
        row["evidence"][0]["kind"] = "SIMULATED"
        self.assertTrue(self.errors())

    def test_nonapplicability_needs_actual_reason_and_proof(self):
        row = self.report["passes"][0]
        row.update(status="N_A", reason="This conditional state is demonstrably absent")
        self.assertEqual(self.errors(), [])
        row["reason"] = ""
        self.assertTrue(self.errors())

    def test_research_predictions_cannot_replace_real_data(self):
        key = "F02.01"
        self.plan["methods"][key].update(selected=True, cells=["job"])
        self.rebind_plan()
        row = next(p for p in self.report["passes"] if p["id"] == key)
        row.update(status="PASS", evidence=[self.receipt("EXPERT")])
        self.assertTrue(any("research cannot" in e for e in self.errors()))
        row["evidence"] = [self.receipt("PARTICIPANT")]
        self.assertEqual(self.errors(), [])

    def finding(self):
        return {"id": "A1", "methods": ["F09.01"], "locator": "export result",
                "impact": "wrong data", "reason": "violates documented requirement", "severity": "Medium",
                "status": "OPEN", "action": "fix", "acceptance": "export matches source",
                "evidence": [self.receipt("OBSERVED")]}

    def test_blocked_or_open_medium_prevents_clean(self):
        finding = self.finding()
        self.report["findings"] = [finding]
        for state in ["OPEN", "BLOCKED"]:
            finding["status"] = state
            self.assertTrue(any("unresolved Medium+" in e for e in self.errors()))
        finding.update(status="FIXED", verification=[self.receipt("OBSERVED")])
        self.assertEqual(self.errors(), [])
        finding["verification"][0]["kind"] = "EXPERT"
        self.assertTrue(self.errors())

    def test_regression_before_fails_after_passes_with_same_test(self):
        finding = self.finding()
        baseline = [{"id": "app", "path": "baseline.txt", "sha256": gate.sha(self.base / "baseline.txt")}]
        old = gate.binding(baseline, self.base)
        test = {"path": "regression.py", "sha256": gate.sha(self.base / "regression.py")}
        before, after = self.receipt(revision=old, code=1), self.receipt()
        before["test_sha256"] = after["test_sha256"] = test["sha256"]
        finding.update(status="FIXED", reproduced_correctness=True, verification=[after],
                       regression={"baseline_artifacts": baseline, "test": test, "before": before, "after": after})
        finding["evidence"] = [before]
        self.report["findings"] = [finding]
        self.assertEqual(self.errors(), [])
        before["exit_code"] = 0
        self.assertTrue(self.errors())
        before["exit_code"] = 1
        after["test_sha256"] = "changed"
        self.assertTrue(self.errors())

    def test_resume_cannot_erase_or_demote_findings(self):
        self.report["status"] = "BLOCKED"
        self.report["findings"] = [self.finding()]
        previous = copy.deepcopy(self.report)
        self.report["findings"] = []
        self.assertTrue(any("erase finding" in e for e in self.errors(previous)))
        self.report["findings"] = [self.finding()]
        self.report["findings"][0]["severity"] = "Low"
        self.assertTrue(any("demote" in e for e in self.errors(previous)))

    def test_resume_cannot_shrink_or_redefine_coverage(self):
        previous = copy.deepcopy(self.report)
        self.plan["matrix"][0]["role"] = "other role"
        self.rebind_plan()
        self.assertTrue(any("frozen matrix" in e for e in self.errors(previous)))

    def test_resume_cannot_weaken_outcomes_invariants_or_acceptance(self):
        previous = copy.deepcopy(self.report)
        self.plan["outcomes"] = ["a weaker substituted outcome"]
        self.plan["invariants"] = []
        self.rebind_plan()
        errors = self.errors(previous)
        self.assertTrue(any("frozen outcomes" in e for e in errors))
        self.assertTrue(any("frozen invariants" in e for e in errors))
        self.report["status"] = "BLOCKED"
        self.report["findings"] = [self.finding()]
        previous = copy.deepcopy(self.report)
        self.report["findings"][0]["acceptance"] = "a weaker result now counts"
        self.assertTrue(any("acceptance" in e for e in self.errors(previous)))

    def test_catalog_definition_change_invalidates_saved_evidence(self):
        self.plan["catalog_sha256"] = "0" * 64
        self.rebind_plan()
        self.assertTrue(any("catalog definitions" in e for e in self.errors()))

    def test_experiment_design_inspection_accepts_expert_evidence(self):
        key = "F29.04"
        self.plan["methods"][key].update(selected=True, cells=["job"])
        self.rebind_plan()
        row = next(p for p in self.report["passes"] if p["id"] == key)
        row.update(status="PASS", evidence=[self.receipt("EXPERT")])
        self.assertEqual(self.errors(), [])
        self.assertEqual(self.methods["F29.04"]["approach"], "inspection")
        self.assertEqual(self.methods["F29.08"]["approach"], "experiment")

    def test_report_only_never_implies_repair_or_clean(self):
        self.report.update(mode="REPORT_ONLY", status="REPORT_ONLY")
        self.assertEqual(self.errors(), [])
        self.report["target_edits"] = 1
        self.assertTrue(self.errors())
        self.report.update(target_edits=0, status="CLEAN")
        self.assertTrue(self.errors())

    def test_malformed_data_fails_closed(self):
        for report in [{}, [], dict(self.report, findings=None), dict(self.report, checks=[None])]:
            with self.subTest(report_type=type(report).__name__):
                self.assertTrue(gate.validate(report, self.base))

    def rebind_plan(self):
        old = self.plan_hash
        self.plan_hash = gate.digest(self.plan)

        def visit(value):
            if isinstance(value, dict):
                if value.get("plan_sha256") == old:
                    value["plan_sha256"] = self.plan_hash
                for item in value.values():
                    visit(item)
            elif isinstance(value, list):
                for item in value:
                    visit(item)
        visit(self.report)


if __name__ == "__main__":
    unittest.main()
