---
name: skaas-setup
description: "Set up SKaaS for Hermes: install the skaas CLI, sign in, choose the organization, connect the MCP server and check it."
version: "1.0.0"
author: SKaaS
license: Apache-2.0
tags: [skaas, setup, mcp]
---

# Set up SKaaS in Hermes

The SKaaS pack gives a Hermes agent three things: the skills of this pack, one MCP server named `skaas`, and a plugin with hooks. The server and the hooks use the `skaas` command-line tool with the person's own sign-in. Work through the steps in order. Ask before a step that signs in, writes a configuration file or turns a setting on.

## 1. Install the command-line tool

1. Run `skaas --version` with `terminal`. If the tool is missing, tell the person to get the current release at https://skaas.io/download. The MCP bridge needs skaas 0.5.0 or later, and it says so when the installed tool is too old.
2. A Hermes gateway that runs as a background service has its own `PATH`, and Hermes hands an MCP server only a short list of variables (`PATH`, `HOME`, `USER`, `LANG`, `TERM`, `SHELL`, `TMPDIR` and `XDG_*`). If `skaas` works in a shell and the `skaas` MCP server still does not start, run `skaas connect hermes --bridge`. It writes the entry `mcp_servers.skaas` into the Hermes configuration with full paths. Add `--print` to see where it writes first.
3. For the plugin's hooks, give the tool's full path when the gateway cannot find it: `hermes config set plugins.entries.skaas.settings.skaas_path <path>`, where `<path>` is what `command -v skaas` prints.

## 2. Sign in and choose the organization

1. Run `skaas whoami`. If it reports no sign-in, or its scopes lack `memory:*` or `tracking:*`, sign in with the scopes the pack uses: `skaas login --scope skills:read skills:search skills:write memory:read memory:write tracking:read tracking:write offline_access`. A plain `skaas login` asks for the `skills` scopes only, and the memory and tracking tools then answer `FORBIDDEN`. On a machine without a browser, add `--key` to sign in with an SSH key registered in the dashboard.
2. Run `skaas config show` to check the profile. Set the organization with `skaas config set org <slug>` when it is missing. Set `repo` only when the person wants one repository. For a self-hosted deployment, set `endpoint` to its API origin.
3. For public skills alone, no sign-in is needed: `skaas mcp-bridge --public` serves them, and `skaas connect hermes --bridge --public` writes that entry.

## 3. Check the connection

1. Run `hermes mcp test skaas`. It connects to the server and lists its tools. `hermes plugins list` shows the plugin `skaas` and whether it is enabled; `hermes skills list` shows the skills of this pack.
2. Start a new session, or run `/reload mcp` in the current one, so that the agent receives the tools. Hermes names an MCP tool `mcp__<server>__<tool>`, so the status tool is `mcp__skaas__skills_status`. It reports the scope, the counts and whether each search channel is ready.
3. Search for a task the person does often with `mcp__skaas__skill_search`. A hit of kind `skill` confirms that the read server routes that task.
4. `skaas doctor` checks the tool's configuration, sign-in, endpoint and installed skills. The bridge names any server it could not reach in its connection instructions.

## 4. Optional hooks

The plugin's hooks call the `skaas` tool and do nothing without it. Hermes loads a plugin only after `hermes plugins enable skaas`.

- **Skill suggestions** are on by default (plugin setting `suggest_skills`). Before each turn the plugin asks the tool which skills match the request and adds the suggestions to that turn's user message. The tool matches against a local catalog: run `skaas hook refresh` once to fill it, and `skaas hook status` to check it.
- **Work hooks** are off by default (plugin setting `work_hooks`). They add the context of a bound project to the first turn of a session, and they tell the tool when a turn ends, when a session is compacted and when it ends, so that the tool can save the session's record. They can send prompt and session text to the person's SKaaS service. Turn them on only when the person asks: run `skaas work bind` in the Git checkout first, then `hermes config set plugins.entries.skaas.settings.work_hooks true`.
- A person who wants the skills without the hooks does not enable the plugin: the skills and the MCP server work alone.

## Without the command-line tool

A machine that cannot hold the tool can still read skills from the hosted endpoint. Add a server to `mcp_servers` in the Hermes configuration with the address `https://mcp.skaas.io/v1/<org>` and an `Authorization` header of `Bearer ${SKAAS_TOKEN}`, and put the token in the `.env` file of the Hermes home folder (Hermes resolves `${SKAAS_TOKEN}` from there and never writes the token into `config.yaml`). `skaas connect hermes` on any machine with the tool writes that entry. The hooks and local installs need the tool.

Report what you checked and what is still missing, in that order.
