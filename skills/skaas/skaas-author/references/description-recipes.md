# Description recipes

## The shape

```text
<What it does, in the user's words>. Use when <the situation>. TRIGGER: <phrase>; <phrase>. SKIP: <nearby task> → <other-skill>; <nearby task> → <other-skill>.
```

Search credits every word before `SKIP:`. It credits none after. The deferral exists to stop a wrong pick, not to add words to match.

## Before and after

**What only.** Fails RTE-001, because nothing says when.

```text
Reviews pull requests.
```

**Better.** What, when, and a boundary.

```text
Review a pull request for correctness, security and style. Use when asked to review a diff, a PR or a patch. SKIP: writing the tests → test-writer; summarizing changes for users → changelog.
```

**Too long to route.** A paragraph of caveats dilutes the match and is cut in listings. Move the caveats into the body.

## Fit it into 200 characters

The Claude apps upload allows 200 characters. Budget them:

| Part | About | Example                                                         |
| ---- | ----- | --------------------------------------------------------------- |
| What | 70    | `Review a pull request for correctness and security.`           |
| When | 45    | `Use when asked to review a diff.`                              |
| Not  | 85    | `SKIP: writing tests → test-writer; release notes → changelog.` |

Rules for the short form:

- Drop the `TRIGGER:` label and let `Use when` carry the cue. One cue is enough for RTE-001.
- Name only the one or two nearest neighbors in `SKIP:`. The body can list the rest.
- No angle brackets. Write the arrow as `→` and never as `->`, because the upload refuses a `>` in a description.
- Count code points, not bytes. Check with `skaas audit --target claude-apps-upload`, which raises TGT-002 over 200.
- Keep the frontmatter to `name` and `description`. Any other key raises TGT-001 for that profile. The product itself accepts more keys, so a skill that never goes to the Claude apps can use them.

## Words that help and words that hurt

- Use the verbs and nouns a user types: `migrate`, `schema`, `runbook`, `review`. The search stems words, so `reviewing` matches `review`.
- Do not stuff synonyms. Coverage counts the share of query words found, and a repeated word adds nothing.
- Do not use a single generic word as the whole name, such as `helper` or `tools`. A name of two or more words that a query contains in full scores a bonus.
- Do not claim more than the skill does. A broad claim wins picks that the body cannot serve, and then the user loses trust.

## When two skills collide

Symptom: a test for skill A returns skill B, or the audit shows COL-001 with a score near 0.85 or higher.

1. Write the one thing that is different about each skill.
2. Put that difference first in both descriptions.
3. Add a `SKIP:` clause to each that names the other.
4. Add a neighbor test for each direction.
5. If you cannot state the difference in a sentence, merge them.
