#!/usr/bin/env python3
"""sweep.py - bookkeeping engine for `deep-optimizer --sweep`.

It enumerates targets, routes each to a member optimizer by artifact type, and
keeps a resumable ledger. It does NOT run any optimizer: the router skill
dispatches them (one subagent per row, concurrency-capped) and reports back
with `done`. Pure stdlib.

    sweep.py plan  --folder DIR            every regular file under DIR (symlinks,
                                           pipes, sockets and devices are not planned)
    sweep.py plan  --session [--base REF] [--since TIME]
                                           files created or modified in this
                                           session, per git (dirty tree plus
                                           commits since REF / TIME; REF must be a
                                           commit; give REF or TIME, not both)
    sweep.py plan  ... [--prose repair|findings] [--map .ext=member] [--ignore GLOB]
    sweep.py next  [--n 4]                 claim up to N pending rows (each carries a claim ID)
    sweep.py done  PATH --status done|failed --claim ID [--verified-sha BLOB_SHA1]
                                           [--findings N] [--note T]
    sweep.py status                        counts, and the rows still open
    sweep.py reset                         running -> pending (after a crash)
    sweep.py retry PATH                    explicitly requeue a failed row, keeping history

Ledger: `<DIR>/.sweep/ledger.json` for a folder sweep, `<git root>/.sweep/session.json`
for a session sweep, or --ledger PATH. Pass the same --folder DIR, --session,
or --ledger PATH on every follow-up command. Without a selector the current
directory must belong to exactly one existing sweep. Re-running `plan` keeps `done` rows whose
file sha is unchanged, so an interrupted or repeated sweep resumes where it
stopped instead of starting over.

The plan routes by file type to the members in ROUTED. The members in SCOPE_MEMBERS
(whole product, site, security review, one command) are never chosen by file type;
they are valid targets of --map only.

Exit codes: 0 ok, 1 refused or I/O error, 2 invalid arguments (argparse).
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import hashlib
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

SCHEMA = 1
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
             "vendor", ".sweep", ".cdo", "target"}
CODE_EXT = {".py", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java",
            ".kt", ".swift", ".c", ".h", ".cc", ".cpp", ".cs", ".rb", ".php", ".sh",
            ".bash", ".zsh", ".lua", ".scala", ".dart", ".vue", ".svelte"}
DOC_EXT = {".md", ".txt", ".rst", ".adoc", ".docx", ".pdf"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".fig"}
UI_EXT = {".html", ".htm", ".css", ".scss"}

ROUTED = {
    "ui-deep-optimizer": "/ui-deep-optimizer",
    "code-deep-optimizer": "/code-deep-optimizer",
    "ddo": "/ddo",
    "document-critique": "document-critique",
    "prompt-deep-optimizer": "/prompt-deep-optimizer",
    "skill-optimizer": "/skill-optimizer",
    "agent-deep-optimizer": "/agent-deep-optimizer",
    "deep-query-optimizer": "/deep-query-optimizer",
    "design-deep-optimizer": "/design-deep-optimizer",
    "deep-strategy-optimizer": "deep-strategy-optimizer",
    "llms-deep-optimizer": "/llms-txt-tooling llms-deep-optimizer",
    "deep-eval-optimizer": "deep-eval-optimizer",
}
# Members that take a scope or have no file type of their own: route() never returns
# them, but --map may point a file type at one.
SCOPE_MEMBERS = {
    "application-deep-optimizer": "/application-deep-optimizer",
    "security-deep-optimizer": "/security-deep-optimizer",
    "seo-deep-optimizer": "/seo-deep-optimizer",
    "command-deep-optimizer": "/command-deep-optimizer",
    "deep-mongodb-mql-query-optimizer": "deep-mongodb-mql-query-optimizer",
}
MEMBERS = {**ROUTED, **SCOPE_MEMBERS}


def route(rel: str, prose: str = "repair") -> tuple[str | None, str]:
    """(member, why) for a repo-relative path; member None means skip, with a reason."""
    p = Path(rel)
    name, ext = p.name, p.suffix.lower()
    low = rel.lower().replace("\\", "/")
    parts = low.split("/")
    if name == "SKILL.md":
        return "skill-optimizer", "SKILL.md"
    if name in ("evals.json", "trigger-eval.json") and "evals" in parts:
        return "deep-eval-optimizer", "eval suite"
    if name.startswith("llms") and ext == ".txt" or any(d.endswith(".llms") for d in parts[:-1]):
        return "llms-deep-optimizer", "llms file"
    if ext == ".toml" and tuple(parts[-3:-1]) == (".codex", "agents"):
        return "agent-deep-optimizer", "Codex custom agent definition"
    if ext == ".md" and "agents" in parts[:-1] and not name.lower().startswith(("readme", "claude")):
        return "agent-deep-optimizer", "agents/ definition"
    if ext == ".md" and any(x in parts[:-1] for x in ("strategy_cards", "strategy-cards")):
        return "deep-strategy-optimizer", "strategy card"
    if ext == ".sql":
        return "deep-query-optimizer", "SQL"
    if "prompts" in parts[:-1] or ".prompt" in name.lower() or name.lower().endswith(".prompt.md"):
        return "prompt-deep-optimizer", "prompt file"
    if ext in IMAGE_EXT:
        return "design-deep-optimizer", "image"
    if ext in UI_EXT:
        return "ui-deep-optimizer", "HTML/CSS"
    if ext in CODE_EXT:
        return "code-deep-optimizer", "source"
    if ext in DOC_EXT:
        if prose == "findings" or ext in {".docx", ".pdf"}:
            return "document-critique", "prose findings only"
        return "ddo", "editable prose repair"
    return None, f"no member optimizer for '{ext or name}'"


def blob_sha(path: Path) -> str:
    data = path.read_bytes()
    h = hashlib.sha1(f"blob {len(data)}\0".encode())
    h.update(data)
    return h.hexdigest()


def git(repo: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def git_root(path: Path) -> Path | None:
    out = git(path, "rev-parse", "--show-toplevel")
    return Path(out.strip()) if out else None


def enumerate_folder(folder: Path, ignore: list[str], skipped: list[str] | None = None) -> list[str]:
    """Regular files under folder. A symlink could lead a repair outside the folder, and
    reading a pipe, socket or device blocks, so those are left out and named in `skipped`."""
    rels = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files) + sorted(d for d in dirs if Path(root, d).is_symlink()):
            full = Path(root, name)
            rel = str(full.relative_to(folder))
            if any(fnmatch.fnmatch(rel, pat) for pat in ignore):
                continue
            if full.is_symlink() or not full.is_file():
                if skipped is not None:
                    skipped.append(rel)
                continue
            rels.append(rel)
    return rels


def default_base(root: Path) -> str | None:
    for ref in ("origin/HEAD", "origin/main", "origin/master", "main", "master"):
        out = git(root, "merge-base", "HEAD", ref)
        if out:
            return out.strip()
    return None


def resolve_commit(root: Path, ref: str) -> str:
    """The commit a user-supplied ref names, as a hash. A ref that starts with '-' would be
    read by git as an option (for example --output=FILE writes a file), so it is refused."""
    if ref.startswith("-"):
        raise SystemExit(f"sweep: --base {ref!r} is not a ref")
    out = git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if not out:
        raise SystemExit(f"sweep: --base {ref!r} is not a commit in {root}")
    return out.strip()


def enumerate_session(root: Path, base: str | None, since: str | None,
                      skipped: list[str] | None = None) -> list[str]:
    """Created or modified per git: dirty tree + commits on the branch / since TIME."""
    found: set[str] = set()
    status = git(root, "status", "--porcelain", "-z", "-uall")
    if status is None:
        raise SystemExit("sweep: --session needs a git repository")
    entries = status.split("\0")
    i = 0
    while i < len(entries):
        e = entries[i]
        i += 1
        if len(e) < 4:
            continue
        code, path = e[:2], e[3:]
        if code[0] in "RC":
            i += 1  # the next field is the rename source; keep the destination
        if "D" not in code:
            found.add(path)
    if since:
        out = git(root, "log", f"--since={since}", "--name-only", "--pretty=format:", "--diff-filter=AMR")
        if out is None:
            raise SystemExit(f"sweep: git could not list commits since {since!r}")
    else:
        base = resolve_commit(root, base) if base else default_base(root)
        if base:
            out = git(root, "diff", "--name-only", "--diff-filter=AMR", f"{base}..HEAD")
            if out is None:
                raise SystemExit(f"sweep: git could not diff {base[:12]}..HEAD")
        else:
            print("sweep: no default branch found; the session covers the dirty tree only", file=sys.stderr)
            out = ""
    found.update(x for x in (out or "").splitlines() if x.strip())
    rels = []
    for r in sorted(found):
        if any(part in SKIP_DIRS for part in Path(r).parts) or not (root / r).exists() and not (root / r).is_symlink():
            continue
        if (root / r).is_symlink() or not (root / r).is_file():
            if skipped is not None:
                skipped.append(r)
            continue
        rels.append(r)
    return rels


def ledger_path(args, root: Path, session: bool) -> Path:
    if args.ledger:
        return Path(args.ledger).resolve()
    return root / ".sweep" / ("session.json" if session else "ledger.json")


def load(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"sweep: no ledger at {path}; run `plan` first")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit(f"sweep: cannot read {path}: {exc}")
    if data.get("version") != SCHEMA:
        raise SystemExit(f"sweep: {path} has an unknown schema")
    return data


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def cmd_plan(args) -> int:
    if bool(args.folder) == bool(args.session):
        print("sweep: give exactly one of --folder DIR or --session", file=sys.stderr)
        return 1
    overrides = {}
    for item in args.map:
        ext, _, member = item.partition("=")
        if member not in MEMBERS:
            print(f"sweep: --map {item}: unknown member '{member}'", file=sys.stderr)
            return 1
        overrides[ext.lower() if ext.startswith(".") else "." + ext.lower()] = member
    if args.base and args.since:
        print("sweep: give --base or --since, not both", file=sys.stderr)
        return 1
    skipped: list[str] = []
    if args.folder:
        root = Path(args.folder).resolve()
        if not root.is_dir():
            print(f"sweep: not a directory: {root}", file=sys.stderr)
            return 1
        rels = enumerate_folder(root, args.ignore, skipped)
    else:
        root = git_root(Path.cwd())
        if root is None:
            print("sweep: --session needs a git repository (run inside one)", file=sys.stderr)
            return 1
        rels = enumerate_session(root, args.base, args.since, skipped)
    path = ledger_path(args, root, bool(args.session))
    kind = "session" if args.session else "folder"
    old = load(path) if path.exists() else {"root": str(root), "kind": kind, "rows": {}}
    if Path(old["root"]).resolve() != root or old["kind"] != kind:
        print(f"sweep: {path} belongs to another sweep; select its own ledger", file=sys.stderr)
        return 1
    set_rels = set(rels)
    missing_running = [rel for rel, row in old["rows"].items()
                       if row["status"] == "running" and rel not in set_rels]
    if missing_running:
        print("sweep: an in-flight target left the plan; finish its claim or reset it first", file=sys.stderr)
        return 1
    rows = {}
    for rel in rels:
        full = root / rel
        try:
            sha = blob_sha(full)
        except OSError as exc:
            print(f"sweep: cannot read {rel}: {exc}", file=sys.stderr)
            return 1
        member, why = route(rel, args.prose)
        ext = Path(rel).suffix.lower()
        if ext in overrides:
            member, why = overrides[ext], f"--map {ext}={overrides[ext]}"
        prev = old.get("rows", {}).get(rel)
        alias = MEMBERS[member] if member else ""
        same_route = prev and prev["member"] == (member or "") and prev["alias"] == alias
        if prev and prev["status"] == "running":
            if not same_route:
                print(f"sweep: {rel} is running under another route; finish or reset its claim first", file=sys.stderr)
                return 1
            rows[rel] = prev  # the member may be in the middle of an authorized repair
            continue
        if prev and prev["status"] == "failed":
            # Retain the original failure receipt even after a file or route change.
            rows[rel] = dict(prev, member=member or "", alias=alias, why=why)
            rows[rel].setdefault("failure_sha", prev["sha"])
            rows[rel].setdefault("failure_member", prev["member"])
            continue
        if same_route and prev["sha"] == sha and prev["status"] in ("pending", "done", "skipped"):
            rows[rel] = prev
            continue
        row = {"sha": sha, "why": why}
        if prev and (prev.get("requires_claim") or prev["status"] == "done"):
            row["requires_claim"] = True
        if member is None:
            row.update(member="", alias="", status="skipped", note=why)
        else:
            row.update(member=member, alias=MEMBERS[member], status="pending")
        rows[rel] = row
    for rel, previous in old["rows"].items():
        if previous["status"] == "failed" and rel not in rows:
            rows[rel] = dict(previous, excluded=True)
    for rel in set_rels:
        rows[rel].pop("excluded", None)
    data = {"version": SCHEMA, "root": str(root), "kind": kind,
            "planned": now(), "rows": rows}
    save(path, data)
    counts = {}
    for r in rows.values():
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print(f"sweep: {len(rows)} target(s) -> {path}")
    print("  " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    by_member = {}
    for r in rows.values():
        if r["member"]:
            by_member[r["member"]] = by_member.get(r["member"], 0) + 1
    for m, n in sorted(by_member.items()):
        print(f"  {n:>4}  {MEMBERS[m]:<6} {m}")
    if skipped:
        print(f"  not planned: {len(skipped)} symlink, pipe, socket or device entr"
              f"{'y' if len(skipped) == 1 else 'ies'} ({', '.join(sorted(skipped)[:5])}"
              f"{', ...' if len(skipped) > 5 else ''})")
    return 0


def find_ledger(args) -> Path:
    if args.ledger:
        return Path(args.ledger).resolve()
    if args.folder:
        return Path(args.folder).resolve() / ".sweep" / "ledger.json"
    cwd = Path.cwd().resolve()
    git_dir = git_root(cwd)
    if args.session:
        if git_dir is None:
            raise SystemExit("sweep: --session needs a git repository")
        return git_dir / ".sweep" / "session.json"
    candidates = []
    for parent in (cwd, *cwd.parents):
        folder_ledger = parent / ".sweep" / "ledger.json"
        if folder_ledger.is_file():
            candidates.append(folder_ledger)
        if parent == git_dir:
            break
    if git_dir and (git_dir / ".sweep" / "session.json").is_file():
        candidates.append(git_dir / ".sweep" / "session.json")
    if len(candidates) != 1:
        raise SystemExit("sweep: select an existing sweep with --folder DIR, --session, or --ledger PATH")
    return candidates[0]


def cmd_next(args) -> int:
    path = find_ledger(args)
    data = load(path)
    running = sum(1 for r in data["rows"].values() if r["status"] == "running")
    room = max(0, args.n - running)  # the cap counts rows already in flight
    picked = []
    for rel, r in sorted(data["rows"].items()):
        if len(picked) >= room:
            break
        if r["status"] == "pending":
            r["status"], r["started"], r["claim"] = "running", now(), uuid.uuid4().hex
            picked.append({"path": rel, "member": r["member"], "alias": r["alias"], "why": r["why"],
                           "claim": r["claim"]})
    save(path, data)
    print(json.dumps({"claimed": picked, "in_flight": running + len(picked)}, indent=1))
    return 0


def cmd_done(args) -> int:
    path = find_ledger(args)
    data = load(path)
    row = data["rows"].get(args.path)
    if row is None:
        print(f"sweep: {args.path} is not in the ledger", file=sys.stderr)
        return 1
    if row["status"] not in {"pending", "running"}:
        print(f"sweep: cannot complete a {row['status']} row: {args.path}", file=sys.stderr)
        return 1
    if (args.claim or row.get("requires_claim")) and (not args.claim or args.claim != row.get("claim")):
        print("sweep: claim replaced or missing; use the claim returned by next", file=sys.stderr)
        return 1
    if args.status == "done":
        try:
            result = blob_sha(Path(data["root"]) / args.path)
        except OSError as exc:
            print(f"sweep: cannot verify the completed file: {exc}", file=sys.stderr)
            return 1
        if args.verified_sha and result != args.verified_sha:
            print("sweep: file changed after verification; retain the open row", file=sys.stderr)
            return 1
        row["sha"] = result
    row.pop("claim", None)
    row.update(status=args.status, findings=args.findings, note=args.note, finished=now())
    save(path, data)
    return 0


def cmd_retry(args) -> int:
    path = find_ledger(args)
    data = load(path)
    row = data["rows"].get(args.path)
    if not row or row["status"] != "failed" or row.get("excluded") or not row["member"]:
        print("sweep: retry requires a failed, routable target in the current plan", file=sys.stderr)
        return 1
    try:
        current = blob_sha(Path(data["root"]) / args.path)
    except OSError as exc:
        print(f"sweep: cannot retry the file: {exc}", file=sys.stderr)
        return 1
    previous = {"sha": row.get("failure_sha", row["sha"]),
                "member": row.get("failure_member", row["member"]),
                "finished": row.get("finished"), "findings": row.get("findings"), "note": row.get("note")}
    data["rows"][args.path] = {"status": "pending", "sha": current, "member": row["member"],
                               "alias": row["alias"], "why": row["why"], "last_failure": previous,
                               "requires_claim": True}
    save(path, data)
    print(f"sweep: {args.path} pending after explicit retry")
    return 0


def cmd_status(args) -> int:
    path = find_ledger(args)
    data = load(path)
    counts = {}
    for r in data["rows"].values():
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    total = len(data["rows"])
    print(f"sweep {data['kind']} {data['root']}: {total} row(s) ({path})")
    for k in ("pending", "running", "done", "failed", "skipped"):
        if counts.get(k):
            print(f"  {k:<8} {counts[k]}")
    for rel, r in sorted(data["rows"].items()):
        if r["status"] in ("pending", "running", "failed"):
            detail = f" — {r.get('note') or 'unspecified failure'}" if r["status"] == "failed" else ""
            if r.get("excluded"):
                detail += " (outside current plan)"
            print(f"  open: {r['status']:<8} {r['alias']:<6} {rel}{detail}")
    return 0


def cmd_reset(args) -> int:
    path = find_ledger(args)
    data = load(path)
    n = 0
    for r in data["rows"].values():
        if r["status"] == "running":
            r["status"], r["requires_claim"] = "pending", True
            r.pop("claim", None)
            n += 1
    save(path, data)
    print(f"sweep: {n} running row(s) back to pending")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="command")

    def where(p):
        p.add_argument("--ledger", default="", help="ledger path override")
        group = p.add_mutually_exclusive_group()
        group.add_argument("--folder", default="", help="folder sweep root (to find its ledger)")
        group.add_argument("--session", action="store_true", help="select the git session sweep")

    p = sub.add_parser("plan", help="enumerate and route targets"); where(p)
    p.add_argument("--prose", choices=("repair", "findings"), default="repair", help="choose the owner for ordinary prose")
    p.add_argument("--base", default="", help="session: diff base (default: merge-base with the default branch)")
    p.add_argument("--since", default="", help='session: git time spec, e.g. "6 hours ago"')
    p.add_argument("--ignore", action="append", default=[], help="glob to exclude (repeatable)")
    p.add_argument("--map", action="append", default=[], help="override a route: .ext=member")
    p = sub.add_parser("next", help="claim pending rows"); where(p)
    p.add_argument("--n", type=int, default=4, help="concurrency cap (default 4)")
    p = sub.add_parser("done", help="record a finished row"); where(p)
    p.add_argument("path"); p.add_argument("--status", choices=("done", "failed"), required=True)
    p.add_argument("--claim", help="claim ID returned by next")
    p.add_argument("--verified-sha", help="git blob SHA-1 of the result on which gates passed")
    p.add_argument("--findings", type=int, default=0); p.add_argument("--note", default="")
    p = sub.add_parser("status", help="counts and open rows"); where(p)
    p = sub.add_parser("reset", help="running rows back to pending"); where(p)
    p = sub.add_parser("retry", help="explicitly requeue one failed row"); where(p)
    p.add_argument("path")

    args = ap.parse_args(argv)
    return {"plan": cmd_plan, "next": cmd_next, "done": cmd_done,
            "status": cmd_status, "reset": cmd_reset, "retry": cmd_retry}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
