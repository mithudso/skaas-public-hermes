#!/usr/bin/env python3
"""Bound canonical claims survive the real reader, compiler and splitter."""
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

SCRIPT = Path(__file__).with_name("concept_abstract.py")
SPEC = importlib.util.spec_from_file_location("concept_abstract", SCRIPT)
LCA = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LCA)


class Provenance(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="lca-provenance-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.pack = self.root / "grid.llms"
        self.lexicon = self.root / "lexicon.json"
        self.lexicon.write_text(json.dumps({"concept": "Grid", "slug": "grid",
                                           "terms": [{"term": "grid", "relation": "self"}]}))
        text = "Grid returns depend on execution costs. " + "Venue-specific assumptions apply. " * 22
        text += "This is a simulation result, not a forecast for another venue."
        self.rows = [{"id": "canonical-claim-1", "type": "definition", "text": text,
                      "source_url": "https://example.invalid/research", "anchor": "#grid",
                      "provenance": {"claim": {"id": "canonical-claim-1", "text": text,
                          "qualifications": ["simulation only", "venue specific"],
                          "evidence": [{"source_id": "src:synthetic", "snapshot_sha256": "a" * 64,
                              "start": 20, "end": 50, "quote": "Synthetic evidence only.",
                              "extraction_status": "complete"}]},
                          "validation": {"status": "PASS", "receipt_sha256": "b" * 64}}}]

    def cli(self, *args, ok=True):
        proc = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                              capture_output=True, text=True)
        if ok:
            self.assertEqual(proc.returncode, 0, proc.stderr)
        else:
            self.assertNotEqual(proc.returncode, 0)
        return proc

    def harvest(self):
        path = self.root / "input.jsonl"
        path.write_text("\n".join(json.dumps(r) for r in self.rows) + "\n")
        self.cli("harvest", "--lexicon", self.lexicon, "--from", path, "--out", self.pack)

    def compile(self, *extra):
        return self.cli("compile", "--out", self.pack, "--lexicon", self.lexicon,
                        "--rights", "extractive", *extra)

    def assert_record(self, pack, row):
        units = [json.loads(s) for s in (pack / "units.jsonl").read_text().splitlines()]
        unit = next(u for u in units if u["id"] == row["id"])
        self.assertEqual(unit["text"], row["text"])
        self.assertEqual(unit["provenance"], row["provenance"])
        self.assertEqual(unit["statement_sha256"], hashlib.sha256(row["text"].encode()).hexdigest())
        records = json.loads((pack / "provenance.json").read_text())["records"]
        record = next(r for r in records if r["id"] == row["id"])
        self.assertEqual(record["provenance"], row["provenance"])
        self.assertEqual(record["record_sha256"], LCA._record_hash(unit))
        for file in pack.glob("llms*.txt"):
            text = file.read_text()
            if row["id"] in text:
                self.assertIn(row["text"], text)
                self.assertIn("record-sha256: " + record["record_sha256"], text)
                self.assertIn("provenance: provenance.json", text)
                self.assertNotIn("Synthetic evidence only.", text)  # long source quotes stay private

    def test_round_trip_and_split_preserve_exact_canonical_record(self):
        self.harvest()
        pool = json.loads((self.pack / "pool.jsonl").read_text())
        self.assertEqual(pool["id"], self.rows[0]["id"])
        self.assertEqual(pool["provenance"], self.rows[0]["provenance"])
        self.compile("--shape", "family")
        self.assert_record(self.pack, self.rows[0])
        for name in ("llms-full.txt", "llms-small.txt", "llms-facts.txt", "llms-vocabulary.txt"):
            self.assertIn(self.rows[0]["text"], (self.pack / name).read_text())
        groups = self.root / "groups.json"
        groups.write_text(json.dumps([{"slug": "grid-child", "concept": "Grid child", "terms": ["grid"]}]))
        self.cli("split", "--out", self.pack, "--groups", groups, "--lexicon", self.lexicon,
                 "--min-units", "1")
        self.assert_record(self.root / "grid-child.llms", self.rows[0])

    def test_many_bound_citations_survive_every_projection_and_split(self):
        row = self.rows[0]
        urls = [row["source_url"], *[f"https://support.example.invalid/{i}" for i in (8, 2, 7, 1, 6, 3, 5, 4)]]
        row["anchor"] = ""
        row["also"] = urls[1:]
        row["provenance"]["claim"]["sources"] = urls
        original = json.loads(json.dumps(row))
        self.harvest()
        input_before = (self.root / "input.jsonl").read_bytes()
        imported = list(LCA.read_units_jsonl(self.root / "input.jsonl", "s00u"))[0]
        self.assertEqual(imported["also"], urls[1:])
        self.assertEqual(row, original)  # the reader never alters the caller's object
        pool = json.loads((self.pack / "pool.jsonl").read_text())
        self.assertEqual(pool["also"], urls[1:])
        original_record_hash = LCA._record_hash(pool)

        def assert_citations(pack, filenames):
            self.assert_record(pack, row)
            unit = json.loads((pack / "units.jsonl").read_text())
            self.assertEqual([unit["source_url"], *unit["also"]], urls)
            self.assertEqual(LCA._record_hash(unit), original_record_hash)
            for name in filenames:
                lines = [line for line in (pack / name).read_text().splitlines()
                         if "claim-id: " + row["id"] in line]
                self.assertTrue(lines, name)
                for line in lines:
                    # Only the actual citation tail counts, not a sitemap or sidecar.
                    tail = line.split(row["text"] + " — ", 1)[1]
                    rendered = tail.split(" · provenance:", 1)[0]
                    self.assertEqual(rendered.split(" · also: ")[-1], ", ".join(urls[1:]))
                    positions = [rendered.index(url) for url in urls]
                    self.assertEqual(positions, sorted(positions), name)
                    self.assertTrue(all(rendered.count(url) == 1 for url in urls), name)

        self.compile("--shape", "family")
        assert_citations(self.pack, ("llms-full.txt", "llms-small.txt", "llms-facts.txt", "llms-vocabulary.txt"))
        groups = self.root / "groups.json"
        groups.write_text(json.dumps([{"slug": "grid-child", "concept": "Grid child", "terms": ["grid"]}]))
        self.cli("split", "--out", self.pack, "--groups", groups, "--lexicon", self.lexicon,
                 "--min-units", "1")
        assert_citations(self.root / "grid-child.llms", ("llms.txt",))
        self.compile("--shape", "single")
        assert_citations(self.pack, ("llms.txt",))
        self.assertEqual((self.root / "input.jsonl").read_bytes(), input_before)
        self.assertEqual(row, original)

    def test_legacy_citation_import_and_rendering_remain_unchanged(self):
        row = self.rows[0]
        row.pop("provenance")
        row["also"] = [f"https://support.example.invalid/{i}" for i in range(8)]
        self.harvest()
        pool = json.loads((self.pack / "pool.jsonl").read_text())
        self.assertEqual(pool["also"], [])  # legacy JSONL reader behavior is preserved
        pool["also"] = row["also"]
        (self.pack / "pool.jsonl").write_text(json.dumps(pool) + "\n")
        self.compile("--shape", "family")
        for name in ("llms-full.txt", "llms-small.txt", "llms-facts.txt"):
            text = (self.pack / name).read_text()
            self.assertIn("also: " + ", ".join(row["also"][:4]), text)
            self.assertNotIn(row["also"][4], text)
        vocabulary = (self.pack / "llms-vocabulary.txt").read_text()
        self.assertNotIn("also:", vocabulary)

    def test_bound_reader_rejects_malformed_supporting_citation_lists(self):
        path = self.root / "input.jsonl"
        for invalid in ("https://example.invalid/secondary", {"url": "https://example.invalid/secondary"},
                        [42], ["https://example.invalid/secondary", None], [{}], 42, False):
            with self.subTest(also=invalid):
                row = dict(self.rows[0], also=invalid)
                path.write_text(json.dumps(row))
                with self.assertRaisesRegex(ValueError, "bound unit 'also' must be a list.*canonical-claim-1"):
                    list(LCA.read_units_jsonl(path, "s00u"))

    def test_bound_reader_accepts_null_supporting_citations(self):
        path = self.root / "input.jsonl"
        path.write_text(json.dumps(dict(self.rows[0], also=None)))
        imported = list(LCA.read_units_jsonl(path, "s00u"))[0]
        self.assertEqual(imported["also"], [])
        self.assertIsNone(json.loads(path.read_text())["also"])

    def test_bound_statement_cannot_be_trimmed_or_tampered(self):
        self.harvest()
        classified = self.root / "classified.jsonl"
        classified.write_text(json.dumps({"id": self.rows[0]["id"], "text_fix": "Grid returns are certain."}))
        proc = self.cli("compile", "--out", self.pack, "--concept", "Grid", "--classified", classified, ok=False)
        self.assertIn("cannot apply text_fix to bound statement", proc.stderr)
        pool = json.loads((self.pack / "pool.jsonl").read_text())
        pool["text"] = "Grid returns are certain."
        (self.pack / "pool.jsonl").write_text(json.dumps(pool) + "\n")
        proc = self.cli("compile", "--out", self.pack, "--concept", "Grid", ok=False)
        self.assertIn("bound statement changed", proc.stderr)

    def test_statement_must_match_embedded_canonical_record(self):
        self.rows[0]["text"] = "Grid returns are certain."
        path = self.root / "input.jsonl"
        path.write_text(json.dumps(self.rows[0]))
        with self.assertRaisesRegex(ValueError, "differs from canonical record"):
            list(LCA.read_units_jsonl(path, "s00u"))

    def test_sitemap_includes_deduplicated_supporting_canonical_sources(self):
        row = self.rows[0]
        support = "https://support.example.invalid/fees"
        verdict_source = "https://verdict.example.invalid/costs"
        row["provenance"]["claim"]["sources"] = [row["source_url"], support]
        row["provenance"]["claim"]["evidence"][0]["url"] = support
        row["provenance"]["claim"]["evidence"].append(dict(row["provenance"]["claim"]["evidence"][0]))
        row["provenance"]["validation"]["evidence"] = [{"url": verdict_source}, {"url": support}]
        self.harvest()
        self.compile()
        text = (self.pack / "llms.txt").read_text()
        sitemap = text.split("## Sitemap", 1)[1].split("## Resources", 1)[0]
        for url in [row["source_url"], support, verdict_source]:
            self.assertEqual(sitemap.count("- " + url + " —"), 1)
            self.assertIn("(1 unit)", next(line for line in sitemap.splitlines() if url in line))
        self.assertEqual(json.loads((self.pack / "manifest.json").read_text())["sitemap_entries"], 3)
        self.assert_record(self.pack, row)

    def test_distinct_bound_claims_and_semantic_merge_keep_evidence(self):
        other = json.loads(json.dumps(self.rows[0]))
        other["id"] = "canonical-claim-2"
        other["provenance"]["claim"]["id"] = other["id"]
        other["provenance"]["claim"]["evidence"][0]["start"] = 99
        self.rows.append(other)
        self.harvest()
        rows = [json.loads(s) for s in (self.pack / "pool.jsonl").read_text().splitlines()]
        self.assertEqual(len(rows), 2)
        (self.pack / "pool.jsonl").write_text(json.dumps(rows[0]) + "\n")
        (self.pack / "semantic.jsonl").write_text(json.dumps(rows[1]) + "\n")
        self.assertEqual(len(LCA.load_pool(self.pack)), 2)
        self.compile()
        for row in self.rows:
            self.assert_record(self.pack, row)

    def test_conflicting_canonical_id_fails_closed(self):
        other = json.loads(json.dumps(self.rows[0]))
        other["provenance"]["validation"]["receipt_sha256"] = "c" * 64
        self.rows.append(other)
        path = self.root / "input.jsonl"
        path.write_text("\n".join(json.dumps(r) for r in self.rows))
        proc = self.cli("harvest", "--lexicon", self.lexicon, "--from", path, "--out", self.pack, ok=False)
        self.assertIn("conflicting bound canonical id", proc.stderr)

    def test_conflicting_keyword_and_semantic_records_fail_before_compile(self):
        self.harvest()
        other = json.loads((self.pack / "pool.jsonl").read_text())
        other["provenance"]["validation"]["receipt_sha256"] = "c" * 64
        (self.pack / "semantic.jsonl").write_text(json.dumps(other) + "\n")
        with self.assertRaisesRegex(ValueError, "conflicting bound canonical id"):
            LCA.load_pool(self.pack)

    @unittest.skipIf(LCA._np is None, "semantic test requires numpy")
    def test_semantic_similarity_cannot_fold_distinct_bound_claims(self):
        other = json.loads(json.dumps(self.rows[0]))
        other["id"] = "canonical-claim-2"
        other["provenance"]["claim"]["id"] = other["id"]
        other["source_url"] = "https://another.example.invalid/research"
        self.rows.append(other)
        self.harvest()

        class FakeCache:
            def __init__(self, *args):
                self.dir = self.root if hasattr(self, "root") else Path("/synthetic-cache")

            def get_many(self, texts, *args):
                return [[1.0, 0.0, 0.0] for _ in texts]  # force cosine similarity of 1

        with patch.object(LCA, "ollama_up", return_value=True), patch.object(LCA, "VecCache", FakeCache):
            LCA.main(["semantic", "--lexicon", str(self.lexicon), "--from", str(self.root / "input.jsonl"),
                      "--out", str(self.pack)])
        report = json.loads((self.pack / "semantic-report.json").read_text())
        self.assertEqual(report["scope_units"], 2)
        self.assertEqual(report["near_duplicates_folded"], 0)
        self.assertEqual(len(LCA.load_pool(self.pack)), 2)

    def test_legacy_reader_and_compiler_add_no_provenance(self):
        self.rows[0].pop("provenance")
        self.harvest()
        self.compile()
        unit = json.loads((self.pack / "units.jsonl").read_text())
        self.assertEqual(unit["id"], "s01u000001")
        self.assertNotIn("provenance", unit)
        self.assertFalse((self.pack / "provenance.json").exists())

    def test_opaque_metadata_without_canonical_source_shape_still_compiles(self):
        self.rows[0]["provenance"] = {"claim": "opaque legacy tag", "validation": {"evidence": None}}
        self.harvest()
        self.compile()
        self.assert_record(self.pack, self.rows[0])
        self.assertEqual(json.loads((self.pack / "manifest.json").read_text())["sitemap_entries"], 1)

    def test_nonfact_guidance_survives_family_and_single_without_facts_or_definitions(self):
        row = self.rows[0]
        row["facts_eligible"] = False
        row["type"] = "quote"
        # Deliberately contradictory opaque metadata cannot override producer placement.
        row["provenance"]["validation"]["status"] = "PASS"
        self.harvest()
        pool = json.loads((self.pack / "pool.jsonl").read_text())
        original_hash = LCA._record_hash(pool)
        self.assertIs(pool["facts_eligible"], False)
        self.compile("--shape", "family")
        self.assert_record(self.pack, row)
        unit = json.loads((self.pack / "units.jsonl").read_text())
        self.assertIs(unit["facts_eligible"], False)
        self.assertEqual(LCA._record_hash(unit), original_hash)
        for name in ("llms-full.txt", "llms-small.txt"):
            text = (self.pack / name).read_text()
            self.assertIn(row["text"], text)
            self.assertIn("facts-eligible: false", text)
        for name in ("llms-facts.txt", "llms-vocabulary.txt"):
            text = (self.pack / name).read_text()
            self.assertNotIn(row["id"], text)
            self.assertNotIn(row["text"], text)
        self.compile("--shape", "single")
        text = (self.pack / "llms.txt").read_text()
        facts = text.split("## Facts\n", 1)[1].split("\n## ", 1)[0]
        self.assertNotIn(row["text"], facts)
        guidance = text.split("## Non-factual guidance\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn(row["text"], guidance)
        self.assertIn("### Quotes", guidance)
        self.assertNotIn("Open question:", guidance)
        self.assert_record(self.pack, row)
        self.assertEqual(LCA._record_hash(json.loads((self.pack / "units.jsonl").read_text())), original_hash)

    def test_classification_nonfact_override_survives_split_and_reharvest(self):
        self.harvest()
        original = json.loads((self.pack / "pool.jsonl").read_text())
        original_hash = LCA._record_hash(original)
        classified = self.root / "classified.jsonl"
        classified.write_text(json.dumps({"id": self.rows[0]["id"], "facts_eligible": False,
                                         "facet": "how-to"}) + "\n")
        self.compile("--shape", "family", "--classified", classified)
        groups = self.root / "groups.json"
        groups.write_text(json.dumps([{"slug": "grid-child", "concept": "Grid child", "terms": ["grid"]}]))
        self.cli("split", "--out", self.pack, "--groups", groups, "--lexicon", self.lexicon,
                 "--min-units", "1")
        child = self.root / "grid-child.llms"
        for pack in (self.pack, child):
            unit = json.loads((pack / "units.jsonl").read_text())
            self.assertIs(unit["facts_eligible"], False)
            self.assertEqual(unit["section"], "how-to")
            self.assertEqual(LCA._record_hash(unit), original_hash)
            self.assert_record(pack, self.rows[0])
        child_text = (child / "llms.txt").read_text()
        self.assertIn("## Non-factual guidance", child_text)
        self.assertNotIn(self.rows[0]["text"], child_text.split("## Facts\n", 1)[1].split("\n## ", 1)[0])
        reharvest = self.root / "reharvest.llms"
        self.cli("harvest", "--lexicon", self.lexicon, "--from", child / "units.jsonl", "--out", reharvest)
        imported = json.loads((reharvest / "pool.jsonl").read_text())
        self.assertIs(imported["facts_eligible"], False)
        self.assertEqual(LCA._record_hash(imported), original_hash)

    def test_false_excludes_misbelief_and_fact_aliases(self):
        self.rows[0]["facts_eligible"] = False
        self.harvest()
        classified = self.root / "classified.jsonl"
        for facet in ("misbeliefs", "facts", "definition", "how-to", "quotes"):
            with self.subTest(facet=facet):
                classified.write_text(json.dumps({"id": self.rows[0]["id"], "facet": facet}))
                self.compile("--shape", "family", "--classified", classified)
                self.assertNotIn(self.rows[0]["text"], (self.pack / "llms-facts.txt").read_text())
                self.assertNotIn(self.rows[0]["text"], (self.pack / "llms-vocabulary.txt").read_text())
                for name in ("llms-full.txt", "llms-small.txt"):
                    rendered = (self.pack / name).read_text()
                    self.assertIn(self.rows[0]["text"], rendered)
                    if facet == "facts":
                        self.assertNotIn("## Facts and statements", rendered)
                        self.assertIn(self.rows[0]["text"], rendered.split("## Non-factual guidance", 1)[1])
                if facet == "facts":
                    index = (self.pack / "llms.txt").read_text()
                    self.assertIn("llms-full.txt#non-factual-guidance", index)
                    self.assertNotIn("llms-full.txt#facts-and-statements", index)
                self.compile("--shape", "single", "--classified", classified)
                text = (self.pack / "llms.txt").read_text()
                facts = text.split("## Facts\n", 1)[1].split("\n## ", 1)[0]
                self.assertNotIn(self.rows[0]["text"], facts)
                self.assertIn(self.rows[0]["text"], text.split("## Non-factual guidance\n", 1)[1])

    def test_classifier_cannot_promote_explicit_producer_exclusion(self):
        self.rows[0]["facts_eligible"] = False
        self.harvest()
        classified = self.root / "classified.jsonl"
        classified.write_text(json.dumps({"id": self.rows[0]["id"], "facts_eligible": True,
                                         "facet": "facts"}))
        self.compile("--shape", "family", "--classified", classified)
        unit = json.loads((self.pack / "units.jsonl").read_text())
        self.assertIs(unit["facts_eligible"], False)
        self.assertNotIn(self.rows[0]["text"], (self.pack / "llms-facts.txt").read_text())
        self.assertIn(self.rows[0]["text"], (self.pack / "llms-full.txt").read_text())

    def test_facts_eligible_requires_strict_boolean_at_every_input_boundary(self):
        self.harvest()
        valid_pool = json.loads((self.pack / "pool.jsonl").read_text())
        path = self.root / "invalid.jsonl"
        for invalid in (None, 0, 1, "false", "true", [], {}):
            with self.subTest(value=invalid):
                path.write_text(json.dumps(dict(self.rows[0], facts_eligible=invalid)))
                with self.assertRaisesRegex(ValueError, "facts_eligible must be a boolean"):
                    list(LCA.read_units_jsonl(path, "s00u"))
                (self.pack / "pool.jsonl").write_text(json.dumps(dict(valid_pool, facts_eligible=invalid)))
                with self.assertRaisesRegex(ValueError, "facts_eligible must be a boolean"):
                    LCA.load_pool(self.pack)
                path.write_text(json.dumps({"id": valid_pool["id"], "facts_eligible": invalid}))
                with self.assertRaisesRegex(ValueError, "facts_eligible must be a boolean"):
                    LCA._apply_classified([dict(valid_pool)], path)

    def test_duplicate_pass_cannot_discard_false_placement_or_hide_invalid_boolean(self):
        self.harvest()
        original = json.loads((self.pack / "pool.jsonl").read_text())
        duplicate = dict(original, facts_eligible=False)
        deduped = LCA.dedupe([dict(original), duplicate])
        self.assertEqual(len(deduped), 1)
        self.assertIs(deduped[0]["facts_eligible"], False)
        (self.pack / "semantic.jsonl").write_text(json.dumps(duplicate))
        combined = LCA.load_pool(self.pack)
        self.assertEqual(len(combined), 1)
        self.assertIs(combined[0]["facts_eligible"], False)
        self.assertEqual(LCA._record_hash(combined[0]), LCA._record_hash(original))
        (self.pack / "semantic.jsonl").write_text(json.dumps(dict(original, facts_eligible=0)))
        with self.assertRaisesRegex(ValueError, "facts_eligible must be a boolean"):
            LCA.load_pool(self.pack)

    def test_omitted_and_true_flags_preserve_legacy_facts_placement_without_gate_inference(self):
        # The compiler does not infer support from any upstream gate verdict.
        self.rows[0]["provenance"]["validation"]["status"] = "NOT_FACTUAL_ASSERTION"
        for flag in (None, True):
            with self.subTest(flag=flag):
                if flag is not None:
                    self.rows[0]["facts_eligible"] = flag
                self.harvest()
                self.compile("--shape", "family")
                unit = json.loads((self.pack / "units.jsonl").read_text())
                if flag is None:
                    self.assertNotIn("facts_eligible", unit)
                else:
                    self.assertIs(unit["facts_eligible"], True)
                for name in ("llms-facts.txt", "llms-vocabulary.txt"):
                    self.assertIn(self.rows[0]["text"], (self.pack / name).read_text())
                self.assert_record(self.pack, self.rows[0])


if __name__ == "__main__":
    unittest.main()
