# Audit ledger and run receipt — code-deep-optimizer

> Reference for `code-deep-optimizer`. SKILL.md § Architecture step 1 and § Report format point
> here. Resolve the selected optimizer directory from its `SKILL.md`, independently of the
> target repository. The engine is `${HERMES_SKILL_DIR}/scripts/cdo_ledger.py` (stdlib). Use its
> absolute path from any working directory; check it with
> `python3 "${HERMES_SKILL_DIR}/scripts/cdo_ledger.py" --help`.

Every command below uses that verified absolute helper path. `--repo <R>` always names
the target repository; its default of the current directory must not select the optimizer
repository by accident. Quote `<R>` and every `<file>` in the shell: either can contain a space.

Resolve the helper from the installed or release-pinned skill; pass the target checkout separately with `--repo <R>`. In read-only/report mode `plan` can read an existing ledger, but `begin`, `record`, `pass`, `receipt` and `prune` write. Emit the receipt's pass states and file read ranges in the report instead. In write-enabled runs, record an assigned file as reviewed only after all its assigned line ranges have been read. A partial read must remain pending, even when its hash matches. Expose the missing ranges in the report.

## Where it lives

`<target repo>/.cdo/ledger.json`, committed with the repo. It is deterministic JSON (sorted keys),
so a re-run that changes nothing produces no diff. Files carry the git blob sha (`git hash-object`),
not an mtime.

## Read-only mode

Under `--read-only` or `--report`, do not invoke `begin`, `record`, `pass`, `receipt` or `prune`: they persist ledger state. `plan` and `status` only read it, so run them to get the plan; they create nothing. Compute the in-memory receipt yourself, with every pass, coverage and reason. No .cdo file or telemetry is created or updated.

## Run protocol (repo write mode)

1. `python3 "${HERMES_SKILL_DIR}/scripts/cdo_ledger.py" begin --repo <R> [--full] [--quick]`
2. `python3 "${HERMES_SKILL_DIR}/scripts/cdo_ledger.py" plan --repo <R> [--full] [--max-files N] --json` — this list **replaces** the
   Stage-1 enumeration. Reasons: `new`, `changed`, `quick-only` (triage is not coverage), `partial` (blocked, incomplete or non-CLEAN), `contract-changed` (legacy/revised coverage contract), `full` (`--full` ignores the ledger). Files not in the list are reported as
   "unchanged since last review" and are not re-read. Files cut by `--max-files` stay unrecorded,
   so the next run picks them up first; emit them as the ready-to-run follow-up.
3. Run the passes as usual. The top level (not a per-file subagent) records each file after its passes complete and its read ranges are confirmed:
   `python3 "${HERMES_SKILL_DIR}/scripts/cdo_ledger.py" record --repo <R> --passes C1,C2,... --findings <n> --verdict <CLEAN|...> <file>`
   The helper locks `.cdo/` while it writes, so a second recorder waits instead of losing an update.
   Record only the passes that actually ran on that file; repo-scope passes (M3, T2, T3) are
   recorded once with `pass <ID> --repo <R> --state ran`.
4. A pass that did not run: `python3 "${HERMES_SKILL_DIR}/scripts/cdo_ledger.py" pass <ID> --repo <R> --state na|blocked --reason "<why>"`.
5. `python3 "${HERMES_SKILL_DIR}/scripts/cdo_ledger.py" receipt --repo <R> --status <Status>` and paste the output into the report as
   section "Passes that ran". Exit 2 means a pass has no row at all: the skill's skip protocol says
   "never silently dropped", so go back and run it or record the reason with `pass`, then run
   `receipt` again. A receipt that exits 2 leaves the run open for exactly this; only a clean one
   closes it. A usage error (unknown flag, missing `--passes`) also exits 2, with an `error:` line
   and no table: only a table ending in `Silently dropped (skip protocol violation)` means a pass
   has no row.

`--scope=changed` and `--scope=<paths>` still work; the ledger only narrows the default repo scope.
Only a current-contract CLEAN review with every file-level pass recorded as run or explicitly N/A with a factual reason counts as complete. Partial/blocked rows stay in the next plan. Use `record --passes <ran-ids> --na-passes <ids> --na-reason "<absence>" --verdict CLEAN <file>` only after full verification. Unknown legacy contracts are requeued; a content hash alone is not coverage.

A file whose sha changed after review (including by this run's own fixes) is re-recorded at its
new sha after the final verify, so an applied fix does not make it look "changed" next time.

## `--full`

Ignores the ledger for planning and still records results. Use it after a cdo version bump that
adds passes, or when the owner asks for a whole-repo audit. Do not use it as the default.

## Receipt (end of every run)

The receipt lists all 18 fix-track passes plus conditional M5 with state (`ran`, `na`, `blocked`),
the number of files each covered, the mode, the Status, files reviewed this run, and ledger
coverage (`covered of total`, remaining). It is the answer to "what did this run actually do".
