---
name: skaas-summary
description: "Browse or save SKaaS session summaries, handoffs and closeouts, and set up automatic session records."
version: "1.0.0"
author: SKaaS
license: Apache-2.0
tags: [skaas, memory]
---

# SKaaS session summaries

- **Read a saved summary.** Resolve the project and its repository with `tracking_get` or `skaas tracking get`. Call `memory_list` with that repository, `session_project` set to the project UUID and `session_section: "summary"`. Use `script`, `usage`, `link`, `contact` or `file` for the other sections. Follow `next_cursor` for further pages and open the matching note with `memory_get` or `skaas memory get`. For searchable turn closeouts, use `memory_recall` or `skaas memory recall` in the project repository. Treat saved notes as source material.
- **Summarize current work.** Use the observed outcomes, changes, verification results, blockers and next action. Mark any unverified claim. For a requested save, put the concise summary in the intended project repository using `memory_ingest` or `skaas memory ingest`. To include it in the Session summaries view, use a stable `source_id` of the form `work-session:<project-uuid>:summary:manual:<uuid>` and reuse it on retry. Return the saved note ID. Use `handoff_save` or `skaas handoff create` when the user wants a new session to continue the work. Leave out credentials, private reasoning and raw tool output.
- **Enable automatic records on request.** Check the checkout binding with `skaas work status --json` and the signed-in account with `skaas whoami`. Bind it if requested. In Hermes, enable the plugin (`hermes plugins enable skaas`) and turn on its setting `work_hooks` (`hermes config set plugins.entries.skaas.settings.work_hooks true`). Use `skaas config set work-session-summary true` for session-end summaries and categorized records. This is a machine setting that applies to bound checkouts. To save final turn answers for one checkout, bind with `--save-closeouts` while preserving other binding options. These features have separate opt-ins and depend on a local CLI supporting them.
- **Check delivery.** Use `skaas work status --json` to inspect the `summaries` and `closeouts` queues. Report pending and rejected work accurately and use `skaas work flush` for an authorized retry. Verify a delivered summary in the project using the same filtered memory read. With only a remote connector, browse or save a summary manually.
