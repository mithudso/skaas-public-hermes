---
name: skaas-author
description: "Draft or improve a skill so that it routes: name, description, trigger and skip clauses, routing tests. Use when a skill is ignored or picked wrongly."
version: "1.0.0"
author: SKaaS
license: Apache-2.0
tags: [skaas, authoring]
---

# Write a skill that routes well

A skill is only useful if an agent picks it at the right moment and leaves it alone at the wrong one. Search reads the **name** and the **description** of a skill, and nothing else, to decide. So most of the work of writing a skill is writing those two fields, then proving with tests that they route.

## When to use this guide

- You are creating a skill, or changing the name, description or structure of one.
- A skill is never picked, or is picked for the wrong task.
- You are adding routing tests, or deciding how to split one big skill into several.

For installing skills use `skaas-use`. For a failing audit use `skaas-audit-fix`.

## The loop

```sh
skaas init my-skill --with-tests     # a directory with SKILL.md and skaas.tests.yaml
skaas audit ./my-skill               # offline, the same rules as the service
skaas test ./my-skill                # offline routing tests
skaas publish ./my-skill --repo acme/platform
```

Run `audit` and `test` after every change to the description. Both work with no network. `skaas init` needs a lowercase name with single hyphens, and the name must equal the directory name.

You can pass the skill directory or its `SKILL.md` to `skaas publish`. A symlinked input uses the target directory name for validation.

A publish creates an immutable release. If the organization has a signing key, the release carries a signature, and readers who install with `skaas add` get it checked. To publish from GitHub Actions without a stored secret, an administrator writes a trust policy on the repository, and the workflow trades its OIDC token for a key that lives for minutes and can publish into that one repository. Ask the administrator, and see `skaas-admin`.

## 1. One job, one name

- A skill does one job that you can say in one sentence. If the sentence has "and" between two unrelated jobs, write two skills.
- The name is the strongest routing signal. Make it a short noun phrase that a person would type: `code-review`, `migrate-schema`, `incident-runbook`. Use 2 to 4 words. Lowercase letters, digits and single hyphens, at most 64 characters.
- Avoid the words `claude` and `anthropic` in a name if you may upload the skill to the Claude Skills API, which refuses them.

## 2. Write the description in three parts

1. **What it does**, in the words a user would use for the task.
2. **When to use it.** Start a sentence with `Use when`, or add a `TRIGGER:` list of the requests that should select it. Without a when-cue the audit raises RTE-001.
3. **When not to use it.** Add a `SKIP:` clause for each nearby task that belongs to another skill, and name that skill after an arrow.

```yaml
description: "Review a pull request for correctness and security. Use when asked to review a diff or a PR. TRIGGER: review this PR; check this diff. SKIP: writing tests → test-writer; release notes → changelog."
```

Rules that the parser follows:

- Text **before the first `SKIP:`** earns routing credit. Text after it earns none, so put every word that should match before it.
- A `TRIGGER:` list ends at the end of its sentence. Items split on semicolons. `TRIGGERS:`, `TRIGGER for:` and `TRIGGER when:` also work, in any case.
- A `SKIP:` clause is `condition → skill-name`. Use the arrow `→` or `->`. The name must be a real skill, or the audit raises RTE-004. A clause with no target is kept as text.
- Write the description as a quoted YAML string, because it holds colons.

How long? At least 40 characters and 6 words (RTE-002). Keep it under 800 characters (RTE-003). The format allows 1,024. **A destination can be stricter: the Claude apps upload takes 200 characters, no angle brackets, and no frontmatter key besides `name` and `description`.** If you may publish there, write the 200-character description first and keep the frontmatter to those two keys. See [description recipes](references/description-recipes.md) for before and after examples and for how to fit the three parts into 200 characters.

## 3. Prove it with routing tests

A skill that never gets picked is a broken skill. Put a `skaas.tests.yaml` next to the skill, or at the root of a repository that holds several. Each test is a query and an expectation.

```yaml
- query: "investigate a latency regression in the checkout service"
  expect: { skill: latency-triage, top_k: 3 }
- query: "good morning"
  expect: { none: true }
```

Write three kinds of test, and write the second and third kinds first:

| Kind       | Query                                                  | Expect                              |
| ---------- | ------------------------------------------------------ | ----------------------------------- |
| Positive   | The task in three different phrasings                  | `skill: <name>` with `top_k` 1 to 3 |
| Neighbor   | A task that your `SKIP:` clauses hand to another skill | `skill: <other skill>`, `top_k: 1`  |
| Abstention | A greeting, or a request that no skill covers          | `none: true`                        |

`skaas test <directory>` searches the skills on disk with the same exact, keyword and rank-fusion code as the service. It has no semantic channel, so a test that passes only by meaning can fail offline. `skaas test --remote --repo org/repo` runs the queries against the service. `--file <path>` reads a tests file that is not named `skaas.tests.yaml`. A failing test exits with code 6. A repository can set `tests_block_publish` so that a failing test blocks the publish. See [routing tests](references/routing-tests.md) for the format, the limits and how to read a failure.

## 4. Keep the body small and honest

- Put the steps an agent always needs in `SKILL.md`. Keep it under 500 lines, about 5,000 tokens (SIZ-001, SIZ-002).
- Move detail to files under `references/`, one level deep. Link **every** reference file from `SKILL.md` with a relative path, so no file is two links away (SIZ-003, PRT-002).
- Use relative paths only. No absolute path, no home directory, no private address, no email address, no link that leaves the directory.
- Never put a secret in any file. A file that holds one is refused.
- Do not tell the agent to keep an action secret from the person it works for, to override its own instructions, or to download and run a script. The auditor blocks these.
- Add a `LICENSE` file, or a `license` key, if the skill will be public (LIC-001).

The frontmatter the product accepts, and every limit, is in [the format reference](references/format.md).

## 5. Relations and neighbors

Two skills that compete for one task confuse search. When the audit shows a collision (COL-001), say in both descriptions what each is for and when not, with a `SKIP:` clause that names the other, or merge them. A skill that needs another can declare it in a `relations` list in the frontmatter, with a type such as `requires` or `defers_to`. A destination that takes only `name` and `description` does not take that list, so keep deferrals in the description for such a skill.

## 6. Authoring through MCP

A deployment also serves an authoring MCP endpoint, separate from the read endpoint that `skaas connect` writes. On the hosted service it is `https://mcp.skaas.io/authoring`. On a self-hosted deployment it is `<api>/mcp-authoring`, such as `http://localhost:8080/mcp-authoring` on the Compose stack, unless the operator set `SKAAS_AUTHORING_MCP_URL`. It uses the same paths as the read endpoint under that address, `/v1/{org}` with the repository named in each call or `/v1/{org}/{repo}`, and it has no public endpoint. The token needs `skills:write`. A draft goes to the `draft` channel and never moves `latest`. It has four tools. `skill_validate` checks a whole package and stores nothing. `skill_draft` stores a draft release and returns its findings. `skill_publish` records a request with the draft's `release_sha256`, and a person with write access promotes the draft in the dashboard. `skill_draft_status` reads the audit and the state. Always send the whole package, show the user every finding, and never describe a clean audit as proof of safety.

## 7. Export for a destination

```sh
skaas export ./my-skill --format skill --target claude-apps
```

`--target` is `default`, `claude-apps` or `claude-api`. The `claude-apps` profile removes frontmatter keys that the upload rejects and lists each change. It refuses a description over 200 characters, so fix the description rather than the export.

## Check yourself

- Does the description say what, when and when not, in that order?
- Is every nearby task either in a `SKIP:` clause or in a test that expects another skill?
- Do the tests include a greeting and an unrelated request that expect `none: true`?
- Do `skaas audit` and `skaas test` both exit 0?
