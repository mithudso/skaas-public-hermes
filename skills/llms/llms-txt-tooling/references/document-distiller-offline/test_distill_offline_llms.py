#!/usr/bin/env python3
"""v3 single-file output tests for distill_offline.py render (temp dirs only)."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("distill_offline", Path(__file__).with_name("distill_offline.py"))
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


def data(n_facts=3, url=False):
    return {"source": {"type": "url" if url else "file", "ref": "https://example.com/doc" if url else "/tmp/x/doc.md",
                       "title": "Doc Title"},
            "generated": "2026-11-06",
            "units": ([{"id": i, "type": "fact", "text": f"Fact number {i}.", "source_anchor": f"s{i}",
                        "salience": "high" if i == 0 else "medium"} for i in range(n_facts)]
                      + [{"id": 90, "type": "concept", "text": "Term — gloss", "salience": "high", "source_anchor": "c"},
                         {"id": 91, "type": "quote", "text": "skip me", "salience": "high"},
                         {"id": 92, "type": "statement", "text": "Misbelief: A. Actually: B.", "source_anchor": "m"}]),
            "followups": [{"concept": "term", "why": "deeper"}]}


class T(unittest.TestCase):
    def test_html_detection_and_text_extraction_are_case_insensitive(self):
        source = "<DIV><P>Visible sentence.</P><SCRIPT>hidden text</SCRIPT></DIV>"
        self.assertTrue(d._looks_like_html(source))
        self.assertEqual(d._html_to_text(source), "Visible sentence.")

    def test_sections_and_sitemap(self):
        txt = d.render_llms_txt(data(url=True), related=[__file__], skills_root=Path("/nonexistent"))
        for h in ("## Facts", "## Sitemap", "## Resources", "Mode: single-file"):
            self.assertIn(h, txt)
        sm = txt.split("## Sitemap")[1].split("## Resources")[0]
        self.assertEqual([l for l in sm.splitlines() if l.startswith("- ")], ["- https://example.com/doc — Doc Title"])
        facts = [l for l in txt.split("## Facts")[1].split("## Sitemap")[0].splitlines() if l.startswith("- ")]
        self.assertTrue(facts[0].startswith("- Misbelief:"))          # misbeliefs first
        self.assertTrue(all("[src:" in l for l in facts))
        self.assertNotIn("skip me", txt)                               # quotes are not facts
        self.assertIn("Term — gloss", txt)                             # high-salience concept
        self.assertIn("(unverified)", txt.split("## Resources")[1])
        self.assertIn("`dr term`", txt)

    def test_byte_cap(self):
        big = data(n_facts=3000)
        for u in big["units"]:
            u["text"] += " padding" * 20
        txt = d.render_llms_txt(big)
        self.assertLessEqual(len(txt.encode()), 32000)
        self.assertIn("omitted to stay under", txt)

    def test_render_writes_llms_txt_beside_md_and_json(self):
        with tempfile.TemporaryDirectory() as t:
            d.DIST_DIR = Path(t) / "central"
            src = Path(t) / "in" / "doc.md"
            src.parent.mkdir()
            src.write_text("x")
            dd = data()
            dd["source"]["ref"] = str(src)
            inp = Path(t) / "units.json"
            inp.write_text(json.dumps(dd))
            args = d.argparse.Namespace(in_file=str(inp), slug="doc", json_only=False)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(d.cmd_render(args), 0)
            names = sorted(p.name for p in (Path(t) / "central").iterdir())
            self.assertEqual(names, ["doc-2026-11-06.json", "doc-2026-11-06.llms.txt", "doc-2026-11-06.md"])
            self.assertTrue((src.parent / "doc-distilled-2026-11-06.llms.txt").exists())


class NoFetch(unittest.TestCase):
    """The script holds no network fetcher: a page is fetched with the agent's web tool and saved, then read as a file."""

    def test_there_is_no_fetch_subcommand_and_no_network_or_process_code(self):
        source = Path(d.__file__).read_text(encoding="utf-8")
        for needle in ("subprocess", "urllib", "socket", "curl", "cmd_fetch", "--allow-private"):
            self.assertNotIn(needle, source, needle)
        err = io.StringIO()
        with self.assertRaises(SystemExit) as stop, contextlib.redirect_stderr(err):
            d.main(["fetch", "--url", "https://example.com/"])
        self.assertEqual(stop.exception.code, 2)
        self.assertIn("invalid choice", err.getvalue())

    def test_clean_reads_a_saved_page_and_drops_the_markup(self):
        with tempfile.TemporaryDirectory() as t:
            page = Path(t) / "page.html"
            page.write_text("<div><p>Saved text.</p><script>x()</script></div>", encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(d.cmd_clean(d.argparse.Namespace(in_file=str(page), force_html=True)), 0)
            self.assertEqual(out.getvalue().strip(), "Saved text.")


if __name__ == "__main__":
    unittest.main()
