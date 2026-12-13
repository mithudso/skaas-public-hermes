# The skill format and its limits

## Package

A skill is a directory. Its name equals the `name` in `SKILL.md`. The directory holds `SKILL.md`, and any supporting files that the guide names, in subdirectories such as `references/`, `scripts/` or `assets/`.

A `reference` is a different kind of artifact: one Markdown file at the package root that is not `SKILL.md`. It is material to read and never instructions. A skill is the only kind that an agent loads and follows. Concept packs and concept nodes are reserved names and cannot be published yet.

## Frontmatter

`SKILL.md` starts with YAML between two lines of three hyphens.

| Key             | Rule                                                                                                                                                |
| --------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| `name`          | Required. Text. Lowercase letters and digits joined by single hyphens, no hyphen at either end. At most 64 characters. Equal to the directory name. |
| `description`   | Required. Text, not blank, at most 1,024 characters.                                                                                                |
| `license`       | Text, such as an SPDX identifier.                                                                                                                   |
| `compatibility` | Text, at most 500 characters.                                                                                                                       |
| `metadata`      | A mapping of text keys to text values. Quote numbers and booleans. `metadata.version` is the release version when you do not pass one.              |
| `allowed-tools` | Text separated by spaces, or a list of text.                                                                                                        |

Routing lists are optional: `keywords`, `triggers` and `when_to_use`, each a string or a list of strings, at the top level or under `metadata`. Items are cut at 500 characters and a list keeps at most 64. Text after a `SKIP:` label in an item earns no credit.

Relations are an optional `relations` list. Each item has `type` and `target` (an artifact address without a selector), and may have `revision` (a release hash) and `reason`. The declared types are `broader`, `part_of`, `requires`, `defers_to`, `uses_evidence_from`, `covers`, `related_to`, `derived_from` and `supersedes`. `broader` and `requires` must not form a cycle. The service computes `collides_with` and `co_loaded_with` itself, so do not declare them.

Quote a description that holds a colon. A value of the wrong type is reported as an audit finding for that field.

## Limits

| Thing                      | Limit                                                              |
| -------------------------- | ------------------------------------------------------------------ |
| Entry file                 | 2 MiB                                                              |
| One file                   | 32 MiB                                                             |
| One release                | 256 MiB, 4,096 files                                               |
| Body of `SKILL.md`         | 500 lines or about 5,000 tokens is the guidance (SIZ-001, SIZ-002) |
| Reference depth            | One level: link every file from `SKILL.md` (SIZ-003)               |
| Pinned set of a repository | 50 skills                                                          |

A release is immutable and identified by a hash over each file's path, content hash, size and executable bit. The same files always give the same hash.

## Destinations

| Destination                        | What it needs                                                                                                                                                                                                                                                                                                                                             |
| ---------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Any agent through MCP or the CLI   | The format above.                                                                                                                                                                                                                                                                                                                                         |
| Claude apps upload (`claude-apps`) | A description of at most 200 characters with no angle brackets. Frontmatter keys other than `name`, `description`, `license`, `allowed-tools`, `metadata` and `compatibility` are removed by the export. The audit profile `claude-apps-upload` is stricter and accepts `name` and `description` only. A name with no reserved word. One `SKILL.md` only. |
| Claude Skills API (`claude-api`)   | A name without `claude` or `anthropic`, a description with no markup, one `SKILL.md`, at most 30 MB uncompressed.                                                                                                                                                                                                                                         |

Destinations change their limits. Check the current documentation of a destination before you rely on a number here.

## Bundles

`skaas export <directory> --format zip|skill --target default|claude-apps|claude-api --out <file>` writes an archive. A skill with a secret in it is refused. The result lists every change that the profile made and the archive's hash.
