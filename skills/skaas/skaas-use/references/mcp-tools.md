# The five skill tools

These are the five skill read tools of the MCP endpoint. Each is read-only and changes nothing on the server. An organization endpoint also serves the meeting memory, documents, work tracking, handoff, board and work queue tools, many of which write: their own descriptions say what each does. A tool that fails returns an error result whose first line is `CODE: message`, so the stable code is in the text.

## skill_search

Needs the `skills:search` scope.

| Argument         | Meaning                                                                                  |
| ---------------- | ---------------------------------------------------------------------------------------- |
| `query`          | Required. The task, in plain words. Not blank.                                           |
| `top`            | Number of hits, 1 to 20. Default 5.                                                      |
| `mode`           | `hybrid` (default), `lexical` or `semantic`.                                             |
| `repo`           | Only this repository, by slug or identifier. Leave it out on a repository endpoint.      |
| `repos`          | Only these repositories, up to 50 slugs or identifiers.                                  |
| `kinds`          | Only these kinds: `skill`, `reference`, `concept_pack`, `concept_node`.                  |
| `min_confidence` | From 0 to 1. Below it the response abstains and returns no hit.                          |
| `max_tokens`     | A budget for the whole response, 100 to 100000. The server drops the lowest hits to fit. |

The result holds:

- `hits`: each with `id`, `address`, `kind`, `name`, `description`, `release_sha256`, `guide_sha256`, `version`, `audit`, `score` and `why`.
- `abstain`: true when nothing is confident enough. Then `hits` is empty.
- `degraded`: true when a channel that the mode needs failed. The hits came from the others.
- `confidence`: of the best hit, 0 to 1, or null.
- `diagnostics.channels`: the state of the `exact`, `lexical` and `semantic` channels, with timing and a stable error code for a failed one.
- `ttlMs` and `cacheScope`: how long you may reuse the answer.

`why` shows which channels found a hit and its rank in each, plus the matched terms. A semantic match with no shared words means the hit is close in meaning. It is not an exact name match.

## skill_catalog

Needs `skills:read`. Pages the routing metadata of every skill that the scope serves: `id`, `name`, `kind`, `description`, `routing`, `release_sha256` and `updated_at`. It never returns a body. Use it to keep a local cache, not to choose a skill.

Arguments: `after` (the `next_after` of the last page, empty for the first) and `limit` (1 to 500, default 200). Stop when `next_after` is null.

## skill_get

Needs `skills:read`. Reads one page of the guide of one skill.

| Argument          | Meaning                                                                                |
| ----------------- | -------------------------------------------------------------------------------------- |
| `skill_id`        | Required. An identifier such as `sk_...` or a human address such as `org/repo/name`.   |
| `expected_sha256` | The `release_sha256` of the hit. Leave it empty only when you accept the current head. |
| `offset`          | Character offset to start at. Default 0.                                               |
| `max_chars`       | Page size, 1 to 32000. Default 16000.                                                  |

The result holds the page `text`, `offset`, `end`, `total_chars`, `truncated` and `next_offset`, and also the `kind`, the `version`, the `state` of the skill, the `audit` summary, a `deprecation` notice or null, a `yanked` notice or null, the `resources` (the files of the release) and the `relations` that the release declares.

Read the relations. A `requires` relation names a skill this one needs. A `defers_to` relation names a skill that is the better choice for some other task. Load them the same way, by search or by address, and pin them too.

A quarantined skill and a release withdrawn for a security reason are refused with an error. They never return text.

## skill_resource

Needs `skills:read`. Reads one page of one file of the pinned release.

Arguments: `skill_id`, `path` (relative to the release, taken from the `resources` list of `skill_get`), `expected_sha256`, `offset` and `max_chars`. A binary file comes back as base64 in the structured content. Page it the same way as a guide.

## skills_status

Needs `skills:read`. Takes no argument. Returns the scope (`organization`, `repository`, `channel` or `public`), the counts, whether lexical and semantic search are ready, the embedding space, the readiness of each channel and the limits of the plan. Call it when a search returns nothing and you do not know why. A semantic channel that is not ready explains weak results on a deployment without an embedding provider.

## Error codes you will meet

| Code                           | What it means and what to do                                                      |
| ------------------------------ | --------------------------------------------------------------------------------- |
| `REVISION_CONFLICT`            | The pin is not the current release. Search again and pin the new hash.            |
| `RELEASE_YANKED`               | The release was withdrawn. Search again and pin a current release.                |
| `NOT_FOUND`                    | The skill does not exist, or you may not read it. Do not guess other names.       |
| `FORBIDDEN`, `UNAUTHENTICATED` | The token lacks a scope, or is missing. Tell the user which scope the call needs. |
| `VALIDATION_FAILED`            | An argument is wrong. The lines after the first name the fields.                  |
| `PAYLOAD_TOO_LARGE`            | The arguments are too large. Shorten the query.                                   |
| `RATE_LIMITED`, `UNAVAILABLE`  | Wait a moment, then retry once.                                                   |

## Addresses and URIs

- A human address is `org/repo/name`. Add `@channel`, `@version` or `@sha256:<hash>` to name a release.
- `latest` always points at the newest release. `stable` is the conventional name for reviewed releases. A repository can add its own channels.
- Hosts that support the MCP skills extension (`io.modelcontextprotocol/skills`) can call `skills/list`, which returns the pinned set of at most 50 skills, and `skills/get`, which loads any skill by URI. On a repository endpoint a URI is `skill://<name>/SKILL.md`. On an organization endpoint it is `skill://<repo>/<name>/SKILL.md`. On the public endpoint it is `skill://<org>/<repo>/<name>/SKILL.md`. A URI never names a release. The host keeps the manifest and checks each file against its digest.
