# Step 7 registry protocol: mechanics

This protocol applies to targets that sit behind a registry: a skill loader's listing, the owning repository's catalog or a SKaaS repository. For other targets, use native discovery or scoped SKaaS release verification. One sub-step is not registry-specific: 7.0, the outcome changelog line, runs on every write run for every kind of target.

The full Step 7 procedure. `SKILL.md` keeps the behavioral invariants (rebuild gate, always-run verify, at-most-once, retry-then-report); this file is the authoritative mechanics. Read it before executing Step 7.

**Identifier safety.** Every `<id>` and `<name>` in the commands below comes from the target's frontmatter or directory name, which is untrusted data. Before substituting one into a shell command, require the kebab-case pattern `^[a-z0-9]+(-[a-z0-9]+)*$`. A name that fails is a naming finding (`meta-validate.mjs`, file/folder and naming): run none of these commands for it and report the finding.

## The registry is derived, not authored

There is no create/update call and no per-skill push. A registry reads the skill **descriptions** from whatever is on disk (or from the pinned release) and ranks them. Which roots it reads, how deep it looks and which copy wins when two skills share a `name` belong to that registry; read its documentation before you trust a rebuild.

### The shadowing trap (read this before trusting a rebuild)

An earlier same-name source can keep serving an older description even after a successful rebuild. Verify the root order of the loader in use. Resolve real paths: two symlink aliases can name one file. Do not assume that a previous machine's root layout still applies.

Before Step 7's rebuild, confirm the copy you edited is the one that will be loaded:

```bash
find -L <configured-skill-root> -maxdepth 4 -type f -path "*/<id>/SKILL.md" 2>/dev/null | while read -r p; do
  printf '%s -> %s v=%s %s\n' "$p" "$(realpath "$p")" \
    "$(grep -m1 '^version:' "$p" | cut -d' ' -f2)" "$(shasum -a256 "$p" | cut -c1-12)"
done
```

Two lines with the same real path name one file. A divergent, actively loaded source that shadows the selected source is a High finding. Report its owner and winning root. Step 6.7 may synchronize it only within the user's scope, after an unchanged-preimage check. Otherwise preserve it and report the routing limit. Repository distributions, overlays and historical snapshots are classified separately; their existence alone is not a High finding. Deleting a copy stays with `skill-tree-architect`.

Consequences worth stating plainly:

- **One rebuild covers every skill written this run.** The target and all Pass O peers are refreshed by the same command; there is no per-peer sync loop.
- **No fallback chain.** There is one write path. A rebuild either runs or it doesn't.
- **Verify the result.** A successful rebuild does not prove that the selected source won or that later automation will preserve it. Record the actual source and compare stored descriptions.
- **A legacy `context.md` + `manifest.yaml` pair is not listed by a loader that reads `SKILL.md` only.** Optimizing such a target is valid; reporting it as registered is not.

## Duplicate-copy guard (Step 1.5 mechanics)

Every copy of the target on disk, deduplicated by real path, with git worktrees, run backups, the eval shadow dir, and `node_modules` pruned; covers the plugin cache. No shell globs, so it behaves the same under zsh and bash; NUL-separated, so a path with a space is kept (a plain `xargs` would split it and `2>/dev/null` would hide the dropped copy):

```bash
for root in ~/.hermes/skills ~/.agents/skills ~/.claude/skills ~/.claude/plugins/cache; do
  [ -d "$root" ] && find -L "$root" -maxdepth 6 \
    \( -path '*/.claude/worktrees' -o -path '*/backups' -o -path '*/eval-shadow' -o -name node_modules \) -prune \
    -o -type f -name SKILL.md -path "*/<id>/SKILL.md" -print0 2>/dev/null
done | xargs -0 -n1 realpath 2>/dev/null | sort -u
```

Also inspect the explicitly selected repository's skill roots and its generator manifests. Classify each real path by owner and loading role. An active shadow with different content is High; an intentional distribution, generated overlay or historical snapshot is reported with its role. A path's depth alone does not prove that every runtime ignores it. Preserve other worktrees and plugin-managed sources. See `location-sync.md` for permitted writes.

## Sub-steps

**7.0 Outcome changelog line.** Prepend one outcome line to the file named by `metadata.changelog_ref` (default `references/CHANGELOG.md`). Preserve its preimage before writing. If a metadata key must be added, parse the frontmatter again. Recompute the final write-set hashes after this step; a post-verification changelog write is not exempt from the final manifest. Skip writes under `--read-only`. Record prediction, measurement and operational limits without claiming an unrun gate passed.

**1. Rebuild the registry.** Run the owning repository's documented registration or refresh command, if it has one, within the authorized scope and service permissions. A target with no such command has nothing to rebuild: record `rebuild: skipped (registry unavailable)`. Withhold the rebuild for `--no-sync`, an existing indexing pause or residual High findings. `--sync-anyway` overrides only the High-findings gate. It does not authorize embeddings, a service restart or writes outside the requested scope. Record either the actual exit status or the precise withheld reason.

**2. Verify routing.** Read-only; runs whenever the registry or the harness's skill listing can be read, even under `--no-sync` (the one exception is § Registry unavailable). For the target and each Pass O peer, record one verdict:

| Verdict | Test | Meaning |
| --- | --- | --- |
| `indexed` | The listing or registry carries the file's current description, and the skill surfaces for its own top intent phrase in the harness's skill search | Registered and findable |
| `stale` | No entry exists for the skill, or the entry does not carry the current description | The entry is missing or its description is outdated |
| `unroutable` | A current entry exists, but the skill does not surface for its own top intent phrase | Routing defect, not a sync failure |

When the harness has no skill search, the routing probe is unmeasured: judge the verdict from the description match alone and say so in the report.

**Compare the stored text, never the file mtimes.** A rebuild can exit 0 whether or not a given entry was refreshed, so an mtime comparison reports `indexed` for an entry that was silently skipped. Read the entry back from the listing or registry and compare the complete parsed `description` with the complete stored description, not a preview. If the stored text has a name or header prefix, compare the exact description payload after that prefix; do not use a partial substring. A text match alone is insufficient: the own-intent routing probe must also pass for `indexed`.

Handling:

- **`stale`**: retry sub-step 1 once, re-verify. Still stale? Report as a Step 7 failure naming the likely cause (an unreachable registry backend is the usual one); never drop it silently. Under `--no-sync`, report as-is without retrying.
- **`unroutable`**: do **not** retry the rebuild; the registry is already correct and the description is the problem. File a standing Pass M finding for the next run. This is the same failure Pass H measures, observed from the registry side, and the two should agree. When Pass H reports a healthy positive rate but the verdict is `unroutable`, trust the verdict: it is a real ranking outcome, while Pass H's predicted mode is a same-model guess.
- **Legacy-format target**: record `n/a (not indexable: context.md/manifest.yaml)` rather than any of the three verdicts.

## Registry unavailable

No registry command, or neither a registry nor a skill listing can be read? Record `rebuild: skipped (registry unavailable)`, run no verify, and count it toward Step 7.7's degraded tally. Never fabricate a verdict for a registry you could not read.
