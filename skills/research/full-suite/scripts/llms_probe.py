#!/usr/bin/env python3
"""The llms.txt probe of the full-suite scout: which authority hosts publish their own llms.txt.

A model that checks "/llms.txt" by hand stops at the first 404 and reports "not found" for sites that
publish the file under the bare domain, under a subpath, or behind a redirect. The probe takes that
judgment away from the model in two steps, and neither step touches the network or starts a program:

    llms_probe.py plan OUT TARGET...   validate the hosts, write OUT/plan.json, and print the one line of
                                       Python that fetches every candidate address inside Hermes's
                                       `execute_code` tool (hermes_page.save_plan)
    llms_probe.py judge OUT            read the fetch results that the plan saved, classify
                                       each, and report per target: FOUND, NOT-FOUND (every check
                                       gave a definite no) or INCONCLUSIVE (a check failed or was refused)

TARGET is a host name or an address: `docs.example.com`, `https://docs.example.com/guide/`. Anything that
is not a plain host name (a space, a quote, `;`, `$`, a non-ASCII letter, an IP address) is refused, so that
the addresses in the plan hold only safe characters. That protects the plan. It cannot protect the command
that asks for it: the shell reads a target before this script does, so a host that came from a web page goes
into that command in single quotes, and a host with a quote in it is skipped.
The probe cannot tell where a name resolves; the fetch tool of the agent refuses private addresses.

Exit code 0 on success, 1 when no target could be judged (every one is INCONCLUSIVE), 2 on a usage
error, an unreadable file or a malformed plan. Python 3.9 or later.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

FILES = ["llms.txt", "llms-full.txt"]
HOST_RE = re.compile(r"^(?=.{1,253}$)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$")
PATH_RE = re.compile(r"^(?:/[A-Za-z0-9._~-]+){0,6}/?$")
OUT_RE = re.compile(r"^[A-Za-z0-9._/-]{1,200}$")
WRAP_START_RE = re.compile(r'<<<EXTERNAL_UNTRUSTED_CONTENT id="([0-9a-f]{8,64})">>>\nSource: [^\n]*\n---\n')
MULTIPART_SUFFIXES = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "net.au", "org.au", "edu.au", "gov.au", "asn.au", "id.au",
    "co.jp", "or.jp", "ne.jp", "ac.jp", "go.jp", "co.nz", "ac.nz", "org.nz", "govt.nz", "com.br", "gov.br",
    "edu.br", "org.br", "net.br", "com.cn", "org.cn", "net.cn", "edu.cn", "gov.cn", "co.in", "ac.in", "gov.in",
    "org.in", "net.in", "nic.in", "co.kr", "go.kr", "or.kr", "ac.kr", "com.mx", "com.tr", "co.za", "com.sg",
    "edu.sg", "org.sg", "gov.sg", "net.sg", "com.hk", "org.hk", "edu.hk", "com.tw", "org.tw", "edu.tw",
    "co.id", "ac.id", "co.il", "org.il", "ac.il", "co.th", "ac.th", "com.my", "edu.my", "com.ph", "com.ar",
    "com.co", "com.pe", "com.ua", "co.ke", "com.ng", "com.eg", "com.sa", "com.vn",
}
MAX_BODY_CHARS = 1_000_000
SHARED_HOSTS = {
    "github.io", "gitlab.io", "readthedocs.io", "netlify.app", "vercel.app", "pages.dev",
    "blogspot.com", "wordpress.com", "substack.com", "medium.com", "herokuapp.com",
}


class UsageError(Exception):
    """A failure that ends the command with exit code 2 and a one-line message."""


def split_target(target: str) -> tuple[str, str]:
    """The lower-case host and the path of a target, or a UsageError."""
    text = target.strip()
    # urlsplit silently drops tabs and line breaks, which would turn one host into another.
    if re.search(r"[\s\x00-\x1f\x7f]", text):
        raise UsageError(f"{target!r} holds a space or a control character")
    try:
        parts = urlsplit(text if "://" in text else "https://" + text)
        port = parts.port
        raw_host = parts.hostname or ""
    except ValueError as error:
        raise UsageError(f"{target!r} is not an address: {error}") from error
    if not parts.netloc.isascii():
        # Checked on the address as it was written: urlsplit makes the host lower case, and the Kelvin sign (U+212A) becomes an ASCII k.
        raise UsageError(f"{target!r} has a host that is not a plain ASCII host name (use the punycode form of a non-ASCII name)")
    host = raw_host.lower().rstrip(".")
    if parts.scheme not in ("http", "https") or parts.username or parts.password or port or parts.query or parts.fragment:
        raise UsageError(f"{target!r} is not a plain host name or an http(s) address without credentials, port, query or fragment")
    if not HOST_RE.match(host) or not re.search(r"[a-z]", host.rsplit(".", 1)[-1]):
        raise UsageError(f"{target!r} has a host that is not a plain ASCII host name (an IP address is refused too; use the punycode form of a non-ASCII name)")
    path = parts.path
    if not PATH_RE.match(path):
        raise UsageError(f"{target!r} has a path with characters outside letters, digits and . _ ~ -")
    return host, path.rstrip("/")


def apex_of(host: str) -> str:
    """The registrable domain of a host, by a rule of thumb."""
    labels = host.split(".")
    if len(labels) <= 2:
        return host
    if labels[0] == "www" and ".".join(labels[1:]) in (SHARED_HOSTS | MULTIPART_SUFFIXES):
        return ".".join(labels[1:])  # www.gov.br and www.medium.com: the suffix itself is the nearest apex
    tail2 = ".".join(labels[-2:])
    if tail2 in SHARED_HOSTS or tail2 in MULTIPART_SUFFIXES:
        return ".".join(labels[-3:])
    return tail2


def candidates(host: str, path: str) -> list[str]:
    """The addresses to check for one target, most likely first, without duplicates."""
    hosts = [host]
    apex = apex_of(host)
    if host == apex and not host.startswith("www."):
        hosts.append("www." + host)
    elif host == "www." + apex:
        hosts.append(apex)
    if apex not in hosts:
        hosts.append(apex)
    bases: list[str] = []
    for item in hosts:
        if path and item == host:
            bases.append(f"https://{item}{path}")
        bases.append(f"https://{item}")
    seen: set[str] = set()
    result: list[str] = []
    for base in bases:
        for name in FILES:
            address = f"{base}/{name}"
            if address not in seen:
                seen.add(address)
                result.append(address)
    return result


def cmd_plan(args) -> int:
    if not OUT_RE.fullmatch(args.out) or ".." in args.out.split("/"):
        raise UsageError("OUT must be a folder path of letters, digits and . _ / - only, without ..")
    out = Path(args.out)
    entries: list[dict] = []
    for target in args.targets:
        host, path = split_target(target)
        for address in candidates(host, path):
            entries.append({"n": len(entries) + 1, "target": host + path, "url": address})
    out.mkdir(parents=True, exist_ok=True)
    (out / "plan.json").write_text(json.dumps({"entries": entries}, indent=2) + "\n", encoding="utf-8")
    script_dir = json.dumps(str(Path(__file__).resolve().parent))
    print(f"import sys; sys.path.insert(0, {script_dir}); from hermes_page import save_plan; print(save_plan({json.dumps(args.out + '/plan.json')}))")
    print(
        f"# {len(entries)} checks for {len({entry['target'] for entry in entries})} target(s). Run the line above in execute_code: one call runs at most 40 checks, "
        f'so call it again with start=N while its last line says {{"next": N}}. Then: llms_probe.py judge {args.out}',
        file=sys.stderr,
    )
    return 0


def unwrap(text: str) -> str:
    """The text inside an untrusted-content wrapper around fetched text; the text itself when there is none."""
    start = WRAP_START_RE.search(text)
    if start is None:
        return text
    end = text.rfind(f'\n<<<END_EXTERNAL_UNTRUSTED_CONTENT id="{start.group(1)}">>>', start.end())
    return text if end < 0 else text[start.end() : end]


def _is_json(text: str) -> bool:
    """True for a text that is a JSON object or list: an error body, not an llms file."""
    if not text.lstrip().startswith(("{", "[")):
        return False
    try:
        return isinstance(json.loads(text), (dict, list))
    except (ValueError, RecursionError):
        return False


def _safe(text, limit: int = 200) -> str:
    """Text that comes from a page or from another program, as printable ASCII for a terminal."""
    return "".join(char if " " <= char <= "~" else "?" for char in str(text))[:limit]


def _same_address(first: str, second: str) -> bool:
    def norm(address: str) -> str:
        parts = urlsplit(address.strip())
        return f"{parts.scheme.lower()}://{parts.netloc.lower()}{parts.path.rstrip('/')}?{parts.query}"

    try:
        return norm(first) == norm(second)
    except ValueError:
        return False


_LINK = re.compile(r"\[[^\[\]\n]{1,300}\]\([^)\s]{1,1000}\)")


def classify(document, expected_url: str | None = None) -> dict:
    """What one saved fetch result says: FOUND, NOT-LLMS, SOFT-404, MISSING, UNREACHABLE or ERROR.

    When expected_url is given, the result must be the result for that address."""
    if not isinstance(document, dict) or document.get("ok") is not True:
        return {"class": "ERROR", "why": "the fetch did not succeed"}
    outputs = document.get("outputs")
    result = outputs[0].get("result") if isinstance(outputs, list) and outputs and isinstance(outputs[0], dict) else None
    if not isinstance(result, dict):
        return {"class": "ERROR", "why": "no result in the fetch output"}
    if expected_url is not None and isinstance(result.get("url"), str) and not _same_address(result["url"], expected_url):
        return {"class": "ERROR", "why": "the saved result is for another address than the plan names (a plan was made again into this folder?)"}
    status = result.get("status")
    final = _safe(result.get("finalUrl") or result.get("url") or "")
    if status in (404, 410):
        return {"class": "MISSING", "status": status, "final": final}
    if status != 200:
        return {"class": "UNREACHABLE", "status": status, "final": final}
    if not isinstance(result.get("text"), str):
        return {"class": "ERROR", "why": "the result holds no text"}
    body = unwrap(result["text"]).lstrip("\ufeff")
    truncated = bool(result.get("truncated")) or len(body) > MAX_BODY_CHARS
    body = body[:MAX_BODY_CHARS]
    stripped = body.lstrip().lower()
    kind = str(result.get("contentType") or "").lower()
    if "html" in kind or stripped.startswith(("<!doctype", "<html", "<head", "<body")):
        return {"class": "SOFT-404", "status": 200, "final": final, "why": "an HTML page where a text file was expected"}
    if not body.strip():
        return {"class": "SOFT-404", "status": 200, "final": final, "why": "an empty body"}
    lines = [line for line in body.splitlines() if line.strip()]
    has_h1 = bool(lines) and lines[0].startswith("# ")
    links = len(_LINK.findall(body))
    if _is_json(body) or not (has_h1 and links >= 1 or links >= 3):
        return {"class": "NOT-LLMS", "status": 200, "final": final, "why": "text that is not an llms file: no title with a link, and fewer than three links"}
    return {
        "class": "FOUND",
        "status": 200,
        "final": final,
        "shape": "conformant" if has_h1 and links else "loose",
        "chars": len(body),
        "links": links,
        "partial": truncated,
    }


DEFINITE_NO = {"MISSING", "SOFT-404", "NOT-LLMS"}


def cmd_judge(args) -> int:
    out = Path(args.out)
    try:
        plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))["entries"]
        if not isinstance(plan, list) or not all(isinstance(entry, dict) and isinstance(entry.get("n"), int) and isinstance(entry.get("url"), str) and isinstance(entry.get("target"), str) for entry in plan):
            raise ValueError("`entries` must be a list of {n, target, url}")
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise UsageError(f"cannot read {out / 'plan.json'}: {error}") from error
    by_target: dict[str, list[dict]] = {}
    for entry in plan:
        saved = out / f"{entry['n']}.json"
        try:
            document = json.loads(saved.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            document = None
        verdict = classify(document, entry["url"])
        if verdict["class"] == "ERROR":
            try:
                note = (out / f"{entry['n']}.err").read_text(encoding="utf-8", errors="replace").strip().splitlines()[:1]
            except OSError:
                note = []
            if note:
                verdict["why"] = f"{verdict['why']}: {_safe(note[0], 120)}"
        by_target.setdefault(entry["target"], []).append({"url": entry["url"], "file": str(saved), **verdict})
    report = []
    for target, rows in by_target.items():
        found = [row for row in rows if row["class"] == "FOUND"]
        result = "FOUND" if found else ("NOT-FOUND" if all(row["class"] in DEFINITE_NO for row in rows) else "INCONCLUSIVE")
        report.append(
            {
                "target": target,
                "result": result,
                "found": found,
                "tried": [{"url": row["url"], "class": row["class"], "status": row.get("status"), "final": row.get("final")} for row in rows],
            }
        )
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        for item in report:
            if item["result"] == "FOUND":
                for row in item["found"]:
                    note = " (partial: the page was cut)" if row["partial"] else ""
                    moved = f" (redirected to {row['final']})" if row.get("final") and row["final"].rstrip("/") != row["url"].rstrip("/") else ""
                    print(f"FOUND         {item['target']}: {row['url']}{moved}  {row['shape']}, {row['chars']} chars, {row['links']} links{note}  saved: {row['file']}")
            elif item["result"] == "NOT-FOUND":
                print(f"NOT-FOUND     {item['target']}: after {len(item['tried'])} checks (" + ", ".join(f"{t['class']} {t['status'] or ''}".strip() for t in item["tried"]) + ")")
            else:
                reasons = "; ".join(sorted({row["why"] for row in by_target[item["target"]] if row.get("why") and row["class"] == "ERROR"}))
                print(f"INCONCLUSIVE  {item['target']}: a check failed or was refused (" + ", ".join(f"{t['class']} {t['status'] or ''}".strip() for t in item["tried"]) + ")" + (f" [{reasons}]" if reasons else "") + "; this is not a verdict on the host")
        hits = sum(1 for item in report if item["result"] == "FOUND")
        print(f"{hits} of {len(report)} target(s) publish an llms.txt or llms-full.txt; found files are leads, and a source only after `source add` pins them")
    return 1 if report and all(item["result"] == "INCONCLUSIVE" for item in report) else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="llms_probe.py", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan", help="validate hosts, write OUT/plan.json, print the fetch commands")
    plan.add_argument("out")
    plan.add_argument("targets", nargs="+")
    plan.set_defaults(handler=cmd_plan)
    judge = commands.add_parser("judge", help="classify the saved fetch results and report per target")
    judge.add_argument("out")
    judge.add_argument("--json", action="store_true")
    judge.set_defaults(handler=cmd_judge)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        return args.handler(args)
    except UsageError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0
    except (OSError, RecursionError, ValueError) as error:
        print(f"error: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # a traceback would end with exit code 1, which means "every target is inconclusive"
        print(f"error: unexpected {type(error).__name__}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
