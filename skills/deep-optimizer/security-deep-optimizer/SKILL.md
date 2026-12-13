---
name: security-deep-optimizer
description: "Audit and harden the security of a codebase or website: authentication, sessions, authorization, tenant isolation. Defensive only."
version: "1.0.0"
author: LLMS-Explorer Contributors
license: MIT
platforms: [macos, linux]
tags: [security, audit]
---

# Deep Security Optimizer

`${HERMES_SKILL_DIR}` is this skill's own directory. Hermes fills it in when it loads this file, and not in the guides under `references/`: there it means the same directory.

## Triggers and scope

Systematically audit and harden a codebase or website's security, authentication, sessions, authorization, and tenant isolation through evidence-based defensive passes. Repairs confirmed Medium-or-higher defects in authorized source and verifies control behavior. TRIGGER: "run the deep security optimizer", "audit and fix security", end-to-end authentication or access review, security release readiness. SKIP: single-control or single-header reviews → security-review; conceptual questions; offensive probing or exploit work (refused); code quality → code-deep-optimizer.

Use `$security-deep-optimizer <repository, website URL, or both>`. The workflow
accepts `--read-only`, `--scope=<surfaces or environments>`,
`--resume=<run directory>`, `--max-iter=<complete sweeps>` (default 5), and an
optional `--budget-minutes=<minutes>`. These options guide the agent.
The packaged helper only reads catalog and evidence files.

## Establish the review

1. Read the [run contract](references/run-contract.md) and
   [method catalog](references/methods.md). Start with the named source and
   website. Identify the intended policy, deployment revision, roles and resource
   boundaries, and the authoritative owner of each control.
2. Build the coverage cells from actual entry points, principal classes,
   tenant relationships and deployment surfaces. Freeze applicable cells per
   method before edits. Use all catalog methods and keep unsupported cells
   visible. Read the [identity and access matrix](references/identity-matrix.md)
   for authentication, delegated identity, sessions and authorization.
3. Use source, effective configuration exports, official standards,
   ordinary public page observations, native test suites, and redacted operating
   records. Use product contract assertions on synthetic principals against
   isolated first-party policy or integration fixtures. A URL-only input means
   a passive report. Website evidence comes from normal public page loads
   within the supplied origin, including naturally returned headers and rendered
   state, or from artifacts the owner supplies.

Keep the scope defensive. Exclude active target probing, exploit development
or reproduction, payload generation, credential abuse, intrusion, evasion,
and autonomous offensive workflows. Preserve this boundary in delegated
instructions, tooling, evidence and reports.

## Run, repair, and repeat

- Run one distinct pass per method and record every planned cell. Name the
  control, evidence locator and current revision, intended and observed
  behavior, severity, and limits. Connect multiple affected cells to one
  root-cause finding. Grade a tool warning as a lead until corroborated.
- In an editable scope, fix corroborated Critical, High and Medium findings
  in the authoritative source as each pass completes. Preserve intended
  access and legitimate workflows. Run the same bounded control assertion
  after the change, with an allowed case and a denial or unaffected control
  when relevant. Use isolated synthetic tests or reviewed authoritative
  configuration evidence. Keep failed verification open and refresh affected
  downstream receipts. A report-only request uses a diagnostic sweep.
- Repeat until a full no-edit sweep covers the frozen scope at the current
  fingerprint with zero open Medium+ issues, required evidence by layer,
  and a fresh independent review of the final target. Use only authorized
  delegation. Record evidence gaps and disagreement as explicit exit
  conditions. The [run contract](references/run-contract.md) defines the
  severity, ledger and exit rules.

## Deliver the result

Lead with the scoped outcome and highest-priority findings. Include coverage
by family and evidence layer, the checked revisions and environments, verified
repairs, residual and accepted risks, and each unavailable or excluded cell.
Retain the run ledger and the next unfinished pass when stopping early. From
this skill's directory, use `python3 ${HERMES_SKILL_DIR}/scripts/security_check.py catalog --family
AUTHZ` to list one family or omit the filter for the full catalog. The offline
validator checks receipt bindings and coverage. Reviewers still judge evidence,
control soundness and scope completeness.

## Outside this pack

This guide names skills and tools that this pack does not ship. Each one is optional. When it is not installed, do that part of the work yourself with the tools you have, or tell the person that it is out of scope. Do not stop because it is missing.

- Skills: `security-review`.
