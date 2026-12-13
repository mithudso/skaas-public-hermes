#!/usr/bin/env python3
"""Tests of cvs_check.py. Every test works in its own temporary folder."""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("cvs_check", Path(__file__).with_name("cvs_check.py"))
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = c.main(argv)
        except SystemExit as stop:
            code = stop.code if isinstance(stop.code, int) else 2
    return code, out.getvalue(), err.getvalue()


def row(concept, rel, use, nov, int_, via, tag="GAP", **extra):
    return {"concept": concept, "tag": tag, "rel": rel, "use": use, "nov": nov, "int": int_, "via": via, "reason": "because", **extra}


# The worked example of the rubric: scores a person can verify by hand.
EXAMPLE = [
    ("Data contracts", 5, 5, 4, 4, 5, 4.65, "RESEARCH"),
    ("OpenLineage and column lineage", 5, 4, 5, 4, 4, 4.45, "RESEARCH"),
    ("Data downtime SLOs", 4, 5, 4, 3, 4, 4.10, "RESEARCH"),
    ("Feature drift observability", 3, 4, 5, 5, 2, 3.80, "RESEARCH"),
    ("Anomaly detection on metrics", 4, 4, 2, 3, 5, 3.60, "RESEARCH"),
    ("Semantic layer", 4, 4, 0, 3, 5, 3.20, "SKIP"),
    ("General DevOps observability", 2, 3, 3, 2, 5, 2.90, "SKIP"),
]


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def scores(self, rows, **extra):
        path = self.root / "scores.json"
        path.write_text(json.dumps({"subject": "x", "rows": rows, **extra}), encoding="utf-8")
        return str(path)

    def load(self, path):
        return json.loads(Path(path).read_text(encoding="utf-8"))


class Composite(unittest.TestCase):
    def test_the_weights_add_to_one(self):
        self.assertAlmostEqual(sum(c.WEIGHTS.values()), 1.0)

    def test_the_worked_example_scores_as_written(self):
        for concept, rel, use, nov, int_, via, score, _ in EXAMPLE:
            self.assertEqual(c.composite(row(concept, rel, use, nov, int_, via)), score, concept)

    def test_half_points_are_allowed(self):
        self.assertEqual(c.composite(row("x", 4.5, 4, 3, 3, 5)), 3.93)

    def test_rounding_does_not_flip_on_a_float_tail(self):
        self.assertEqual(c.composite(row("x", 3, 3, 3, 3, 3)), 3.0)
        self.assertEqual(c.composite(row("x", 1, 1, 1, 1, 1)), 1.0)


class Decisions(unittest.TestCase):
    def test_a_gap_at_the_threshold_is_researched(self):
        self.assertEqual(c.decide(row("x", 4, 4, 2, 3, 5), 3.2)[0], "RESEARCH")
        self.assertEqual(c.decide(row("x", 4, 4, 2, 3, 5), 3.8)[0], "SKIP")

    def test_a_stale_concept_is_refreshed(self):
        self.assertEqual(c.decide(row("x", 5, 5, 4, 4, 5, tag="STALE"), 3.2)[0], "REFRESH")

    def test_viability_one_is_a_hard_gate(self):
        self.assertEqual(c.decide(row("x", 5, 5, 5, 5, 1), 2.6), ("SKIP", "hard gate: viability 1 or less"))
        self.assertEqual(c.decide(row("x", 5, 5, 5, 5, 0), 2.6)[0], "SKIP")
        self.assertEqual(c.decide(row("x", 5, 5, 5, 5, 1.5), 2.6)[0], "RESEARCH")

    def test_novelty_zero_beats_a_passing_score(self):
        self.assertEqual(c.composite(row("x", 4, 4, 0, 3, 5)), 3.2)
        self.assertEqual(c.decide(row("x", 4, 4, 0, 3, 5), 3.2), ("SKIP", "hard gate: novelty 0, a duplicate"))

    def test_ties_go_to_viability_then_relevance(self):
        higher_via = row("higher via", 4, 4, 3, 3, 5)
        higher_rel = row("higher rel", 5, 3, 3, 4, 4)
        self.assertEqual(c.composite(higher_via), c.composite(higher_rel))
        self.assertEqual([item["concept"] for item in sorted([higher_rel, higher_via], key=c.sort_key)], ["higher via", "higher rel"])
        same_via_rel_5 = row("rel 5", 5, 3, 3, 3, 4)
        same_via_rel_4 = row("rel 4", 4, 4, 3, 3, 4)
        self.assertEqual(c.composite(same_via_rel_5), c.composite(same_via_rel_4))
        self.assertEqual(sorted([same_via_rel_4, same_via_rel_5], key=c.sort_key)[0]["concept"], "rel 5")

    def test_a_full_tie_is_ordered_by_name(self):
        first, second = row("alpha", 4, 4, 3, 3, 4), row("beta", 4, 4, 3, 3, 4)
        self.assertEqual([item["concept"] for item in sorted([second, first], key=c.sort_key)], ["alpha", "beta"])


class Validation(Base):
    def test_axes_must_be_numbers_from_zero_to_five(self):
        for bad in (6, -1, "4", None, True):
            self.assertTrue(c.validate_row(row("x", bad, 3, 3, 3, 3), 0), bad)

    def test_a_have_concept_is_not_scored(self):
        self.assertTrue(any("tag" in item for item in c.validate_row(row("x", 3, 3, 3, 3, 3, tag="HAVE"), 0)))

    def test_a_missing_concept_and_a_bad_neighborhood_are_named(self):
        problems = c.validate_row({"tag": "GAP", "rel": 1, "use": 1, "nov": 1, "int": 1, "via": 1, "neighborhood": "faraway"}, 3)
        self.assertEqual(len(problems), 2)

    def test_the_threshold_range_is_enforced(self):
        path = self.scores([row("x", 3, 3, 3, 3, 3)])
        code, _, err = run(["apply", path, "--threshold", "4.5"])
        self.assertEqual(code, 2)
        self.assertIn("outside 2.6 to 3.8", err)
        self.assertEqual(run(["apply", path, "--threshold", "2.6"])[0], 0)

    def test_a_concept_scored_twice_is_refused(self):
        path = self.scores([row("Data  Contracts", 3, 3, 3, 3, 3), row("data contracts", 3, 3, 3, 3, 3)])
        code, _, err = run(["apply", path])
        self.assertEqual(code, 2)
        self.assertIn("scored twice", err)

    def test_a_file_that_is_not_scores_is_a_usage_error(self):
        path = self.root / "bad.json"
        path.write_text("[]", encoding="utf-8")
        self.assertEqual(run(["check", str(path)])[0], 2)
        self.assertEqual(run(["check", str(self.root / "missing.json")])[0], 2)


class ApplyAndCheck(Base):
    def example(self, shuffled=True):
        rows = [row(*item[:6]) for item in EXAMPLE]
        return list(reversed(rows)) if shuffled else rows

    def test_apply_writes_scores_decisions_and_the_order(self):
        path = self.scores(self.example())
        code, out, _ = run(["apply", path])
        self.assertEqual(code, 0)
        self.assertIn("7 rows at threshold 3.2: 5 RESEARCH, 0 REFRESH, 2 SKIP", out)
        rows = self.load(path)["rows"]
        self.assertEqual([item["concept"] for item in rows], [item[0] for item in EXAMPLE])
        self.assertEqual([item["cvs"] for item in rows], [item[6] for item in EXAMPLE])
        self.assertEqual([item["decision"] for item in rows], [item[7] for item in EXAMPLE])
        self.assertIn("novelty 0", rows[5]["rule"])

    def test_apply_is_idempotent(self):
        path = self.scores(self.example())
        run(["apply", path])
        first = Path(path).read_text(encoding="utf-8")
        run(["apply", path])
        self.assertEqual(Path(path).read_text(encoding="utf-8"), first)

    def test_the_scores_file_is_readable_by_others_after_apply(self):
        old = os.umask(0o022)
        try:
            path = self.scores(self.example())
            run(["apply", path])
        finally:
            os.umask(old)
        self.assertEqual(Path(path).stat().st_mode & 0o044, 0o044)

    def test_apply_refuses_to_write_a_number_that_json_cannot_hold(self):
        path = self.scores(self.example())
        document = json.loads(Path(path).read_text(encoding="utf-8"))
        document["rows"][0]["extra"] = 12345
        text = json.dumps(document).replace("12345", "1e999")  # a number that Python reads as infinity
        Path(path).write_text(text, encoding="utf-8")
        before = Path(path).read_text(encoding="utf-8")
        code, _, err = run(["apply", path])
        self.assertEqual(code, 2)
        self.assertIn("not a finite number", err)
        self.assertEqual(Path(path).read_text(encoding="utf-8"), before)
        self.assertEqual([item.name for item in Path(path).parent.iterdir()], ["scores.json"])

    def test_a_score_that_is_not_a_number_is_refused_whatever_the_form(self):
        for token in ("NaN", "Infinity", "-Infinity"):
            path = self.root / "scores.json"
            path.write_text('{"rows": [{"concept": "A", "rel": 4, "use": 4, "nov": 4, "int": 4, "via": 4, "cvs": ' + token + "}]}", encoding="utf-8")
            for command in ("check", "apply", "queue"):
                code, _, err = run([command, str(path)])
                self.assertEqual(code, 2, (token, command))
                self.assertIn("is not a number", err)

    def test_check_passes_after_apply(self):
        path = self.scores(self.example())
        run(["apply", path])
        code, out, _ = run(["check", path])
        self.assertEqual(code, 0, out)
        self.assertIn("7 of 7 rows pass", out)

    def test_check_names_a_wrong_score(self):
        path = self.scores(self.example())
        run(["apply", path])
        document = self.load(path)
        document["rows"][0]["cvs"] = 4.9
        Path(path).write_text(json.dumps(document), encoding="utf-8")
        code, out, _ = run(["check", path])
        self.assertEqual(code, 1)
        self.assertIn("cvs 4.9 but the weights give 4.65", out)

    def test_check_accepts_a_score_within_the_tolerance(self):
        path = self.scores(self.example())
        run(["apply", path])
        document = self.load(path)
        document["rows"][0]["cvs"] = 4.654
        Path(path).write_text(json.dumps(document), encoding="utf-8")
        self.assertEqual(run(["check", path])[0], 0)

    def test_check_names_a_wrong_decision_and_a_missing_reason(self):
        path = self.scores(self.example())
        run(["apply", path])
        document = self.load(path)
        document["rows"][5]["decision"] = "RESEARCH"
        del document["rows"][6]["reason"]
        Path(path).write_text(json.dumps(document), encoding="utf-8")
        code, out, _ = run(["check", path])
        self.assertEqual(code, 1)
        self.assertIn("decision RESEARCH but hard gate: novelty 0, a duplicate makes it SKIP", out)
        self.assertIn("no reason recorded", out)
        self.assertIn("5 of 7 rows pass", out)

    def test_check_names_rows_that_are_out_of_order(self):
        path = self.scores(self.example())
        run(["apply", path])
        document = self.load(path)
        document["rows"].reverse()
        Path(path).write_text(json.dumps(document), encoding="utf-8")
        code, out, _ = run(["check", path])
        self.assertEqual(code, 1)
        self.assertIn("not in queue order", out)

    def test_a_missing_score_is_named(self):
        path = self.scores(self.example())
        code, out, _ = run(["check", path])
        self.assertEqual(code, 1)
        self.assertIn("cvs is missing", out)

    def test_a_threshold_in_the_file_is_used(self):
        path = self.scores(self.example(), threshold=3.7)
        run(["apply", path])
        self.assertEqual([item["decision"] for item in self.load(path)["rows"]][:5], ["RESEARCH", "RESEARCH", "RESEARCH", "RESEARCH", "SKIP"])


class Queue(Base):
    def test_the_queue_is_ordered_and_split_into_cohorts(self):
        rows = [row(f"Concept {n:02d}", 5, 5, 4, 4, 5, neighborhood="children") for n in range(1, 11)] + [row("Neighbor", 4, 4, 3, 3, 5, neighborhood="adjacent")]
        path = self.scores(rows)
        code, out, _ = run(["queue", path, "--json", "--cohort-size", "4"])
        self.assertEqual(code, 0)
        queue = json.loads(out)["queue"]
        self.assertEqual([item["cohort"] for item in queue], [1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 4])
        self.assertEqual(queue[-1]["concept"], "Neighbor")
        self.assertEqual([item["position"] for item in queue], list(range(1, 12)))

    def test_an_explicit_cohort_keeps_concepts_that_share_sources_together(self):
        rows = [row("A", 5, 5, 4, 4, 5, neighborhood="children", cohort="rfcs"), row("B", 4, 4, 3, 3, 5, neighborhood="adjacent", cohort="rfcs"), row("C", 5, 5, 5, 5, 5, neighborhood="children")]
        queue = json.loads(run(["queue", self.scores(rows), "--json"])[1])["queue"]
        self.assertEqual([item["concept"] for item in queue], ["C", "A", "B"])
        self.assertEqual([item["cohort"] for item in queue], [1, 2, 2])

    def test_skips_are_listed_with_their_rule(self):
        rows = [row(*item[:6]) for item in EXAMPLE]
        out = run(["queue", self.scores(rows)])[1]
        self.assertIn("5 to research, 2 skipped", out)
        self.assertIn("Semantic layer: hard gate: novelty 0, a duplicate", out)
        self.assertIn("General DevOps observability: below the threshold 3.2", out)

    def test_a_stale_row_is_marked_for_refresh(self):
        out = json.loads(run(["queue", self.scores([row("Old", 5, 5, 4, 4, 5, tag="STALE")]), "--json"])[1])
        self.assertEqual(out["queue"][0]["decision"], "REFRESH")

    def test_the_cohort_size_must_be_positive(self):
        self.assertEqual(run(["queue", self.scores([row("x", 5, 5, 5, 5, 5)]), "--cohort-size", "0"])[0], 2)


INDEX = (
    "| date | slug | topic | status | concepts | claims | skill |\n"
    "| --- | --- | --- | --- | --- | --- | --- |\n"
    "| 2026-12-01 | tcp-slow-start | TCP slow start | COMPLETED | 3 | 41 | skills/tcp-slow-start |\n"
    "| 2026-06-01 | raft | Raft | COMPLETED | 4 | 60 | skills/raft |\n"
    "| 2026-12-05 | bloom | Bloom filters | BLOCKED | 2 | 0 |  |\n"
)


class Coverage(Base):
    def index(self, text=INDEX):
        path = self.root / "INDEX.md"
        path.write_text(text, encoding="utf-8")
        return str(path)

    def tags(self, *flags):
        code, out, err = run(["coverage", self.index(), "--today", "2026-12-12", "--json", *flags])
        self.assertEqual(code, 0, err)
        return {item["slug"]: item for item in json.loads(out)}

    def test_runs_are_tagged_by_status_and_age(self):
        tags = self.tags()
        self.assertEqual(tags["tcp-slow-start"]["tag"], "HAVE")
        self.assertEqual(tags["tcp-slow-start"]["age_days"], 11)
        self.assertEqual(tags["raft"]["tag"], "STALE")
        self.assertEqual(tags["bloom"]["tag"], "GAP")

    def test_the_stale_limit_can_move(self):
        self.assertEqual(self.tags("--stale-days", "200")["raft"]["tag"], "HAVE")
        self.assertEqual(self.tags("--stale-days", "5")["tcp-slow-start"]["tag"], "STALE")

    def test_an_unreadable_date_is_stale(self):
        text = INDEX.replace("2026-12-01", "unknown")
        code, out, _ = run(["coverage", self.index(text), "--today", "2026-12-12", "--json"])
        self.assertEqual(json.loads(out)[0]["tag"], "STALE")

    def test_the_text_form_lists_every_run(self):
        code, out, _ = run(["coverage", self.index(), "--today", "2026-12-12"])
        self.assertEqual(code, 0)
        self.assertIn("HAVE", out)
        self.assertIn("3 run(s)", out)

    def test_a_bad_today_is_a_usage_error(self):
        for bad in ("12/12/2026", "20261212", "2026-12-12T00:00", "2026-W50-5", "2026-12-12\n"):
            code, _, err = run(["coverage", self.index(), "--today", bad])
            self.assertEqual(code, 2, repr(bad))
            self.assertIn("YYYY-MM-DD", err)

    def test_a_compact_date_in_the_index_reads_the_same_on_every_python(self):
        text = INDEX.replace("2026-12-01", "20261201")
        code, out, _ = run(["coverage", self.index(text), "--today", "2026-12-12", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)[0]["tag"], "STALE")

    def test_the_index_written_by_the_gate_script_is_read(self):
        gate_path = Path(__file__).resolve().parents[2] / "dr" / "scripts" / "dr_gate.py"
        if not gate_path.is_file():
            self.skipTest("the dr skill is not next to this one")
        gate_spec = importlib.util.spec_from_file_location("dr_gate", gate_path)
        gate = importlib.util.module_from_spec(gate_spec)
        gate_spec.loader.exec_module(gate)
        directory = self.root / "research" / "tcp"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(gate.main(["init", str(directory), "--topic", "TCP", "--concepts", "a,b"]), 0)
            self.assertEqual(gate.main(["finish", str(directory), "--status", "BLOCKED"]), 0)
        code, out, _ = run(["coverage", str(self.root / "research" / "INDEX.md"), "--json"])
        self.assertEqual(code, 0)
        item = json.loads(out)[0]
        self.assertEqual((item["slug"], item["status"], item["tag"]), ("tcp", "BLOCKED", "GAP"))


class Lock(Base):
    def old(self, path, days=3):
        """Makes a file look as if it had been written some days ago."""
        stamp = time.time() - days * 86400
        os.utime(path, (stamp, stamp))

    def test_a_lock_is_taken_once(self):
        run_dir = str(self.root / "research" / "cfe-x")
        self.assertEqual(run(["lock", run_dir, "--holder", "a"])[0], 0)
        code, out, _ = run(["lock", run_dir, "--holder", "b"])
        self.assertEqual(code, 1)
        self.assertIn("LOCK-HELD by a", out)
        self.assertEqual(json.loads((Path(run_dir) / "LOCK").read_text(encoding="utf-8"))["holder"], "a")

    def test_a_stale_lock_is_taken_over(self):
        run_dir = self.root / "cfe-x"
        run(["lock", str(run_dir), "--holder", "old"])
        self.old(run_dir / "LOCK")
        code, out, _ = run(["lock", str(run_dir), "--holder", "new"])
        self.assertEqual(code, 0)
        self.assertIn("took over the lock of old", out)
        self.assertEqual(json.loads((run_dir / "LOCK").read_text(encoding="utf-8"))["holder"], "new")
        self.assertEqual([item.name for item in run_dir.iterdir()], ["LOCK"])

    def test_a_lock_with_no_readable_content_is_held_while_it_is_fresh_and_taken_when_it_is_old(self):
        run_dir = self.root / "cfe-x"
        run_dir.mkdir()
        (run_dir / "LOCK").write_text("garbage", encoding="utf-8")
        code, out, _ = run(["lock", str(run_dir), "--holder", "first"])
        self.assertEqual(code, 1)
        self.assertIn("LOCK-HELD by unknown", out)
        self.old(run_dir / "LOCK")
        self.assertEqual(run(["lock", str(run_dir), "--holder", "me"])[0], 0)

    def test_a_lock_that_names_a_date_far_ahead_still_goes_stale(self):
        run_dir = self.root / "cfe-x"
        run_dir.mkdir()
        (run_dir / "LOCK").write_text(json.dumps({"holder": "odd", "at": "2999-01-01T00:00:00Z"}), encoding="utf-8")
        self.old(run_dir / "LOCK")
        self.assertEqual(run(["lock", str(run_dir), "--holder", "one"])[0], 0)
        (run_dir / "LOCK").write_text("{}", encoding="utf-8")
        self.old(run_dir / "LOCK", days=-3)  # a file dated in the future
        self.assertEqual(run(["lock", str(run_dir), "--holder", "two"])[0], 0)

    def test_the_stale_limit_can_move(self):
        run_dir = self.root / "cfe-x"
        run(["lock", str(run_dir), "--holder", "a"])
        self.old(run_dir / "LOCK", days=0.001)  # about 90 seconds
        self.assertEqual(run(["lock", str(run_dir), "--holder", "b"])[0], 1)
        self.assertEqual(run(["lock", str(run_dir), "--holder", "b", "--stale-hours", "0.01"])[0], 0)

    def test_a_stale_limit_that_is_not_a_positive_number_is_refused(self):
        run_dir = self.root / "cfe-x"
        run(["lock", str(run_dir), "--holder", "a"])
        for value in ("nan", "inf", "-inf", "0", "-1", "abc"):
            code, _, err = run(["lock", str(run_dir), "--holder", "b", "--stale-hours", value])
            self.assertEqual(code, 2, value)
            self.assertEqual(json.loads((run_dir / "LOCK").read_text(encoding="utf-8"))["holder"], "a")

    def test_unlock_releases_only_ones_own_lock(self):
        run_dir = str(self.root / "cfe-x")
        run(["lock", run_dir, "--holder", "a"])
        code, _, err = run(["unlock", run_dir, "--holder", "b"])
        self.assertEqual(code, 1)
        self.assertIn("belongs to a", err)
        self.assertEqual(run(["unlock", run_dir, "--holder", "b", "--force"])[0], 0)
        self.assertFalse((Path(run_dir) / "LOCK").exists())
        self.assertIn("no lock", run(["unlock", run_dir, "--holder", "a"])[1])

    def test_unlock_of_a_lock_that_is_not_an_object_does_not_crash(self):
        run_dir = self.root / "cfe-x"
        run_dir.mkdir()
        (run_dir / "LOCK").write_text("[]", encoding="utf-8")
        self.assertEqual(run(["unlock", str(run_dir), "--holder", "me"])[0], 0)
        self.assertFalse((run_dir / "LOCK").exists())

    def test_a_lock_is_renewed_only_on_request_and_only_by_the_session_that_holds_it(self):
        run_dir = self.root / "cfe-x"
        run(["lock", str(run_dir), "--holder", "me"])
        self.old(run_dir / "LOCK", days=0.05)
        before = (run_dir / "LOCK").stat().st_mtime
        # a second session that picked the same label asks for the lock: it is held
        code, out, _ = run(["lock", str(run_dir), "--holder", "me"])
        self.assertEqual(code, 1)
        self.assertIn("LOCK-HELD by me", out)
        self.assertEqual((run_dir / "LOCK").stat().st_mtime, before)
        code, out, _ = run(["lock", str(run_dir), "--holder", "me", "--renew"])
        self.assertEqual(code, 0)
        self.assertIn("lock renewed for me", out)
        self.assertGreater((run_dir / "LOCK").stat().st_mtime, before)
        code, out, _ = run(["lock", str(run_dir), "--holder", "other", "--renew"])
        self.assertEqual(code, 1)
        self.assertIn("not yours to renew", out)

    def test_a_label_is_never_cut_or_cleaned_so_that_two_labels_cannot_become_one(self):
        run_dir = self.root / "cfe-x"
        first = "s" * 120
        self.assertEqual(run(["lock", str(run_dir), "--holder", first])[0], 0)
        for label in ("s" * 121, "a\x07b", "a\u200bb", "a\x00b"):
            code, _, err = run(["lock", str(run_dir), "--holder", label])
            self.assertEqual(code, 2, repr(label))
            self.assertIn("--holder needs a label", err)
        code, _, err = run(["lock", str(run_dir), "--holder", first + "x"])
        self.assertEqual(code, 2)
        self.assertEqual(run(["lock", str(run_dir), "--holder", "t" * 120])[0], 1)

    def test_a_session_that_asks_again_is_told_how_to_renew(self):
        run_dir = self.root / "cfe-x"
        run(["lock", str(run_dir), "--holder", "me"])
        out = run(["lock", str(run_dir), "--holder", "me"])[1]
        self.assertIn("renew it with --renew", out)
        self.assertNotIn("renew it with --renew", run(["lock", str(run_dir), "--holder", "other"])[1])

    def test_a_lock_that_is_gone_cannot_be_renewed(self):
        run_dir = self.root / "cfe-x"
        run_dir.mkdir()
        code, out, _ = run(["lock", str(run_dir), "--holder", "me", "--renew"])
        self.assertEqual(code, 1)
        self.assertIn("no lock to renew", out)
        self.assertFalse((run_dir / "LOCK").exists())

    def test_a_renewal_that_cannot_touch_the_file_is_an_error_and_not_a_success(self):
        run_dir = self.root / "cfe-x"
        run(["lock", str(run_dir), "--holder", "me"])
        real = os.utime

        def refuse(*arguments, **keywords):
            raise PermissionError("read-only")

        c.os.utime = refuse
        try:
            code, out, err = run(["lock", str(run_dir), "--holder", "me", "--renew"])
        finally:
            c.os.utime = real
        self.assertEqual(code, 2)
        self.assertNotIn("renewed", out)
        self.assertIn("cannot renew", err)

    def test_a_label_is_required_and_must_be_visible(self):
        run_dir = self.root / "cfe-x"
        for argv in (["lock", str(run_dir)], ["lock", str(run_dir), "--holder", ""], ["lock", str(run_dir), "--holder", "  "], ["lock", str(run_dir), "--holder", "\u200b"], ["unlock", str(run_dir)]):
            code, _, err = run(argv)
            self.assertEqual(code, 2, argv)
            self.assertIn("--holder needs a label", err)
        self.assertFalse((run_dir / "LOCK").exists())
        self.assertEqual(run(["unlock", str(run_dir), "--force"])[0], 0)

    def test_a_takeover_that_moves_a_fresh_lock_puts_it_back(self):
        run_dir = self.root / "cfe-x"
        run(["lock", str(run_dir), "--holder", "old"])
        self.old(run_dir / "LOCK")
        real = os.rename

        def rename_after_another_session_took_over(source, target):
            # Between the check and the move, another session finished its own takeover.
            os.unlink(source)
            Path(source).write_text(json.dumps({"holder": "quick", "at": "2026-12-12T00:00:00Z"}), encoding="utf-8")
            real(source, target)

        c.os.rename = rename_after_another_session_took_over
        try:
            code, out, _ = run(["lock", str(run_dir), "--holder", "slow"])
        finally:
            c.os.rename = real
        self.assertEqual(code, 1)
        self.assertIn("LOCK-HELD by quick", out)
        self.assertEqual(json.loads((run_dir / "LOCK").read_text(encoding="utf-8"))["holder"], "quick")
        self.assertEqual([item.name for item in run_dir.iterdir()], ["LOCK"])

    def test_a_filesystem_problem_is_exit_2_with_a_message(self):
        not_a_folder = self.root / "plain-file"
        not_a_folder.write_text("x", encoding="utf-8")
        for argv in (["lock", str(not_a_folder), "--holder", "me"], ["unlock", str(not_a_folder), "--holder", "me"]):
            code, _, err = run(argv)
            self.assertIn(code, (0, 2), argv)
            self.assertNotIn("Traceback", err)
            self.assertNotIn("unexpected", err)
        locked = self.root / "dir-lock"
        (locked / "LOCK").mkdir(parents=True)
        code, _, err = run(["unlock", str(locked), "--force"])
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)
        self.assertIn("cannot remove", err)
        self.assertNotIn("unexpected", err)
        deep = self.root / "deep.json"
        deep.write_text("[" * 200000, encoding="utf-8")
        code, _, err = run(["check", str(deep)])
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)

    def race(self, run_dir, count=8):
        script = str(Path(__file__).with_name("cvs_check.py"))
        processes = [
            subprocess.Popen(
                [sys.executable, "-I", script, "lock", str(run_dir), "--holder", f"session-{n}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
            for n in range(count)
        ]
        for process in processes:
            process.communicate()
        return sorted(process.returncode for process in processes)

    def test_of_many_sessions_that_ask_at_once_one_gets_the_lock(self):
        run_dir = self.root / "cfe-race"
        self.assertEqual(self.race(run_dir), [0] + [1] * 7)

    def test_of_many_sessions_that_find_a_stale_lock_one_takes_it(self):
        run_dir = self.root / "cfe-stale"
        run(["lock", str(run_dir), "--holder", "old"])
        self.old(run_dir / "LOCK")
        self.assertEqual(self.race(run_dir), [0] + [1] * 7)


class Threshold(Base):
    def test_the_decision_uses_the_exact_sum_and_not_the_rounded_score(self):
        near = row("x", 3.2, 3.2, 3.2, 3.2, 3.2 + 0.0)  # sums to 3.2
        self.assertEqual(c.decide(near, 3.2)[0], "RESEARCH")
        below = row("y", 3.1953, 3.1953, 3.1953, 3.1953, 3.1953)
        self.assertEqual(c.composite(below), 3.2)
        self.assertEqual(c.decide(below, 3.2)[0], "SKIP")

    def test_a_missing_index_is_no_runs_and_not_an_error(self):
        code, out, err = run(["coverage", str(self.root / "none.md"), "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [])
        self.assertIn("no run was ever closed", err)


if __name__ == "__main__":
    unittest.main()
