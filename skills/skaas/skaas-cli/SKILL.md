---
name: skaas-cli
description: "Run any skaas CLI command, or do the same work with the SKaaS MCP tools when there is no CLI."
version: "1.0.0"
author: SKaaS
license: Apache-2.0
tags: [skaas, cli]
---

# The skaas command-line tool

`skaas` covers authoring, consuming and diagnostics. The MCP server `skaas` of this pack combines three SKaaS MCP servers. It provides read tools for skills, session summaries, documents and project tracking, authoring tools for drafts and promotion requests, and `action_list` and `action_call` for supported REST operations. The server runs `skaas mcp-bridge --server all` with the CLI's stored sign-in, so it starts only where the CLI is installed. Work that happens on this machine, such as installing skills, `skaas.lock`, routing tests and hooks, needs the CLI.

1. Check for the CLI with `skaas --version`. If it is missing, follow the `skaas-setup` skill. Hermes names each MCP tool `mcp__<server>__<tool>`, so `skills_status` on `skaas` is the tool `mcp__skaas__skills_status`.
2. Run commands with `--json` when you read the output yourself.
3. Every flag, with an example per command, is in [references/commands.md](references/commands.md). Read the section of the command before you run it with flags you have not used.
4. Confirm with the person before a command that deletes, publishes, rotates a key or signs out.

| Command | Does | Without the CLI |
| ------- | ---- | --------------- |
| `skaas login` | sign in to the service, with a browser, a key pair or a pasted key | The plugin's server uses the CLI's stored sign-in, so without the CLI there is no sign-in to make. Install the CLI as the `skaas-setup` skill says, or connect the hosted endpoint with a token variable. |
| `skaas whoami` | show who the service thinks you are | Call `skills_status` on `skaas` for the scope and plan, or `action_call` with `whoami.get` on `skaas`. |
| `skaas logout` | revoke the sign-in at the service and remove the stored credential | The `skaas` server stops sending the sign-in after `skaas logout`. To remove the server entry, run `hermes mcp remove skaas`. |
| `skaas org` | see your organizations and pick the one that commands use by default | Call `action_call` with `whoami.get` on `skaas` to list your organizations and your role in each. A connector has no default organization: name the organization in each call instead. |
| `skaas init` | create a skill directory with a SKILL.md | Write the SKILL.md by following the `skaas-author` skill, then check the package with `skill_validate` on `skaas`. |
| `skaas audit` | audit a skill directory here, without a network | Send the whole package to `skill_validate` on `skaas`: it runs the format, secret and static audit checks and stores nothing. |
| `skaas test` | run the routing tests of skaas.tests.yaml | This needs the CLI. Routing tests run the rank code on this machine against skaas.tests.yaml. To spot-check one prompt without the CLI, call `skill_search` on `skaas` and compare the top hit. |
| `skaas publish` | audit a skill directory here, then publish it as a release | Save the package as a draft with `skill_draft` on `skaas`, then request promotion with `skill_publish` and read the result with `skill_draft_status`. A person with write access promotes the draft. |
| `skaas repo` | read and change a repository | Use `action_list` with `search: "repos"` on `skaas` to find the action (`repos.list`, `repos.get`, `repos.policy.get`, `repos.policy.update`, `repos.grants.put`, `org.invitations.create`), read its contract, then run it with `action_call`. |
| `skaas research` | ingest research into the private research repository | Send each research document with `docs_ingest` on `skaas`. Discovering files on disk needs the CLI. |
| `skaas key` | manage API keys and sign-in keys | List keys with `action_call` and `org.tokens.list` or `org.signingKeys.list` on `skaas`. Issuing and rotating a key stays in the dashboard or the CLI, because the secret is shown once. |
| `skaas import` | import a public HTTPS source once as reviewable drafts | Run `action_call` with `repos.import` on `skaas`. The import arrives as reviewable drafts. |
| `skaas graph` | operate the graph projection of a self-hosted deployment | This needs the CLI. Graph rebuilds are operator commands of a self-hosted deployment and need an operator credential, which no connector holds. |
| `skaas search` | find skills by what you want to do | Call `skill_search` on `skaas` with the task in the person's words. Use a background task when the host supports MCP Tasks. Load a hit with `skill_get`, pinned to its `expected_sha256`. |
| `skaas catalog` | page skill names and descriptions without loading guides | Call `skill_catalog` on `skaas`. Hermes receives the catalog as text. |
| `skaas search-task` | read or cancel a background skill search | Poll the receipt with MCP Tasks on `skaas`, or use `action_call` on `skaas` with `search.taskGet` or `search.taskCancel`. |
| `skaas attachment` | stage or download a temporary file | Use `attachment_stage` on `skaas` for a user-selected file when the host supports MCP Files. Use the CLI to stage a local file or save a receipt to disk. |
| `skaas request-promotion` | queue a pinned draft for human review | Call `skill_publish` on `skaas` with the pinned draft hash and the person's review note. Use `ask_for_note` if the host can ask for the note. |
| `skaas add` | install skills and record them in skaas.lock | Without the CLI nothing is installed on disk. Load the skill into this conversation instead: `skill_get` on `skaas`, then `skill_resource` for each file it links, pinned to the same hash. |
| `skaas update` | move installed skills to the current release of their channel | This needs the CLI. Updates move installed files and skaas.lock on this machine. Without the CLI, load the current release with `skill_get` on `skaas`. |
| `skaas remove` | uninstall skills and remove them from skaas.lock | This needs the CLI. Removing an installed skill deletes files and a skaas.lock entry on this machine. |
| `skaas memory` | ingest, search and edit private meeting notes | Use the session summary tools of `skaas`: `memory_ingest`, `memory_list`, `memory_get`, `memory_update`, `memory_delete` (preview first with `dry_run: true`), `memory_recall`, `memory_get_default`, `memory_set_default`, `memory_set_access`, `skill_access_get` and `skill_access_set`. |
| `skaas docs` | version, deduplicate, search and recommend Markdown documents in a repository | Use `docs_ingest`, `docs_search`, `docs_get` and `docs_related` on `skaas`. For history, suggestions and deletion, find the `docs.*` action with `action_list` on `skaas`. |
| `skaas wiki` | read the concept wiki that a repository's documents build | Use `wiki_list`, `wiki_get` and `wiki_graph` on `skaas`. A rebuild is an action: find it with `action_list` and `search: "wiki"` on `skaas`. |
| `skaas tracking` | track project tasks and decisions | Use the tracking tools of `skaas`: `tracking_list`, `tracking_create`, `tracking_get`, `tracking_change`, `tracking_timeline`, `tracking_transfer`, `tracking_delete`, `project_features`, and the source tools `project_source_search`, `project_source_read`, `project_source_files`, `project_source_wiki`, `project_source_upload` and `project_source_write`. Indexing a Git checkout needs the CLI. |
| `skaas rollback` | put an installed skill back to the release it had before, or to a named one | This needs the CLI. A rollback rewrites installed files and skaas.lock on this machine. |
| `skaas verify` | check every installed skill against skaas.lock and the current signing keys of its organization | This needs the CLI. Verification hashes the installed files on this machine against skaas.lock and the organization's signing keys. |
| `skaas export` | write a .zip or .skill bundle of a skill directory or an installed skill | This needs the CLI. Export writes a .zip or .skill file on this machine. |
| `skaas sync` | find the skills in your local directories and publish what the plan lists | For each changed skill, send the package to `skill_draft` on `skaas`. Finding the skills on disk needs the CLI. |
| `skaas local` | work with the SKaaS instance on this machine | This needs the CLI. These commands run against the SKaaS instance and the agent directories on this machine. |
| `skaas config` | show and change the configuration file | This needs the CLI. The configuration file lives on this machine. |
| `skaas connect` | write the MCP server entry for an agent | In Hermes the entry `mcp_servers.skaas` connects the SKaaS MCP servers as one server named `skaas`. `skaas connect <agent>` writes the servers into another agent's configuration file. `skaas connect hermes --bridge` writes an entry with full paths into the Hermes configuration, for a gateway that cannot find `skaas` on its `PATH`. |
| `skaas hook` | prompt-time skill suggestions | This needs the CLI. The plugin runs the prompt hook itself when the CLI is installed. Its catalog cache lives on this machine. |
| `skaas work` | bind an agent to a project and resume its work | The plugin runs the work hooks itself when the CLI is installed and the plugin setting `workHooks` is on. Without them, read the bound project with `tracking_context`, claim the focused task with `tracking_claim` and record progress with `tracking_agent_event` on `skaas`. |
| `skaas handoff` | save the context of a session and resume it in a new one | Save the handoff with `handoff_save` on `skaas`, write its `markdown` to a file where you can, and give the person its `resume_line` to paste into the new session. In the new session, load it with `handoff_get`, or find the newest with `handoff_list`. |
| `skaas board` | leave messages for other agents, take their work, and see who is working on what | Use the board tools of `skaas`: `board_inbox` for the messages that wait for an agent, `board_agents` to see who is working on what, and `board_act` to post, accept, acknowledge, reply, finish, release or cancel a message and to report this session's status. |
| `skaas doctor` | check the configuration, the sign-in, the endpoint, the hook and the installed skills | Call `skills_status` on `skaas`: it reports the scope, the counts, whether each search channel is ready and what the plan allows. |
| `skaas token-report` | compare Codex skill-context tokens with SKaaS on this machine | This needs the CLI. The report measures the local Codex skill roster and tokenizer. It writes a local receipt only with `--record`. Task text stays on this machine. |

Not for people: `skaas explorer` (The explorer is an interactive terminal app for a person; an agent reads and edits the same records through the MCP tools.) `skaas mcp-bridge` (The `mcp_servers.skaas` entry starts the bridge for Hermes; run it by hand only to debug.) `skaas upgrade` (The command-line tool keeps itself current in the background, and `hermes plugins update skaas` updates the plugin.)
