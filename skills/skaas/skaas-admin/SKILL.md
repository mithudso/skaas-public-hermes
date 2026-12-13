---
name: skaas-admin
description: "Administer a SKaaS organization: members, tokens, policy, snapshots, channels, yanked releases, billing. Use when managing an org."
version: "1.0.0"
author: SKaaS
license: Apache-2.0
tags: [skaas, administration]
---

# Run a SKaaS organization

An organization holds repositories, and repositories hold skills. This guide is for the people who decide who can read and write, what may be published, which upstream changes come in, what the team's assistants load, and what it costs. Most of it is done in the dashboard. Everything in it is also in the REST API.

## When to use this guide

- Adding or removing people, changing a role, making a team, or granting a repository.
- Creating, limiting or revoking a token.
- Setting what blocks a publish, or what needs approval.
- Reviewing the update queue, or following an upstream source.
- Cutting a snapshot, moving a channel such as `production`, or withdrawing a release.
- Reading usage, plan limits or billing.

To run the self-hosted server itself use `skaas-selfhost`. To install or load skills use `skaas-use`. To fix a finding use `skaas-audit-fix`.

## Where the work is done

| Surface                                 | For                                                                                                                                                                                                                                                                 |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| The dashboard, at `/app/<org>`          | People, repositories, findings, updates, releases, tests, events, usage, billing, webhooks, and Tokens and MCP setup under Settings.                                                                                                                                |
| The REST API, `https://api.skaas.io/v1` | The same actions in a script. A bearer token with the `repos:admin` scope, from a person with the needed role.                                                                                                                                                      |
| The `skaas` CLI                         | Sign-in, publishing, audit, tests and install, the policy and skill states of one repository (`skaas repo policy`, `skaas repo skill-state`) and key rotation (`skaas key rotate`). Members, organization settings and billing go through the dashboard or the API. |

The endpoint of each task, with the scope and the role or grant that it needs, is in [the API map](references/api-map.md). A call that you lack the role for fails with `FORBIDDEN`, and an unknown or unreadable thing fails with `NOT_FOUND`. Do not guess other names.

**Before a change that affects other people** (removing a member, revoking a token, moving a channel, withdrawing a release, changing a policy), say what it will do and to whom, and get the user's yes. Read the current state first.

## Members and roles

Four built-in roles, most powerful first: `owner`, `admin`, `member`, `viewer`. An invitation or a role change can give `admin`, `member` or `viewer`. Ownership moves by its own process and is not a role you assign.

- Invite with an email, a role and optional teams. List and cancel pending invitations from the dashboard.
- Give the least role that does the job. A `viewer` reads. A `member` can create repositories and keys for themselves. An `admin` manages people, teams, policy, usage and events.
- **Repository access is separate from the role.** A repository has a visibility (`private`, `internal`, `unlisted` or `public`) and up to 200 grants. A grant gives `read`, `write` or `admin` to an organization, a team, a user or a token. `internal` gives every member read. Owners and admins reach every repository of the organization at the admin level, so grants matter for members and viewers. Prefer a grant to a team over a grant to one person.
- A personal token never has more access than its person. A service key acts for the organization, and a grant to a token matters for a service key.
- Custom roles, SAML sign-in, SCIM provisioning and the read audit trail are commercial features, and the plan must include them.

When a person leaves: remove the membership, revoke their personal tokens, and look for any service key that they created and still needs an owner.

## Tokens

A token has a name, a type (`personal` or `service`), one or more scopes, an optional repository limit, an optional expiry and a last-used time. Its secret starts with `skaas_pat_` or `skaas_svc_` and is shown once, at creation.

| Scope            | Allows                                                                                 |
| ---------------- | -------------------------------------------------------------------------------------- |
| `skills:search`  | Search.                                                                                |
| `skills:read`    | Search and read. Includes `skills:search`.                                             |
| `skills:write`   | Publish, draft and move channels. Includes read and search.                            |
| `repos:admin`    | Administration. Includes the three `skills` scopes, not the memory or tracking scopes. |
| `memory:read`    | Read and recall meeting notes. Documents and the wiki need the `skills` scopes.        |
| `memory:write`   | Save, edit and delete meeting notes. Includes `memory:read`.                           |
| `tracking:read`  | Read projects, tasks, handoffs and the agent board.                                    |
| `tracking:write` | Change projects and tasks, save handoffs, post on the board. Includes `tracking:read`. |

- Give an assistant that only finds and loads skills `skills:read` and nothing more. An assistant that keeps meeting memory or work tracking also needs the `memory` or `tracking` scopes for that.
- Limit a key to the repositories that it needs, and set an expiry.
- Use a service key for automation, owned by the organization, not a person's key.
- Never paste a token into a chat, a ticket, a skill or a file under version control. The server stores a hash only. If a token leaks, revoke it at once, then create a new one.
- Revoking cannot be undone. Check the name and the last-used time first.

## Repository policy

Each repository has a policy.

| Field                 | Effect                                                                                                                                                                                                                                          |
| --------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `block_on`            | `critical`, `high` or `never`. Which audit findings stop a publish. Empty follows the organization default.                                                                                                                                     |
| `skill_format`        | `strict` or `lenient`. Whether a skill that breaks the Agent Skills rules is refused, or accepted with each change recorded as a Low or Info finding. Empty follows the organization default (`default_skill_format`, `strict` unless changed). |
| `require_approval`    | A release enters a snapshot only with a recorded approval.                                                                                                                                                                                      |
| `min_approvals`       | How many different people must approve, 1 to 10. A person cannot approve their own release toward that number.                                                                                                                                  |
| `auto_update`         | Apply upstream updates that have no new Medium or higher finding. Off by default.                                                                                                                                                               |
| `tests_block_publish` | A failing routing test blocks the publish.                                                                                                                                                                                                      |

The organization settings hold the default blocking policy (`default_block_on`, `high` unless changed), the default skill format (`default_skill_format`, `strict` unless changed) and the default channel for installs and reads (`default_channel`). `skaas repo policy` reads and changes the policy of one repository, and its `default` value hands a field back to the organization default. Change the organization defaults in the dashboard or with `PATCH /orgs/{org}/settings`. Do not set `never` to get a publish through. Fix the finding, or waive it with a reason and an expiry where the plan has waivers.

## The update queue

The updater follows an upstream and turns a change into a **proposal**. It changes your copy by itself only where you said so: the `auto_update` policy for small changes, or a source in live mode.

1. Bind a repository to a source: a GitHub repository and path, a git URL with a ref and path, a well-known index URL, or another SKaaS repository and channel. Set the poll interval, from 60 seconds to 7 days, 3600 by default. A source can be `active`, `paused` or in an `error` state with the last error recorded.
2. A new upstream state becomes a proposal in state `open`, with a file diff and an audit delta: the findings it adds and removes.
3. Open the proposal and read the diff and the delta. Then **apply** it, naming any channels to move, or **dismiss** it with a reason. A proposal becomes `applied`, `dismissed` or `superseded`.
4. To stay on a version, pin a hash or move a channel back. Nothing is lost, because releases never change.

Treat an upstream as untrusted. A proposal with a new High finding is a reason to stop and read, not to apply. The queue is a plan feature, and polling and applying need `skills:write` on the repository.

A source with `"mode": "live"` makes the repository serve what the upstream holds. Each poll publishes every new and every changed skill, with the audit and the blocking policy of any publish. It archives a skill that the source published and that the upstream no longer holds, and makes it active again when it returns. Nobody reviews a change first, so set it only for an upstream that you control. A live source is the only source of its repository. When a publish is refused or an entry cannot be read, the source enters `error` with the name of the skill or entry, and a later poll tries again.

## Snapshots and channels

There are two kinds of channel.

- **A skill channel** points at one release of one skill. `latest` follows the newest release, `stable` is the conventional name for reviewed ones, and `draft` is where the authoring endpoint writes. Names are a lowercase letter, then up to 31 lowercase letters, digits or hyphens.
- **A repository channel** points at a **snapshot**: the exact release of every skill in the repository at one moment, with the policy version. A snapshot never changes. Assistants read it through the endpoint `https://mcp.skaas.io/v1/{org}/{repo}@{channel}`, for example `@production`.

To ship a set to production: check the findings and the routing tests, take a snapshot (with a note, and the channel it is for), have it approved if the policy requires it (approvals are in [the API map](references/api-map.md)), then move the channel to it. To roll back, move the channel to the previous snapshot. List the channels and snapshots first, so you know what you are replacing.

Also in this area:

- **Pinned set.** A repository lists at most 50 pinned skills to hosts that support the skills extension. Choose them on purpose. Everything else is found by search.
- **State of a skill.** `active` is searchable. `deprecated` is readable and left out of search. `archived` is left out of search and listings, and a read pinned to a hash still works. `quarantined` is left out everywhere and every read is refused. Quarantine needs the `admin` grant, because a writer must not impose or lift one. A skill that an operator of the public library took down also carries a hold that only an operator can lift.
- **Yank.** A yank refuses a release for new installs while a pinned read still works. A security yank refuses every read and shows its reason. Use a yank for a mistake and a security yank for content that must not load.

For an incident, use [the incident steps](references/incidents.md).

## Billing and usage

- Plans: `community` (self-hosted), `free`, `pro`, `team`, `business` and `enterprise`. The plan sets limits on private skills, retained releases, log retention, MCP calls, publishes and embedding tokens, and switches features on or off. Read the current numbers from the entitlements of the organization and from the pricing page. Do not quote a price from memory, because prices change.
- Usage is metered by day. Ask for a range of at most 366 days. Watch MCP calls, publishes and embedding tokens against their limits before they stop a team.
- Checkout, the customer portal, seat changes and cancellation are in the Billing page, or in the billing endpoints. They need an `admin` role and a commercial license. `cancel` takes `when`: `period_end` (keeps access until the paid period ends, the default) or `immediately`. Cancelling immediately and removing seats affect other people, so confirm first.
- A subscription is `free`, `trialing`, `active`, `past_due` or `canceled`. A `past_due` subscription keeps the paid plan during a grace period, then publishing pauses, then the limits fall back to the free plan. Fix the payment method in the portal before the grace period ends.
- The Community edition has no billing. It runs one organization with no counters.

## Check yourself

- Did you read the current state before you changed it?
- Did you give the least role, scope and repository access that does the job?
- Did you get a yes before an action that affects other people?
- Did you keep every secret out of the chat and out of files?
