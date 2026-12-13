# The skaas command-line tool, consumer side

Global options for every command: `--json` (machine-readable output), `--quiet`, `--no-color`, `--endpoint <url>`, `--profile <name>` and `--debug`.

## Sign in

| Command               | Does                                                                                                                                                   |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `skaas login`         | Device flow: it prints a code and you approve it in the browser. `--scope` asks for scopes.                                                            |
| `skaas login --token` | Stores a key that you pipe in on standard input. For machines with no browser.                                                                         |
| `skaas whoami`        | Shows who the service thinks you are.                                                                                                                  |
| `skaas logout`        | Asks the service to revoke a browser sign-in, then removes the stored credential of the profile. A key from `--token` stays valid until you revoke it. |

A command also reads the `SKAAS_TOKEN` variable. Keys start with `skaas_pat_` for a person or `skaas_svc_` for a service. A key is shown once, when it is created.

Public skills need no account, on the site or in the CLI. With no sign-in, `skaas search` searches the public catalog by words, and `skaas add` and `skaas update` install and update public skills from it; `skaas verify --public` checks installed files without credentials. A private skill, and a search by meaning, need a sign-in or a key in `SKAAS_TOKEN` (exit code 3 without one). `skaas rollback` to the release that `update` kept needs none, because it works on this machine. Under `--signatures require` it still needs the signature of the release, which it cannot read without a sign-in (exit code 7), and `--to` a release that is not kept downloads it, so that needs a sign-in too.

## Find, install, update, remove

| Command                    | Does                                                                                                                                                      |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `skaas search <query...>`  | Finds skills by what you want to do. `--top` (1 to 20, default 5), `--mode hybrid\|semantic\|lexical`, `--kind` (repeatable), `--repo`, `--org`.          |
| `skaas add <address...>`   | Installs skills and records them in `skaas.lock`.                                                                                                         |
| `skaas update [name...]`   | Moves installed skills to the current release of their channel.                                                                                           |
| `skaas remove <name...>`   | Uninstalls skills and removes them from `skaas.lock`.                                                                                                     |
| `skaas rollback <name...>` | Puts a skill back to the release that `update` kept, or to `--to <version or hash>`. `--dry-run` shows the plan, and `--force` goes back over hand edits. |
| `skaas verify [name...]`   | Checks every installed skill, or the ones named, against `skaas.lock` and the current signing keys of its organization. `--dir`, `-g` and `--signatures`. |
| `skaas doctor`             | Checks the configuration, sign-in, cache freshness, hook trust, the endpoints, the signature setting and the signing keys.                                |

Options of `add`: `--dir <directory>`, `-g` (install for your user), `--pin <hash>` (fail unless the address names this release now; the 64 hex characters that a search prints, without the `sha256:` prefix), `--link auto|symlink|copy|none` (how to link the skill for Claude Code), `--force` (install again even when the exact release is installed and intact) and `--replace-unmanaged` (move a directory that skaas did not install aside, then install).

`add`, `update`, `rollback` and `verify` take `--signatures require|warn|off`, which is described under Signatures below. Options of `update`: `--dir`, `-g` and `--dry-run`. Options of `remove`: `--dir` and `-g`. A rollback checks every file against the pinned hash, swaps the directory in one step, and refuses a release that the service says was withdrawn. With no network it still goes back to the kept release, and reports the withdrawal check as unchecked.

An address is `org/repo/name`, with an optional `@channel`, `@version` or `@sha256:<hash>`. The hash is all 64 lowercase hex characters, a bare hash is refused, and so is `sha256:` followed by fewer than 64 characters. `add` tries every address, prints each refusal, and exits with the code of the first one.

## Where files go

`skaas add` writes the files to `.agents/skills/<name>` and adds a link in `.claude/skills/<name>`. Hermes (after `hermes skills trust`), Codex, Cursor, Copilot, Gemini CLI, OpenCode and Devin read the first location. Claude Code reads the second. With `-g` the same layout is used under your user directory.

## The lockfile

`skaas.lock` records the address, the release hash and the files of every skill that you installed, and the result of the signature check of that install in a `signature` field of the entry (`verified` with the key and the algorithm, `unsigned` or `unverifiable`, and `null` for an install made with signatures off). Earlier versions of the tool wrote that result to `.skaas/signatures/<name>.json`. The tool no longer writes that file and moves an old one into the lockfile at the next install. Commit it. A teammate who runs the same install gets the same files. If the installed files stop matching the lockfile, `skaas doctor` names what is missing, changed or extra, and a command that bundles the files fails with a digest mismatch (exit code 8). Install again with `skaas add <address>@sha256:<hash> --force`. `skaas update` keeps the previous release locally so that you can go back.

## Connect and hook

| Command                 | Does                                                                                                                                                                                                |
| ----------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `skaas connect <agent>` | Writes the MCP entry. `--scope project\|user`, `--print`, `--name`, `--org`, `--repo`, `--url`, `--public`, `--token-env`, `--dir`, `--vscode-layout native\|editor`.                               |
| `skaas hook install`    | Adds the prompt hook. `--agent claude-code\|codex\|gemini-cli`, `--scope project\|user` (user by default), `--dir`, `--print`, and `--binary <file>` to run the compiled hook, which needs no Node. |
| `skaas hook uninstall`  | Removes the hook that skaas installed.                                                                                                                                                              |
| `skaas hook status`     | Shows the state of the local catalog cache.                                                                                                                                                         |
| `skaas hook refresh`    | Fetches the catalog and replaces the cache. The hook starts this in the background.                                                                                                                 |

The hook cache holds metadata only, at most 20 MiB and 50,000 rows, and expires after 24 hours. The hook suggests at most three skills, stays silent on a weak match or a greeting, and fails open: any error leaves your prompt untouched. A remote fallback is off by default. When you turn it on with `skaas config set hook-remote-fallback true`, the hook asks the service whenever the local catalog has no confident match, and it sends at most 2,000 characters of the prompt, once, with a limit of 800 milliseconds.

## Signatures

An organization can sign its releases. `skaas add`, `skaas update` and `skaas rollback` check the signature of each release before they write a file, against the public keys of the organization. The **signatures** setting says what an unsigned release, or one that cannot be verified, means.

| Setting   | What the CLI does with a release that is unsigned or that it cannot verify |
| --------- | -------------------------------------------------------------------------- |
| `require` | Refuses it. Nothing is written.                                            |
| `warn`    | Installs it and prints a warning that says why. This is the default.       |
| `off`     | Does not look at signatures. Nothing is printed.                           |

Set it with `--signatures <mode>` for one command, the `SKAAS_SIGNATURES` variable for a shell or a job, or `skaas config set signatures <mode>` for every command. The flag wins over the variable, and the variable over the file.

A signature that does not verify, and a signature made with a key that the organization revoked, are refused under `require` and `warn`. Only `off` lets them through. A retired key is not a failure. A release that was not checked is not a bad one, and not a verified one. The key lists are cached for five minutes, so a revocation can go unseen by `add`, `update` and `rollback` for that long. `skaas verify` never uses the cache, so use it for a check that must be current, such as `skaas verify --signatures require` in CI.

## Exit codes

| Code | Name        | Meaning                                                                                                                                  |
| ---- | ----------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| 0    | OK          | Done.                                                                                                                                    |
| 1    | FAILURE     | An unexpected failure. Run again with `--debug`.                                                                                         |
| 2    | USAGE       | The command line or an input is invalid. Nothing changed.                                                                                |
| 3    | AUTH        | Not signed in, or not allowed.                                                                                                           |
| 4    | NOT_FOUND   | The named thing does not exist.                                                                                                          |
| 5    | CONFLICT    | The request conflicts with the current state, such as an existing file, or a release that was withdrawn for security.                    |
| 6    | LIMIT       | A policy, plan, size or rate limit stopped it. For a signature: unsigned, or a key that the organization does not list, under `require`. |
| 7    | UNAVAILABLE | A dependency is down or missing. Retry later. For a signature: the keys or the release record could not be read, under `require`.        |
| 8    | INTEGRITY   | A digest does not match. For a signature: invalid, or a revoked key. For `verify`: a changed file or Claude Code copy.                   |
