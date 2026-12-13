#!/usr/bin/env python3
"""v3 shape tests for concept_abstract.py compile (fixtures only, temp dirs, no network)."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("concept_abstract.py")


def row(i, url, text, facet="definition", typ="definition"):
    return {"id": f"u{i}", "type": typ, "text": text, "source_url": url, "anchor": "#a%d" % i,
            "matched": ["index"], "score": 1.0, "facet": facet, "relation": "self", "also": [],
            "keywords": ["index"], "code": None, "origin": "text", "pass": "keyword"}


def compile_fixture(rows, *extra):
    d = Path(tempfile.mkdtemp(prefix="ca-v3-"))
    (d / "pool.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    (d / "harvest-report.json").write_text(json.dumps({"inputs": [str(d)]}))
    r = subprocess.run([sys.executable, str(SCRIPT), "compile", "--out", str(d), "--concept", "Index", *extra],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return d


class V3(unittest.TestCase):
    def test_unbound_guidance_cannot_supply_summary_or_a_facts_alias(self):
        guidance = row(1, "https://docs.example.com/a", "Index is a proposed operating policy.")
        guidance["facts_eligible"] = False
        d = compile_fixture([guidance], "--shape", "family")
        self.assertNotIn(guidance["text"], json.loads((d / "manifest.json").read_text())["summary"])
        for name in ("llms-full.txt", "llms-small.txt"):
            text = (d / name).read_text()
            self.assertIn(guidance["text"], text)
            self.assertIn("facts-eligible: false", text)
        self.assertNotIn(guidance["text"], (d / "llms-facts.txt").read_text())
        self.assertIs(json.loads((d / "units.jsonl").read_text())["facts_eligible"], False)

    def test_small_pack_collapses_to_single_file(self):
        rows = [row(i, f"https://docs.example.com/p{i % 3}", f"An index is structure number {i} that speeds lookups.")
                for i in range(6)]
        d = compile_fixture(rows)
        txt = (d / "llms.txt").read_text()
        self.assertLessEqual(len(txt.encode()), 32000)
        for h in ("## Facts", "## Sitemap", "## Resources"):
            self.assertIn(h, txt)
        self.assertIn("Mode: single-file", txt)
        self.assertEqual([p.name for p in d.glob("llms-*.txt")], [])
        self.assertEqual(sum(1 for l in txt.split("## Sitemap")[1].split("## Resources")[0].splitlines()
                             if l.startswith("- ")), 3)
        m = json.loads((d / "manifest.json").read_text())
        self.assertEqual(m["shape"], "single-file")
        self.assertTrue((d / "units.jsonl").exists())

    def test_one_document_is_single_even_when_large(self):
        rows = [row(i, "https://docs.example.com/only", "An index entry " + "word " * 120 + str(i)) for i in range(300)]
        d = compile_fixture(rows)
        self.assertEqual([p.name for p in d.glob("llms-*.txt")], [])
        self.assertIn("## Sitemap", (d / "llms.txt").read_text())

    def test_large_pack_is_family_with_sitemap(self):
        rows = [row(i, f"https://docs.example.com/p{i}", "An index entry " + "word " * 60 + str(i)) for i in range(120)]
        d = compile_fixture(rows)
        names = {p.name for p in d.glob("llms-*.txt")}
        self.assertIn("llms-sitemap.txt", names)
        self.assertNotIn("llms-filemap.txt", names)
        idx = (d / "llms.txt").read_text()
        self.assertIn("llms-sitemap.txt", idx)
        self.assertIn("llms-sitemap.txt#resources", idx)
        sm = (d / "llms-sitemap.txt").read_text()
        self.assertRegex(sm, r"Kind: store · Entries: 120")
        files = sm.split("## Files")[1].split("## Resources")[0]
        self.assertEqual(sum(1 for l in files.splitlines() if l.startswith("- ")), 120)
        self.assertIn("## Resources", sm)
        self.assertIn("### Scripts", sm)

    def test_legacy_filemap_removed_and_shape_flag(self):
        rows = [row(i, f"https://docs.example.com/p{i}", f"An index is thing {i}.") for i in range(4)]
        d = compile_fixture(rows, "--shape", "family")
        self.assertTrue((d / "llms-sitemap.txt").exists())
        (d / "llms-filemap.txt").write_text("old")
        subprocess.run([sys.executable, str(SCRIPT), "compile", "--out", str(d), "--concept", "Index", "--shape", "family"],
                       check=True, capture_output=True)
        self.assertFalse((d / "llms-filemap.txt").exists())

    def test_resources_unverified_marker(self):
        d = compile_fixture([row(1, "https://docs.example.com/a", "An index is a thing.")])
        txt = (d / "llms.txt").read_text()
        res = txt.split("## Resources")[1]
        self.assertIn("(unverified)", res)           # websites are never fetched
        self.assertRegex(res, r"### Related files\n\n- " + re.escape(str(d.resolve())))


if __name__ == "__main__":
    unittest.main()
