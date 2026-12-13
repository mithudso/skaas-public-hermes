---
name: skaas-connectors
description: "Browse the SKaaS catalog, run background skill searches, move temporary files, or request review of a draft."
version: "1.0.0"
author: SKaaS
license: Apache-2.0
tags: [skaas, catalog]
---

# SKaaS connector workflows

Use the installed SKaaS connection. Read the catalog with `skill_catalog`; a host with MCP Apps can open its catalog panel. Use the text rows or `skaas catalog` in a terminal. Load only relevant guides and pass the release hash from discovery to `skill_get` and `skill_resource`.

- Start a hybrid or semantic `skill_search` as an MCP task when the host supports Tasks. Use the returned handle to poll or cancel. The terminal equivalents are `skaas search --background` and `skaas search-task`.
- Transfer a person-selected file with `attachment_stage` when the host supports MCP Files. Use `skaas attachment put` and `skaas attachment get` for local files. Send bytes through the transfer operation and keep temporary URLs out of chat.
- Queue review with `skill_publish` tied to the exact draft hash. Ask for a review note with `ask_for_note` when the host supports elicitation. The terminal equivalent is `skaas request-promotion`. A review request does not promote a release.
- A Claude administrator can enroll the connector in Enterprise Managed Auth. The CLI accepts a managed assertion for a registered public client with `skaas login --managed-client`. Read the assertion from standard input. Do not ask the person to paste it into the conversation.
