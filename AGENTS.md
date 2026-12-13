# Instructions for coding agents

This repository is one Hermes Agent pack: 34 skills, a plugin with hooks, the SKaaS MCP server entries
and a skills snapshot. It is public. Hermes's formats are in its documentation,
https://hermesagent.com/docs. Read the page for the format you change before you change it. Do not
write a format from memory.

## Commands

| Command                  | Does                                                                                                                            |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------- |
| `npm run lint`           | Checks every skill, the plugin manifest, the MCP entries and the snapshot. Must pass.                                           |
| `npm test`               | Runs the tests in `test/*.test.mjs`. Must pass.                                                                                 |
| `npm run test:python`    | Runs the tests of the skills' helper scripts (`test_*.py` under `skills/`) and of the plugin (`test/plugin`). Must pass.        |
| `npm run screen`         | Looks for secrets and personal data with the built-in rules. Must find nothing.                                                 |
| `npm run style`          | Checks the code style of the JavaScript with Biome. `npm run format` applies it.                                                |
| `npm run snapshot`       | Writes `skaas.snapshot.json` again after a skill is added, renamed or moved.                                                    |
| `npm run check`          | Runs the five checks above, one after the other.                                                                                |
| `npm run release:screen` | The screen with the maintainer's private lists and everything that git stores for a push. The maintainer runs it before a push. |

No install step is needed: nothing here has a dependency. `npm run style` downloads Biome through
`npx`. The Python tests need Python 3 as `python3` or `python`; run the tests of one directory with
`python3 -I -m unittest discover -s <directory> -p 'test_*.py' -q`. The plugin needs Python 3.11 or
later when Hermes runs it, and uses only the standard library.

## Rules

- **A skill is Hermes-optimized when the lint passes for it.** Skills sit at
  `skills/<category>/<skill>/SKILL.md`: a Hermes tap walks one level under a path, so the snapshot lists
  one tap for each category. The frontmatter is flat, one line for each key: `name` (equal to the
  directory), `description` (one line, ends with a period), `version`, `author`, `license`
  (equal to the `LICENSE` file of the skill), `tags`, and `platforms: [macos, linux]` for a skill with
  helper scripts. No `metadata` block: SKaaS audits a nested value as a medium finding, and nothing here needs
  one. Hermes shows only the first 60 characters of a description in the skill list of the system
  prompt, so the first words say what the skill is for.
- **Use `${HERMES_SKILL_DIR}` for a skill's own files.** Hermes replaces it with the absolute path when
  `SKILL.md` is loaded. It does not replace it in a file under `references/`, so a skill whose
  references use it says so in `SKILL.md`.
- **No foreign dependency.** Do not name a tool, a home path or a variable of another harness in an
  instruction. Use the Hermes tool (`terminal`, `read_file`, `write_file`, `patch`, `search_files`,
  `web_search`, `web_extract`, `execute_code`, `delegate_task`, `clarify`, `skill_view`) or plain words.
  An MCP tool is `mcp__<server>__<tool>`. A file whose subject is another harness gets an entry with a
  reason in `lint/allow.json`. Do not add an entry to silence a failure that you can fix in the text.
- **A hub is one skill.** Put its guides under `references/` as plain files. Never add a second
  `SKILL.md` below a skill.
- **Helper scripts stay as reviewed.** `dr_gate.py` (two copies), `cvs_check.py`, `llms_probe.py` and
  their tests were reviewed in six rounds. `cvs_check.py` is byte-identical to the OpenClaw pack; `dr_gate.py` and `llms_probe.py` differ from it only where the README says (help text, docstrings and what `llms_probe.py plan` prints), and no line of logic of `dr_gate.py` changed. The two copies of
  `dr_gate.py` and of `evidence-contract.md`, and the three copies of `hermes_page.py`, stay
  byte-identical to each other: a test compares them. Do not weaken a test.
- **A page is saved by a script and never typed.** The research skills save a web page with
  `hermes_page.py` inside `execute_code`, then pin the saved page document with `dr_gate.py source add --fetch`.
  The address of a page goes into a list file written by `write_file`, never into the code of a call
  and never into a command without single quotes.
- **A skill must scan well.** Hermes scans a skill when it is installed from a tap and when a project
  loads it. A `critical` finding blocks the install even with `--force`: keep a sample secret, a
  password path and a `.env` path out of skills. The scan of this pack is 25 `safe`, 9 `caution` and no `dangerous`.
  Run `hermes skills install` on a path in a scratch Hermes home before you rely on a change.
- **Hooks never fail a turn.** A hook does nothing when the `skaas` tool is missing, slow or silent, and
  says once in the log why. Work hooks stay off by default. Text from the tool goes to the model inside
  the `<skaas-context>` block, in the user message of the turn.
- **Nothing private.** No token, no organization name of a person, no path or host of one person's
  machine, no customer name. Use `example.com` and placeholders. Run the screen before you push.
- **A sample value that the screen reports** gets an entry in `lint/screen-allow.json`:
  `<file>::<rule>::<line key>` with the reason. `node scripts/screen.mjs --keys` prints the key of each
  finding. A change to `lint/screen-allow.json` weakens the screen, so review each new entry as you review code.
- **A contributor opens a pull request; the maintainer lands it.** The repository is public. GitHub's merge button
  writes the merge commit with the name and email of the account that presses it, which can be a personal name
  and address and not the no-reply identity of the commits in the branch. So the maintainer lands a pull request
  after its checks pass: commit as the GitHub no-reply identity, push the branch, wait for the checks of the
  pushed head, then fast-forward `main` with `git push origin <branch>:main` and delete the branch. A contributor
  does not push to `main`; open the pull request and wait. `npm run release:screen` reads the name and the
  email of every commit, so the maintainer runs it before a push and after a landing.
- Keep `plugins/skaas/plugin.yaml`, `package.json`, the settings that the code reads and the README in
  step: the lint and the tests compare them.
- After you change what a real Hermes loads, check it in a scratch Hermes home (`HERMES_HOME` and `HOME`
  set to a new folder): `hermes plugins validate plugins/skaas`, `hermes plugins doctor skaas`,
  `hermes skills list`. The README says what was verified and with which version.
