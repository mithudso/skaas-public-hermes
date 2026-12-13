---
name: skaas-task
description: "List, create, assign, claim, checkpoint, complete or link SKaaS tasks and decisions. Use for 'what is open' or to track work."
version: "1.0.0"
author: SKaaS
license: Apache-2.0
tags: [skaas, tracking]
---

# SKaaS tasks and decisions

1. Resolve the project with `skaas work status --json` or `tracking_list`. Read its work items and links with `tracking_get` or `skaas tracking get`. For blockers, claims and checkpoints on one task, also read `tracking_context`. A task and a decision have different status values.
2. Create or update with `tracking_change` (`item.create` or `item.update`), or with `skaas tracking change` and the equivalent structured request. Use the latest `expected_rev`. Set requested owners, deadlines and status on the exact item. Use `link.add` or `link.remove` for dependencies and other relationships. On a revision conflict, reread and make sure the same change still applies. Use each returned project revision for the next mutation.
3. Use `tracking_claim` or the bound CLI's `skaas work claim`, `renew` and `release` for temporary execution claims. Keep the same session ID and the server's claim ID for renew or release. A claim is separate from item ownership and status.
4. Use `tracking_agent_event` with a stable event ID for a checkpoint or a test, Git, CI or failure receipt. A checkpoint includes the outcome, the exact next action and any blocker. For a focused checkout, `skaas work checkpoint` reads the checkpoint JSON from stdin and `skaas work flush` can retry delivery. Distinguish a queued event from a receipt returned by the service.
5. For a requested deletion, check the exact item and linked dependencies first, then use `item.delete` at the current revision or preview with `skaas tracking delete-item --dry-run`. For tasks or decisions suggested from meeting notes, use `tracking_transfer` with the exact source passage and obtain explicit approval before accepting a proposal.

Report item IDs and the observed final state. Complete a task after the requested outcome is verified. Keep credentials and raw tool output out of the tracker.
