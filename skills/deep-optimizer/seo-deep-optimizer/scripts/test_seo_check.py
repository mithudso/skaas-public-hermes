"""Test the SEO ledger's actual evidence barriers."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest

from seo_check import CATALOG, file_hash, fingerprint, load_catalog, main, validate


class SeoCheckTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.source = self.base / "template.html"
        self.source.write_text('<meta name="robots" content="noindex">', encoding="utf-8")
        prior = self.receipt("before.log", "FAIL: public fixture has unintended noindex", "EXECUTED")
        self.source.write_text('<meta name="robots" content="index">', encoding="utf-8")
        self.current = fingerprint([self.source])
        observed = self.receipt("response.txt", "200 public page, index; private control, noindex", "OBSERVED")
        review = self.receipt("review.txt", "Fresh reviewer verified the intended output", "ISOLATED")
        self.catalog = self.base / "methods.json"
        data = load_catalog()
        data["families"] = [f for f in data["families"] if f["id"] == "C"]
        data["methods"] = [m for m in data["methods"] if m["id"] in {"C02", "C04"}]
        self.catalog.write_text(json.dumps(data), encoding="utf-8")
        self.plan = {
            "schema": 1, "catalog_sha256": file_hash(self.catalog), "target": "fixture preview",
            "cells": ["public", "excluded"], "plan": {"C02": ["public", "excluded"], "C04": []},
        }
        self.report = {
            **deepcopy(self.plan), "version": "1.0.0", "delta": "Repaired index directive",
            "status": "CLEAN", "runtime": "fixture build 2", "editable": True,
            "fingerprint": self.current, "final_sweep_no_edits": True, "runtime_evidence": [observed],
            "passes": [
                {"id": "C02", "status": "PASS", "reason": "matched index intent",
                 "checked": ["public", "excluded"], "evidence": [observed]},
                {"id": "C04", "status": "N_A", "reason": "checked this fixture has no crawler logs",
                 "checked": [], "evidence": [observed]},
            ],
            "findings": [
                {"id": "wrong-directive", "methods": ["C02"], "severity": "Medium",
                 "status": "FIXED", "locator": "template.html", "criterion": "stated index intent",
                 "impact": "public guide is excluded", "verification": {
                     "test": "replay public and excluded control", "before": [prior],
                     "before_result": "FAIL", "after_result": "PASS", "after": [observed],
                 }},
            ],
            "independent_review": {"verdict": "PASS", "evidence": [review]},
        }

    def receipt(self, name, contents, kind):
        path = self.base / name
        path.write_text(contents, encoding="utf-8")
        return {"path": name, "sha256": file_hash(path),
                "fingerprint": fingerprint([self.source]), "kind": kind}

    def check(self):
        return validate(self.report, self.plan, [self.source], self.base, self.catalog)

    def test_catalog_is_complete_and_source_linked(self):
        data = load_catalog(CATALOG)
        self.assertGreaterEqual(len(data["methods"]), 85)
        self.assertGreaterEqual(len(data["families"]), 15)
        self.assertEqual(len({m["id"] for m in data["methods"]}), len(data["methods"]))

    def test_clean_with_current_bound_evidence(self):
        self.assertEqual(self.check(), [])

    def test_scope_shrink_is_rejected(self):
        self.report["plan"]["C02"].remove("excluded")
        self.report["passes"][0]["checked"].remove("excluded")
        self.assertIn("frozen plan changed: plan", self.check())

    def test_missing_method_is_rejected(self):
        del self.report["passes"][1]
        self.assertIn("final sweep must include each catalog method exactly once in order", self.check())

    def test_pass_requires_every_planned_cell(self):
        self.report["passes"][0]["checked"] = ["public"]
        self.assertIn("C02: pass has incomplete planned coverage", self.check())

    def test_core_cannot_disappear_from_both_ledgers(self):
        self.report["plan"]["C02"] = self.plan["plan"]["C02"] = []
        self.report["passes"][0].update(status="OUT_OF_SCOPE", checked=[])
        self.assertIn("C02: core method cannot be excluded", self.check())

    def test_unavailable_blocks_clean_but_not_partial_reporting(self):
        self.report["passes"][0].update(status="UNAVAILABLE", checked=[], evidence=[])
        self.assertIn("C02: incomplete evidence prevents CLEAN", self.check())
        self.report["status"] = "NEEDS_EVIDENCE"
        self.assertEqual(self.check(), [])

    def test_runtime_proof_cannot_be_expert_only(self):
        self.report["passes"][0]["evidence"] = [
            self.receipt("opinion.txt", "I think it works", "EXPERT")
        ]
        self.assertIn("C02: missing required evidence kind", self.check())

    def test_source_mutation_makes_receipts_stale(self):
        self.source.write_text("later change", encoding="utf-8")
        errors = self.check()
        self.assertIn("report fingerprint is stale", errors)
        self.assertIn("C02: stale evidence", errors)

    def test_read_only_cannot_claim_clean_or_a_repair(self):
        self.report["editable"] = False
        errors = self.check()
        self.assertIn("read-only run cannot be CLEAN", errors)
        self.assertIn("wrong-directive: repair needs an editable target", errors)

    def test_unverified_medium_finding_blocks_clean(self):
        self.report["findings"][0]["status"] = "BLOCKED"
        self.assertIn("wrong-directive: unresolved Medium-or-higher finding", self.check())

    def test_failed_change_cannot_close_finding(self):
        self.report["findings"][0]["verification"]["after_result"] = "FAIL"
        self.assertIn("wrong-directive: matched test must fail before and pass after", self.check())

    def test_author_review_does_not_satisfy_independent_gate(self):
        self.report["independent_review"]["evidence"] = [self.receipt("own.txt", "self-review", "EXPERT")]
        self.assertIn("independent review: missing required evidence kind", self.check())

    def test_evidence_hash_detects_mutation(self):
        (self.base / "response.txt").write_text("changed evidence", encoding="utf-8")
        self.assertIn("C02: evidence hash mismatch", self.check())

    def test_evidence_must_stay_inside_the_run_directory(self):
        with tempfile.NamedTemporaryFile(dir=self.base.parent, delete=False) as handle:
            handle.write(b"200 public page, index")
        outside = Path(handle.name).resolve()
        self.addCleanup(outside.unlink)
        link = self.base / "link.txt"
        link.symlink_to(outside)
        for label, name in (("parent traversal", f"../{outside.name}"),
                            ("absolute path", str(outside)), ("symlink escape", "link.txt")):
            with self.subTest(label):
                report = deepcopy(self.report)
                report["passes"][0]["evidence"] = [{
                    **report["passes"][0]["evidence"][0], "path": name, "sha256": file_hash(outside)}]
                errors = validate(report, self.plan, [self.source], self.base, self.catalog)
                self.assertIn("C02: evidence must be a file inside the run directory", errors)

    def test_before_receipt_must_bind_the_prior_state(self):
        before = self.report["findings"][0]["verification"]["before"][0]
        before["fingerprint"] = self.current
        self.assertIn("wrong-directive: before evidence must bind the prior state", self.check())

    def test_catalog_change_is_rejected(self):
        self.plan["catalog_sha256"] = self.report["catalog_sha256"] = "0" * 64
        self.assertIn("catalog hash mismatch", self.check())

    def test_not_applicable_needs_measured_evidence(self):
        self.report["passes"][1]["evidence"] = [self.receipt("opinion.txt", "no logs, I think", "EXPERT")]
        self.assertIn("C04: missing required evidence kind", self.check())

    def test_malformed_ledger_shapes_are_reported_not_raised(self):
        cases = {
            "independent review is text": lambda r: r.update(independent_review="done"),
            "verification is null": lambda r: r["findings"][0].update(verification=None),
            "status is a list": lambda r: r.update(status=["CLEAN"]),
            "severity is a list": lambda r: r["findings"][0].update(severity=["Medium"]),
            "pass id is a list": lambda r: r["passes"][0].update(id=["C02"]),
        }
        for label, mutate in cases.items():
            with self.subTest(label):
                report = deepcopy(self.report)
                mutate(report)
                errors = validate(report, self.plan, [self.source], self.base, self.catalog)
                self.assertTrue(errors)
        self.assertEqual(validate([], self.plan, [self.source], self.base, self.catalog),
                         ["ledger and plan must each be a JSON object"])
        self.assertEqual(validate(self.report, [], [self.source], self.base, self.catalog),
                         ["ledger and plan must each be a JSON object"])


class CommandLineTest(unittest.TestCase):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_catalog_lists_one_family(self):
        code, out, _ = self.run_cli("catalog", "--family", "C")
        self.assertEqual(code, 0)
        self.assertIn("C01 Robots.txt response and parsing", out)
        self.assertNotIn("H01 ", out)

    def test_unknown_family_is_an_error(self):
        code, _, err = self.run_cli("catalog", "--family", "QQ")
        self.assertEqual((code, err.strip()), (1, "unknown family: QQ"))

    def test_fingerprint_rejects_duplicate_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "page.html"
            page.write_text("<title>x</title>", encoding="utf-8")
            code, out, _ = self.run_cli("fingerprint", str(page))
            self.assertEqual((code, out.strip()), (0, fingerprint([page])))
            code, _, err = self.run_cli("fingerprint", str(page), str(page))
            self.assertEqual((code, err.strip()), (1, "fingerprint requires distinct source paths"))

    def test_validate_exit_codes_on_the_shipped_catalog(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder).resolve()
            source = base / "robots.txt"
            source.write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
            current = fingerprint([source])
            proof = base / "crawl.txt"
            proof.write_text("200 public page, index", encoding="utf-8")
            receipt = {"path": "crawl.txt", "sha256": file_hash(proof),
                       "fingerprint": current, "kind": "OBSERVED"}
            ids = [method["id"] for method in load_catalog()["methods"]]
            plan = {"schema": 1, "target": "fixture", "catalog_sha256": file_hash(CATALOG),
                    "cells": ["public"], "plan": {ident: ["public"] for ident in ids}}
            report = {**deepcopy(plan), "version": "1.0.0", "delta": "diagnostic sweep",
                      "status": "REPORT_ONLY", "runtime": "fixture", "editable": False,
                      "fingerprint": current, "findings": [],
                      "passes": [{"id": ident, "status": "PASS", "reason": "observed",
                                  "checked": ["public"], "evidence": [receipt]} for ident in ids]}
            (base / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            ledger = base / "ledger.json"
            ledger.write_text(json.dumps(report), encoding="utf-8")
            args = ("validate", str(ledger), str(source), "--plan", str(base / "plan.json"))
            code, out, _ = self.run_cli(*args)
            self.assertEqual((code, out.strip()), (0, "Ledger and receipt bindings verified."))
            source.write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
            code, _, err = self.run_cli(*args)
            self.assertEqual(code, 1)
            self.assertIn("report fingerprint is stale", err)
            ledger.write_text("[]", encoding="utf-8")
            code, _, err = self.run_cli(*args)
            self.assertEqual((code, err.strip()), (1, "ledger and plan must each be a JSON object"))


if __name__ == "__main__":
    unittest.main()
