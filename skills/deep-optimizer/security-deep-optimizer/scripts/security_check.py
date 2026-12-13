#!/usr/bin/env python3
"""Read the defensive method catalog and validate local assessment records."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


CATALOG = Path(__file__).resolve().parents[1] / "references" / "methods.md"
KINDS = frozenset("SDTO")
LAYERS = {"source", "fixture", "deployed", "operations"}
STATES = {"PASS", "FAIL", "PARTIAL", "UNAVAILABLE", "N_A", "OUT_OF_SCOPE"}
ACTIONABLE = {"Critical", "High", "Medium"}
OUTCOMES = {
    "CLEAN", "REPORT_ONLY", "NEEDS_EVIDENCE", "BLOCKED", "VERIFY_FAILED",
    "CYCLING", "STALLED", "BLIND-AUDIT-DISSENT", "CAPPED", "BUDGET_EXHAUSTED",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def is_sha(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{64}", value))


def file_sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fingerprint(paths):
    resolved = sorted(str(Path(path).resolve(strict=True)) for path in paths)
    require(resolved and len(resolved) == len(set(resolved)), "use distinct fingerprint inputs")
    pairs = [(name, file_sha(name)) for name in resolved]
    return hashlib.sha256(json.dumps(pairs, separators=(",", ":")).encode()).hexdigest()


def catalog(content=None):
    methods = {}
    families = set()
    titles = set()
    family = None
    if content is None:
        content = CATALOG.read_text(encoding="utf-8")
    for line in content.splitlines():
        heading = re.fullmatch(r"## ([A-Z]+) — .+", line)
        if heading:
            family = heading[1]
            require(family not in families, f"duplicate family {family}")
            families.add(family)
        if not line.startswith("| ") or line.startswith(("| ID |", "| ---")):
            continue
        fields = [field.strip() for field in line.strip("|").split("|")]
        require(len(fields) == 4 and all(fields), "invalid method row")
        ident, title, evidence, outcome = fields
        proof = evidence.split("+")
        require(family and re.fullmatch(f"{family}[0-9]{{2}}", ident), f"invalid method ID {ident}")
        require(ident not in methods and title.casefold() not in titles, f"duplicate method {ident}")
        require(set(proof) <= KINDS and len(set(proof)) == len(proof), f"invalid evidence for {ident}")
        titles.add(title.casefold())
        methods[ident] = {
            "id": ident, "family": family, "title": title, "evidence": proof, "outcome": outcome,
        }
    require(methods and {row["family"] for row in methods.values()} == families, "incomplete catalog")
    return methods


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "JSON contains duplicate keys")
    return obj


def read_json(path):
    content = Path(path).read_bytes()
    return json.loads(content, object_pairs_hook=unique_object), hashlib.sha256(content).hexdigest()


def plan_pairs(plan, methods, catalog_sha):
    require(type(plan["schema"]) is int and plan["schema"] == 1, "unsupported plan schema")
    require(plan["catalog_sha256"] == catalog_sha, "plan catalog digest differs from installed catalog")
    require(nonempty(plan["target"]), "plan needs a named target")
    cells = plan["cells"]
    require(cells, "plan needs named cells with scope and expected policy")
    for key, record in cells.items():
        require(nonempty(key) and all(nonempty(record[field]) for field in ("description", "environment"))
                and record["layer"] in LAYERS, f"{key}: cell needs scope, environment and evidence layer")
    require(set(plan["methods"]) == set(methods), "plan must contain every catalog method")
    planned = {}
    for ident, mapping in plan["methods"].items():
        require(mapping and set(mapping) <= set(cells), f"{ident}: missing or unknown planned cells")
        for cell, exclusion in mapping.items():
            require(exclusion is None or nonempty(exclusion), f"{ident}/{cell}: invalid exclusion")
            require(exclusion is None or methods[ident]["family"] != "SCP",
                    f"{ident}/{cell}: core scope method cannot be excluded")
            planned[ident, cell] = exclusion
    require({cell for _, cell in planned} == set(cells), "plan has unassigned cells")
    return planned


def verify_receipt(row, root, current=None, *, cell=None):
    require(row["kind"] in KINDS and nonempty(row["locator"]), "invalid evidence kind or locator")
    observed = row["fingerprint"]
    require(is_sha(observed) and (current is None or observed == current), "stale evidence fingerprint")
    require(cell is None or row["cell"] == cell, "evidence belongs to another scope cell")
    relative = Path(row["path"])
    path = (root / relative).resolve(strict=True)
    require(not relative.is_absolute() and path.is_relative_to(root) and path.is_file(),
            "evidence artifact must be a file inside the run directory")
    require(row["sha256"] == file_sha(path), "evidence artifact digest mismatch")
    return row["kind"]


def required_kinds(pair, methods, cells):
    method, cell = pair
    kinds = set(methods[method]["evidence"])
    if cells[cell]["layer"] == "deployed":
        kinds.add("D")
    return kinds


def validate_passes(rows, planned, methods, cells, root, current, clean):
    require(isinstance(rows, list), "passes must be a list")
    states = {}
    for row in rows:
        pair = (row["method"], row["cell"])
        label = "/".join(pair)
        require(pair in planned and pair not in states, f"{label}: unplanned or duplicate pass")
        state = row["state"]
        states[pair] = state
        require(state in STATES and nonempty(row["note"]), f"{label}: invalid state or missing note")
        require((state == "OUT_OF_SCOPE") == (planned[pair] is not None),
                f"{label}: exclusion differs from plan")
        kinds = {verify_receipt(receipt, root, current, cell=pair[1]) for receipt in row["evidence"]}
        if state == "PASS":
            require(required_kinds(pair, methods, cells) <= kinds, f"{label}: missing evidence layer")
        if state == "N_A":
            require(methods[pair[0]]["family"] != "SCP" and kinds & {"S", "O"},
                    f"{label}: feature absence needs source or operational evidence")
        if state == "FAIL":
            require(kinds, f"{label}: failure needs evidence")
        if clean:
            require(state in {"PASS", "N_A", "OUT_OF_SCOPE"}, f"{label}: unresolved pass in CLEAN")
    if clean:
        require(states.keys() == planned.keys(), "CLEAN needs a complete frozen-scope sweep")
    return states


def validate_findings(rows, states, methods, cells, root, current, clean):
    require(isinstance(rows, list), "findings must be a list")
    findings = set()
    open_pairs = set()
    for finding in rows:
        ident = finding["id"]
        pair = (finding["method"], finding["cell"])
        severity = finding["severity"]
        state = finding["state"]
        require(nonempty(ident) and ident not in findings, "invalid or duplicate finding ID")
        findings.add(ident)
        affected = [pair, *((row["method"], row["cell"]) for row in finding.get("affected", []))]
        require(len(affected) == len(set(affected)), f"{ident}: duplicate affected pass")
        require(all(row in states and states[row] not in {"N_A", "OUT_OF_SCOPE"} for row in affected),
                f"{ident}: finding needs in-scope passes")
        require(severity in ACTIONABLE | {"Low", "Nit"}, f"{ident}: invalid severity")
        require(state in {"OPEN", "BLOCKED", "ACCEPTED", "FIXED"} and nonempty(finding["note"]),
                f"{ident}: invalid state or missing note")
        require(finding["evidence"], f"{ident}: missing baseline evidence")
        for receipt in finding["evidence"]:
            verify_receipt(receipt, root, cell=pair[1])
        if state == "FIXED":
            require(all(states[row] in {"PASS", "FAIL", "PARTIAL"} for row in affected),
                    f"{ident}: fixed finding needs an evaluated pass")
            verification = finding["verification"]
            check = verification["check"]
            before = verification["before"]
            after = verification["after"]
            require(nonempty(check) and before["check"] == after["check"] == check,
                    f"{ident}: before and after checks differ")
            verify_receipt(before, root, cell=pair[1])
            kind = verify_receipt(after, root, current, cell=pair[1])
            require(kind == before["kind"] and kind in required_kinds(pair, methods, cells),
                    f"{ident}: wrong verification layer")
            require((before["sha256"], before["locator"]) != (after["sha256"], after["locator"]),
                    f"{ident}: before and after need distinct observations")
        else:
            open_pairs.update(affected)
            require(not clean or severity not in ACTIONABLE, f"{ident}: unresolved Medium+ finding")
    require(all(state != "FAIL" or pair in open_pairs for pair, state in states.items()),
            "failed pass needs a linked unresolved finding")


def validate(args, methods, catalog_sha):
    expected = args.plan_sha256
    plan, plan_sha = read_json(args.plan)
    require(is_sha(expected) and plan_sha == expected, "frozen plan digest mismatch")
    planned = plan_pairs(plan, methods, catalog_sha)
    current = fingerprint(args.inputs)
    report, _ = read_json(args.ledger)
    require(type(report["schema"]) is int and report["schema"] == 1, "unsupported ledger schema")
    require(report["plan_sha256"] == expected, "ledger references another plan")
    require(report["fingerprint"] == current, "ledger fingerprint is stale")
    outcome = report["status"]
    clean = outcome == "CLEAN"
    require(outcome in OUTCOMES and nonempty(report["reason"]) and nonempty(report["author"]),
            "ledger needs a valid outcome, reason and author")
    require(type(report["no_edit_sweep"]) is bool, "no_edit_sweep must be a boolean")
    root = Path(args.ledger).resolve().parent
    cells = plan["cells"]
    states = validate_passes(report["passes"], planned, methods, cells, root, current, clean)
    validate_findings(report["findings"], states, methods, cells, root, current, clean)
    if outcome == "REPORT_ONLY":
        require(all(row["state"] != "FIXED" for row in report["findings"]),
                "report-only run cannot record fixes")
    if clean:
        review = report["review"]
        reviewer = review["reviewer"]
        require(report["no_edit_sweep"], "CLEAN needs a no-edit sweep")
        require(nonempty(reviewer) and reviewer.strip().casefold() != report["author"].strip().casefold()
                and review["verdict"] == "AGREE", "CLEAN needs an agreeing independent review")
        kinds = {verify_receipt(row, root, current) for row in review["evidence"]}
        require("O" in kinds, "CLEAN needs a current independent review receipt")
    return outcome, len(states), len(planned)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    show = sub.add_parser("catalog")
    show.add_argument("--family")
    show.add_argument("--json", action="store_true")
    sub.add_parser("freeze").add_argument("plan", type=Path)
    sub.add_parser("fingerprint").add_argument("inputs", nargs="+", type=Path)
    check = sub.add_parser("validate")
    check.add_argument("ledger", type=Path)
    check.add_argument("--plan", required=True, type=Path)
    check.add_argument("--plan-sha256", required=True)
    check.add_argument("--inputs", required=True, nargs="+", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "fingerprint":
            print(fingerprint(args.inputs))
            return 0
        content = CATALOG.read_bytes()
        methods = catalog(content.decode("utf-8"))
        digest = hashlib.sha256(content).hexdigest()
        if args.command == "catalog":
            rows = [row for row in methods.values() if args.family in {None, row["family"]}]
            require(rows, "unknown catalog family")
            if args.json:
                print(json.dumps({"catalog_sha256": digest, "methods": rows}, indent=2))
            else:
                for row in rows:
                    print(f'{row["id"]}  {row["title"]}  [{"+".join(row["evidence"])}]  {row["outcome"]}')
        elif args.command == "freeze":
            plan, plan_sha = read_json(args.plan)
            plan_pairs(plan, methods, digest)
            print(plan_sha)
        else:
            outcome, recorded, planned = validate(args, methods, digest)
            print(f"{outcome} — {recorded}/{planned} planned rows recorded")
    except KeyError as exc:
        print(f"Invalid assessment input: missing required field {exc.args[0]!r}", file=sys.stderr)
        return 1
    except (TypeError, AttributeError) as exc:
        print(f"Invalid assessment input: a record has the wrong shape ({exc})", file=sys.stderr)
        return 1
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Invalid assessment input: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
