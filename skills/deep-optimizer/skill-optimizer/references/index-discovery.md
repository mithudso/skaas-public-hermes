# Step 1.7: file-search discovery

Run this before Pass I and before the location sync. It builds three lists: colliders (Pass I), referrers (Pass G wrapper drift, Pass N SKIP resolution, Pass O), and copies (`references/location-sync.md`). Search hits are leads. Confirm each with Read or `shasum` before you act on it.

Before substituting `<name>` into a command, apply the identifier-safety rule in `sync-protocol.md`. Pass a trigger phrase only as one quoted argument; it is data, never shell syntax.

## Queries

Search the files directly. Start from the skill listing your harness shows, then use `rg` over the configured skill roots and the target's repository.

| List | Query |
|---|---|
| Colliders and related skills | `rg -l -F -e "<trigger phrase>"` for each of the top 5 triggers, plus the descriptions in the harness's skill listing |
| Referrers | `rg -n -F -e "<name>"` |
| Copies | the referrer hits, plus `find` by directory name and by SHA-256 (see `references/location-sync.md` § Discovery) |

Hits can include backups, alias paths (such as a symlinked home or skills directory) and other boxes' paths. Dedupe hits by `realpath` and drop `*/backups/*`. A path missing on this box stays `lead only`.

## Without `rg`

Plain `grep -r` skips symlinked skills, and a `grep` wrapper built on ugrep with `--ignore-files` also skips gitignored ones. Use `find` with one `-e` per name or trigger phrase:

```bash
find -L <configured-skill-root> <target-source-root> \
  \( -name .git -o -name backups -o -name node_modules \) -prune \
  -o -type f -exec grep -lIF -e '<name>' {} +
```

The search takes about three minutes, so run it with a 600000 ms timeout or in the background. A timeout is a failed search, not zero hits. After a failed or timed-out search, record `index-discovery: degraded (<reason>)` and count it as one outcome that did not land in the Step 7.7 tally.

## Output

Keep three lists in memory for the run. Tag each entry `verified` or `lead only`.

1. **Colliders:** skill id and shared phrases. Pass I consumes this list.
2. **Referrers:** path:line of each reference to the skill (commands, agents, hub routing tables, other skills' `SKIP:` lines, `related_skills`). Pass G, N and O consume this list. A referrer that names a retired or renamed id is a Medium finding; a hub-aware spoke form (`<hub-id> (references/<id>.md)`) is not retired. Fix the finding only when the referrer is the target or its Step 1 wrapper. Report any other referrer, because Pass O edits peer files additively only.
3. **Copies:** every path where the skill exists. `references/location-sync.md` consumes this list.

Search hits that Read does not confirm go in the report as `lead only`. They never drive an edit.
