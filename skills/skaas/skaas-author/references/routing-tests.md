# Routing tests

## The file

`skaas.tests.yaml` is a YAML list. Each item has a `query` and an `expect`.

```yaml
- query: "write a migration for a new column"
  expect: { skill: migrate-schema, top_k: 3 }
- query: "what is on the lunch menu"
  expect: { none: true }
```

| Field          | Rule                                                                   |
| -------------- | ---------------------------------------------------------------------- |
| `query`        | Text, 1 to 2,000 characters, not blank. Write it the way a user would. |
| `expect.skill` | A skill name, or `repo/name`, or `org/repo/name`. No `@` selector.     |
| `expect.top_k` | 1 to 20. Default 5. The skill must rank at or above it.                |
| `expect.none`  | `true`. Passes when no hit is confident.                               |

A file holds at most 500 tests. Every key is checked: an unknown key or a wrong type fails with the line and column.

## What a test proves

A positive test passes when the skill is within `top_k`. A hit that the search flags as weak still counts for its rank. A `none` test passes when no hit is confident, so it fails if any skill is returned with confidence.

A passing suite shows that your cases pass. It does not measure search quality in general.

## Designing the cases

For each skill write:

1. Three positive queries. Phrase them differently: a short command, a full sentence, and a request in the user's own jargon.
2. One neighbor query for each `SKIP:` clause. Expect the other skill with `top_k: 1`.
3. At least one abstention query for the repository: a greeting, a thanks, and a request about something unrelated.

For a repository of several skills, keep the tests in one file at the root, or one file in each skill and join them for a repository run. Both forms are lists, so joining is plain concatenation.

## Running them

| Command                                | Does                                                                                        |
| -------------------------------------- | ------------------------------------------------------------------------------------------- |
| `skaas test <directory>`               | Reads `skaas.tests.yaml` in the directory and searches the skills at and below it. Offline. |
| `skaas test <directory> --file <path>` | Reads the tests from another file, and searches the skills under the directory.             |
| `skaas test --remote --repo org/repo`  | Sends each query to the service. Needs sign-in.                                             |

Offline search uses the exact channel, BM25 keyword ranking, rank fusion and the positive-intent score. It has no semantic channel. If a query needs a synonym to match, the offline run can fail while the service passes. Put the shared words in the description rather than relying on meaning.

The output marks each case `pass` or `FAIL`, gives the reason, and for a failure lists the top hits. Exit code 0 means all passed. Exit code 6 means at least one failed.

## Reading a failure

| Message                                                           | Likely cause and fix                                                                                                   |
| ----------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| `expected X in the top 3, but it was not returned`                | The query shares no words with the description or name. Add the user's words to the description before `SKIP:`.        |
| `expected X in the top 1, but it ranked 2`                        | A neighbor wins. Make the first words of both descriptions say what differs, and add a `SKIP:` clause.                 |
| `expected no confident match, but Y was returned with confidence` | The query shares two or more stemmed words with Y. Make Y's description more specific, or change the abstention query. |
| `There is no skaas.tests.yaml`                                    | Run the command in the directory that holds it, or pass `--file`.                                                      |

## In the service

A repository can keep its tests with its skills. They run on every publish against the candidate corpus, and results show in the dashboard with the skill that won each failing case. A repository policy can block a publish that breaks a test.
