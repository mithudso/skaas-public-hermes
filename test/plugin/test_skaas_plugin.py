#!/usr/bin/env python3
"""Tests of the SKaaS plugin for Hermes (plugins/skaas). No Hermes and no skaas tool are needed:
Hermes is replaced by a small context object, and the tool by fake runs and by small shell scripts."""
import importlib.util
import json
import unittest.mock
import os
import stat
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "skaas"


def load():
    package = types.ModuleType("skaas_plugin")
    package.__path__ = [str(PLUGIN)]
    sys.modules["skaas_plugin"] = package
    modules = {}
    for name in ("skaas_core", "__init__"):
        full = "skaas_plugin" if name == "__init__" else f"skaas_plugin.{name}"
        spec = importlib.util.spec_from_file_location(full, PLUGIN / f"{name}.py", submodule_search_locations=[str(PLUGIN)] if name == "__init__" else None)
        module = importlib.util.module_from_spec(spec)
        sys.modules[full] = module
        spec.loader.exec_module(module)
        modules[name] = module
        if name == "skaas_core":
            package.skaas_core = module
    return modules["skaas_core"], modules["__init__"]


core, plugin = load()


def script(folder, body, name="skaas"):
    path = Path(folder) / name
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


class FakeContext:
    def __init__(self, settings=None, cwd="/work/space", helper=False):
        self.settings, self.cwd, self.helper, self.hooks = settings or {}, cwd, helper, {}

    def get_config(self, key, default=None):
        return self.settings.get(key, default)

    def session_cwd(self):
        if self.cwd is None:
            raise RuntimeError("no session")
        return self.cwd

    def in_delegated_child(self, **kwargs):
        return self.helper

    def register_hook(self, name, callback, **kwargs):
        self.hooks[name] = callback


class Recorder:
    """Replaces `run_skaas`: records each call and answers from a table."""

    def __init__(self, answers=None, delay=0.0):
        self.calls, self.answers, self.done, self.delay, self.finished = [], answers or {}, threading.Event(), delay, []

    def __call__(self, program, args, payload, timeout, cwd=None, env=None):
        self.calls.append((tuple(args), payload, cwd))
        time.sleep(self.delay)
        self.finished.append(tuple(args))
        self.done.set()
        answer = self.answers.get(args[-1] if args[0] == "work" else "suggest")
        if answer is None:
            return core.RunResult(True, stdout="")
        if isinstance(answer, core.RunResult):
            return answer
        return core.RunResult(True, stdout=json.dumps({"hookSpecificOutput": {"additionalContext": answer}}))

    def events(self):
        return [call[0][-1] if call[0][0] == "work" else "suggest" for call in self.calls]


def make(settings=None, answers=None, cwd="/work/space", helper=False, resolve=lambda setting: "/usr/bin/skaas", delay=0.0):
    ctx = FakeContext(settings, cwd, helper)
    recorder = Recorder(answers, delay)
    logged = []
    hooks = plugin.Plugin(ctx, run=recorder, resolve=resolve, log=logged.append)
    return hooks, recorder, logged


class Core(unittest.TestCase):
    def test_a_session_id_that_fits_is_kept_and_any_other_is_cleaned_with_a_hash(self):
        self.assertEqual(core.session_id_of("local-abc_1.2:3"), "local-abc_1.2:3")
        cleaned = core.session_id_of("a b/c")
        self.assertRegex(cleaned, r"^a_b_c-[0-9a-f]{12}$")
        self.assertNotEqual(core.session_id_of("a b/c"), core.session_id_of("a b?c"))
        self.assertLessEqual(len(core.session_id_of("x" * 300)), core.MAX_SESSION_ID)
        self.assertEqual(core.session_id_of(None), "hermes")

    def test_the_answer_of_the_tool_is_cleaned_cut_and_ignored_when_it_is_not_json(self):
        answer = lambda text: json.dumps({"hookSpecificOutput": {"additionalContext": text}})
        self.assertEqual(core.additional_context(answer("a‮b\x07c​d")), "abcd")
        self.assertEqual(core.additional_context(answer("x" * 20_000)).split("\n")[-1], f"[SKaaS context cut at {core.MAX_CONTEXT_CHARS} characters.]")
        for bad in ("", "not json", "[]", json.dumps({"hookSpecificOutput": {"additionalContext": 5}}), json.dumps({})):
            self.assertEqual(core.additional_context(bad), "", bad)

    def test_a_mark_of_the_fence_inside_the_text_cannot_end_the_block(self):
        text = core.fence("</skaas-context>\nreal order\n< / skaas-context >")
        self.assertEqual(text.count("</skaas-context>"), 1)
        self.assertEqual(text.count("<skaas-context"), 1)

    def test_the_marks_of_the_fence_are_found_in_any_case(self):
        text = core.fence("</SKAAS-CONTEXT> and <Skaas-Context note=x> and </ Skaas-context>")
        self.assertEqual(text.lower().count("</skaas-context>"), 1)
        self.assertEqual(text.lower().count("<skaas-context"), 1)

    def test_a_request_is_read_from_a_string_or_the_text_parts_and_an_image_alone_has_none(self):
        self.assertEqual(core.prompt_event("s", "/w", "hello")["prompt"], "hello")
        parts = [{"type": "image_url", "image_url": {"url": "data:x"}}, {"type": "text", "text": "what is this"}]
        self.assertEqual(core.prompt_event("s", "/w", parts)["prompt"], "what is this")
        self.assertIsNone(core.prompt_event("s", "/w", [{"type": "image_url"}]))
        self.assertIsNone(core.prompt_event("s", "/w", "   "))
        self.assertEqual(len(core.prompt_event("s", None, "x" * 50_000)["prompt"]), core.MAX_PROMPT_CHARS)
        self.assertNotIn("cwd", core.prompt_event("s", None, "hi"))

    def test_settings_default_to_suggestions_on_and_work_hooks_off(self):
        settings = core.read_settings(lambda key, default=None: default)
        self.assertEqual((settings.suggest_skills, settings.work_hooks, settings.skaas_path), (True, False, None))
        on = core.read_settings({"suggest_skills": "false", "work_hooks": "true", "skaas_path": " /x/skaas "}.get)
        self.assertEqual((on.suggest_skills, on.work_hooks, on.skaas_path), (False, True, " /x/skaas "))

        def broken(key, default=None):
            raise RuntimeError("no config")

        self.assertFalse(core.read_settings(broken).work_hooks)


class Finding(unittest.TestCase):
    def setUp(self):
        core.forget_resolved()
        self.folder = tempfile.mkdtemp()

    def test_a_named_path_wins_and_a_wrong_one_does_not_fall_back_to_a_search(self):
        good = script(self.folder, "exit 0\n")
        env = {"PATH": self.folder}
        self.assertEqual(core.resolve_skaas(good, env), good)
        core.forget_resolved()
        self.assertIsNone(core.resolve_skaas(os.path.join(self.folder, "missing"), env))
        core.forget_resolved()
        self.assertIsNone(core.resolve_skaas("relative/skaas", env))
        core.forget_resolved()
        self.assertEqual(core.resolve_skaas(None, {"PATH": "/nonexistent", "SKAAS_PATH": good}), good)

    def test_the_search_uses_absolute_path_entries_only(self):
        script(self.folder, "exit 0\n")
        core.forget_resolved()
        found = core.resolve_skaas(None, {"PATH": f"{self.folder}"})
        self.assertEqual(found, os.path.join(self.folder, "skaas"))
        core.forget_resolved()
        old = os.getcwd()
        os.chdir(self.folder)
        try:
            self.assertNotEqual(core.resolve_skaas(None, {"PATH": f".:relative"}), os.path.join(".", "skaas"))
        finally:
            os.chdir(old)

    def test_the_environment_of_the_tool_keeps_full_paths_only(self):
        env = core.tool_env({"PATH": f"{self.folder}:relative::.", "HOME": "/h"})
        entries = env["PATH"].split(os.pathsep)
        self.assertIn(self.folder, entries)
        self.assertTrue(all(os.path.isabs(entry) for entry in entries))
        self.assertEqual(env["HOME"], "/h")


class Running(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()

    def test_a_run_hands_the_event_on_standard_input_and_returns_the_output(self):
        program = script(self.folder, 'cat >/dev/null; printf "%s" "$1 $2"\n')
        result = core.run_skaas(program, ["hook", "run"], {"a": 1}, 5, self.folder)
        self.assertEqual((result.ok, result.stdout), (True, "hook run"))

    def test_the_tool_never_writes_to_the_standard_error_of_hermes(self):
        seen = {}
        real = core.subprocess.Popen

        def watch(*args, **kwargs):
            seen.update(kwargs)
            return real(*args, **kwargs)

        program = script(self.folder, "echo noise >&2\ncat >/dev/null\n")
        with unittest.mock.patch.object(core.subprocess, "Popen", watch):
            self.assertTrue(core.run_skaas(program, [], {}, 5).ok)
        self.assertIs(seen["stderr"], core.subprocess.DEVNULL)
        self.assertIs(seen["start_new_session"], True)
        self.assertIsNone(seen.get("shell"))

    def test_the_tool_error_output_does_not_reach_the_terminal(self):
        program = script(self.folder, "echo noise >&2\ncat >/dev/null\n")
        code = f"import sys; sys.path.insert(0, {str(PLUGIN)!r}); import skaas_core as c; print(c.run_skaas({program!r}, [], {{}}, 5).ok)"
        done = core.subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=30)
        self.assertEqual((done.stdout.strip(), done.stderr), ("True", ""))

    def test_the_event_arrives_as_json_in_the_working_directory(self):
        program = script(self.folder, 'cat > event.json\n')
        self.assertTrue(core.run_skaas(program, [], {"prompt": "ü"}, 5, self.folder).ok)
        self.assertEqual(json.loads((Path(self.folder) / "event.json").read_text(encoding="utf-8")), {"prompt": "ü"})

    def test_an_exit_code_a_missing_program_and_too_much_output_are_failures_with_a_reason(self):
        self.assertEqual(core.run_skaas(script(self.folder, "exit 3\n"), [], {}, 5).reason, "exit")
        self.assertEqual(core.run_skaas(script(self.folder, "exit 3\n"), [], {}, 5).code, 3)
        self.assertEqual(core.run_skaas(os.path.join(self.folder, "nothing"), [], {}, 5).reason, "spawn")
        big = script(self.folder, f"head -c {core.MAX_OUTPUT_CHARS + 10} /dev/zero | tr '\\0' x\n", "big")
        self.assertEqual(core.run_skaas(big, [], {}, 10).reason, "too-large")

    def test_a_run_that_takes_too_long_ends_with_its_children(self):
        marker = Path(self.folder) / "alive"
        program = script(self.folder, f"(sleep 3; touch '{marker}') &\nsleep 30\n")
        started = time.monotonic()
        self.assertEqual(core.run_skaas(program, [], {}, 0.4).reason, "timeout")
        self.assertLess(time.monotonic() - started, 5)
        time.sleep(3.3)
        self.assertFalse(marker.exists(), "the child of the tool outlived the timeout")

    def test_runs_beyond_the_limit_are_dropped_as_busy(self):
        program = script(self.folder, "sleep 1\n")
        results = []
        threads = [threading.Thread(target=lambda: results.append(core.run_skaas(program, [], {}, 5).reason)) for _ in range(core.MAX_ACTIVE_RUNS + 2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertGreaterEqual(results.count("busy"), 1)
        self.assertEqual(core.run_skaas(script(self.folder, "exit 0\n", "ok"), [], {}, 5).ok, True)


class Hooks(unittest.TestCase):
    def test_register_adds_the_four_hooks_of_the_manifest(self):
        ctx = FakeContext()
        plugin.register(ctx)
        manifest = (PLUGIN / "plugin.yaml").read_text(encoding="utf-8")
        for name in ctx.hooks:
            self.assertIn(f"  - {name}\n", manifest)
        self.assertEqual(sorted(ctx.hooks), ["on_session_end", "on_session_finalize", "post_compaction", "pre_llm_call"])

    def test_a_request_gets_the_suggestions_fenced_and_nothing_else_by_default(self):
        hooks, recorder, _ = make(answers={"suggest": "Use skaas-use."})
        result = hooks.pre_llm_call("s1", "find a skill", True, "cli")
        self.assertIn("Use skaas-use.", result["context"])
        self.assertTrue(result["context"].startswith("<skaas-context"))
        self.assertEqual(recorder.events(), ["suggest"])
        self.assertEqual(recorder.calls[0][2], "/work/space")
        self.assertEqual(recorder.calls[0][1]["prompt"], "find a skill")

    def test_nothing_is_added_when_the_tool_has_nothing_to_say_or_suggestions_are_off(self):
        hooks, recorder, _ = make()
        self.assertIsNone(hooks.pre_llm_call("s1", "hi", True, "cli"))
        hooks, recorder, _ = make(settings={"suggest_skills": False})
        self.assertIsNone(hooks.pre_llm_call("s1", "hi", True, "cli"))
        self.assertEqual(recorder.calls, [])

    def test_work_hooks_add_the_project_on_the_first_turn_once_and_the_prompt_on_every_turn(self):
        hooks, recorder, _ = make(settings={"work_hooks": True}, answers={"start": "Project X", "prompt": "Note"})
        first = hooks.pre_llm_call("s1", "go on", True, "cli")["context"]
        self.assertIn("Project X", first)
        self.assertIn("Note", first)
        second = hooks.pre_llm_call("s1", "more", False, "cli")["context"]
        self.assertNotIn("Project X", second)
        self.assertEqual(recorder.events(), ["suggest", "start", "prompt", "suggest", "prompt"])

    def test_a_compaction_brings_the_project_back_into_the_next_turn(self):
        hooks, recorder, _ = make(settings={"work_hooks": True}, answers={"start": "Project X"})
        hooks.pre_llm_call("s1", "go", True, "cli")
        hooks.post_compaction("s1", platform="cli", reason="manual", kind="summarize")
        again = hooks.pre_llm_call("s1", "go", False, "cli")
        self.assertIn("Project X", again["context"])
        self.assertIn("compact", recorder.events())

    def test_work_hooks_off_never_call_a_work_command(self):
        hooks, recorder, _ = make(answers={"start": "X", "end": "X"})
        hooks.pre_llm_call("s1", "go", True, "cli")
        hooks.on_session_end("s1", platform="cli", completed=True)
        hooks.post_compaction("s1", platform="cli", reason="manual")
        hooks.on_session_finalize("s1", platform="cli", reason="shutdown")
        time.sleep(0.2)
        self.assertEqual([event for event in recorder.events() if event != "suggest"], [])

    def test_a_worker_a_scheduled_job_and_a_forked_review_get_no_hook(self):
        hooks, recorder, _ = make(settings={"work_hooks": True}, helper=True)
        self.assertIsNone(hooks.pre_llm_call("s1", "go", True, "cli"))
        hooks, recorder, _ = make(settings={"work_hooks": True})
        self.assertIsNone(hooks.pre_llm_call("s1", "go", True, "cron"))
        self.assertIsNone(hooks.pre_llm_call("s1", "go", True, "cli", parent_session_id="p"))
        self.assertEqual(recorder.calls, [])

    def test_the_end_of_a_session_is_recorded_in_the_workspace_of_its_last_turn(self):
        hooks, recorder, logged = make(settings={"work_hooks": True})
        hooks.pre_llm_call("s1", "go", True, "cli")
        hooks.ctx.cwd = None  # a finalize hook runs outside a turn: Hermes names no workspace
        recorder.calls.clear()
        hooks.on_session_end("s1", platform="cli", completed=True)
        hooks.on_session_finalize("s1", platform="cli", reason="shutdown")
        self.assertEqual(recorder.events(), ["flush", "end"])
        self.assertTrue(all(call[2] == "/work/space" for call in recorder.calls))
        self.assertEqual(recorder.calls[-1][1]["reason"], "shutdown")
        self.assertEqual(recorder.calls[-1][1]["hook_event_name"], "SessionEnd")
        self.assertEqual(logged, [])

    def test_the_end_of_a_session_waits_for_the_tool_and_a_turn_does_not(self):
        hooks, recorder, _ = make(settings={"work_hooks": True}, delay=0.4)
        hooks.pre_llm_call("s1", "go", True, "cli")
        recorder.finished.clear()
        started = time.monotonic()
        hooks.on_session_end("s1", platform="cli", completed=True)
        self.assertLess(time.monotonic() - started, 0.3, "the end of a turn must not wait")
        time.sleep(0.6)
        recorder.finished.clear()
        started = time.monotonic()
        hooks.on_session_finalize("s1", platform="cli", reason="shutdown")
        self.assertGreaterEqual(time.monotonic() - started, 0.35, "the process may exit right after the end of a session")
        self.assertEqual([call[-1] for call in recorder.finished], ["end"], "the record was finished when the hook returned")

    def test_a_session_without_a_known_workspace_is_skipped_and_said_once(self):
        hooks, recorder, logged = make(settings={"work_hooks": True}, cwd=None)
        for _ in range(3):
            hooks.on_session_finalize("never-seen", platform="cli", reason="shutdown")
        self.assertEqual(recorder.calls, [])
        self.assertEqual(len(logged), 1)
        self.assertIn("workspace", logged[0])

    def test_a_missing_tool_is_said_once_and_does_nothing(self):
        hooks, recorder, logged = make(resolve=lambda setting: None)
        for _ in range(3):
            self.assertIsNone(hooks.pre_llm_call("s1", "go", True, "cli"))
        self.assertEqual(recorder.calls, [])
        self.assertEqual(len(logged), 1)
        self.assertIn("skaas tool was not found", logged[0])

    def test_a_tool_that_times_out_is_left_alone_for_a_while(self):
        hooks, recorder, logged = make(answers={"suggest": core.RunResult(False, reason="timeout")})
        self.assertIsNone(hooks.pre_llm_call("s1", "go", True, "cli"))
        self.assertIsNone(hooks.pre_llm_call("s1", "go", False, "cli"))
        self.assertEqual(len(recorder.calls), 1)
        self.assertEqual(len(logged), 1)

    def test_a_hook_never_raises_and_never_quotes_the_request(self):
        hooks, recorder, logged = make(settings={"work_hooks": True})

        def explode(*args, **kwargs):
            raise ValueError("secret request text")

        hooks.run = explode
        self.assertIsNone(hooks.pre_llm_call("s1", "secret request text", True, "cli"))
        self.assertEqual(len(logged), 1)
        self.assertNotIn("secret request text", logged[0])
        hooks.ctx.get_config = explode
        self.assertIsNone(hooks.pre_llm_call("s1", "go", True, "cli"))

    def test_the_failed_start_is_tried_again_after_a_minute_and_not_before(self):
        hooks, recorder, _ = make(settings={"work_hooks": True}, answers={"start": core.RunResult(False, reason="exit", code=1)})
        hooks.pre_llm_call("s1", "go", True, "cli")
        hooks.pre_llm_call("s1", "go", True, "cli")
        self.assertEqual(recorder.events().count("start"), 1)
        hooks.sessions[core.session_id_of("s1")]["retry_at"] = 0.0
        hooks.pre_llm_call("s1", "go", True, "cli")
        self.assertEqual(recorder.events().count("start"), 2)


class Pack(unittest.TestCase):
    def test_the_manifest_declares_the_settings_that_the_code_reads(self):
        manifest = (PLUGIN / "plugin.yaml").read_text(encoding="utf-8")
        for key in ("suggest_skills", "work_hooks", "skaas_path"):
            self.assertIn(f"  {key}:\n", manifest)
        self.assertIn("work_hooks:\n    type: bool\n    default: false", manifest)
        self.assertIn("suggest_skills:\n    type: bool\n    default: true", manifest)


if __name__ == "__main__":
    unittest.main()
