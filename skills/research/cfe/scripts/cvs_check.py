#!/usr/bin/env python3
"""Arithmetic and bookkeeping for a cfe run, done by a program and not by eye.

    cvs_check.py apply FILE      compute the score and the decision of every row, write them back
    cvs_check.py check FILE      verify a file that holds scores, without changing it
    cvs_check.py queue FILE      print the research queue: order, cohorts, skips
    cvs_check.py coverage INDEX  tag finished research runs HAVE or STALE by age
    cvs_check.py lock RUN        take the run lock of a cfe run, or report who holds it
    cvs_check.py unlock RUN      release it

The score file is JSON:

    {"subject": "data observability", "threshold": 3.2,
     "rows": [{"concept": "Data contracts", "tag": "GAP", "neighborhood": "children",
               "rel": 5, "use": 5, "nov": 4, "int": 4, "via": 5, "reason": "..."}]}

Composite: CVS = 0.25 rel + 0.25 use + 0.20 nov + 0.15 int + 0.15 via, on axes of 0 to 5.
Hard gates beat the threshold: via 1 or less is SKIP, nov 0 is SKIP. A GAP at or above the
threshold is RESEARCH, a STALE one is REFRESH, anything else is SKIP. The decision uses the exact
weighted sum; the score that is shown is rounded to two decimals.

The script reads and writes only the files that it is given and makes no network request and
starts no program. Exit code 0 on success, 1 when a check fails or a lock is held, 2 on a usage
error or an unreadable file. Python 3.9 or later.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import sys
import tempfile
import time
from pathlib import Path

WEIGHTS = {"rel": 0.25, "use": 0.25, "nov": 0.20, "int": 0.15, "via": 0.15}
AXES = list(WEIGHTS)
DEFAULT_THRESHOLD = 3.2
THRESHOLD_RANGE = (2.6, 3.8)
TOLERANCE = 0.005
TAGS = ["GAP", "STALE"]
DECISIONS = ["RESEARCH", "REFRESH", "SKIP"]
NEIGHBORHOODS = ["parent", "siblings", "children", "adjacent", "frontier"]
DEFAULT_COHORT = 8
DEFAULT_STALE_DAYS = 90
LOCK_STALE_HOURS = 2.0


class UsageError(Exception):
    """A failure that ends the command with exit code 2 and a one-line message."""


def read_scores(path: str) -> dict:
    def refuse(name: str):
        raise ValueError(f"{name} is not a number that a score can be")

    try:
        document = json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=refuse)
    except (OSError, ValueError) as error:
        raise UsageError(f"cannot read {path}: {error}") from error
    if not isinstance(document, dict) or not isinstance(document.get("rows"), list):
        raise UsageError(f"{path} must be a JSON object with a list `rows`")
    return document


def write_scores(path: str, document: dict) -> None:
    target = Path(path)
    descriptor, temporary = tempfile.mkstemp(dir=str(target.parent), prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(document, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
        mask = os.umask(0)
        os.umask(mask)
        os.chmod(temporary, 0o666 & ~mask)  # readable like any other file of the run, not 0600 as mkstemp makes it
        os.replace(temporary, target)
    except ValueError as error:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise UsageError(f"{path} would hold a value that is not a finite number: {error}") from error
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def threshold_of(document: dict, override: float | None) -> float:
    value = override if override is not None else document.get("threshold", DEFAULT_THRESHOLD)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise UsageError("the threshold must be a number")
    if not THRESHOLD_RANGE[0] <= value <= THRESHOLD_RANGE[1]:
        raise UsageError(f"the threshold {value} is outside {THRESHOLD_RANGE[0]} to {THRESHOLD_RANGE[1]}: raise it to be selective, lower it to cast a wide net")
    return float(value)


def exact(row: dict) -> float:
    """The weighted sum, not rounded."""
    return sum(WEIGHTS[axis] * row[axis] for axis in AXES)


def composite(row: dict) -> float:
    """The weighted score, rounded to two decimals, as it is shown."""
    return round(exact(row) + 1e-9, 2)


def validate_row(row, index: int) -> list[str]:
    """Problems of one row, as short messages. An empty list means the row can be scored."""
    where = f"row {index}"
    if not isinstance(row, dict):
        return [f"{where}: not an object"]
    problems: list[str] = []
    name = row.get("concept")
    if not isinstance(name, str) or not name.strip():
        problems.append(f"{where}: missing concept")
    else:
        where = f"row {index} ({name})"
    if row.get("tag") not in TAGS:
        problems.append(f"{where}: tag must be one of {', '.join(TAGS)} (a HAVE concept is not scored)")
    for axis in AXES:
        value = row.get(axis)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 5:
            problems.append(f"{where}: {axis} must be a number from 0 to 5")
    if "neighborhood" in row and row["neighborhood"] not in NEIGHBORHOODS:
        problems.append(f"{where}: neighborhood must be one of {', '.join(NEIGHBORHOODS)}")
    return problems


def decide(row: dict, threshold: float) -> tuple[str, str]:
    """The decision of a valid row and the rule that made it."""
    if row["via"] <= 1:
        return "SKIP", "hard gate: viability 1 or less"
    if row["nov"] == 0:
        return "SKIP", "hard gate: novelty 0, a duplicate"
    if exact(row) + 1e-9 < threshold:
        return "SKIP", f"below the threshold {threshold}"
    return ("RESEARCH" if row["tag"] == "GAP" else "REFRESH"), f"at or above the threshold {threshold}"


def sort_key(row: dict):
    """Highest score first. A tie goes to viability, then relevance, then interest, then the name."""
    return (-composite(row), -row["via"], -row["rel"], -row["int"], row["concept"].lower())


def all_problems(document: dict) -> list[str]:
    problems: list[str] = []
    seen: set[str] = set()
    for index, row in enumerate(document["rows"]):
        problems.extend(validate_row(row, index))
        if isinstance(row, dict) and isinstance(row.get("concept"), str):
            key = re.sub(r"\s+", " ", row["concept"].strip().lower())
            if key in seen:
                problems.append(f"row {index} ({row['concept']}): the concept is scored twice")
            seen.add(key)
    return problems


def cmd_apply(args) -> int:
    document = read_scores(args.file)
    threshold = threshold_of(document, args.threshold)
    problems = all_problems(document)
    if problems:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        return 2
    counts = {name: 0 for name in DECISIONS}
    for row in document["rows"]:
        row["cvs"] = composite(row)
        row["decision"], row["rule"] = decide(row, threshold)
        counts[row["decision"]] += 1
    document["threshold"] = threshold
    document["rows"].sort(key=sort_key)
    write_scores(args.file, document)
    print(f"scored {len(document['rows'])} rows at threshold {threshold}: " + ", ".join(f"{counts[name]} {name}" for name in DECISIONS))
    return 0


def cmd_check(args) -> int:
    document = read_scores(args.file)
    threshold = threshold_of(document, args.threshold)
    problems = all_problems(document)
    if problems:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        return 2
    failures: list[str] = []
    failing_rows: set[int] = set()
    for index, row in enumerate(document["rows"]):
        label = f"row {index} ({row['concept']})"
        expected = composite(row)
        recorded = row.get("cvs")
        if isinstance(recorded, bool) or not isinstance(recorded, (int, float)):
            failures.append(f"{label}: cvs is missing (computed {expected})")
            failing_rows.add(index)
        elif abs(recorded - expected) >= TOLERANCE:
            failures.append(f"{label}: cvs {recorded} but the weights give {expected}")
            failing_rows.add(index)
        decision, rule = decide(row, threshold)
        if row.get("decision") != decision:
            failures.append(f"{label}: decision {row.get('decision')} but {rule} makes it {decision}")
            failing_rows.add(index)
        if not isinstance(row.get("reason"), str) or not row["reason"].strip():
            failures.append(f"{label}: no reason recorded (a skip is saturation evidence only when it says why)")
            failing_rows.add(index)
    ordered = [row["concept"] for row in sorted(document["rows"], key=sort_key)]
    if ordered != [row["concept"] for row in document["rows"]]:
        failures.append("the rows are not in queue order: run `apply`, which sorts them")
    for failure in failures:
        print(f"FAIL {failure}")
    print(f"check: {len(document['rows']) - len(failing_rows)} of {len(document['rows'])} rows pass at threshold {threshold}")
    return 1 if failures else 0


def cmd_queue(args) -> int:
    document = read_scores(args.file)
    threshold = threshold_of(document, args.threshold)
    problems = all_problems(document)
    if problems:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        return 2
    if args.cohort_size < 1:
        raise UsageError("the cohort size must be 1 or more")
    selected = []
    skipped = []
    for row in sorted(document["rows"], key=sort_key):
        decision, rule = decide(row, threshold)
        (skipped if decision == "SKIP" else selected).append({**row, "cvs": composite(row), "decision": decision, "rule": rule})
    groups: dict[str, list[dict]] = {}
    for row in selected:
        groups.setdefault(str(row.get("cohort") or row.get("neighborhood") or "ungrouped"), []).append(row)
    queue = []
    cohort_number = 0
    for label, rows in sorted(groups.items(), key=lambda item: -composite(item[1][0])):
        for start in range(0, len(rows), args.cohort_size):
            cohort_number += 1
            for row in rows[start : start + args.cohort_size]:
                queue.append({"position": len(queue) + 1, "cohort": cohort_number, "group": label, "concept": row["concept"], "cvs": row["cvs"], "decision": row["decision"]})
    if args.json:
        print(json.dumps({"threshold": threshold, "queue": queue, "skipped": [{"concept": row["concept"], "cvs": row["cvs"], "rule": row["rule"]} for row in skipped]}, indent=2, ensure_ascii=False))
        return 0
    print(f"threshold {threshold}: {len(queue)} to research, {len(skipped)} skipped")
    print(f"{'#':>3} {'cohort':>6} {'cvs':>5}  {'decision':<9} concept")
    for item in queue:
        print(f"{item['position']:>3} {item['cohort']:>6} {item['cvs']:>5.2f}  {item['decision']:<9} {item['concept']}  [{item['group']}]")
    for row in skipped:
        print(f"    skip {row['cvs']:>5.2f}  {row['concept']}: {row['rule']}")
    return 0


def parse_index(text: str) -> list[dict]:
    """The rows of research/INDEX.md as written by dr_gate.py finish."""
    rows: list[dict] = []
    header: list[str] | None = None
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and cells[0] == "date":
            header = cells
            continue
        if header is None or set("".join(cells)) <= set("-: "):
            continue
        if len(cells) == len(header):
            rows.append(dict(zip(header, cells)))
    return rows


_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def _day(text) -> dt.date:
    """A date written YYYY-MM-DD, and no other form (Python 3.11 and later also read 20261212)."""
    if not isinstance(text, str) or not _DAY.fullmatch(text):
        raise ValueError(f"{text!r} is not YYYY-MM-DD")
    return dt.date.fromisoformat(text)


def cmd_coverage(args) -> int:
    try:
        text = Path(args.index).read_text(encoding="utf-8")
    except FileNotFoundError:
        text = ""
        print(f"no index at {args.index}: no run was ever closed, so every candidate that no skill covers is a gap", file=sys.stderr)
    except (OSError, UnicodeDecodeError) as error:
        raise UsageError(f"cannot read {args.index}: {error}") from error
    try:
        today = _day(args.today) if args.today else dt.date.today()
    except ValueError as error:
        raise UsageError(f"--today must be YYYY-MM-DD: {error}") from error
    report = []
    for row in parse_index(text):
        try:
            age = (today - _day(row.get("date", ""))).days
        except ValueError:
            age = None
        finished = row.get("status") == "COMPLETED"
        if not finished:
            tag = "GAP"
        elif age is None or age > args.stale_days:
            tag = "STALE"
        else:
            tag = "HAVE"
        report.append({"slug": row.get("slug", ""), "topic": row.get("topic", ""), "status": row.get("status", ""), "date": row.get("date", ""), "age_days": age, "tag": tag, "skill": row.get("skill", "")})
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"{'tag':<6} {'age':>5}  {'status':<22} slug: topic")
        for item in report:
            age = "?" if item["age_days"] is None else str(item["age_days"])
            print(f"{item['tag']:<6} {age:>5}  {item['status']:<22} {item['slug']}: {item['topic']}")
        print(f"{len(report)} run(s); stale after {args.stale_days} days; a run that did not finish counts as a gap")
    return 0


def _utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _create_lock(path: Path, payload: str) -> bool:
    """Creates the lock file with its content in one step. False when a lock exists."""
    descriptor, temporary = tempfile.mkstemp(dir=str(path.parent), prefix=".lock-")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(payload)
        try:
            os.link(temporary, path)
        except FileExistsError:
            return False
        except OSError:
            # A file system without hard links: create it exclusively, and accept the short window.
            try:
                fallback = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            except FileExistsError:
                return False
            with os.fdopen(fallback, "w", encoding="utf-8") as handle:
                handle.write(payload)
        return True
    finally:
        try:
            os.unlink(temporary)
        except OSError:
            pass


def _read_lock(path: Path) -> dict:
    try:
        held = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return held if isinstance(held, dict) else {}


def _holder_of(text) -> str:
    """A label for a session: visible characters on one line, at most 120 of them. A label is never cut or
    cleaned, so that two different labels cannot become one."""
    raw = str(text or "")
    label = " ".join(raw.split())
    if not label or len(label) > 120 or any(not (char.isprintable() or char == " ") for char in label):
        raise UsageError("--holder needs a label of visible characters (at most 120), unique to this session (for example its session id)")
    return label


def _renew(path: Path, holder: str) -> int:
    """Renews the lock of this session. Exit 1 when it is gone or when another session holds it."""
    try:
        path.stat()
    except FileNotFoundError:
        print("no lock to renew: it is gone, and another session may have taken the run. Stop, or take the lock again with `lock` and say so in the report")
        return 1
    held_by = str(_read_lock(path).get("holder", "unknown"))
    if held_by != holder:
        print(f"LOCK-HELD by {held_by}: the lock is not yours to renew")
        return 1
    try:
        os.utime(path)
    except OSError as error:
        raise UsageError(f"cannot renew {path}: {error}") from error
    print(f"lock renewed for {holder}")
    return 0


def cmd_lock(args) -> int:
    """Takes the lock of a run folder, or with --renew renews it. Exit 1 when someone else holds it and it is not stale.

    The age of a lock is the age of its file, in either direction, so that a lock whose content names a
    date far ahead still goes stale. The file is looked at once, and that one look gives its age and its
    identity. A stale lock is taken over by moving it aside, which only one session can do, and the file
    that was moved must be the one that was looked at: otherwise it is put back.
    """
    holder = _holder_of(args.holder)
    if not math.isfinite(args.stale_hours) or args.stale_hours <= 0:
        raise UsageError("--stale-hours must be a number above 0")
    directory = Path(args.run)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "LOCK"
    if args.renew:
        return _renew(path, holder)
    payload = json.dumps({"holder": holder, "at": _utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")})
    for _ in range(5):
        if _create_lock(path, payload):
            print(f"lock acquired by {holder}")
            return 0
        try:
            seen = path.stat()
        except FileNotFoundError:
            continue  # it was released while we looked: try again
        held_by = str(_read_lock(path).get("holder", "unknown"))
        hours = abs(time.time() - seen.st_mtime) / 3600
        if hours < args.stale_hours:
            own = " If it is your own lock, renew it with --renew." if held_by == holder else ""
            print(f"LOCK-HELD by {held_by} for {hours * 60:.0f} minutes; a lock older than {args.stale_hours:g} hours is taken over.{own}")
            return 1
        aside = path.with_name(f"LOCK.stale-{time.time_ns()}-{os.getpid()}")
        try:
            os.rename(path, aside)
        except FileNotFoundError:
            continue
        except OSError:
            print(f"LOCK-HELD by {held_by}: the stale lock could not be moved")
            return 1
        moved = os.stat(aside)
        if (moved.st_ino, moved.st_mtime_ns) != (seen.st_ino, seen.st_mtime_ns):
            # What was moved is a lock that another session made after we looked: put it back.
            try:
                os.link(aside, path)
            except OSError:
                pass
            os.unlink(aside)
            print(f"LOCK-HELD by {str(_read_lock(path).get('holder', 'unknown'))}: another session took the lock first")
            return 1
        os.unlink(aside)
        if _create_lock(path, payload):
            print(f"took over the lock of {held_by}, which was {hours:.1f} hours old")
            return 0
        print(f"LOCK-HELD by {str(_read_lock(path).get('holder', 'unknown'))}: another session took the lock first")
        return 1
    print("LOCK-HELD: the lock changed hands while it was being taken; try again")
    return 1


def cmd_unlock(args) -> int:
    path = Path(args.run) / "LOCK"
    if not args.force:
        holder = _holder_of(args.holder)
    if not path.exists():
        print("no lock to release")
        return 0
    owner = _read_lock(path).get("holder")
    if not args.force and owner is not None and owner != holder:
        print(f"the lock belongs to {owner}: pass --force to release it", file=sys.stderr)
        return 1
    try:
        path.unlink()
    except FileNotFoundError:
        pass
    except OSError as error:
        raise UsageError(f"cannot remove {path}: {error}") from error
    print("lock released")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cvs_check.py", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name, handler, text in (
        ("apply", cmd_apply, "compute the score and the decision of every row and write them back, sorted"),
        ("check", cmd_check, "verify the scores, the decisions and the order of a file, without changing it"),
        ("queue", cmd_queue, "print the research queue, in cohorts, and the skips"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("file")
        command.add_argument("--threshold", type=float, help=f"{THRESHOLD_RANGE[0]} to {THRESHOLD_RANGE[1]}; default: the file's, else {DEFAULT_THRESHOLD}")
        if name == "queue":
            command.add_argument("--cohort-size", type=int, default=DEFAULT_COHORT, help="most concepts per cohort (default 8)")
            command.add_argument("--json", action="store_true")
        command.set_defaults(handler=handler)
    lock = commands.add_parser("lock", help="take the run lock of a cfe run folder")
    lock.add_argument("run")
    lock.add_argument("--holder", help="a label for this session, unique to it (required)")
    lock.add_argument("--renew", action="store_true", help="renew the lock that this session holds (do it at the start of each round)")
    lock.add_argument("--stale-hours", type=float, default=LOCK_STALE_HOURS, help="a lock older than this is taken over (default 2)")
    lock.set_defaults(handler=cmd_lock)
    unlock = commands.add_parser("unlock", help="release the run lock")
    unlock.add_argument("run")
    unlock.add_argument("--holder", help="the label that took the lock (required unless --force)")
    unlock.add_argument("--force", action="store_true", help="release a lock that another holder took")
    unlock.set_defaults(handler=cmd_unlock)
    coverage = commands.add_parser("coverage", help="tag the runs of research/INDEX.md as HAVE, STALE or GAP")
    coverage.add_argument("index")
    coverage.add_argument("--today", help="YYYY-MM-DD; default: today")
    coverage.add_argument("--stale-days", type=int, default=DEFAULT_STALE_DAYS)
    coverage.add_argument("--json", action="store_true")
    coverage.set_defaults(handler=cmd_coverage)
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
    except Exception as error:  # a traceback would end with exit code 1, which means "a check failed or a lock is held"
        print(f"error: unexpected {type(error).__name__}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
