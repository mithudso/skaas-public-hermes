#!/usr/bin/env python3
"""A plan from llms_probe.py, run by hermes_page.save_plan, is judged by llms_probe.py judge."""
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


probe = load("llms_probe")
page = load("hermes_page")

LLMS = "# Example\n\n> Docs.\n\n- [Guide](https://example.com/guide): start here\n- [API](https://example.com/api): reference\n"


class SavedPlan(unittest.TestCase):
    def test_a_found_file_a_missing_file_and_a_failure_are_judged_as_what_they_are(self):
        with tempfile.TemporaryDirectory() as folder:
            out = f"{folder}/probe"
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(probe.main(["plan", out, "docs.example.com", "docs.example.org"]), 0)

            def fetch(address, char_limit):
                if address == "https://docs.example.com/llms.txt":
                    return {"results": [{"url": address, "title": "", "content": LLMS, "error": None}]}
                if address.startswith("https://docs.example.org/"):
                    raise RuntimeError("connection reset")
                return {"results": [{"url": address, "title": "", "content": "", "error": f"404 Not Found: {address}"}]}

            lines = page.save_plan(f"{out}/plan.json", fetch).splitlines()
            self.assertTrue(lines)
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                probe.main(["judge", out, "--json"])
            report = {item["target"]: item["result"] for item in json.loads(buffer.getvalue())}
            self.assertEqual(report["docs.example.com"], "FOUND")
            self.assertEqual(report["docs.example.org"], "INCONCLUSIVE")


if __name__ == "__main__":
    unittest.main()
