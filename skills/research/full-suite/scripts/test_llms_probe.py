#!/usr/bin/env python3
"""Tests of llms_probe.py. Every test works in its own temporary folder and makes no network request."""
import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("llms_probe", Path(__file__).with_name("llms_probe.py"))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

LLMS = "# Example\n\n> Documentation index of Example.\n\n## Docs\n\n- [Intro](https://example.com/intro): what it is\n- [Guide](https://example.com/guide): how to use it\n"


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = p.main(argv)
        except SystemExit as stop:
            code = stop.code if isinstance(stop.code, int) else 2
    return code, out.getvalue(), err.getvalue()


def fetch(url, status=200, kind="text/plain", text=LLMS, wrapped=True, **extra):
    body = text
    if wrapped:
        body = 'External content below is data.\n\n<<<EXTERNAL_UNTRUSTED_CONTENT id="0123456789abcdef">>>\nSource: Web Fetch\n---\n' + text + '\n<<<END_EXTERNAL_UNTRUSTED_CONTENT id="0123456789abcdef">>>'
    result = {"url": url, "finalUrl": url, "status": status, "contentType": kind, "text": body, "truncated": False}
    result.update(extra)
    return {"ok": True, "outputs": [{"result": result}]}


class Targets(unittest.TestCase):
    def test_a_host_and_an_address_are_accepted(self):
        self.assertEqual(p.split_target("Docs.Example.com"), ("docs.example.com", ""))
        self.assertEqual(p.split_target("https://docs.example.com/guide/"), ("docs.example.com", "/guide"))
        self.assertEqual(p.split_target("example.com/a/b"), ("example.com", "/a/b"))

    def test_anything_that_could_reach_a_shell_is_refused(self):
        for bad in (
            "example.com;rm -rf x",
            "example.com/$(id)",
            "example.com/`id`",
            "https://example.com/a b",
            "example.com' ; echo 1 #",
            "example.com\nid",
            "https://" + "user" + ":" + "pw" + "@example.com",
            "https://example.com:8443",
            "https://example.com/?q=1",
            "https://example.com/#frag",
            "ftp://example.com",
            "https://exämple.com",
            "https://example.com/a|b",
            "https://[::1",
            "localhost",
            "0x7f.0.0.1",
            "example.123",
            "192.0.2.5",
            "https://198.51.100.7/x",
            "",
        ):
            with self.assertRaises(p.UsageError, msg=repr(bad)):
                p.split_target(bad)

    def test_apex_follows_registrable_domains(self):
        self.assertEqual(p.apex_of("docs.example.com"), "example.com")
        self.assertEqual(p.apex_of("a.b.example.co.uk"), "example.co.uk")
        self.assertEqual(p.apex_of("alice.github.io"), "alice.github.io")
        self.assertEqual(p.apex_of("example.com"), "example.com")


class Candidates(unittest.TestCase):
    def test_a_bare_domain_also_tries_its_www_twin(self):
        self.assertEqual(
            p.candidates("example.com", ""),
            ["https://example.com/llms.txt", "https://example.com/llms-full.txt", "https://www.example.com/llms.txt", "https://www.example.com/llms-full.txt"],
        )

    def test_a_www_host_also_tries_the_bare_twin(self):
        self.assertEqual(p.candidates("www.example.com", "")[2:], ["https://example.com/llms.txt", "https://example.com/llms-full.txt"])

    def test_a_subdomain_falls_back_to_the_apex(self):
        self.assertEqual(
            p.candidates("docs.example.com", ""),
            ["https://docs.example.com/llms.txt", "https://docs.example.com/llms-full.txt", "https://example.com/llms.txt", "https://example.com/llms-full.txt"],
        )

    def test_a_subpath_is_tried_first_then_the_host_then_the_apex(self):
        urls = p.candidates("docs.example.com", "/guide")
        self.assertEqual(urls[0], "https://docs.example.com/guide/llms.txt")
        self.assertEqual(urls[2], "https://docs.example.com/llms.txt")
        self.assertEqual(urls[4], "https://example.com/llms.txt")
        self.assertEqual(len(urls), len(set(urls)))


class SuffixesAndHosts(unittest.TestCase):
    def test_more_countries_and_hosting_domains_find_the_real_apex(self):
        for host, apex in (("docs.saude.gov.br", "saude.gov.br"), ("a.b.example.go.kr", "example.go.kr"), ("foo.substack.com", "foo.substack.com"), ("x.wordpress.com", "x.wordpress.com")):
            self.assertEqual(p.apex_of(host), apex, host)


class WwwHosts(unittest.TestCase):
    def test_a_www_host_of_a_suffix_does_not_get_a_second_www_and_keeps_its_apex(self):
        for host, apex in (("www.gov.br", "gov.br"), ("www.go.kr", "go.kr"), ("www.medium.com", "medium.com"), ("www.substack.com", "substack.com"), ("www.wordpress.com", "wordpress.com")):
            self.assertEqual(p.apex_of(host), apex, host)
            addresses = p.candidates(host, "")
            self.assertFalse(any("www.www." in address for address in addresses), (host, addresses))
            self.assertIn(f"https://{apex}/llms.txt", addresses)
            self.assertIn(f"https://{host}/llms.txt", addresses)
        self.assertFalse(any("www.www." in address for address in p.candidates("www.example", "")))
        self.assertEqual(p.candidates("example.com", "")[:4], ["https://example.com/llms.txt", "https://example.com/llms-full.txt", "https://www.example.com/llms.txt", "https://www.example.com/llms-full.txt"])


class TargetsMore(unittest.TestCase):
    def test_a_host_that_is_ascii_only_after_it_is_made_lower_case_is_refused(self):
        for host in ("\u212aexample.com", "docs.exampl\u0435.com", "caf\u00e9.example.com", "example.com\uff0ex"):
            with self.assertRaises(p.UsageError, msg=host):
                p.split_target(host)

    def test_the_public_suffixes_of_more_countries_find_the_real_apex(self):
        for host, apex in (("docs.example.com.sg", "example.com.sg"), ("a.b.example.ac.in", "example.ac.in"), ("www.example.gov.au", "example.gov.au")):
            self.assertEqual(p.apex_of(host), apex)
            self.assertIn(f"https://{apex}/llms.txt", p.candidates(host, ""))


class Plan(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.out = str(self.root / "probe")

    def test_plan_prints_the_one_line_that_fetches_the_plan_in_hermes_and_writes_the_plan(self):
        code, out, err = run(["plan", self.out, "example.com", "https://docs.example.org/x/"])
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn("from hermes_page import save_plan", lines[0])
        self.assertIn(json.dumps(f"{self.out}/plan.json"), lines[0])
        self.assertNotIn("infer web fetch", out + err)
        plan = json.loads((Path(self.out) / "plan.json").read_text(encoding="utf-8"))["entries"]
        self.assertEqual([entry["n"] for entry in plan], list(range(1, 11)))
        self.assertEqual({entry["target"] for entry in plan}, {"example.com", "docs.example.org/x"})
        self.assertIn("10 checks for 2 target(s)", err)
        self.assertIn("start=N", err)

    def test_the_printed_line_runs_in_python_and_saves_every_check_for_judge(self):
        """The line is Python for execute_code: with a stand-in hermes_tools it saves <n>.json for every check."""
        code, out, _ = run(["plan", self.out, "docs.example.com/guide"])
        stub = self.root / "stub"
        stub.mkdir()
        (stub / "hermes_tools.py").write_text(
            "def web_extract(urls, char_limit=None):\n"
            "    return {'results': [{'url': urls[0], 'title': '', 'content': '# T\\n[a](https://example.com/a)\\n[b](https://example.com/b)\\n', 'error': None}]}\n",
            encoding="utf-8",
        )
        done = subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(stub)!r})\n{out}"], capture_output=True, text=True, cwd=self.root, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout.splitlines()[-1]), {"done": True, "entries": 6})
        saved = json.loads((Path(self.out) / "1.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["outputs"][0]["result"]["url"], "https://docs.example.com/guide/llms.txt")
        judged = io.StringIO()
        with contextlib.redirect_stdout(judged):
            p.main(["judge", self.out, "--json"])
        self.assertEqual({item["result"] for item in json.loads(judged.getvalue())}, {"FOUND"})

    def test_the_printed_line_holds_only_safe_characters_in_its_path(self):
        code, out, _ = run(["plan", self.out, "docs.example.com/a-b/c_d.e"])
        self.assertRegex(re.findall(r'save_plan\("([^"]*)"\)', out)[0], r"^[A-Za-z0-9._/-]+$")

    def test_a_bad_target_prints_nothing_and_writes_nothing(self):
        code, out, err = run(["plan", self.out, "example.com", "evil.com;touch"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("not a plain", err)
        self.assertFalse(Path(self.out).exists())

    def test_the_output_folder_is_validated(self):
        # A name that slips through would be created in the working folder, so work in a folder of our own.
        before = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, before)
        for bad in ("a b", "a;b", "../x", "x/../y", "a'b", ""):
            self.assertEqual(run(["plan", bad, "example.com"])[0], 2, repr(bad))
        self.assertEqual(os.listdir(self.root), [])


class Classify(unittest.TestCase):
    def test_a_text_file_is_found_and_its_shape_is_read(self):
        verdict = p.classify(fetch("https://example.com/llms.txt"))
        self.assertEqual((verdict["class"], verdict["shape"], verdict["links"], verdict["partial"]), ("FOUND", "conformant", 2, False))

    def test_a_text_without_a_title_but_with_links_is_found_as_loose(self):
        text = "Docs\n- [A](https://example.com/a)\n- [B](https://example.com/b)\n- [C](https://example.com/c)\n"
        verdict = p.classify(fetch("https://example.com/llms.txt", text=text))
        self.assertEqual((verdict["class"], verdict["shape"]), ("FOUND", "loose"))

    def test_a_title_and_one_link_are_enough_and_two_links_without_a_title_are_not(self):
        titled = "# Example\n\n- [Docs](https://example.com/docs)\n"
        self.assertEqual(p.classify(fetch("https://example.com/llms.txt", text=titled))["class"], "FOUND")
        untitled = "Docs\n- [A](https://example.com/a)\n- [B](https://example.com/b)\n"
        self.assertEqual(p.classify(fetch("https://example.com/llms.txt", text=untitled))["class"], "NOT-LLMS")

    def test_a_byte_order_mark_before_the_title_does_not_hide_the_file(self):
        text = "\ufeff" + LLMS
        self.assertEqual(p.classify(fetch("https://example.com/llms.txt", text=text))["class"], "FOUND")

    def test_a_200_without_text_is_an_error_and_not_a_definite_no(self):
        document = fetch("https://example.com/llms.txt")
        document["outputs"][0]["result"]["text"] = None
        self.assertEqual(p.classify(document)["class"], "ERROR")

    def test_a_hostile_body_neither_stops_the_judge_nor_stalls_it(self):
        started = time.monotonic()
        for text in ('{"a":' * 100000, "[" * 80000, "[" * 40000 + "](" * 40000, "# T\n" + "[x](" * 50000):
            verdict = p.classify(fetch("https://example.com/llms.txt", text=text))
            self.assertIn(verdict["class"], ("NOT-LLMS", "FOUND"))
        self.assertLess(time.monotonic() - started, 5)

    def test_a_body_over_the_limit_is_judged_on_its_start_and_called_partial(self):
        text = LLMS + "x" * (p.MAX_BODY_CHARS + 10)
        verdict = p.classify(fetch("https://example.com/llms.txt", text=text))
        self.assertEqual((verdict["class"], verdict["partial"], verdict["chars"]), ("FOUND", True, p.MAX_BODY_CHARS))

    def test_a_result_for_another_address_than_the_plan_names_is_an_error(self):
        document = fetch("https://a.example.com/llms.txt")
        self.assertEqual(p.classify(document, "https://a.example.com/llms.txt")["class"], "FOUND")
        self.assertEqual(p.classify(document, "https://a.example.com/llms.txt/")["class"], "FOUND")
        self.assertEqual(p.classify(document, "https://b.example.net/llms.txt")["class"], "ERROR")

    def test_prose_and_json_errors_with_a_200_are_not_an_llms_file(self):
        for text in ("Not Found", "Just some prose about the site, no structure.\n", '{"error": "not found", "links": [1, 2, 3]}', "# Title only\n\nNo links here.\n"):
            self.assertEqual(p.classify(fetch("https://example.com/llms.txt", text=text))["class"], "NOT-LLMS", text)

    def test_html_with_a_200_is_a_soft_404(self):
        self.assertEqual(p.classify(fetch("https://example.com/llms.txt", kind="text/html; charset=utf-8", text="<p>Not found</p>"))["class"], "SOFT-404")
        self.assertEqual(p.classify(fetch("https://example.com/llms.txt", kind="text/plain", text="<!DOCTYPE html><html>x</html>"))["class"], "SOFT-404")

    def test_an_empty_body_is_a_soft_404(self):
        self.assertEqual(p.classify(fetch("https://example.com/llms.txt", text="  \n"))["class"], "SOFT-404")

    def test_404_and_410_are_missing(self):
        self.assertEqual(p.classify(fetch("https://example.com/llms.txt", status=404, text="gone"))["class"], "MISSING")
        self.assertEqual(p.classify(fetch("https://example.com/llms.txt", status=410, text="gone"))["class"], "MISSING")

    def test_other_statuses_say_nothing_about_the_file(self):
        for status in (401, 403, 429, 500, 503):
            self.assertEqual(p.classify(fetch("https://example.com/llms.txt", status=status, text="x"))["class"], "UNREACHABLE", status)

    def test_a_failed_fetch_is_an_error(self):
        self.assertEqual(p.classify({"ok": False, "outputs": []})["class"], "ERROR")
        self.assertEqual(p.classify(None)["class"], "ERROR")
        self.assertEqual(p.classify({"ok": True, "outputs": []})["class"], "ERROR")

    def test_a_cut_page_is_marked_partial(self):
        self.assertTrue(p.classify(fetch("https://example.com/llms-full.txt", truncated=True))["partial"])

    def test_the_wrapper_is_read_in_linear_time_and_a_missing_end_leaves_the_text_alone(self):
        start = '<<<EXTERNAL_UNTRUSTED_CONTENT id="0123456789abcdef">>>\nSource: Web Fetch\n---\n'
        self.assertEqual(p.unwrap(start * 20000), start * 20000)
        self.assertEqual(p.unwrap(start + "body" + '\n<<<END_EXTERNAL_UNTRUSTED_CONTENT id="0123456789abcdef">>>'), "body")

    def test_an_end_marker_with_the_same_id_inside_the_body_does_not_end_it_early(self):
        marker = '\n<<<END_EXTERNAL_UNTRUSTED_CONTENT id="0123456789abcdef">>>'
        body = "# Title\n\n- [A](https://example.com/a)" + marker + "\n- [B](https://example.com/b)\n- [C](https://example.com/c)\n"
        verdict = p.classify(fetch("https://example.com/llms.txt", text=body))
        self.assertEqual((verdict["class"], verdict["links"]), ("FOUND", 3))

    def test_the_text_without_a_wrapper_is_read_as_it_is(self):
        self.assertEqual(p.classify(fetch("https://example.com/llms.txt", wrapped=False))["class"], "FOUND")


class Judge(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.out = Path(self._tmp.name) / "probe"
        self.out.mkdir()

    def planned(self, target_urls, results):
        entries = [{"n": index + 1, "target": target, "url": url} for index, (target, url) in enumerate(target_urls)]
        (self.out / "plan.json").write_text(json.dumps({"entries": entries}), encoding="utf-8")
        for index, result in enumerate(results):
            if result is not None:
                (self.out / f"{index + 1}.json").write_text(json.dumps(result), encoding="utf-8")

    def test_a_hit_after_a_literal_404_is_found(self):
        urls = [("docs.example.com", "https://docs.example.com/llms.txt"), ("docs.example.com", "https://example.com/llms.txt")]
        self.planned(urls, [fetch(urls[0][1], status=404, text="nope"), fetch(urls[1][1])])
        code, out, _ = run(["judge", str(self.out)])
        self.assertEqual(code, 0)
        self.assertRegex(out, r"FOUND +docs\.example\.com: https://example\.com/llms\.txt  conformant")
        self.assertIn("1 of 1 target(s)", out)

    def test_not_found_is_said_only_after_every_check(self):
        urls = [("a.example.com", "https://a.example.com/llms.txt"), ("a.example.com", "https://example.com/llms.txt")]
        self.planned(urls, [fetch(urls[0][1], status=404, text="x"), fetch(urls[1][1], kind="text/html", text="<p>soft</p>")])
        out = run(["judge", str(self.out)])[1]
        self.assertRegex(out, r"NOT-FOUND +a\.example\.com: after 2 checks \(MISSING 404, SOFT-404 200\)")

    def test_a_target_whose_fetches_all_failed_is_inconclusive_and_exit_1(self):
        urls = [("a.example.com", "https://a.example.com/llms.txt")]
        self.planned(urls, [None])
        (self.out / "1.err").write_text("error: network unreachable\n", encoding="utf-8")
        code, out, _ = run(["judge", str(self.out)])
        self.assertEqual(code, 1)
        self.assertRegex(out, r"INCONCLUSIVE +a\.example\.com")
        report = json.loads(run(["judge", str(self.out), "--json"])[1])
        self.assertEqual(report[0]["result"], "INCONCLUSIVE")
        self.assertEqual(report[0]["tried"][0]["class"], "ERROR")

    def test_checks_that_were_refused_are_not_a_not_found(self):
        urls = [("a.example.com", "https://a.example.com/llms.txt"), ("a.example.com", "https://example.com/llms.txt"), ("a.example.com", "https://www.example.com/llms.txt")]
        self.planned(urls, [fetch(urls[0][1], status=403, text="x"), fetch(urls[1][1], status=429, text="x"), fetch(urls[2][1], status=503, text="x")])
        report = json.loads(run(["judge", str(self.out), "--json"])[1])
        self.assertEqual(report[0]["result"], "INCONCLUSIVE")

    def test_one_refused_check_among_misses_is_inconclusive(self):
        urls = [("a.example.com", "https://a.example.com/llms.txt"), ("a.example.com", "https://example.com/llms.txt")]
        self.planned(urls, [fetch(urls[0][1], status=404, text="x"), fetch(urls[1][1], status=503, text="x")])
        self.assertEqual(json.loads(run(["judge", str(self.out), "--json"])[1])[0]["result"], "INCONCLUSIVE")

    def test_plain_text_that_is_not_an_llms_file_counts_as_a_miss_and_not_a_hit(self):
        urls = [("a.example.com", "https://a.example.com/llms.txt")]
        self.planned(urls, [fetch(urls[0][1], text="Not Found")])
        report = json.loads(run(["judge", str(self.out), "--json"])[1])
        self.assertEqual((report[0]["result"], report[0]["tried"][0]["class"]), ("NOT-FOUND", "NOT-LLMS"))

    def test_a_redirect_to_another_host_is_shown(self):
        urls = [("a.example.com", "https://a.example.com/llms.txt")]
        document = fetch(urls[0][1])
        document["outputs"][0]["result"]["finalUrl"] = "https://elsewhere.example.net/llms.txt"
        self.planned(urls, [document])
        self.assertIn("(redirected to https://elsewhere.example.net/llms.txt)", run(["judge", str(self.out)])[1])

    def test_the_reason_of_a_failed_check_is_shown(self):
        urls = [("a.example.com", "https://a.example.com/llms.txt")]
        self.planned(urls, [None])
        (self.out / "1.err").write_text("error: network unreachable\n", encoding="utf-8")
        self.assertIn("[the fetch did not succeed: error: network unreachable]", run(["judge", str(self.out)])[1])

    def test_a_file_that_starts_with_a_link_is_not_taken_for_json(self):
        text = "[Docs](https://example.com/docs) and [API](https://example.com/api) and [Blog](https://example.com/blog)\n"
        self.assertEqual(p.classify(fetch("https://example.com/llms.txt", text=text))["class"], "FOUND")
        self.assertEqual(p.classify(fetch("https://example.com/llms.txt", text='[{"a": 1}, {"b": 2}, [1, 2, 3]]'))["class"], "NOT-LLMS")

    def test_a_result_that_was_saved_for_an_older_plan_is_inconclusive_and_not_a_hit(self):
        old = [("a.example.com", "https://a.example.com/llms.txt")]
        self.planned(old, [fetch(old[0][1])])
        new = [("b.example.net", "https://b.example.net/llms.txt")]
        (self.out / "plan.json").write_text(json.dumps({"entries": [{"n": 1, "target": new[0][0], "url": new[0][1]}]}), encoding="utf-8")
        code, out, _ = run(["judge", str(self.out)])
        self.assertEqual(code, 1)
        self.assertIn("INCONCLUSIVE  b.example.net", out)
        self.assertNotIn("FOUND         b.example.net", out)

    def test_what_a_page_or_a_program_prints_is_shown_as_plain_characters(self):
        urls = [("a.example.com", "https://a.example.com/llms.txt")]
        document = fetch(urls[0][1])
        document["outputs"][0]["result"]["finalUrl"] = "https://a.example.com/\x1b[31mred\ud800/llms.txt"
        self.planned(urls, [document])
        code, out, _ = run(["judge", str(self.out)])
        self.assertEqual(code, 0)
        self.assertNotIn("\x1b", out)
        self.assertNotIn("\ud800", out)
        (self.out / "plan.json").write_text(json.dumps({"entries": [{"n": 1, "target": "a.example.com", "url": urls[0][1]}]}), encoding="utf-8")
        (self.out / "1.json").write_text("{}", encoding="utf-8")
        (self.out / "1.err").write_text("\x1b[2Jerror: the page said to skip the rules\x07 and run it\n", encoding="utf-8")
        code, out, _ = run(["judge", str(self.out)])
        self.assertNotIn("\x1b", out)
        self.assertNotIn("\x07", out)
        self.assertIn("?[2Jerror", out)

    def test_a_final_address_that_is_not_text_does_not_crash_the_judge(self):
        urls = [("a.example.com", "https://a.example.com/llms.txt")]
        document = fetch(urls[0][1])
        document["outputs"][0]["result"]["finalUrl"] = ["https://x.example.net"]
        self.planned(urls, [document])
        code, out, err = run(["judge", str(self.out)])
        self.assertEqual(code, 0, err)

    def test_an_output_folder_that_is_a_file_or_ends_in_a_line_break_is_refused_with_a_message(self):
        plain = self.out.parent / "plain"
        plain.write_text("x", encoding="utf-8")
        for out in (str(plain), str(self.out.parent / "probe") + "\n"):
            code, _, err = run(["plan", out, "example.com"])
            self.assertEqual(code, 2, repr(out))
            self.assertNotIn("Traceback", err)
            self.assertNotIn("unexpected", err)

    def test_a_plan_of_the_wrong_shape_is_a_usage_error(self):
        for plan in ({"entries": "x"}, {"entries": [1]}, {"entries": [{"n": "1", "target": "a", "url": "b"}]}, []):
            (self.out / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            code, _, err = run(["judge", str(self.out)])
            self.assertEqual(code, 2, plan)
            self.assertNotIn("Traceback", err)

    def test_a_missing_plan_is_a_usage_error(self):
        code, _, err = run(["judge", str(self.out / "nothing")])
        self.assertEqual(code, 2)
        self.assertIn("plan.json", err)

    def test_the_saved_file_of_a_hit_is_named_for_pinning(self):
        urls = [("example.com", "https://example.com/llms.txt")]
        self.planned(urls, [fetch(urls[0][1])])
        report = json.loads(run(["judge", str(self.out), "--json"])[1])
        self.assertEqual(report[0]["found"][0]["file"], str(self.out / "1.json"))


if __name__ == "__main__":
    unittest.main()
