# Final report format

Load this reference during shared finalization. These templates are the Step 6a–6e-bis
output formats; they do not authorize writes or override the selected mode.

## 6a. Iteration summary table
```
| Iter | Blocking | Major | Medium | Minor | Nits | Action |
|------|----------|-------|--------|-------|------|--------|
| 1    | 0        | 3     | 5      | 4     | 2    | Fixed B+M+Med; deferred rest |
| 2    | 0        | 0     | 0      | 3     | 1    | Converged ✅ |
```

## 6b. Pass scorecard (final state)
```
| Pass  | Name                    | Final status                            |
|-------|-------------------------|-----------------------------------------|
| 0     | Domain awareness        | ✅ pass                                 |
| 3.5   | Terminology consistency | ✅ pass (3 terms standardized)          |
...
```

## 6c. Top-5 most impactful edits
Give one sentence on why each change mattered.

## 6d. Deferred issues
Minor/nit findings not applied (and Medium findings in `--minimal` mode).

## 6e. File confirmation
```
[after a guarded write and verified readback: Document written to <file path>; review status <terminal status>]
[unchanged: No eligible changes; target left unchanged.]
[otherwise: <terminal status> — <what remains; do not certify optimization>]
   Original: [N] words → Optimized: [N] words ([±N%])
   [if |word delta| >10%: justified by — <Step 5.5 check-4 mapping: growth → Blocking/Major completeness findings; shrinkage → Pass 12 cleanup / terminology collapse / voice tightening>]
   [if report receipt succeeded: findings report → [filename].ddo-report.md]
   [if annotation receipt succeeded: annotated version → [filename].annotated.md]
   [if artifact failed/conflicted: <artifact status and recoverable output path>]
   Changes: [N] edits across [N] sections ([N] Blocking, [N] Major, [N] Medium)
   [only after an in-place write with a verified snapshot: restore with `cp <shell-quoted-absolute-snapshot> <shell-quoted-resolved-target>`]
```

## 6e-bis. Coverage & confidence caveats (emit in every mode that produces output — including `--read-only` and `--annotate`; use the "Reviewed at the selected depth" line when none apply)
```
⚠️ Coverage limits:
- [if >2000 lines: "Partial review — only high-risk sections audited. Not reviewed: <list>."]
- [if small profile ran: "Small-document profile: selected-depth passes retained; diagnostic bundles merged."]
- [if reduced depth: list the quick/voice-only checks that were skipped.]
- [if required reference, reviewer, or source was unavailable: identify the uncovered checks.]
- [if any claim left unverifiable: "Unverifiable claims: <N> — NOT confirmed against a source (flagged inline in write modes; listed here under `--read-only`/`--annotate`); verify before relying on them."]
- [if --minimal: "Medium findings deferred, not fixed: <N>."]
```
If none apply, state: "Reviewed at the selected depth; no coverage limits triggered."
