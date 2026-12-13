#!/usr/bin/env python3
"""Offline tests for the llms-deep-optimizer scripts (stdlib unittest, no network).

Run:  python3 -B -m unittest discover -s <this directory> -p 'test_*.py'

Every URL and host is invented (example.com or a loopback server started here).
"""
from __future__ import annotations

import http.server
import subprocess
import sys
import tempfile
import threading
import unittest
from ipaddress import ip_address
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import _ldo_v3 as ldo  # noqa: E402
import llms_acquire  # noqa: E402

GOOD_INDEX = (
    "# Example Docs\n\n"
    "> Docs for the invented Example product, for developers.\n\n"
    "## Guides\n"
    "- [Start](https://example.com/start.md): Install and first run, with the "
    "EXAMPLE_TOKEN environment variable and the --verbose flag explained.\n"
)


def _run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", "-B", str(HERE / "llms_lint.py"), *args],
        capture_output=True, text=True, timeout=60, check=False,
    )


class PublicAddressTests(unittest.TestCase):
    def test_non_global_addresses_are_refused(self):
        for raw in (
            "127.0.0.1", "10.1.2.3", "192.168.0.9", "169.254.169.254", "0.0.0.0",
            "100.64.0.1", "100.100.100.100",  # carrier-grade NAT, Tailscale
            "::1", "fe80::1", "fc00::1",
            "::ffff:127.0.0.1", "::ffff:10.0.0.1",  # IPv4-mapped
            "64:ff9b::7f00:1",  # NAT64 wrapping loopback
            "2002:7f00:1::",  # 6to4 wrapping loopback
        ):
            with self.subTest(addr=raw):
                self.assertFalse(ldo._addr_is_public(ip_address(raw)))

    def test_global_addresses_are_allowed(self):
        for raw in ("8.8.8.8", "93.184.216.34", "2606:4700::1111"):
            with self.subTest(addr=raw):
                self.assertTrue(ldo._addr_is_public(ip_address(raw)))

    def test_public_url_rejects_schemes_and_loopback(self):
        for url in ("file:///var/example.txt", "ftp://example.com/x", "http://127.0.0.1/",
                    "http://[::1]/", "http://100.64.0.1/", "http:///nohost"):
            with self.subTest(url=url):
                self.assertFalse(ldo._public_url(url))

    def test_public_url_needs_every_resolved_address_public(self):
        def fake(_host, _port):
            return [(0, 0, 0, "", ("93.184.216.34", 0)), (0, 0, 0, "", ("10.0.0.5", 0))]
        with mock.patch.object(ldo, "getaddrinfo", fake):
            self.assertFalse(ldo._public_url("https://example.com/"))

    def test_public_url_allows_all_public(self):
        def fake(_host, _port):
            return [(0, 0, 0, "", ("93.184.216.34", 0))]
        with mock.patch.object(ldo, "getaddrinfo", fake):
            self.assertTrue(ldo._public_url("https://example.com/"))


class _Handler(http.server.BaseHTTPRequestHandler):
    seen: list[tuple[str, str]] = []

    def log_message(self, *a):  # keep test output quiet
        pass

    def _reply(self, code, body=b""):
        type(self).seen.append((self.command, self.path))
        self.send_response(code)
        self.send_header("Content-Type", "text/markdown")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self._reply(405 if self.path == "/nohead" else 200 if self.path == "/ok" else 404)

    def do_GET(self):
        self._reply(200 if self.path == "/nohead" else 404, b"x")


class HeadFallbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        _Handler.seen = []
        patcher = mock.patch.object(ldo, "_public_url", lambda _u: True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_head_200(self):
        _, status, ctype, _ = ldo._head(self.base + "/ok")
        self.assertEqual(status, 200)
        self.assertIn("markdown", ctype)
        self.assertEqual(_Handler.seen, [("HEAD", "/ok")])

    def test_405_on_head_falls_back_to_get(self):
        _, status, _, _ = ldo._head(self.base + "/nohead")
        self.assertEqual(status, 200)
        self.assertEqual(_Handler.seen, [("HEAD", "/nohead"), ("GET", "/nohead")])

    def test_real_404_stays_dead(self):
        _, status, _, _ = ldo._head(self.base + "/gone")
        self.assertEqual(status, 404)
        self.assertEqual(_Handler.seen, [("HEAD", "/gone")])

    def test_refused_url_is_minus_one_and_sends_nothing(self):
        with mock.patch.object(ldo, "_public_url", lambda _u: False):
            _, status, _, why = ldo._head(self.base + "/ok")
        self.assertEqual(status, -1)
        self.assertIn("refused", why)
        self.assertEqual(_Handler.seen, [])


class HygieneTests(unittest.TestCase):
    def test_bom_crlf_trailing_space_and_eof(self):
        raw = b"\xef\xbb\xbf# T\r\n\r\n> s  \r\n\r\n## A\r\n-\t[x](https://example.com/a)  \r\n\r\n\r\n"
        findings, fixed = ldo.pass_hygiene(raw)
        self.assertTrue(findings)
        self.assertFalse(fixed.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\r", fixed)
        self.assertTrue(fixed.endswith(b"\n") and not fixed.endswith(b"\n\n"))
        self.assertNotIn(b"  \n", fixed)

    def test_clean_file_has_no_findings(self):
        findings, fixed = ldo.pass_hygiene(GOOD_INDEX.encode())
        self.assertEqual(findings, [])
        self.assertEqual(fixed, GOOD_INDEX.encode())

    def test_invalid_utf8_is_high_and_bytes_untouched(self):
        raw = b"# T\n\xff\xfe\n"
        findings, fixed = ldo.pass_hygiene(raw)
        self.assertEqual([f["severity"] for f in findings], ["high"])
        self.assertEqual(fixed, raw)

    def test_check_fix_refuses_to_rewrite_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "llms.txt"
            raw = b"# T\n\n> s\n\n## A\n- [x](https://example.com/a): \xff\xfe\n"
            p.write_bytes(raw)
            _run_cli("check", str(p), "--fix")
            self.assertEqual(p.read_bytes(), raw)


class CliTests(unittest.TestCase):
    def test_version_runs_under_isolated_mode(self):
        r = _run_cli("--version")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("llms_lint.py", r.stdout)

    def test_detect_index(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "llms.txt"
            p.write_text(GOOD_INDEX)
            r = _run_cli("detect", str(p))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('"kind": "index"', r.stdout)

    def test_check_flags_missing_provenance(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "llms.txt"
            p.write_text(GOOD_INDEX)
            r = _run_cli("check", str(p))
            self.assertIn("no provenance banner", r.stdout)

    def test_check_fix_normalises_crlf(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "llms.txt"
            p.write_bytes(GOOD_INDEX.replace("\n", "\r\n").encode())
            _run_cli("check", str(p), "--fix")
            self.assertNotIn(b"\r", p.read_bytes())


class SplitFullTests(unittest.TestCase):
    def test_mintlify_grammar(self):
        text = ("# Page One\nSource: https://example.com/one\n\nBody one.\n\n"
                "# Page Two\nSource: https://example.com/two\n\nBody two.\n")
        pages = llms_acquire.split_llms_full(text)
        self.assertEqual([p["url"] for p in pages],
                         ["https://example.com/one", "https://example.com/two"])

    def test_heading_inside_fence_does_not_split(self):
        text = ("# Page One\nSource: https://example.com/one\n\n```\n"
                "# Fake\nSource: https://example.com/fake\n```\n")
        pages = llms_acquire.split_llms_full(text)
        self.assertEqual(len(pages), 1)

    def test_firecrawl_delimiters_get_synthetic_urls(self):
        text = "<|firecrawl-page-1-lllmstxt|>\n# A\nbody\n<|firecrawl-page-2-lllmstxt|>\n# B\nbody\n"
        pages = llms_acquire.split_llms_full(text)
        self.assertEqual(len(pages), 2)
        self.assertTrue(all(p["url"] for p in pages))

    def test_strip_index_blockquote(self):
        out = llms_acquire.strip_index_blockquote(
            "> ## Documentation Index\n> Fetch the index at https://example.com/llms.txt\n\nReal text.\n")
        self.assertIn("Real text.", out)
        self.assertNotIn("Documentation Index", out)


class MirrorAnchorTests(unittest.TestCase):
    """A facts file is checked against a mirror file in this package: no outside helper is needed."""

    MIRROR = (
        "==========\nURL: https://example.com/docs/a\n==========\n"
        "# Title\n\n## Real Heading, with punctuation!\n\ntext\n\n"
        "==========\nURL: https://example.com/docs/b\n==========\n## Other\n"
    )

    def test_a_mirror_is_split_into_pages_and_headings_become_anchors(self):
        pages = ldo._parse_mirror(self.MIRROR)
        self.assertEqual([page["url"] for page in pages], ["https://example.com/docs/a", "https://example.com/docs/b"])
        self.assertIsNone(ldo._parse_mirror("# no banner at all\n"))
        self.assertEqual(ldo._slug("Real Heading, with punctuation!"), "real-heading-with-punctuation")

    def test_an_anchor_that_the_mirror_does_not_have_is_unresolved(self):
        with tempfile.TemporaryDirectory() as folder:
            mirror = Path(folder) / "mirror.md"
            mirror.write_text(self.MIRROR, encoding="utf-8")
            heads = ldo._mirror_headings(mirror)
            self.assertEqual(heads["https://example.com/docs/a"], {"#title", "#real-heading-with-punctuation"})
            self.assertFalse(ldo._anchor_unresolved(heads, "https://example.com/docs/a#real-heading-with-punctuation"))
            self.assertTrue(ldo._anchor_unresolved(heads, "https://example.com/docs/a#missing"))
            self.assertFalse(ldo._anchor_unresolved(heads, "https://example.com/docs/unknown#x"))

    def test_the_package_imports_no_module_that_it_does_not_ship(self):
        source = Path(ldo.__file__).read_text(encoding="utf-8")
        for name in ("docset_refine", "docset_indexer", "semantic_ops"):
            self.assertNotIn(name, source)


if __name__ == "__main__":
    unittest.main()
