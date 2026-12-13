#!/usr/bin/env python3
"""Read the catalog and validate declared audit evidence; never execute an app audit."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATUSES = {"CLEAN", "REPORT_ONLY", "VERIFY_FAILED", "BLOCKED", "NEEDS_EVIDENCE",
            "CYCLING", "STALLED", "REVIEW_DISSENT", "CAPPED", "BUDGET_EXHAUSTED"}
PASS_STATES = {"PASS", "N_A", "PARTIAL", "UNAVAILABLE", "OUT_OF_SCOPE"}
SEVERITIES = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1, "Nit": 0}
KINDS = {"EXECUTED", "OBSERVED", "PARTICIPANT", "EXPERT", "ISOLATED", "SIMULATED"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def binding(artifacts, base):
    if not isinstance(artifacts, list) or not artifacts:
        raise ValueError("artifacts must be a nonempty list")
    records = []
    for row in artifacts:
        if not isinstance(row.get("id"), str) or not row["id"].strip():
            raise ValueError("artifact needs a stable id")
        actual = sha(Path(base) / row["path"])
        if actual != row.get("sha256"):
            raise ValueError("stale artifact hash: " + row["id"])
        records.append((row["id"], actual))
    if len({key for key, _ in records}) != len(records):
        raise ValueError("duplicate artifact id")
    return digest(sorted(records))


def catalogue():
    data = json.loads((ROOT / "references/evaluation-catalog.json").read_text())
    methods, names, family_ids = {}, set(), set()
    for family in data["families"]:
        if family["id"] in family_ids:
            raise ValueError("duplicate family")
        family_ids.add(family["id"])
        for key in ("name", "selection", "applicability", "prerequisites", "inspect",
                    "evidence", "medium_trigger", "repairs", "verify"):
            if not family.get(key):
                raise ValueError(f"{family['id']}: missing {key}")
        for method in family["methods"]:
            for key in ("id", "name", "question", "evidence", "verify", "approach", "selection"):
                if not method.get(key):
                    raise ValueError(f"{family['id']}: incomplete method {key}")
            key = method["id"]
            if key in methods or method["name"].casefold() in names:
                raise ValueError("duplicate method id/name")
            if not key.startswith(family["id"] + "."):
                raise ValueError("method outside family")
            if method["selection"] not in {"core", "conditional", "study", "experiment"}:
                raise ValueError("invalid selection class")
            if method["approach"] not in {"inspection", "measurement", "study", "experiment"}:
                raise ValueError("invalid approach")
            if method["approach"] in {"study", "experiment"} and method["selection"] == "core":
                raise ValueError("research cannot be mandatory without evidence/authority")
            names.add(method["name"].casefold())
            methods[key] = dict(method, family=family)
    if not methods:
        raise ValueError("empty catalog")
    return data, methods


def validate(report, base, previous=None):
    """Return consistency errors. Receipts and coverage still require honest collection."""
    errors = []
    base = Path(base)

    def need(condition, message):
        if not condition:
            errors.append(message)

    def proof(row, label):
        try:
            need(sha(base / row["path"]) == row.get("sha256"), label + ": proof hash mismatch")
        except (KeyError, OSError, TypeError, AttributeError):
            errors.append(label + ": missing proof file")

    try:
        _, methods = catalogue()
        need(report.get("schema_version") == 1, "unsupported schema")
        need(bool(report.get("version")) and bool(report.get("delta")), "missing version/delta")
        status = report.get("status")
        clean = status == "CLEAN"
        need(status in STATUSES, "invalid status")
        need(report.get("mode") in {"REPAIR", "REPORT_ONLY"}, "invalid mode")
        if report.get("mode") == "REPORT_ONLY":
            need(status == "REPORT_ONLY", "read-only cannot claim convergence")
            need(type(report.get("target_edits")) is int and report["target_edits"] == 0,
                 "read-only target was edited or edit count is invalid")
        current = binding(report["artifacts"], base)
        need(report.get("artifact_sha256") == current, "stale artifact binding")
        plan = report["plan"]
        need(bool(plan.get("target")) and isinstance(plan.get("outcomes"), list)
             and bool(plan["outcomes"]), "plan needs target and outcomes list")
        need(isinstance(plan.get("invariants"), list), "plan needs explicit invariants")
        need(plan.get("catalog_sha256") == sha(ROOT / "references/evaluation-catalog.json"),
             "stale catalog definitions; replan and recollect affected evidence")
        planned = plan["methods"]
        plan_hash = digest(plan)
        need(report.get("plan_sha256") == plan_hash, "stale plan binding")
        matrix = plan["matrix"]
        cells = {c["id"] for c in matrix}
        need(bool(cells) and len(cells) == len(matrix), "invalid matrix ids")
        need(all(all(c.get(k) for k in ("id", "surface", "role", "journey", "state"))
                 for c in matrix), "incomplete matrix cell")
        need(type(plan.get("runtime_required")) is bool, "declare runtime applicability in plan")
        need(set(planned) == set(methods), "plan must retain every catalog method")
        for key, item in planned.items():
            need(type(item.get("selected")) is bool, key + ": selected must be boolean")
            need(bool(item.get("reason")), key + ": missing selection reason")
            if methods[key]["selection"] == "core":
                need(item.get("selected") is True, key + ": cannot drop core method")
            if item.get("selected"):
                subset = item.get("cells", [])
                need(bool(subset) and len(subset) == len(set(subset)) and set(subset) <= cells,
                     key + ": invalid planned cells")

        def receipt(row, label, kind=None, revision=current, success=True, fresh=True):
            need(row.get("kind") in KINDS, label + ": invalid evidence kind")
            if kind:
                need(row.get("kind") == kind, label + ": requires " + kind)
            need(row.get("completed") is True, label + ": incomplete result")
            proof(row.get("proof"), label)
            if fresh:
                need(row.get("artifact_sha256") == revision, label + ": stale evidence")
                need(row.get("plan_sha256") == plan_hash, label + ": stale scope")
            if row.get("kind") == "EXECUTED":
                command, tool = bool(row.get("command")), bool(row.get("tool"))
                need(command != tool, label + ": declare one command or tool")
                if command:
                    code = row.get("exit_code")
                    need(type(code) is int and (success is None or ((code == 0) == success)),
                         label + ": failed/invalid exit")
                else:
                    # Initial finding evidence passes success=None and may record a failing tool run.
                    outcome = row.get("success")
                    need(type(outcome) is bool and (success is None or outcome is success),
                         label + ": tool success absent")

        def receipts(rows, label, kind=None, research=False, fresh=True):
            need(isinstance(rows, list) and bool(rows), label + ": missing evidence")
            for row in rows if isinstance(rows, list) else []:
                receipt(row, label, kind, fresh=fresh, success=True if fresh else None)
                if fresh:
                    need(row.get("kind") != "SIMULATED", label + ": predictions cannot close current evidence")
                if research:
                    need(row.get("kind") in {"EXECUTED", "OBSERVED", "PARTICIPANT"},
                         label + ": research cannot use invented participants/predictions")

        passes = report["passes"]
        ids = [p["id"] for p in passes]
        need(len(ids) == len(set(ids)) and set(ids) == set(methods), "retain exactly one row per method")
        for row in passes:
            key, result = row["id"], row.get("status")
            need(result in PASS_STATES, key + ": invalid pass status")
            item = planned[key]
            if not item.get("selected"):
                need(result == "OUT_OF_SCOPE" and bool(row.get("reason")), key + ": unselected row needs reason")
                continue
            need(result != "OUT_OF_SCOPE", key + ": selected method cannot disappear")
            if result != "PASS":
                need(bool(row.get("reason")), key + ": state needs a reason")
            if clean:
                need(result in {"PASS", "N_A"}, key + ": selected evidence incomplete")
                receipts(row.get("evidence"), key,
                         research=methods[key]["approach"] in {"study", "experiment"} and result == "PASS")
                if result == "PASS":
                    checked = row.get("checked_cells", [])
                    need(len(checked) == len(set(checked)) and set(checked) == set(item["cells"]),
                         key + ": incomplete cell coverage")

        findings = report["findings"]
        need(len({f["id"] for f in findings}) == len(findings), "duplicate finding id")
        for finding in findings:
            label = finding["id"]
            need(all(finding.get(k) for k in ("id", "methods", "locator", "impact", "reason", "action", "acceptance")),
                 label + ": incomplete finding")
            need(set(finding["methods"]) <= set(methods), label + ": unknown method")
            need(finding.get("severity") in SEVERITIES, label + ": invalid severity")
            need(finding.get("status") in {"OPEN", "BLOCKED", "FIXED"}, label + ": invalid finding state")
            receipts(finding.get("evidence"), label + " initial", fresh=False)
            if finding.get("status") == "FIXED":
                receipts(finding.get("verification"), label + " verification")
                need(all(r.get("kind") in {"EXECUTED", "OBSERVED", "ISOLATED"}
                         for r in finding.get("verification", [])), label + ": unverified repair")
                if finding.get("reproduced_correctness") is True:
                    regression = finding["regression"]
                    old = binding(regression["baseline_artifacts"], base)
                    need(old != current, label + ": regression needs changed artifacts")
                    need({r["id"] for r in regression["baseline_artifacts"]} == {r["id"] for r in report["artifacts"]},
                         label + ": baseline ids changed")
                    need(sorted(r["sha256"] for r in regression["baseline_artifacts"]) !=
                         sorted(r["sha256"] for r in report["artifacts"]), label + ": relabeled unchanged artifacts")
                    proof(regression["test"], label + " regression test")
                    before, after = regression["before"], regression["after"]
                    receipt(before, label + " before", "EXECUTED", old, False)
                    receipt(after, label + " after", "EXECUTED")
                    need(bool(before.get("command")) and before.get("command") == after.get("command"),
                         label + ": regression command changed")
                    need(before.get("test_sha256") == after.get("test_sha256") == regression["test"]["sha256"],
                         label + ": regression test changed")
            if clean and SEVERITIES.get(finding.get("severity"), 0) >= 2:
                need(finding.get("status") == "FIXED", label + ": unresolved Medium+")

        if previous is not None:
            old_plan = previous["plan"]
            need(old_plan["target"] == plan["target"], "cannot change the target of a resumed run")
            for field in ("outcomes", "invariants"):
                need(all(value in plan[field] for value in old_plan[field]),
                     "cannot weaken frozen " + field)
            old_cells = {c["id"]: c for c in old_plan["matrix"]}
            new_cells = {c["id"]: c for c in matrix}
            need(all(new_cells.get(k) == v for k, v in old_cells.items()), "cannot shrink/change frozen matrix")
            need(old_plan["runtime_required"] == plan["runtime_required"], "cannot drop runtime applicability")
            for key, old_item in old_plan["methods"].items():
                if old_item["selected"]:
                    need(planned[key]["selected"] and set(old_item["cells"]) <= set(planned[key]["cells"]),
                         key + ": cannot shrink selection/coverage")
            old_findings = {f["id"]: f for f in previous["findings"]}
            new_findings = {f["id"]: f for f in findings}
            need(set(old_findings) <= set(new_findings), "cannot erase finding history")
            for key in old_findings.keys() & new_findings.keys():
                need(SEVERITIES[new_findings[key]["severity"]] >= SEVERITIES[old_findings[key]["severity"]],
                     key + ": cannot demote findings to obtain clean")
                need(new_findings[key]["acceptance"] == old_findings[key]["acceptance"],
                     key + ": cannot rewrite finding acceptance during resume")

        if clean:
            need(report.get("mode") == "REPAIR", "CLEAN requires repair authority")
            sweep = report["final_sweep"]
            need(type(sweep.get("edits")) is int and sweep["edits"] == 0 and sweep.get("completed") is True,
                 "CLEAN requires complete no-edit sweep")
            need(sweep.get("artifact_sha256") == current and sweep.get("plan_sha256") == plan_hash,
                 "stale final sweep")
            checks = report.get("checks", [])
            need(bool(checks), "CLEAN requires executed checks")
            for check in checks:
                receipt(check, "required check", "EXECUTED")
            review = report["review"]
            receipt(review, "final review", "ISOLATED")
            need(bool(review.get("reviewer")) and review.get("verdict") == "PASS", "independent review absent/dissent")
            runtime = report["runtime"]
            need(runtime.get("required") is plan["runtime_required"], "runtime applicability changed")
            if runtime.get("required"):
                need(bool(runtime.get("identity")) and runtime.get("loaded_artifact_sha256") == current,
                     "loaded revision differs or is unknown")
                receipt(runtime["observation"], "running observation", "OBSERVED")
                receipt(runtime["entrypoint"], "running entrypoint", "EXECUTED")
            else:
                need(bool(runtime.get("reason")), "source-only limitation needs a reason")
    except (KeyError, TypeError, ValueError, OSError, AttributeError) as exc:
        errors.append("invalid ledger: " + str(exc))
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    cat = sub.add_parser("catalog")
    cat.add_argument("--family")
    cat.add_argument("--markdown", action="store_true")
    check = sub.add_parser("validate")
    check.add_argument("ledger", type=Path)
    check.add_argument("--previous", type=Path)
    finger = sub.add_parser("fingerprint")
    finger.add_argument("ledger", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "catalog":
            data, _ = catalogue()
            families = [f for f in data["families"] if not args.family or f["id"] == args.family]
            if not families:
                raise ValueError("unknown family")
            if args.markdown:
                print("# Application evaluation catalog\n\n" + data["scope_note"])
                for family in families:
                    print(f"\n## {family['id']} — {family['name']}\n")
                    for method in family["methods"]:
                        print(f"- **{method['id']} {method['name']}** — {method['question']}")
            else:
                print(json.dumps(dict(data, families=families), ensure_ascii=False, indent=2))
            return 0
        report = json.loads(args.ledger.read_text())
        if args.command == "fingerprint":
            print(json.dumps({"artifact_sha256": binding(report["artifacts"], args.ledger.parent),
                              "plan_sha256": digest(report["plan"]),
                              "catalog_sha256": sha(ROOT / "references/evaluation-catalog.json")}))
            return 0
        previous = json.loads(args.previous.read_text()) if args.previous else None
        errors = validate(report, args.ledger.parent, previous)
        print(json.dumps({"valid": not errors, "errors": errors, "evidence": "EXECUTED"}, indent=2))
        return 1 if errors else 0
    except (ValueError, TypeError, KeyError, OSError) as exc:
        print(json.dumps({"valid": False, "errors": [str(exc)]}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
