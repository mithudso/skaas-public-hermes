#!/usr/bin/env python3
"""restart_ollama stops every local `ollama serve` process, so it acts only for an Ollama on this machine."""
import importlib.util
import io
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("concept_abstract", HERE / "concept_abstract.py")
m = importlib.util.module_from_spec(spec)
sys.modules["concept_abstract"] = m
spec.loader.exec_module(m)


class RestartOllama(unittest.TestCase):
    def test_a_loopback_address_is_recognized(self):
        for url in ("http://127.0.0.1:11434", "http://localhost:11434", "http://LOCALHOST", "http://[::1]:11434", "http://127.1.2.3/", "localhost:11434"):
            self.assertTrue(m.is_loopback_url(url), url)

    def test_any_other_address_is_not_loopback(self):
        for url in ("http://ollama.example.com:11434", "http://192.0.2.5:11434", "http://10.0.0.5", "http://localhost.example.com", "http://127.0.0.1.example.com", "http://[2001:db8::1]/", "", "http://"):
            self.assertFalse(m.is_loopback_url(url), url)

    def test_a_remote_address_runs_no_program_and_says_why(self):
        for url in ("http://ollama.example.com:11434", "http://192.0.2.5:11434"):
            # A regressed guard must fail at once: the mocks raise when a program would start, nothing sleeps,
            # and the service never answers, so no loop can run on.
            stop = AssertionError("a program was started for a remote address")
            with mock.patch("subprocess.run", side_effect=stop) as run, mock.patch("subprocess.Popen", side_effect=stop) as popen, \
                    mock.patch.object(m, "ollama_up", return_value=False), mock.patch.object(m.time, "sleep"), redirect_stderr(io.StringIO()) as err:
                self.assertFalse(m.restart_ollama(url, wait=1))
            run.assert_not_called()
            popen.assert_not_called()
            self.assertIn("not a loopback address", err.getvalue())

    def test_a_loopback_address_restarts_the_local_ollama(self):
        done = mock.Mock(returncode=0)
        with mock.patch("subprocess.run", return_value=done) as run, mock.patch.object(m, "ollama_up", return_value=True), mock.patch.object(m.time, "sleep"):
            self.assertTrue(m.restart_ollama("http://127.0.0.1:11434", wait=1))
        self.assertEqual(run.call_args_list[0].args[0], ["pkill", "-f", "ollama serve"])


if __name__ == "__main__":
    unittest.main()
