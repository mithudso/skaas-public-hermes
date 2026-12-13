#!/usr/bin/env python3
"""Tests of hermes_page.py. Every test works in its own temporary folder and makes no network request."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


page = load("hermes_page")
gate = load("dr_gate")

BODY = "The protocol establishes a connection with a three-way handshake.\nThe initial window is 10 segments.\n"
URL = "https://docs.example.com/tcp"
HOST = "docs.example.com"
#: Hermes names the cache file of a page after the host and the first 10 hex digits of sha256 of the result URL.
HASH = hashlib.sha256(URL.encode("utf-8")).hexdigest()[:10]


class CacheFolder:
    """A folder that stands in for `cache/web` of the Hermes home."""

    def __enter__(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(os.path.realpath(self.directory.name))
        folder = self.root / "cache" / "web"
        folder.mkdir(parents=True)
        self.folders = [folder]
        return self

    def __exit__(self, *exc):
        self.directory.cleanup()

    def write(self, name, text):
        path = self.folders[0] / name
        path.write_text(text, encoding="utf-8")
        return str(path)


WHOLE = BODY + "the middle of the page\n" * 40 + BODY


def cut_text(saved):
    """What `web_extract` returns for a page that it cut: a head, a mark, a tail and a footer."""
    return f"{BODY}\n\n[... middle omitted — see footer ...]\n\n{BODY}\n\n{chr(0x2500) * 8} [TRUNCATED] {chr(0x2500) * 8}\nShowing 10 chars of 99 total clean characters.\nFull text saved to: {saved}\n"


def response(content, url=URL, title="TCP", error=None):
    return {"results": [{"url": url, "title": title, "content": content, "error": error}]}


def fetcher(reply):
    calls = []

    def fetch(address, char_limit):
        calls.append((address, char_limit))
        if isinstance(reply, Exception):
            raise reply
        return reply

    fetch.calls = calls
    return fetch


class PageDocument(unittest.TestCase):
    def test_a_whole_page_becomes_a_complete_document(self):
        document = page.page_document(URL, response(BODY))
        result = document["outputs"][0]["result"]
        self.assertTrue(document["ok"])
        self.assertEqual(result["text"], BODY)
        self.assertEqual((result["url"], result["finalUrl"], result["truncated"]), (URL, URL, False))

    def test_the_final_address_is_the_one_the_tool_reports(self):
        document = page.page_document(URL, response(BODY, url="https://docs.example.com/tcp/"))
        self.assertEqual(document["outputs"][0]["result"]["finalUrl"], "https://docs.example.com/tcp/")

    def test_an_error_entry_is_a_failure_that_says_why(self):
        document = page.page_document(URL, response("", error="Blocked: URL targets a private or internal network address"))
        self.assertFalse(document["ok"])
        self.assertIn("private", document["error"])

    def test_a_response_without_results_is_a_failure(self):
        for reply in ({"success": False, "error": "no backend"}, "not json", None, {"results": []}):
            self.assertFalse(page.page_document(URL, reply)["ok"], reply)

    def test_a_json_text_response_is_read(self):
        document = page.page_document(URL, json.dumps(response(BODY)))
        self.assertTrue(document["ok"])

    def test_a_cut_page_is_replaced_by_the_whole_text_that_the_tool_saved(self):
        with CacheFolder() as cache:
            whole = BODY * 50
            saved = cache.write(f"{HOST}-{HASH}.md", whole)
            result = page.page_document(URL, response(cut_text(saved)), cache.folders)["outputs"][0]["result"]
            self.assertEqual(result["text"], whole)
            self.assertFalse(result["truncated"])

    def test_a_cut_page_whose_whole_text_cannot_be_read_is_marked_truncated(self):
        with CacheFolder() as cache:
            result = page.page_document(URL, response(cut_text(f"{cache.root}/{HOST}-{HASH}.md")), cache.folders)["outputs"][0]["result"]
            self.assertTrue(result["truncated"])

    def test_a_saved_file_that_is_itself_cut_is_not_taken_as_whole(self):
        with CacheFolder() as cache:
            saved = cache.write(f"{HOST}-{HASH}.md", BODY + "[... middle omitted — see footer ...]" + BODY)
            self.assertTrue(page.page_document(URL, response(cut_text(saved)), cache.folders)["outputs"][0]["result"]["truncated"])


class ForgedFooter(unittest.TestCase):
    """The text of a page is data. A page can print the marker and a `Full text saved to:` line, and
    must not make the script read any other file."""

    def truncated(self, cache, path_text, content_marker=True):
        return page.page_document(URL, response(cut_text(path_text)), cache.folders)["outputs"][0]["result"]["truncated"]

    def test_a_relative_path_is_refused(self):
        with CacheFolder() as cache:
            cache.write(f"{HOST}-{HASH}.md", BODY)
            old = os.getcwd()
            os.chdir(cache.folders[0])  # the file is right here, under the name that Hermes writes
            try:
                self.assertTrue(self.truncated(cache, f"{HOST}-{HASH}.md"))
                (cache.root / "secret.env").write_text("TOKEN=abc\n", encoding="utf-8")
                self.assertTrue(self.truncated(cache, "secret.env"))
            finally:
                os.chdir(old)

    def test_an_absolute_path_outside_the_cache_is_refused(self):
        with CacheFolder() as cache:
            outside = Path(cache.root) / "elsewhere"
            outside.mkdir()
            (outside / f"{HOST}-{HASH}.md").write_text(BODY, encoding="utf-8")
            self.assertTrue(self.truncated(cache, str(outside / f"{HOST}-{HASH}.md")))
            self.assertTrue(self.truncated(cache, "/etc/hosts"))
            self.assertTrue(self.truncated(cache, f"{cache.folders[0]}/../elsewhere/{HOST}-{HASH}.md"))

    def test_a_name_that_hermes_does_not_write_or_that_names_another_host_is_refused(self):
        with CacheFolder() as cache:
            cache.write("notes.md", BODY)
            cache.write("other.example.org-0123456789.md", BODY)
            cache.write(f"{HOST}-{HASH}.txt", BODY)
            for name in ("notes.md", "other.example.org-0123456789.md", f"{HOST}-{HASH}.txt"):
                self.assertTrue(self.truncated(cache, f"{cache.folders[0]}/{name}"), name)

    def test_a_link_in_the_cache_is_refused(self):
        with CacheFolder() as cache:
            target = Path(cache.root) / "secret.md"
            target.write_text("TOKEN=abc\n", encoding="utf-8")
            os.symlink(target, cache.folders[0] / f"{HOST}-{HASH}.md")
            self.assertTrue(self.truncated(cache, f"{cache.folders[0]}/{HOST}-{HASH}.md"))

    def test_a_cache_folder_that_is_a_link_to_another_folder_is_refused(self):
        with CacheFolder() as cache:
            real = Path(cache.root) / "real"
            real.mkdir()
            (real / f"{HOST}-{HASH}.md").write_text(BODY, encoding="utf-8")
            link = Path(cache.root) / "linked"
            os.symlink(real, link)
            self.assertTrue(self.truncated(cache, f"{link}/{HOST}-{HASH}.md"))

    def test_a_file_that_another_user_owns_is_refused(self):
        with CacheFolder() as cache:
            saved = cache.write(f"{HOST}-{HASH}.md", WHOLE)
            with mock.patch.object(page.os, "getuid", return_value=os.getuid() + 1):
                self.assertTrue(self.truncated(cache, saved))
            self.assertFalse(self.truncated(cache, saved))

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs mkfifo")
    def test_the_name_of_the_file_must_be_the_hash_of_the_url_that_hermes_reports(self):
        """A page can name another cache file of its host whose head and tail it copies: the hash in the name is bound to the URL."""
        with CacheFolder() as cache:
            whole = BODY + "the middle of the page\n" * 40 + BODY
            other_hash = hashlib.sha256(b"https://docs.example.com/other").hexdigest()[:10]
            other = cache.write(f"{HOST}-{other_hash}.md", whole)
            self.assertTrue(self.truncated(cache, other), "a cache file of another URL of the same host")
            mine = cache.write(f"{HOST}-{HASH}.md", whole)
            self.assertFalse(self.truncated(cache, mine))
            # the response reports a final URL: Hermes hashed that one
            final = "https://docs.example.com/tcp/final"
            final_hash = hashlib.sha256(final.encode("utf-8")).hexdigest()[:10]
            name = cache.write(f"{HOST}-{final_hash}.md", whole)
            reply = response(cut_text(name), url=final)
            self.assertFalse(page.page_document(URL, reply, cache.folders)["outputs"][0]["result"]["truncated"])
            reply = response(cut_text(mine), url=final)
            self.assertTrue(page.page_document(URL, reply, cache.folders)["outputs"][0]["result"]["truncated"])

    def test_a_fifo_named_like_a_cache_file_is_refused_and_does_not_block(self):
        with CacheFolder() as cache:
            name = cache.folders[0] / f"{HOST}-{HASH}.md"
            os.mkfifo(name)
            outcome = []
            worker = threading.Thread(target=lambda: outcome.append(self.truncated(cache, str(name))), daemon=True)
            worker.start()
            worker.join(5)
            if worker.is_alive():
                # release the reader that is waiting for a writer, so that the test ends
                writer = os.open(name, os.O_WRONLY)
                os.close(writer)
                worker.join(5)
                self.fail("opening a FIFO blocked")
            self.assertEqual(outcome, [True])

    def test_a_file_over_the_size_cap_is_refused(self):
        with CacheFolder() as cache:
            saved = cache.write(f"{HOST}-{HASH}.md", BODY * 20)
            self.assertFalse(self.truncated(cache, saved))
            with mock.patch.object(page, "MAX_SAVED_BYTES", 100):
                self.assertTrue(self.truncated(cache, saved))
            with mock.patch.object(page, "MAX_SAVED_CHARS", 100):
                self.assertTrue(self.truncated(cache, saved))

    def test_another_page_of_the_same_host_is_refused_when_it_is_not_the_cut_page(self):
        """The name of the footer can be forged to name another cache file of the same host."""
        with CacheFolder() as cache:
            other = cache.write(f"{HOST}-ffffffffff.md", "A different page of the same host.\n" * 40)
            self.assertTrue(self.truncated(cache, other))
            # starts with the head but does not end with the tail
            start_only = cache.write(f"{HOST}-eeeeeeeeee.md", BODY + "something else entirely\n" * 40)
            self.assertTrue(self.truncated(cache, start_only))
            end_only = cache.write(f"{HOST}-dddddddddd.md", "something else entirely\n" * 40 + BODY)
            self.assertTrue(self.truncated(cache, end_only))
            real = cache.write(f"{HOST}-{HASH}.md", BODY + "the middle\n" * 40 + BODY)
            result = page.page_document(URL, response(cut_text(real)), cache.folders)["outputs"][0]["result"]
            self.assertFalse(result["truncated"])

    def test_a_whole_text_that_is_not_longer_than_the_response_is_refused(self):
        with CacheFolder() as cache:
            saved = cache.write(f"{HOST}-{HASH}.md", BODY.rstrip("\n") + BODY.strip("\n"))  # no middle: nothing was cut
            self.assertTrue(page.page_document(URL, response(cut_text(saved)), cache.folders)["outputs"][0]["result"]["truncated"])
            saved = cache.write(f"{HOST}-{HASH}.md", BODY + "the middle\n" + BODY)
            self.assertFalse(page.page_document(URL, response(cut_text(saved)), cache.folders)["outputs"][0]["result"]["truncated"])

    def test_a_cut_response_that_carries_no_head_and_tail_cannot_vouch_for_a_file(self):
        with CacheFolder() as cache:
            saved = cache.write(f"{HOST}-{HASH}.md", BODY * 30)
            for content in (f"\n[... middle omitted — see footer ...]\nFull text saved to: {saved}\n", f"{BODY}\n[... middle omitted — see footer ...]\n\nFull text saved to: {saved}\n"):
                self.assertTrue(page.page_document(URL, response(content), cache.folders)["outputs"][0]["result"]["truncated"])

    def test_a_hard_link_is_refused(self):
        with CacheFolder() as cache:
            secret = Path(cache.root) / "secret.md"
            secret.write_text(BODY * 5, encoding="utf-8")
            os.link(secret, cache.folders[0] / f"{HOST}-{HASH}.md")
            self.assertTrue(self.truncated(cache, f"{cache.folders[0]}/{HOST}-{HASH}.md"))

    def test_a_link_is_refused_even_when_the_check_before_the_open_is_fooled(self):
        """The file is opened without following a link and checked on the descriptor, so a swap between a check and the read changes nothing."""
        with CacheFolder() as cache:
            target = Path(cache.root) / "secret.md"
            target.write_text(BODY * 5, encoding="utf-8")
            name = cache.folders[0] / f"{HOST}-{HASH}.md"
            os.symlink(target, name)
            regular = os.stat(target)
            with mock.patch.object(page.os, "lstat", return_value=regular), mock.patch.object(Path, "lstat", return_value=regular), mock.patch.object(Path, "is_symlink", return_value=False):
                self.assertTrue(self.truncated(cache, str(name)))

    def test_a_stored_text_as_long_as_the_hermes_cap_may_be_cut_and_is_not_whole(self):
        with CacheFolder() as cache:
            with mock.patch.object(page, "HERMES_STORE_CAP", 400), mock.patch.object(page, "MAX_SAVED_CHARS", 400):
                saved = cache.write(f"{HOST}-{HASH}.md", BODY + "m" * 300 + BODY)
                self.assertGreaterEqual(len(Path(saved).read_text(encoding="utf-8")), 400)
                self.assertTrue(self.truncated(cache, saved))
            self.assertFalse(self.truncated(cache, saved))
        self.assertEqual(page.HERMES_STORE_CAP, 2_000_000)

    def test_a_file_that_is_not_utf8_is_refused(self):
        with CacheFolder() as cache:
            saved = cache.write(f"{HOST}-{HASH}.md", BODY)
            Path(saved).write_bytes(b"\xff\xfe not text")
            self.assertTrue(self.truncated(cache, saved))

    def test_the_default_folders_are_the_cache_of_the_hermes_home(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"HERMES_HOME": home}):
            self.assertEqual([str(folder) for folder in page.cache_dirs()], [f"{home}/cache/web", f"{home}/web_cache"])
            (Path(home) / "cache" / "web").mkdir(parents=True)
            saved = Path(home) / "cache" / "web" / f"{HOST}-{HASH}.md"
            saved.write_text(BODY * 3, encoding="utf-8")
            result = page.page_document(URL, response(cut_text(saved)))["outputs"][0]["result"]
            self.assertEqual((result["text"], result["truncated"]), (BODY * 3, False))

    def test_the_host_slug_is_the_one_that_hermes_writes(self):
        self.assertEqual(page.host_slug("https://Docs.Example.com:8443/a"), "docs.example.com")
        self.assertEqual(page.host_slug("https://[::1]/x"), "__1")
        self.assertEqual(page.host_slug("file:///x"), "page")


class WriteAtomically(unittest.TestCase):
    def test_a_failed_write_leaves_the_old_file_and_no_temporary_file(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "1.json"
            target.write_text("old\n", encoding="utf-8")
            with mock.patch.object(page.os, "replace", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    page.save_page(URL, str(target), fetcher(response(BODY)))
            self.assertEqual(target.read_text(encoding="utf-8"), "old\n")
            self.assertEqual(sorted(path.name for path in Path(folder).iterdir()), ["1.json"])

    def test_a_reader_never_sees_a_half_written_file(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "1.json"
            seen = []
            real = page.os.replace

            def watch(source, destination):
                seen.append(Path(destination).exists())
                return real(source, destination)

            with mock.patch.object(page.os, "replace", watch):
                page.save_page(URL, str(target), fetcher(response(BODY)))
            self.assertEqual(seen, [False], "the file appears only by the rename of a finished temporary file")


class SavePage(unittest.TestCase):
    def test_it_writes_a_document_and_reports_without_the_text(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "fetch" / "1.json"
            fetch = fetcher(response(BODY))
            result = page.save_page(URL, str(out), fetch)
            self.assertEqual(fetch.calls, [(URL, page.DEFAULT_CHAR_LIMIT)])
            self.assertTrue(result["ok"] and result["complete"])
            self.assertEqual(result["chars"], len(BODY))
            self.assertNotIn(BODY.strip(), json.dumps(result))
            self.assertTrue(json.loads(out.read_text(encoding="utf-8"))["ok"])

    def test_a_failed_fetch_writes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "1.json"
            for reply in (RuntimeError("timeout"), response("", error="empty")):
                result = page.save_page(URL, str(out), fetcher(reply))
                self.assertFalse(result["ok"])
                self.assertFalse(out.exists())

    def test_an_address_with_a_quote_or_another_scheme_is_refused_before_a_fetch(self):
        with tempfile.TemporaryDirectory() as folder:
            for address in ("file:///var/example.txt", "https://example.com/a'b", "ftp://example.com/x", "", None):
                fetch = fetcher(response(BODY))
                self.assertFalse(page.save_page(address, f"{folder}/x.json", fetch)["ok"], address)
                self.assertEqual(fetch.calls, [])
            self.assertEqual(os.listdir(folder), [])

    def test_save_pages_prints_one_json_line_for_each_page(self):
        with tempfile.TemporaryDirectory() as folder:
            lines = page.save_pages([(URL, f"{folder}/1.json"), ("https://example.com/b", f"{folder}/2.json")], fetcher(response(BODY))).splitlines()
            self.assertEqual([json.loads(line)["ok"] for line in lines], [True, True])

    def test_save_listed_reads_a_list_file_and_saves_each_page(self):
        with tempfile.TemporaryDirectory() as folder:
            listing = Path(folder) / "pages.json"
            listing.write_text(json.dumps([{"url": URL, "out": f"{folder}/a.json"}, {"url": "https://example.com/b", "out": f"{folder}/b.json"}]), encoding="utf-8")
            lines = page.save_listed(str(listing), fetcher(response(BODY))).splitlines()
            self.assertEqual([json.loads(line)["ok"] for line in lines], [True, True])
            self.assertTrue(Path(folder, "b.json").is_file())

    def test_save_listed_refuses_a_bad_list_and_a_bad_entry(self):
        with tempfile.TemporaryDirectory() as folder:
            listing = Path(folder) / "pages.json"
            for content in ("not json", "[]", "{}", '[{"url": 1, "out": "x"}]', json.dumps([{"url": URL, "out": "x"}] * 41)):
                listing.write_text(content, encoding="utf-8")
                fetch = fetcher(response(BODY))
                self.assertFalse(json.loads(page.save_listed(str(listing), fetch).splitlines()[0])["ok"], content)
                self.assertEqual(fetch.calls, [])
            self.assertFalse(json.loads(page.save_listed(f"{folder}/missing.json"))["ok"])

    def test_save_plan_writes_a_numbered_file_for_each_check_with_the_status_the_probe_reads(self):
        with tempfile.TemporaryDirectory() as folder:
            plan = Path(folder) / "plan.json"
            entries = [{"n": n, "target": "example.com", "url": f"https://example.com/{n}"} for n in (1, 2, 3)]
            plan.write_text(json.dumps({"entries": entries}), encoding="utf-8")
            replies = {"https://example.com/1": response("# T\n[a](https://example.com/a)\n"), "https://example.com/2": {"results": [{"url": "x", "content": "", "error": "HTTP 404 Not Found: https://example.com/2"}]}, "https://example.com/3": RuntimeError("timed out")}

            def fetch(address, char_limit):
                reply = replies[address]
                if isinstance(reply, Exception):
                    raise reply
                return reply

            lines = [json.loads(line) for line in page.save_plan(str(plan), fetch).splitlines()]
            self.assertEqual(lines[-1], {"done": True, "entries": 3})
            self.assertEqual([line["ok"] for line in lines[:-1]], [True, True, False])
            self.assertEqual(json.loads(Path(folder, "1.json").read_text())["outputs"][0]["result"]["status"], 200)
            self.assertEqual(json.loads(Path(folder, "2.json").read_text())["outputs"][0]["result"]["status"], 404)
            self.assertFalse(Path(folder, "3.json").exists())
            self.assertIn("timed out", Path(folder, "3.err").read_text())

    def test_save_plan_runs_at_most_one_chunk_a_call_and_says_where_to_go_on(self):
        with tempfile.TemporaryDirectory() as folder:
            plan = Path(folder) / "plan.json"
            total = page.MAX_LISTED * 2 + 5
            plan.write_text(json.dumps({"entries": [{"n": n, "target": "example.com", "url": f"https://example.com/{n}"} for n in range(1, total + 1)]}), encoding="utf-8")
            fetch = fetcher(response(BODY))
            first = page.save_plan(str(plan), fetch).splitlines()
            self.assertEqual(len(fetch.calls), page.MAX_LISTED)
            self.assertEqual(json.loads(first[-1]), {"next": page.MAX_LISTED})
            second = page.save_plan(str(plan), fetch, start=page.MAX_LISTED).splitlines()
            self.assertEqual(json.loads(second[-1]), {"next": page.MAX_LISTED * 2})
            third = page.save_plan(str(plan), fetch, start=page.MAX_LISTED * 2).splitlines()
            self.assertEqual(json.loads(third[-1]), {"done": True, "entries": total})
            self.assertEqual(len(fetch.calls), total)
            self.assertTrue(Path(folder, f"{total}.json").is_file())
            self.assertFalse(json.loads(page.save_plan(str(plan), fetch, start=-1))["ok"])
            self.assertLess(page.MAX_LISTED, 50, "Hermes ends an execute_code run after 50 tool calls")

    def test_only_a_real_status_shape_is_a_definite_no(self):
        for shape in ("HTTP 404 Not Found: {u}", "404 Not Found ({u})", "Error: status: 404 for {u}", "{u}: HTTP/1.1 410 Gone", "status_code=404 url={u}", '{{"url": "{u}", "status": 410}}'):
            text = shape.format(u="https://example.com/x")
            self.assertIsNotNone(page.probe_document("https://example.com/x", {"results": [{"content": "", "error": text}]}), text)
        for text in ("HTTP 404 Not Found", "404 Not Found", "status_code=404", "Firecrawl API key not found", "not found", "No backend found", "model 404ed", "port 4040 refused", "timed out"):
            self.assertIsNone(page.probe_document("https://example.com/x", {"results": [{"content": "", "error": text}]}), text)

    def test_save_plan_refuses_a_start_beyond_the_list(self):
        with tempfile.TemporaryDirectory() as folder:
            plan = Path(folder) / "plan.json"
            plan.write_text(json.dumps({"entries": [{"n": 1, "target": "t", "url": "https://example.com/1"}]}), encoding="utf-8")
            fetch = fetcher(response(BODY))
            for start in (1, 5, True):
                self.assertFalse(json.loads(page.save_plan(str(plan), fetch, start=start))["ok"], start)
            self.assertEqual(fetch.calls, [])
            self.assertEqual(json.loads(page.save_plan(str(plan), fetch, start=0).splitlines()[-1]), {"done": True, "entries": 1})

    def test_a_status_that_names_another_address_is_not_a_definite_no(self):
        address = "https://example.com/llms.txt"
        probe = lambda text: page.probe_document(address, {"results": [{"content": "", "error": text}]})
        self.assertIsNone(probe("404 Not Found (POST https://api.firecrawl.dev/v1/scrape)"))
        self.assertIsNone(probe("HTTP 404 from https://api.example.org/v1/extract"))
        self.assertIsNone(
            probe("404 Not Found (POST https://api.firecrawl.dev/v1/scrape) while reading https://example.com/llms.txt"),
            "the page is only mentioned: the status is about the API",
        )
        self.assertIsNone(probe("404 Not Found"), "no address: inconclusive")
        self.assertIsNone(probe("HTTP 404"))
        self.assertIsNotNone(probe("HTTP 404 Not Found: https://example.com/llms.txt"))
        self.assertIsNotNone(probe("404 Not Found (GET https://example.com/llms.txt)."))
        self.assertIsNotNone(probe("https://example.com/llms.txt returned HTTP 404"))
        self.assertIsNotNone(probe("Failed to fetch https://example.com/llms.txt: 410 Gone"))

    def test_an_address_with_a_trailing_newline_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            for address in ("https://example.com/a\n", "https://example.com/a\r\n"):
                fetch = fetcher(response(BODY))
                self.assertFalse(page.save_page(address, f"{folder}/x.json", fetch)["ok"])
                self.assertEqual(fetch.calls, [])
            self.assertEqual(os.listdir(folder), [])
        with tempfile.TemporaryDirectory() as folder:
            plan = Path(folder) / "plan.json"
            plan.write_text(json.dumps({"entries": [{"n": 1, "target": "t", "url": "https://example.com/a\n"}]}), encoding="utf-8")
            fetch = fetcher(response(BODY))
            self.assertFalse(json.loads(page.save_plan(str(plan), fetch).splitlines()[0])["ok"])
            self.assertEqual(fetch.calls, [])

    def test_running_the_file_explains_that_it_is_a_module(self):
        with self.assertRaises(SystemExit) as stop:
            with contextlib.redirect_stderr(io.StringIO()):
                exec(compile((HERE / "hermes_page.py").read_text(encoding="utf-8"), "hermes_page.py", "exec"), {"__name__": "__main__"})
        self.assertIn("module", str(stop.exception))

    def test_the_module_has_no_network_or_process_import(self):
        source = (HERE / "hermes_page.py").read_text(encoding="utf-8")
        for word in ("socket", "urllib", "subprocess", "requests", "http.client"):
            self.assertNotIn(f"import {word}", source)


class PinnedByTheGate(unittest.TestCase):
    """The document must be one that dr_gate.py pins: that is the contract of the file."""

    def run_gate(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = gate.main(list(argv))
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def test_source_add_fetch_pins_a_saved_page_as_a_complete_web_source(self):
        with tempfile.TemporaryDirectory() as folder:
            run = f"{folder}/research/tcp"
            self.assertEqual(self.run_gate("init", run, "--topic", "tcp", "--depth", "quick", "--concepts", "Handshake")[0], 0)
            out = f"{folder}/fetch/1.json"
            self.assertTrue(page.save_page(URL, out, fetcher(response(BODY)))["ok"])
            code, stdout, stderr = self.run_gate("source", "add", run, "--fetch", out, "--tier", "docs", "--concept", "Handshake")
            self.assertEqual(code, 0, stdout + stderr)
            sidecars = list(Path(run, "sources").glob("s-*.json"))
            self.assertEqual(len(sidecars), 1)
            record = json.loads(sidecars[0].read_text(encoding="utf-8"))
            self.assertTrue(record["complete"])
            self.assertEqual(record["url"], URL)
            self.assertEqual(record["origin"], "example.com")

    def test_a_truncated_page_is_pinned_as_incomplete(self):
        with tempfile.TemporaryDirectory() as folder:
            run = f"{folder}/research/tcp"
            self.run_gate("init", run, "--topic", "tcp", "--depth", "quick", "--concepts", "Handshake")
            cut = f"{BODY}\n[... middle omitted — see footer ...]\n{BODY}\n"
            out = f"{folder}/1.json"
            page.save_page(URL, out, fetcher(response(cut)))
            code, stdout, stderr = self.run_gate("source", "add", run, "--fetch", out, "--tier", "docs", "--concept", "Handshake")
            self.assertEqual(code, 0, stdout + stderr)
            record = json.loads(next(Path(run, "sources").glob("s-*.json")).read_text(encoding="utf-8"))
            self.assertFalse(record["complete"])


if __name__ == "__main__":
    unittest.main()
