# Post-sync steps 7.5-7.7

The three steps that run after Step 7's registry rebuild and before Step 8's report. `SKILL.md` keeps a one-paragraph summary and this pointer; this file is authoritative. Read it before executing Step 7.5.

## Step 7.5 — Compress optimized skill (opt-in)

**Default off.** Run only when caller passes `--compress`. Compression is a phrasing-level saving applied to what is usually a structural problem: when a body is over the Pass J budget, the fix is extraction to `references/` (Pass J), which cuts the same tokens without costing readability. Reach for compression only after extraction has already run and the body is still over budget.

- Invoke `caveman:caveman-compress` skill on target file path.
- Applies only to Markdown skills (`SKILL.md`); skip legacy `context.md` files.
- `caveman-compress` backs up original as `SKILL.md.original.md` automatically, so no separate action is needed. Sweep that backup out of the skill dir once the run is verified; a stray `*.original.md` is a second copy of the skill sitting next to the real one.
- **Verify the compressed candidate before keeping it.** Save the already verified uncompressed artifact first. Re-run strict YAML parsing, the description cap, and the blind content gate from Step 6 using an unused blind-dispatch slot (maximum two per invocation). No slot remains, or a corroborated Medium+ cannot be resolved within the existing iteration budget? Restore the verified uncompressed artifact and report `compress: skipped (verification budget unavailable or residual finding)`. Never report a compressed artifact as clean solely from a routing check.
- **Refresh only indexed changes.** A registry indexes descriptions, not body text. Compare the description before and after compression. If it changed, refresh and re-verify under Step 7's existing `--no-sync` and High-findings gates; body-only changes need no registry rebuild.
- Skip when `--compress` absent, skill has `category: hub` (hub router prose density carries deferral semantics losing precision under compression), or running in `--meta` mode (no content optimized this run).
- `caveman:caveman-compress` unavailable or errors? Record `compress: skipped (unavailable or failed)` and continue; the step is non-blocking.
- Record outcome in Step 8 report: `compress: done (n → m lines)` or `compress: skipped (<reason>)`.

## Step 7.6 — Refresh skill-library index (SKILLS-INDEX)

The run changed the target's `description`, `triggers`, and `version`, and `--compress` may have changed its byte size, so the consolidated cross-family index at `<configured-index-root>/SKILLS-INDEX.{json,md}` is now stale. This step is the post-completion hook that keeps it fresh:

- **Regenerate:** run `node <configured-index-root>/gen-skills-index.mjs`. It re-reads every `SKILL.md` in a bounded parallel pass and rewrites both `SKILLS-INDEX.json` and `SKILLS-INDEX.md`.
- **Gate:** then run `node <configured-index-root>/gen-skills-index.mjs --check`; it must exit 0. A non-zero (`STALE`) exit means the regenerate did not land, so re-run it once and re-gate.
- **Checkout that is not the installed root.** The generator writes the root it runs from into `skillsRoot` and every `path` row. From a repository clone or a worktree, add `--portable` to both commands so the rows keep the canonical install paths. Without it, one changed skill rewrites every row of the index.
- **Scope first.** This local artifact is independent of the registry. Under `--no-sync`, run `--check` only and report the result. In `--meta`, refresh it only when it indexes the changed source and the destination is within the authorized write scope. A repository-only run does not rewrite an unrelated installed-library index. If those conditions do not hold, inspect with `--check` when available and report the scope limit.
- **Non-blocking:** generator unavailable or errors? Record `index: skipped (<reason>)`, continue.
- Record outcome in Step 8 report: `index: refreshed (N skills)` or `index: skipped (<reason>)`.

## Step 7.7 — Degraded-run rule

Steps 7.5 and 7.6 are each individually non-blocking, which on its own lets a run skip all of them and still report `converged`. Count them together instead:

- Tally the post-sync outcomes that did not land: `compress: skipped` (only when `--compress` was actually passed), `index: skipped`, `index-discovery: degraded (<reason>)` from Step 1.7 (`references/index-discovery.md`), `rebuild: skipped (registry unavailable)` from Step 7 (`references/sync-protocol.md`), plus a Step 7 verdict of `stale` or `unroutable`.
- A skip that the run's mode causes is not tallied: `--read-only` skips Steps 7.5 and 7.6, and `--no-sync` or the `--meta` scope limit can reduce Step 7.6 to a check. Report the line (for example `index: skipped (--read-only)`) and leave it out of the count.
- **Two or more ⇒ exit status `DEGRADED`, not `converged`.** The content work still stands and the files are still written; `DEGRADED` says the surrounding index and registration state is not known-good, so an orchestrator knows to re-run Step 7 rather than trust the routing surface.
- One or zero ⇒ normal exit status; the individual outcome line still appears in Step 8.
- `DEGRADED` never withholds writes and never re-enters the convergence loop; it is a report-and-exit signal only.
