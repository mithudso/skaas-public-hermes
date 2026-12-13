"""Tests for tool_bootstrap.py (pass M5 template). Run from this directory:
python3 -m unittest test_tool_bootstrap. Nothing here touches the network or a real venv.
"""
import contextlib
import io
import os
import unittest
from unittest import mock

import tool_bootstrap as B


def preflight_error(**kwargs):
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        try:
            B.preflight(**kwargs)
        except SystemExit as exc:
            return exc.code, err.getvalue()
    return None, err.getvalue()


class Preflight(unittest.TestCase):
    def test_nothing_missing_returns_quietly(self):
        self.assertEqual(preflight_error(modules=["json"], executables=["sh"]), (None, ""))

    def test_missing_module_exits_3_and_names_the_fix(self):
        code, text = preflight_error(modules=["no_such_module_for_cdo_test"])
        self.assertEqual(code, 3)
        self.assertIn("no_such_module_for_cdo_test", text)
        self.assertIn("pip install no_such_module_for_cdo_test", text)

    def test_custom_fix_hint_replaces_the_default(self):
        code, text = preflight_error(modules=["no_such_module_for_cdo_test"], fix_hint="uv sync")
        self.assertEqual(code, 3)
        self.assertIn("fix: uv sync", text)

    def test_missing_program_names_the_install_command(self):
        code, text = preflight_error(executables=["no-such-program-for-cdo-test"])
        self.assertEqual(code, 3)
        self.assertIn("brew install no-such-program-for-cdo-test", text)

    def test_unreachable_service_is_reported_by_name_and_url(self):
        with mock.patch.object(B, "_tcp_json", side_effect=OSError("down")):
            code, text = preflight_error(services=[("ollama", "http://127.0.0.1:1/api/tags")])
        self.assertEqual(code, 3)
        self.assertIn("service 'ollama' not reachable at http://127.0.0.1:1/api/tags", text)

    def test_unpulled_model_gets_a_pull_command_and_pulled_one_passes(self):
        tags = {"models": [{"name": "mxbai-embed-large:latest"}]}
        with mock.patch.object(B, "_tcp_json", return_value=tags):
            self.assertEqual(preflight_error(ollama_models=["mxbai-embed-large"]), (None, ""))
            code, text = preflight_error(ollama_models=["other-model:7b"])
        self.assertEqual(code, 3)
        self.assertIn("ollama pull other-model:7b", text)

    def test_ollama_not_running_is_not_reported_as_a_missing_model(self):
        with mock.patch.object(B, "_tcp_json", side_effect=OSError("down")):
            self.assertEqual(preflight_error(ollama_models=["any-model"]), (None, ""))

    def test_every_problem_is_listed_in_one_run(self):
        code, text = preflight_error(modules=["no_such_module_for_cdo_test"],
                                     executables=["no-such-program-for-cdo-test"])
        self.assertEqual(code, 3)
        self.assertEqual(text.count("\n  - "), 2)


class EnsureVenv(unittest.TestCase):
    def test_opt_out_returns_without_exec(self):
        with mock.patch.dict(os.environ, {"TOOL_NO_VENV": "1"}), \
                mock.patch.object(B, "_in_venv", return_value=False), \
                mock.patch.object(B.os, "execv") as execv:
            B.ensure_venv(requirements=["anything"])
        execv.assert_not_called()

    def test_already_inside_a_venv_returns_without_exec(self):
        with mock.patch.object(B, "_in_venv", return_value=True), \
                mock.patch.object(B.os, "execv") as execv:
            B.ensure_venv(requirements=["anything"])
        execv.assert_not_called()


if __name__ == "__main__":
    unittest.main()
