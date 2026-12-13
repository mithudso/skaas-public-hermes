"""SKaaS for Hermes: hooks that ask the `skaas` command-line tool for skill suggestions and project
context, and hand it the lifecycle events of a session so that it can save the session's record.

Hermes calls `register(ctx)` once. Every hook below does nothing when the tool is missing, slow or
silent, says once in the log why, and never raises: a hook must not fail the turn that it serves.
The skills of this pack and the MCP server entry need no plugin code; see the README.
"""

from __future__ import annotations

import logging
import threading
import time

try:  # Hermes imports this file as a package; a test imports it as a plain module.
    from . import skaas_core as core
except ImportError:  # pragma: no cover
    import skaas_core as core

logger = logging.getLogger(__name__)

#: How many sessions are remembered: their start context and their working directory.
MAX_SESSIONS = 256
#: After a failed start, how long the tool is left alone before the start is tried again.
START_RETRY_SECONDS = 60.0
#: What a Hermes turn is that no person sent: a scheduled job and a background review.
SKIPPED_PLATFORMS = {"cron", "batch", "kanban"}


class Plugin:
    """The state of the hooks of one Hermes process, and the hooks themselves."""

    def __init__(self, ctx, run=None, resolve=None, log=None):
        self.ctx = ctx
        self.run = run or core.run_skaas
        self.resolve = resolve or core.resolve_skaas
        self.log = log or (lambda message: logger.warning("%s", message))
        self.lock = threading.Lock()
        self.said: dict[str, float] = {}
        self.rest_until = 0.0
        # session id -> {"cwd": str, "started": bool, "retry_at": float, "reinject": bool}
        self.sessions: dict[str, dict] = {}

    # --- small helpers -----------------------------------------------------------------------

    def settings(self) -> core.Settings:
        return core.read_settings(self.ctx.get_config)

    def note(self, why: str) -> None:
        """Says a kind of failure, and not again for a while: a broken setup is visible, a busy log is not."""
        now = time.monotonic()
        with self.lock:
            if now - self.said.get(why, -1e9) < core.NOTE_AGAIN_SECONDS:
                return
            self.said[why] = now
        try:
            self.log(f"skaas hook: {why}")
        except Exception:
            pass

    def locate(self, settings: core.Settings) -> str | None:
        program = self.resolve(settings.skaas_path)
        if program is None:
            self.note(core.MISSING_NOTE)
        return program

    def failed(self, result: core.RunResult, waited_for: bool = False) -> bool:
        if result.ok:
            return False
        if waited_for and result.reason == "timeout":
            self.rest_until = time.monotonic() + core.REST_SECONDS
        why = core.FAILURE_NOTES.get(result.reason or "", "a call of the skaas tool failed")
        self.note(f"{why} (exit code {result.code})" if isinstance(result.code, int) else why)
        return True

    def resting(self) -> bool:
        return time.monotonic() < self.rest_until

    def cwd(self) -> str | None:
        try:
            return core.text_of(self.ctx.session_cwd())
        except Exception:
            return None

    def is_helper(self, platform=None, **kwargs) -> bool:
        """A delegated worker, a scheduled job and a forked review get no hooks: the tool records the
        session of a person, and a worker's task is part of that session."""
        if str(platform or "").lower() in SKIPPED_PLATFORMS:
            return True
        try:
            if self.ctx.in_delegated_child():
                return True
        except Exception:
            pass
        return bool(kwargs.get("parent_session_id"))

    def session(self, session_id) -> dict:
        key = core.session_id_of(session_id)
        with self.lock:
            entry = self.sessions.get(key)
            if entry is None:
                entry = {"cwd": None, "started": False, "retry_at": 0.0, "reinject": False}
                self.sessions[key] = entry
                while len(self.sessions) > MAX_SESSIONS:
                    self.sessions.pop(next(iter(self.sessions)))
            return entry

    # --- hooks -------------------------------------------------------------------------------

    def pre_llm_call(self, session_id=None, user_message=None, is_first_turn=False, platform=None, **kwargs):
        """Skill suggestions for the request; project context for it with work hooks on."""
        try:
            return self._pre_llm_call(session_id, user_message, is_first_turn, platform, kwargs)
        except Exception as error:  # the name of the error is enough; its message could quote a request
            self.note(f"an error inside the hook ({type(error).__name__})")
            return None

    def _pre_llm_call(self, session_id, user_message, is_first_turn, platform, kwargs):
        settings = self.settings()
        if not (settings.suggest_skills or settings.work_hooks) or self.is_helper(platform, **kwargs):
            return None
        cwd = self.cwd()
        entry = self.session(session_id)
        if cwd:
            entry["cwd"] = cwd
        if self.resting():
            return None
        program = self.locate(settings)
        if program is None:
            return None
        parts: list[str] = []
        event = core.prompt_event(session_id, cwd, user_message)
        if settings.suggest_skills and event is not None:
            result = self.run(program, core.COMMANDS["suggest"], event, core.TIMEOUTS["suggest"], cwd)
            if not self.failed(result, waited_for=True):
                text = core.additional_context(result.stdout)
                if text:
                    parts.append(text)
        if settings.work_hooks and cwd and not self.resting():
            wanted = (is_first_turn and not entry["started"]) or entry["reinject"]
            if wanted and time.monotonic() >= entry["retry_at"]:
                result = self.run(program, core.COMMANDS["start"], core.start_event(session_id, cwd), core.TIMEOUTS["start"], cwd)
                if self.failed(result, waited_for=True):
                    entry["retry_at"] = time.monotonic() + START_RETRY_SECONDS
                else:
                    entry["started"], entry["reinject"] = True, False
                    text = core.additional_context(result.stdout)
                    if text:
                        parts.append(text)
            if event is not None and not self.resting():
                result = self.run(program, core.COMMANDS["prompt"], {**event, "hook_event_name": "UserPromptSubmit"}, core.TIMEOUTS["prompt"], cwd)
                if not self.failed(result, waited_for=True):
                    text = core.additional_context(result.stdout)
                    if text:
                        parts.append(text)
        if not parts:
            return None
        return {"context": "\n\n".join(core.fence(part) for part in parts)}

    def _record(self, command: str, session_id, reason=None, platform=None, wait=False, **kwargs) -> None:
        """Hands the tool one lifecycle event. A turn is never kept waiting: the call runs in a thread
        of its own. The end of a session is the exception, because the process may exit right after
        it: it waits for the tool, for at most the time limit of that call."""
        settings = self.settings()
        if not settings.work_hooks or self.is_helper(platform, **kwargs):
            return
        entry = self.session(session_id)
        cwd = self.cwd() or entry["cwd"]
        if cwd is None:
            self.note(
                "a session record was skipped: the workspace of the session is not known, because no turn of it "
                "ran since Hermes started"
            )
            return
        program = self.locate(settings)
        if program is None:
            return
        event_name = {"flush": "Stop", "compact": "PreCompact", "end": "SessionEnd"}[command]
        event = core.lifecycle_event(event_name, session_id, cwd, reason)

        def work():
            try:
                self.failed(self.run(program, core.COMMANDS[command], event, core.TIMEOUTS[command], cwd))
            except Exception as error:
                self.note(f"an error inside the hook ({type(error).__name__})")

        thread = threading.Thread(target=work, name=f"skaas-{command}", daemon=True)
        thread.start()
        if wait:
            thread.join(core.TIMEOUTS[command] + 1.0)

    def on_session_end(self, session_id=None, platform=None, **kwargs):
        """The end of one turn (Hermes names it session end): tells the tool, so that the record of the session is flushed."""
        try:
            self._record("flush", session_id, platform=platform, **kwargs)
        except Exception as error:
            self.note(f"an error inside the hook ({type(error).__name__})")

    def post_compaction(self, session_id=None, platform=None, reason=None, **kwargs):
        """A compaction committed: tells the tool, and brings the project context back into the next turn."""
        try:
            entry = self.session(session_id)
            entry["reinject"] = True
            self._record("compact", session_id, reason=reason if isinstance(reason, str) else None, platform=platform, **kwargs)
        except Exception as error:
            self.note(f"an error inside the hook ({type(error).__name__})")

    def on_session_finalize(self, session_id=None, platform=None, **kwargs):
        """A session is torn down (/new, a reset, an exit): tells the tool that it ended."""
        try:
            reason = kwargs.pop("reason", None)
            if session_id:
                self._record("end", session_id, reason=reason if isinstance(reason, str) else None, platform=platform, wait=True, **kwargs)
                with self.lock:
                    self.sessions.pop(core.session_id_of(session_id), None)
        except Exception as error:
            self.note(f"an error inside the hook ({type(error).__name__})")
        return None


def register(ctx):
    """Hermes calls this once. The hooks read their settings on every call, so a change applies at once."""
    plugin = Plugin(ctx)
    ctx.register_hook("pre_llm_call", plugin.pre_llm_call)
    ctx.register_hook("on_session_end", plugin.on_session_end)
    ctx.register_hook("post_compaction", plugin.post_compaction)
    ctx.register_hook("on_session_finalize", plugin.on_session_finalize)
