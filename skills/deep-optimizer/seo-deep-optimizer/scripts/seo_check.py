#!/usr/bin/env python3
"""Print the SEO catalog and check scope, coverage, and receipt bindings offline."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit


CATALOG = Path(__file__).resolve().parents[1] / "references" / "methods.json"
STATUSES = {
    "CLEAN", "REPORT_ONLY", "NEEDS_EVIDENCE", "BLOCKED", "VERIFY_FAILED",
    "CYCLING", "STALLED", "CAPPED", "BUDGET_EXHAUSTED", "BLIND-AUDIT-DISSENT",
}
PASS_STATES = {"PASS", "N_A", "OUT_OF_SCOPE", "PARTIAL", "UNAVAILABLE"}
SEVERITIES = {"Critical", "High", "Medium", "Low", "Nit"}
ACTIONABLE = {"Critical", "High", "Medium"}
RECEIPT_KINDS = {"EXECUTED", "OBSERVED", "EXPERT", "ISOLATED"}
MEASURED = {"EXECUTED", "OBSERVED"}
HEX = re.compile(r"[0-9a-f]{64}")


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fingerprint(files):
    paths = sorted(str(Path(path).resolve(strict=True)) for path in files)
    if not paths or len(set(paths)) != len(paths):
        raise ValueError("fingerprint requires distinct source paths")
    data = [(path, file_hash(path)) for path in paths]
    return hashlib.sha256(json.dumps(data, separators=(",", ":")).encode()).hexdigest()


def load_catalog(path=CATALOG):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data["schema"] != 1 or not data["version"]:
        raise ValueError("invalid catalog schema or version")
    family_ids = [family["id"] for family in data["families"]]
    if not family_ids or len(set(family_ids)) != len(family_ids):
        raise ValueError("catalog family IDs must be nonempty and unique")
    sources = data["sources"]
    for url in sources.values():
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.hostname:
            raise ValueError(f"invalid primary source URL: {url}")
    ids = set()
    titles = set()
    methods = data["methods"]
    for method in methods:
        ident = method["id"]
        title = method["title"].casefold()
        if ident in ids or title in titles:
            raise ValueError(f"duplicate method ID or title: {ident}")
        if method["family"] not in family_ids or not re.fullmatch(
            re.escape(method["family"]) + r"[0-9]{2}", ident
        ):
            raise ValueError(f"invalid method family or ID: {ident}")
        if method["mode"] not in {"core", "conditional"}:
            raise ValueError(f"invalid method mode: {ident}")
        if method["proof"] not in {"observed", "analyst", "source"}:
            raise ValueError(f"invalid proof class: {ident}")
        for field in ("title", "inspect", "medium", "repair", "verify"):
            if not isinstance(method[field], str) or not method[field].strip():
                raise ValueError(f"{ident}: missing {field}")
        if not method["sources"] or set(method["sources"]) - sources.keys():
            raise ValueError(f"{ident}: missing or unknown sources")
        ids.add(ident)
        titles.add(title)
    if {method["family"] for method in methods} != set(family_ids):
        raise ValueError("every family must include a method")
    return data


def string_list(value):
    return (
        isinstance(value, list)
        and all(isinstance(item, str) and item.strip() for item in value)
        and len(set(value)) == len(value)
    )


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def member(value, allowed):
    """Test set membership without raising on an unhashable ledger value."""
    return isinstance(value, str) and value in allowed


def mapping(value):
    """Return a ledger object, or an empty one so the missing fields are reported."""
    return value if isinstance(value, dict) else {}


def validate(report, plan, files, base, catalog_path=CATALOG):
    catalog = load_catalog(catalog_path)
    methods = {method["id"]: method for method in catalog["methods"]}
    current = fingerprint(files)
    errors = []

    def require(condition, message):
        if not condition:
            errors.append(message)

    def receipts(rows, label, *, fresh=True, required_kinds=frozenset()):
        if not isinstance(rows, list) or not rows:
            errors.append(f"{label}: missing evidence")
            return
        kinds = set()
        for row in rows:
            if not isinstance(row, dict):
                errors.append(f"{label}: invalid receipt")
                continue
            kind = row.get("kind")
            if kind in RECEIPT_KINDS:
                kinds.add(kind)
            else:
                errors.append(f"{label}: invalid evidence kind")
            if not nonempty(row.get("path")):
                errors.append(f"{label}: missing evidence path")
                continue
            relative = Path(row["path"])
            path = (base / relative).resolve()
            if relative.is_absolute() or not path.is_relative_to(base) or not path.is_file():
                errors.append(f"{label}: evidence must be a file inside the run directory")
            else:
                require(row.get("sha256") == file_hash(path), f"{label}: evidence hash mismatch")
            binding = row.get("fingerprint", "")
            require(isinstance(binding, str) and bool(HEX.fullmatch(binding)),
                    f"{label}: missing evidence fingerprint")
            if fresh:
                require(binding == current, f"{label}: stale evidence")
        if required_kinds:
            require(bool(kinds & required_kinds), f"{label}: missing required evidence kind")

    if not isinstance(report, dict) or not isinstance(plan, dict):
        return ["ledger and plan must each be a JSON object"]
    status = report.get("status")
    clean = status == "CLEAN"
    require(report.get("schema") == 1 and plan.get("schema") == 1, "unsupported schema")
    require(member(status, STATUSES), "unknown run status")
    require(nonempty(report.get("version")) and nonempty(report.get("delta")),
            "missing version or delta")
    require(nonempty(report.get("target")) and nonempty(report.get("runtime")),
            "missing target or checked runtime identity")
    require(type(report.get("editable")) is bool, "editable must be a boolean")
    require(report.get("fingerprint") == current, "report fingerprint is stale")
    require(report.get("catalog_sha256") == file_hash(catalog_path), "catalog hash mismatch")
    for key in ("catalog_sha256", "target", "cells", "plan"):
        require(report.get(key) == plan.get(key), f"frozen plan changed: {key}")
    cells = plan.get("cells")
    require(string_list(cells) and bool(cells), "missing or invalid coverage cells")
    cell_ids = set(cells) if string_list(cells) else set()
    planned = plan.get("plan", {})
    if not isinstance(planned, dict):
        errors.append("invalid pass plan")
        return errors
    require(list(planned) == list(methods), "plan must include each catalog method in order")
    rows = report.get("passes", [])
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        errors.append("invalid pass rows")
        return errors
    require([row.get("id") for row in rows] == list(methods),
            "final sweep must include each catalog method exactly once in order")
    for row in rows:
        ident = row.get("id")
        if not member(ident, methods):
            continue
        expected = planned.get(ident)
        checked = row.get("checked")
        if not string_list(expected) or not string_list(checked):
            errors.append(f"{ident}: invalid planned or checked cells")
            continue
        require(set(expected) <= cell_ids, f"{ident}: unknown planned cell")
        require(set(checked) <= set(expected), f"{ident}: checked outside its plan")
        if methods[ident]["mode"] == "core":
            require(bool(expected), f"{ident}: core method cannot be excluded")
        state = row.get("status")
        require(member(state, PASS_STATES) and nonempty(row.get("reason")),
                f"{ident}: unknown status or missing reason")
        if state == "PASS":
            require(bool(expected) and set(checked) == set(expected),
                    f"{ident}: pass has incomplete planned coverage")
            proof = methods[ident]["proof"]
            receipts(row.get("evidence"), ident,
                     required_kinds=MEASURED if proof != "source" else RECEIPT_KINDS)
        elif state in {"N_A", "OUT_OF_SCOPE"}:
            require(not expected, f"{ident}: cannot exclude planned work")
            if state == "N_A":
                receipts(row.get("evidence"), ident, required_kinds=MEASURED)
        elif clean:
            errors.append(f"{ident}: incomplete evidence prevents CLEAN")

    findings = report.get("findings")
    if not isinstance(findings, list) or any(not isinstance(row, dict) for row in findings):
        errors.append("invalid findings")
        return errors
    finding_ids = [row.get("id") for row in findings]
    require(string_list(finding_ids), "missing or duplicate finding IDs")
    for row in findings:
        ident = row.get("id")
        severity = row.get("severity")
        state = row.get("status")
        links = row.get("methods")
        require(member(severity, SEVERITIES) and member(state, {"OPEN", "BLOCKED", "FIXED"}),
                f"{ident}: unknown severity or finding status")
        require(string_list(links) and bool(links) and set(links) <= methods.keys(),
                f"{ident}: missing or unknown method link")
        for field in ("locator", "criterion", "impact"):
            require(nonempty(row.get(field)), f"{ident}: missing {field}")
        if not member(severity, ACTIONABLE):
            continue
        if state == "FIXED":
            proof = mapping(row.get("verification"))
            require(nonempty(proof.get("test")), f"{ident}: missing matched test")
            require(proof.get("before_result") == "FAIL" and proof.get("after_result") == "PASS",
                    f"{ident}: matched test must fail before and pass after")
            before = proof.get("before")
            require(isinstance(before, list) and all(
                isinstance(entry, dict) and entry.get("fingerprint") != current for entry in before
            ), f"{ident}: before evidence must bind the prior state")
            require(report.get("editable") is True, f"{ident}: repair needs an editable target")
            receipts(before, f"{ident} before", fresh=False, required_kinds=MEASURED)
            receipts(proof.get("after"), f"{ident} after", required_kinds=MEASURED)
        elif clean:
            errors.append(f"{ident}: unresolved Medium-or-higher finding")
    if clean:
        require(report.get("editable") is True, "read-only run cannot be CLEAN")
        require(report.get("final_sweep_no_edits") is True, "missing final no-edit sweep")
        receipts(report.get("runtime_evidence"), "runtime identity", required_kinds=MEASURED)
        review = mapping(report.get("independent_review"))
        require(review.get("verdict") == "PASS", "missing passing independent review")
        receipts(review.get("evidence"), "independent review", required_kinds={"ISOLATED"})
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("catalog", help="print method instructions and references")
    listing.add_argument("--family", help="family ID, for example C")
    listing.add_argument("--json", action="store_true", help="emit machine-readable methods")
    digest = commands.add_parser("fingerprint", help="hash the exact observed source path set")
    digest.add_argument("files", nargs="+")
    check = commands.add_parser("validate", help="check a saved ledger and evidence")
    check.add_argument("ledger", type=Path)
    check.add_argument("files", nargs="+")
    check.add_argument("--plan", required=True, type=Path, help="the separately frozen plan JSON")
    args = parser.parse_args(argv)
    try:
        if args.command == "catalog":
            catalog = load_catalog()
            families = {family["id"]: family["title"] for family in catalog["families"]}
            if args.family and args.family not in families:
                raise ValueError(f"unknown family: {args.family}")
            methods = [method for method in catalog["methods"]
                       if args.family is None or method["family"] == args.family]
            if args.json:
                print(json.dumps(methods, indent=2))
            else:
                for method in methods:
                    print(f"{method['id']} {method['title']} ({method['mode']}, {method['proof']})")
                    for key in ("inspect", "medium", "repair", "verify"):
                        print(f"  {key}: {method[key]}")
                    for key in method["sources"]:
                        print(f"  {catalog['sources'][key]}")
        elif args.command == "fingerprint":
            print(fingerprint(args.files))
        else:
            report = json.loads(args.ledger.read_text(encoding="utf-8"))
            plan = json.loads(args.plan.read_text(encoding="utf-8"))
            errors = validate(report, plan, args.files, args.ledger.resolve().parent)
            if errors:
                print("\n".join(errors), file=sys.stderr)
                return 1
            print("Ledger and receipt bindings verified.")
    except (AttributeError, KeyError, OSError, TypeError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
