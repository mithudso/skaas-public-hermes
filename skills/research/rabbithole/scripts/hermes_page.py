#!/usr/bin/env python3
"""Saves web pages as page documents, the files that `dr_gate.py source add --fetch FILE` pins.

Hermes fetches a page with its `web_extract` tool. A tool result enters the model's context, and a
model that copies a page into a file by hand can change it. So the page is saved by a script: run
this module inside the `execute_code` tool, which can call `web_extract` and whose own output is the
only text that returns to the model.

    import sys
    sys.path.insert(0, "<skill dir>/scripts")
    from hermes_page import save_listed
    print(save_listed("research/<slug>/fetch/pages-<concept>.json"))

The list file is JSON, written with the `write_file` tool: [{"url": "https://example.com/spec",
"out": "research/<slug>/fetch/<concept>-1.json"}]. Addresses come from search results and pages, so
they never go into the code of the call: a quote inside one would end a string and run what follows.

Each call writes one JSON file: {"ok": true, "outputs": [{"result": {"text": ..., "url": ...}}]}.
`web_extract` cuts a long page to a head and a tail and saves the whole text in its cache. This
module reads that whole text when it can. When it cannot, the document says "truncated": the gate
then treats the source as incomplete.

The module makes no network request of its own: `web_extract` does, through Hermes. It starts no
program. Python 3.9 or later, standard library only.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

#: What `web_extract` puts between the head and the tail of a page that it cut.
CUT_MARK = "[... middle omitted"
#: The line of the footer that names the file with the whole text.
SAVED_RE = re.compile(r"^Full text saved to: (.+?)\s*$", re.MULTILINE)
#: The most characters of one page that `web_extract` is asked to return in the call itself.
DEFAULT_CHAR_LIMIT = 500_000
#: The most pages that one call may fetch. Hermes ends an `execute_code` run after 50 tool calls
#: (DEFAULT_MAX_TOOL_CALLS in tools/code_execution_tool.py), so a longer list is cut into calls.
MAX_LISTED = 40
#: Hermes stores at most this many characters of a page (`MAX_STORED_TEXT_CHARS` in
#: tools/web_tools_truncate.py) and adds a note when it cuts. A stored file this long may be cut: it is not whole.
HERMES_STORE_CAP = 2_000_000
#: The most characters read back from the cache file of a cut page.
MAX_SAVED_CHARS = HERMES_STORE_CAP
#: The most bytes of that file: Hermes stores at most 2,000,000 characters of a page and a short note.
MAX_SAVED_BYTES = 8_000_000
#: The name that Hermes gives the cache file of a page: the host of the address, a hash, `.md`
#: (`_store_full_text` in tools/web_tools_truncate.py of Hermes).
SAVED_NAME_RE = re.compile(r"[A-Za-z0-9._-]{1,60}-[0-9a-f]{10}\.md")


def _web_extract(address: str, char_limit: int):
    """Asks Hermes for a page. `hermes_tools` exists only inside `execute_code`."""
    from hermes_tools import web_extract  # type: ignore[import-not-found]

    return web_extract([address], char_limit=char_limit)


def _entry(response) -> dict:
    """The first result of a `web_extract` response, or a dict that carries the error."""
    if isinstance(response, str):
        try:
            response = json.loads(response)
        except ValueError:
            return {"error": "web_extract returned text that is not JSON"}
    if not isinstance(response, dict):
        return {"error": "web_extract returned no result"}
    results = response.get("results")
    if isinstance(results, list) and results and isinstance(results[0], dict):
        return results[0]
    return {"error": str(response.get("error") or "web_extract returned no result")[:300]}


def cache_dirs() -> list[Path]:
    """The folders in which Hermes saves the whole text of a cut page: `cache/web` of the Hermes home
    (`web_cache` in an old home). `execute_code` hands its child `HERMES_HOME`."""
    home = Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes").expanduser()
    return [home / "cache" / "web", home / "web_cache"]


def host_slug(address: str) -> str:
    """The host part of the cache file name, as Hermes writes it (`_host_slug`)."""
    host = (urlsplit(address).hostname or "page").replace(":", "_")
    return re.sub(r"[^A-Za-z0-9._-]", "-", host)[:60].strip("-") or "page"


def _read_saved(path_text: str, address: str, folders=None, url=None):
    """The bytes of the file that `web_extract` saved for this page, or None. A page can print any footer,
    so the name in the footer is trusted only when it is a file that Hermes could have written for this
    address: an absolute path in a cache folder of Hermes, named as Hermes names it for the host of the
    address, opened without following a link, a regular file with one name (no hard link) that this user
    owns. The checks run on the open descriptor, so a file cannot be swapped between the check and the
    read. The read is capped, so a file over the size cap is refused after at most MAX_SAVED_BYTES bytes."""
    try:
        path = Path(path_text)
        if not path.is_absolute() or not SAVED_NAME_RE.fullmatch(path.name):
            return None
        if not path.name.startswith(host_slug(address) + "-"):
            return None
        # Hermes names the file `<host>-<first 10 hex digits of sha256 of the result URL>.md`
        # (`_store_full_text` in tools/web_tools_truncate.py), so a page cannot point at the file of another URL.
        if not path.name.endswith("-" + hashlib.sha256((url or address).encode("utf-8")).hexdigest()[:10] + ".md"):
            return None
        allowed = [Path(os.path.realpath(folder)) for folder in (cache_dirs() if folders is None else folders)]
        if Path(os.path.realpath(path.parent)) not in allowed:
            return None
        # O_NONBLOCK: opening a FIFO that a page named like a cache file must not wait for a writer.
        flags = os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
        descriptor = os.open(path, flags)
    except (OSError, ValueError):
        return None
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            return None
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            return None
        with os.fdopen(descriptor, "rb", closefd=False) as handle:
            return handle.read(MAX_SAVED_BYTES + 1)
    except (OSError, ValueError):
        return None
    finally:
        os.close(descriptor)


def _shown_parts(content: str):
    """The head and the tail that a cut response carries around the mark, or None."""
    mark = content.find(CUT_MARK)
    if mark < 0:
        return None
    head = content[:mark].rstrip("\n")
    rest = content[mark:]
    rest = rest[rest.find("]") + 1 :] if "]" in rest else ""
    end = re.search(r"\n+[^\n]*\[TRUNCATED\]|\nFull text saved to:", rest)
    tail = (rest[: end.start()] if end else rest).strip("\n")
    return (head, tail) if head.strip() and tail.strip() else None


def _whole_text(content: str, address: str, folders=None, url=None):
    """The text of a cut page, read from the file that `web_extract` saved, or None.

    A file that passes the checks of `_read_saved` can still be another page of the same host, so the
    text must also start with the head and end with the tail that the response itself carries, and be
    longer than the response. A text that is HERMES_STORE_CAP characters or more may have been cut."""
    found = SAVED_RE.search(content)
    shown = _shown_parts(content)
    if found is None or shown is None:
        return None
    raw = _read_saved(found.group(1), address, folders, url)
    if raw is None or len(raw) > MAX_SAVED_BYTES:
        return None
    try:
        text = raw.decode("utf-8")
    except ValueError:
        return None
    head, tail = shown
    if not text.strip() or len(text) >= MAX_SAVED_CHARS or CUT_MARK in text:
        return None
    if not text.startswith(head) or not text.rstrip().endswith(tail.rstrip()) or len(text) <= len(head) + len(tail):
        return None
    return text


def page_document(address: str, response, folders=None) -> dict:
    """The page document for a `web_extract` response, or {"ok": False, "error": ...}."""
    entry = _entry(response)
    content = entry.get("content")
    if not isinstance(content, str) or not content.strip():
        return {"ok": False, "error": str(entry.get("error") or "the page has no text")[:300]}
    final = entry.get("url") if isinstance(entry.get("url"), str) and entry.get("url") else address
    truncated = CUT_MARK in content
    if truncated:
        whole = _whole_text(content, address, folders, final)
        if whole is not None:
            content, truncated = whole, False
    title = entry.get("title") if isinstance(entry.get("title"), str) else ""
    return {
        "ok": True,
        "outputs": [
            {
                "result": {
                    "text": content,
                    "url": address,
                    "finalUrl": final,
                    "title": title[:200],
                    "extractor": "hermes-web_extract",
                    "fetchedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "truncated": truncated,
                }
            }
        ],
    }


#: An error text that carries an HTTP status of "no such page". `web_extract` reports no status of its
#: own, so this reads the shapes that a backend puts into its error text: `HTTP 404`, `404 Not Found`,
#: `410 Gone`, `status: 404`. The words "not found" alone say nothing: "API key not found" is a
#: backend that is not configured, and that is an inconclusive check, not a definite no.
MISSING_RE = re.compile(
    r"\bHTTP[/ \d.]*\s(?:404|410)\b|\b(?:404\s+Not\s+Found|410\s+Gone)\b|[\"']?status(?:_code)?[\"']?\s*[:=]\s*(?:404|410)\b",
    re.IGNORECASE,
)


_URL_IN_ERROR_RE = re.compile(r"https?://[^\s'\"<>]+")


def _status_is_for(error: str, address: str) -> bool:
    """A status in an error text counts only when it describes the page that was asked for. The address that
    the status is about is the first address after it (`HTTP 404: <address>`, `404 Not Found (GET <address>)`)
    or, when none follows, the last one before it (`<address> returned HTTP 404`). A mention of the page
    elsewhere in the text does not count (`404 Not Found (POST <api address>) while reading <address>` is a
    failure of the API), and a text that names no address at all is inconclusive."""
    wanted = address.rstrip("/")
    for found in MISSING_RE.finditer(error):
        after = _URL_IN_ERROR_RE.search(error, found.end())
        if after is not None:
            target = after
        else:
            before = list(_URL_IN_ERROR_RE.finditer(error, 0, found.start()))
            if not before:
                continue
            target = before[-1]
        if target.group(0).rstrip(".,;:)]'\"").rstrip("/") == wanted:
            return True
    return False


def probe_document(address: str, response) -> dict | None:
    """The page document of one llms.txt probe, with the status that `llms_probe.py judge` reads.

    A page with text is status 200. An error that says "404", "410" or "not found" is status 404.
    Any other failure returns None: the probe then judges that check INCONCLUSIVE, which is true.
    """
    document = page_document(address, response)
    if document["ok"]:
        document["outputs"][0]["result"]["status"] = 200
        return document
    if MISSING_RE.search(document["error"]) and _status_is_for(document["error"], address):
        return {"ok": True, "outputs": [{"result": {"text": "", "url": address, "status": 404}}]}
    return None


def save_plan(plan_path: str, fetch=None, char_limit: int = DEFAULT_CHAR_LIMIT, start: int = 0) -> str:
    """Runs the checks of an `llms_probe.py plan` file and saves each as `<n>.json` beside the plan.

    One call runs at most MAX_LISTED checks, from entry number `start` on, because Hermes ends an
    `execute_code` run after 50 tool calls. The last line says `{"done": true}` or `{"next": N}`: call
    again with `start=N` until it says done. A failure that is not a definite "not found" leaves no
    `<n>.json` and a one-line `<n>.err`.
    """
    plan = Path(plan_path).expanduser()
    try:
        entries = json.loads(plan.read_text(encoding="utf-8"))["entries"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        return json.dumps({"ok": False, "error": f"cannot read the plan {plan_path}: {type(error).__name__}"})
    if not isinstance(entries, list) or not entries or not isinstance(start, int) or isinstance(start, bool) or not 0 <= start < len(entries):
        return json.dumps({"ok": False, "error": f"the plan holds no entries, or start is not a number from 0 to {max(len(entries) - 1, 0) if isinstance(entries, list) else 0}"})
    lines = []
    for entry in entries[start : start + MAX_LISTED]:
        address = entry.get("url") if isinstance(entry, dict) else None
        number = entry.get("n") if isinstance(entry, dict) else None
        if not isinstance(number, int) or not isinstance(address, str) or not re.fullmatch(r"https?://[^\s'\"<>]+", address):
            lines.append(json.dumps({"ok": False, "error": "a plan entry has no number or no address"}))
            continue
        try:
            response = (fetch or _web_extract)(address, char_limit)
        except Exception as error:
            response = {"error": f"{type(error).__name__}: {str(error)[:150]}"}
        document = probe_document(address, response)
        if document is None:
            reason = (str(page_document(address, response).get("error", "")).splitlines() or ["failed"])[0]
            _write_atomic(plan.parent / f"{number}.err", reason[:200] + "\n")
            lines.append(json.dumps({"ok": False, "n": number, "url": address, "error": "inconclusive"}))
            continue
        _write_atomic(plan.parent / f"{number}.json", json.dumps(document, ensure_ascii=False) + "\n")
        lines.append(json.dumps({"ok": True, "n": number, "url": address, "status": document["outputs"][0]["result"]["status"]}))
    end = start + MAX_LISTED
    lines.append(json.dumps({"next": end} if end < len(entries) else {"done": True, "entries": len(entries)}))
    return "\n".join(lines)


def _write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=str(path.parent), prefix=".page-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.replace(name, path)
    except BaseException:
        try:
            os.unlink(name)
        except OSError:
            pass
        raise


def save_page(address: str, out: str, fetch=None, char_limit: int = DEFAULT_CHAR_LIMIT) -> dict:
    """Fetches one page and writes its page document to `out`. Returns what happened, as a dict.

    The result holds `ok`, `out` (the absolute path), `chars`, `complete` and `error`. It never holds
    the page text, so printing it costs the model's context almost nothing.
    """
    if not isinstance(address, str) or not re.fullmatch(r"https?://[^\s'\"<>]+", address):
        return {"ok": False, "url": str(address)[:200], "error": "the address must be an http or https address"}
    try:
        response = (fetch or _web_extract)(address, char_limit)
    except Exception as error:  # a refused or failed fetch is a result, not a crash
        return {"ok": False, "url": address, "error": f"{type(error).__name__}: {str(error)[:200]}"}
    document = page_document(address, response)
    if not document["ok"]:
        return {"ok": False, "url": address, "error": document["error"]}
    path = Path(out).expanduser()
    _write_atomic(path, json.dumps(document, ensure_ascii=False) + "\n")
    result = document["outputs"][0]["result"]
    return {
        "ok": True,
        "url": address,
        "out": str(path.resolve()),
        "chars": len(result["text"]),
        "complete": not result["truncated"],
    }


def save_pages(pairs, fetch=None, char_limit: int = DEFAULT_CHAR_LIMIT) -> str:
    """Saves each (address, out) pair and returns one JSON line per page."""
    lines = [json.dumps(save_page(address, out, fetch, char_limit), ensure_ascii=False) for address, out in pairs]
    return "\n".join(lines)


def save_listed(list_path: str, fetch=None, char_limit: int = DEFAULT_CHAR_LIMIT) -> str:
    """Saves the pages that a JSON list file names: [{"url": ..., "out": ...}, ...] (at most 40)."""
    try:
        with open(Path(list_path).expanduser(), encoding="utf-8") as handle:
            entries = json.load(handle)
    except (OSError, ValueError) as error:
        return json.dumps({"ok": False, "error": f"cannot read the list {list_path}: {type(error).__name__}"})
    if not isinstance(entries, list) or not entries or len(entries) > MAX_LISTED:
        return json.dumps({"ok": False, "error": f"the list must hold 1 to {MAX_LISTED} entries"})
    pairs = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("url"), str) or not isinstance(entry.get("out"), str):
            return json.dumps({"ok": False, "error": 'every entry needs a "url" and an "out" text'})
        pairs.append((entry["url"], entry["out"]))
    return save_pages(pairs, fetch, char_limit)


if __name__ == "__main__":
    raise SystemExit(
        "hermes_page.py is a module: import it inside the execute_code tool of Hermes. "
        "See the dr skill, references/research-method.md."
    )
