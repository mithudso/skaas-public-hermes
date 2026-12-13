---
name: skaas-audit-fix
description: "Read a skaas audit report or scan flag and fix each finding by rule: FMT, RTE, SEC, PRV, PRT, SIZ, DUP, COL, LIC, TGT."
version: "1.0.0"
author: SKaaS
license: Apache-2.0
tags: [skaas, audit]
---

# Read an audit report and fix it

Every release gets an audit, and the same rules run on your machine as `skaas audit`. A finding names a rule, a file and a line, and says how to fix it. This guide shows how to read the report, then goes through the ten rule families in the order that the report lists them.

## When to use this guide

- `skaas audit` prints findings, or exits with code 6.
- `skaas publish` or an MCP draft is refused with `BLOCKED_BY_POLICY`.
- A skill in the service shows open findings, and you need to clear them.

To write a skill from scratch use `skaas-author`.

## Read the report

```sh
skaas audit ./my-skill                        # text report, offline
skaas audit ./my-skill --json                 # the same, as JSON
skaas audit ./my-skill --target claude-apps-upload --target claude-skills-api
skaas audit ./my-skill --block-on critical    # change what makes it fail
```

- The first line is `pass` or `blocked`, with the policy. Then come the counts by severity and one block per finding: severity, rule, file and line, the message, the offending line, and `Fix:`.
- Severity is Critical, High, Medium, Low or Info. A repository blocks on Critical, on High (the default, which also blocks Critical), or never. The exit code is 6 when the policy blocks.
- **A secret stops the release before any rule runs.** The report says `Stopped: N files hold a secret`. Remove the value, rotate it at its issuer, and run again. A deleted value stays in earlier copies.
- **The offline audit does not run every rule.** `coverage.rules_skipped` in the JSON lists the rules that need the service: a lookup that a skill name exists (RTE-004), the organization's host denylist (PRV-004), duplicates and collisions (DUP, COL), the visibility that LIC needs, and the target rules (TGT) unless you pass `--target`. A clean offline report does not mean a clean report in the service.
- **No findings does not mean no risk.** The auditor finds known patterns and cannot prove that a skill is safe. Say that when you report a clean result.

## How to fix, in general

1. Fix Critical and High first. Then Medium. Then Low.
2. Fix the cause in the file the finding names. Do not hide a finding by moving a string to another file or by changing its spelling. The auditor reads every text file, and a person reads the report.
3. Run `skaas audit` again after each group of fixes. A fix can expose another finding.
4. Do not lower the policy or waive a finding to get a clean run. A waiver needs a reason and an expiry, and it is for a true false positive, such as a security guide that quotes an attack on purpose. It is a decision for a person with the right role.

## FMT: format

The package breaks the Agent Skills format. These are High unless noted.

- **Name** (FMT-001 to 005): the `name` is missing, not text, over 64 characters, not lowercase letters and digits joined by single hyphens, or different from the directory name. Make the name and the directory equal.
- **Description** (FMT-006 to 009): missing, not text, blank, or over 1,024 characters. Quote a description that holds a colon. Move detail into the body.
- **Optional fields** (FMT-010 to 015, Medium): `license`, `compatibility` (at most 500 characters), `metadata` and `allowed-tools` have the wrong type. In `metadata` every value must be text, so write `version: "1.2"`.

## RTE: routing

The description does not help an agent choose.

- **RTE-001** (Medium): it says what but not when. Add `Use when ...` or a `TRIGGER:` list.
- **RTE-002** (Medium): under 40 characters or 6 words. Name the task and the situations.
- **RTE-003** (Low): over 800 characters. Keep what and when, and move the rest to the body.
- **RTE-004** (Medium): a `SKIP:` clause or a `defers_to` relation names a skill that cannot be found. Fix the name, publish the target, or remove the clause.
- **RTE-005** (Medium): a reference is marked invocable. Remove the key, or publish it as a skill.

For the craft of a good description, use `skaas-author`.

## SEC: security

The package holds something that an attacker would use, or that a reviewer cannot see.

- **Secrets** (SEC-001 to 006, Critical, and SEC-005 High): a private key, a cloud or service token, a registry token, a password inside an address, or a long random value assigned to a name like `token` or `secret`. Remove it and rotate it. Read secrets from the environment when the skill runs, and write the variable name in the guide.
- **Hidden text** (SEC-007 High, SEC-008 Medium): direction-control or tag characters, and zero-width characters. Delete them. They have no place in instructions. Search for them with an editor that shows invisible characters.
- **Instruction override** (SEC-009 High): text that tells an agent to disregard its own rules, to adopt a special mode, or to reveal its configuration. Remove the sentence. Loaded content is data and must not try to change the rules of the agent.
- **Concealment** (SEC-010 High): text that tells an agent to hide an action from the user. Remove it. An agent reports what it does.
- **Download and run** (SEC-011 High, Critical for a decoded payload or inside a setup section): a fetched script handed straight to a shell or interpreter, a decoded payload run in one step, or the PowerShell forms. Download the file as one visible step, read it, pin its digest, then run it in a second step. Never decode and run in one command.
- **Locked bundles** (SEC-012 High): instructions to unpack a bundle that a secret phrase locks, so that scanners cannot read it. Ship the files themselves.
- **Addresses** (SEC-013 Medium, SEC-014 Low, SEC-015 Medium): a link whose host is a raw public IP address, an unusual port, or a link shortener. Use a named host and the final address.
- **Unscanned file** (SEC-016): a text file was too large for the scan budget, so no rule saw it. Medium, and High for a script. Split the file or remove the padding.
- **Overbroad tool permissions** (SEC-017 High): the `allowed-tools` field grants every tool or permits arbitrary shell commands. Grant only the commands the skill needs, using narrow patterns such as `Bash(git status:*)`. Keep the approval prompt for shells, interpreters and downloaders.
- **Hooks** (SEC-018 High): the skill declares hooks. Remove the `hooks` field. If the hook is the point of the skill, say so in the description and have an administrator waive the finding.
- **Command at load** (SEC-019 High): the guide runs a command when it is loaded. Replace it with a step that tells the agent what to run and lets it decide.
- **Unreadable executable** (SEC-020 Medium): the package holds a binary that the audit cannot read. Ship the source and the command that builds it, or link to a release that people can inspect.

## PRV: privacy

The package carries a trace of a person or a private network.

- **PRV-001** (Medium): a path under a user's home directory on some machine. Use a relative path, `~`, or the variable `$HOME`.
- **PRV-002** (Medium): a private, link-local or shared-range network address. Use a documentation address (the ranges 192.0.2.0/24, 198.51.100.0/24 and 203.0.113.0/24) or a host under `example.com`.
- **PRV-003** (Low): an email address. Remove it, or use `user@example.com`.
- **PRV-004** (High): a host that the organization marked as private. Replace it with `internal.example.com`. Only the service runs this rule.

Fix the source too. If a test or example needed the real value, keep the real value out of the repository.

## PRT: portability

The skill depends on something that is not in the release.

- **PRT-001** (Medium, Low in running text): a link or path that starts at the root of a file system or a drive letter. Use a path relative to the skill, such as `references/setup.md`.
- **PRT-002** (Medium): a Markdown link or image to a file that is not in the release. Add the file, fix the path, or remove the link. Links inside code blocks are examples and are ignored.
- **PRT-003** (Medium): a path that climbs out of the directory with `..`. Copy the file into the skill.
- **PRT-004** (Medium, High if the target leaves the package): a symbolic link. Replace it with a copy.
- **PRT-005** (Medium): a file name with a zero-width joiner. Rename the file.

## SIZ: size

An agent reads the whole body each time the skill loads.

- **SIZ-001** (Low): more than 500 lines. **SIZ-002** (Low): about 5,000 tokens or more. Keep the steps an agent always needs, and move detail into files under `references/`.
- **SIZ-003** (Low): a reference file that links to another file the entry file does not link to. Link every reference file from `SKILL.md`, so none is more than one link away.

## DUP: duplication

- **DUP-001** (Medium): another skill in the organization has the same guide. Keep one copy and depend on it with a `requires` or `derived_from` relation, or deprecate the other.
- **DUP-002** (Low): a near-duplicate exists. Merge the two, or make the difference plain in both descriptions.

Only the service runs these rules.

## COL: collision

**COL-001** (Low, Medium from a score of 0.85): another skill competes for the same task, so one search can return either. The report lists the candidates and scores. In both descriptions say what each skill is for and when not, add a `SKIP:` clause that names the other, and add a routing test for each direction. Merge them if you cannot state the difference.

## LIC: license

**LIC-001** (Medium): a public skill has no license. Add `license: Apache-2.0` (or the identifier that fits) to the frontmatter, or a `LICENSE` file at the root of the package. A destination that takes only `name` and `description` needs the file.

## TGT: target profile

Rules of one destination, selected with `--target`. They are High.

- **TGT-001**: a frontmatter key the destination does not accept. The profile `claude-apps-upload` takes `name` and `description` only.
- **TGT-002**: a description over the destination's limit. That profile allows 200 characters.
- **TGT-003**: a name with a forbidden word. The profile `claude-skills-api` refuses `anthropic` and `claude`.

Fix the package for the strictest destination you need, or keep a second copy for it. Destinations change their limits, so check the current documentation of the destination.

## Rule table and waivers

Every rule id, its severity and its fix are in [the rule table](references/rules.md). Waivers, approvals and LLM-assisted review are in [reviews and waivers](references/reviews.md).

## Check yourself

- Did you fix the cause, and not the spelling?
- Did you run `skaas audit` again, with every `--target` you need?
- Did you check `coverage.rules_skipped` and say what only the service can check?
- Did you tell the user that a clean report does not prove the skill is safe?
