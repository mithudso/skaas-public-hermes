# Run records, evidence and continuation

Resolve helper/resource paths from the installed skill directory. The helper is
stdlib-only, offline and read-only. It does not inspect an application, choose
features, run tests, install anything, or decide whether a judgment is true.

## Catalog and selection

```sh
python3 "<skill-directory>/scripts/app_check.py" catalog --family F23
python3 "<skill-directory>/scripts/app_check.py" catalog --markdown
```

The JSON catalog is authoritative. A method inherits the family's applicability,
prerequisites, procedure, evidence rules, Medium trigger, repair options and
verification. Its explicit `selection` and `approach` take precedence. `core`
methods are selected. `conditional` methods require a matching capability or an
evidenced requirement. `study` and `experiment` require existing relevant evidence
or an explicitly authorized study scope. An experiment-design review is not
authorization to launch the experiment. Preserve a row for every catalog method.

Add a new method when the commissioned domain exposes a missing evaluation lens.
Version the catalog, update its count in the skill, retain old IDs, and explain
the scope expansion. Do not invent missing methods to avoid evaluating an existing
one. Overlapping methods may share one root-cause finding.

## Ledger

Save the immutable original request and versioned continuation in the target's
established locations. Keep private data and raw operational captures outside
published repositories. A ledger has the following structure; the skeleton omits
the 240 actual method rows and is not a passing example:

```json
{
  "schema_version": 1,
  "version": "1.0.0",
  "delta": "Initial scoped application assessment",
  "mode": "REPAIR",
  "status": "NEEDS_EVIDENCE",
  "target_edits": 0,
  "artifacts": [{"id": "application", "path": "source-manifest.txt", "sha256": "actual file hash"}],
  "artifact_sha256": "computed artifact binding",
  "plan": {
    "target": "Stable application identity and environment boundary",
    "outcomes": ["Complete the documented primary job without duplicate entry"],
    "invariants": ["Keep existing authorization and data-loss protections"],
    "catalog_sha256": "exact evaluation-catalog.json hash at planning",
    "runtime_required": true,
    "matrix": [{"id": "export-owner-error", "surface": "CLI", "role": "owner", "journey": "export", "state": "error"}],
    "methods": {"F01.01": {"selected": true, "reason": "Core primary-job assessment", "cells": ["export-owner-error"]}}
  },
  "plan_sha256": "computed plan binding",
  "passes": [],
  "findings": [],
  "opportunities": [],
  "attempts": [],
  "sweeps": [],
  "checks": [],
  "runtime": {"required": true},
  "final_sweep": {},
  "review": {}
}
```

Use stable artifact IDs across source, snapshots and installation. Include every
source/configuration/dependency file that can affect the declared result, or an
actual complete source/deployment manifest with hashes and explicit absent/added
paths. Preserve external data/build identities as actual captures. Changing a
manifest's declaration without checking its inputs proves nothing.

`plan.target` identifies the application and environment boundary; put changing
source/build revisions in the artifact/runtime records, not in this stable name.
The plan is frozen before repair. Add cells/methods only through recorded scope
expansion. Preserve every previously selected method, its cells, old cell meanings,
runtime applicability, outcomes, invariants, finding acceptance criteria, and all
finding IDs. The validator checks the catalog's actual current hash against
`plan.catalog_sha256`; changed definitions require a replanned scope and newly
collected affected evidence, not relabeling old receipts. User-requested goal or
acceptance changes and scope reduction start a new
run with a reference to the earlier unresolved ledger.

Compute bindings from real bytes and the actual plan. Record each artifact's
real SHA-256 first (for example `shasum -a 256 "<file>"`); `fingerprint` exits 2
with `stale artifact hash` when a recorded value differs from the file. A relative
artifact or `proof` `path` resolves against the ledger file's directory, not the
current directory; an absolute path also works. Quote every path argument in the
shell: a ledger or skill directory can contain a space.

```sh
python3 "<skill-directory>/scripts/app_check.py" fingerprint "<ledger.json>"
```

First record the returned `catalog_sha256` in `plan.catalog_sha256`, then rerun
fingerprint so `plan_sha256` includes it. Copy the final artifact/plan bindings into
the ledger and receipts collected for that revision and scope. This is bookkeeping,
not evidence that a prior operation was rerun.

Each pass row has `id`, `status`, `reason`, `checked_cells`, and `evidence`.
Statuses are `PASS`, `N_A`, `PARTIAL`, `UNAVAILABLE`, `OUT_OF_SCOPE`.
Selected PASS rows must check exactly their planned cells. N_A requires a factual
reason plus evidence of non-applicability. Unselected rows require OUT_OF_SCOPE
and the pre-repair reason. Missing selected evidence prevents CLEAN.

Each confirmed finding has `id`, `methods`, `locator`, `impact`, `reason`,
`severity`, `status`, `action`, `acceptance`, `evidence`, and later `verification`.
Also retain confidence, alternatives, benefit/effort/risk, dependencies and rollback
in the human record. Severity is Critical/High/Medium/Low/Nit. State is
OPEN/BLOCKED/FIXED. Deferred confirmed work stays OPEN or BLOCKED. Unsupported
feature ideas go in `opportunities`; they are not disguised Medium findings.

## Receipts

Every receipt records the actual operation and immutable proof:

```json
{
  "kind": "EXECUTED",
  "completed": true,
  "command": "exact command actually executed",
  "exit_code": 0,
  "artifact_sha256": "binding at execution",
  "plan_sha256": "scope at execution",
  "proof": {"path": "actual-result.log", "sha256": "exact log hash"}
}
```

EXECUTED has exactly one `command` with its integer exit code or one `tool` with
a boolean `success`. Current evidence (pass evidence, checks, verification, runtime) needs exit
code 0 or `success: true`; a finding's initial evidence may record a failing
command or `success: false`. Keep stderr, final exit and underlying logs; never let a
successful log reader hide a failed check. OBSERVED uses real running actions and
captures. PARTICIPANT uses actual authorized research. EXPERT is a locatable
inspection judgment. SIMULATED remains a prediction and cannot fill a current
PASS, repair verification, executed check, observed runtime or independent review.
ISOLATED identifies an actual separate reviewer and preserves its real output.

Initial finding evidence can describe an older or failing state. A FIXED finding's
verification must be current and EXECUTED, OBSERVED or ISOLATED. A subjective
product judgment needs meaningful review/replay, not an invented test failure.

For a reproduced correctness bug, set `reproduced_correctness: true` and provide
`regression` containing `baseline_artifacts`, `test` (path/hash), `before` and
`after`. Baseline/final artifact IDs match, actual content hashes differ, and both
receipts use the same command and `test_sha256`. Before binds to the actual baseline
and exits nonzero; after binds to current artifacts and exits zero. A complete
source manifest can represent added/deleted paths without fabricating baseline
files. An unavailable reproduction remains an explicit verification gap.

For CLEAN, `checks` is a nonempty list of all required completed EXECUTED checks.
`final_sweep` has `completed: true`, integer `edits: 0`, and current artifact/plan
bindings. Preserve per-sweep timing, counts and attempts in `sweeps`; finish a full
current selected-method sweep after any edit. Record blocked IDs at each boundary.

`review` is a current ISOLATED receipt with `reviewer` and `verdict: PASS`; it is
not the author's self-review. `runtime.required` equals the frozen plan boolean.
When true, include `identity`, `loaded_artifact_sha256`, `observation` (OBSERVED)
and `entrypoint` (EXECUTED). Verify the actual installed command or running journey.
When false, provide an explicit source-only limitation in `reason`. Never turn it
off merely because the runtime is unavailable.

Validate at checkpoints, including resume consistency with the preserved prior
ledger, and at the final gate (`-B` keeps the test run from writing `__pycache__`
into the installed skill directory):

```sh
python3 "<skill-directory>/scripts/app_check.py" validate "<ledger.json>"
python3 "<skill-directory>/scripts/app_check.py" validate "<ledger.json>" --previous "<prior-ledger.json>"
python3 -B -m unittest discover -s "<skill-directory>/scripts" -p 'test_app_check.py'
```

Exit 0 means declared evidence is consistent with the supplied files/plan. Exit 1
means the ledger failed a requirement. Exit 2 means input could not be loaded.
Only a `CLEAN` ledger is checked against every receipt: per-method evidence and
cell coverage, `checks`, `final_sweep`, `review` and `runtime`. Any other status
is checked for plan and catalog bindings, row retention, finding fields, finding
evidence and `--previous` resume rules, so exit 0 there is a checkpoint, not
convergence.
Hashes and row counts cannot establish honest observations, complete application
coverage, business impact or independent authorship. The agent must inspect those.

## Report and continuation

Each new invocation permits at most **three independent final reviews**. Record
each attempt against the exact artifact it reviewed. A changed source invalidates
a prior review for current acceptance; never relabel an old review or rewrite a
completed run's original review limit. Remaining Medium+ dissent after the third
review exits `REVIEW_DISSENT`. The complete-sweep ceiling remains unchanged.

Report purpose/scope and evidence limits first, then the changes by action
(preserve/add/fix/adjust/streamline/subtract/automate), confirmed findings versus
opportunities, each sweep's method coverage and edits, checks with real outcomes,
source and loaded identity, remaining gaps, final status, delivery and rollback.
State measured benefits separately from predicted benefits. Do not label a
constrained partial audit "world class" or imply that local tests prove adoption.

Increment `version` and `delta` at every checkpoint. Save the current phase,
unresolved IDs, completed/invalidated methods, attempts and exact next action.
Resume without repeating accepted work when its source, data, plan and evidence
bindings remain valid. A changed source invalidates affected checks; a changed plan
requires new current coverage and review. Never erase earlier failed attempts.
