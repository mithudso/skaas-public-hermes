# API map for administrators

Base address: `https://api.skaas.io/v1`. The API follows OpenAPI 3.1, pages with cursors, reports errors as `application/problem+json` with a stable `code`, and takes an idempotency key on writes. A write that creates something is safe to repeat with the same key.

The columns say what a call needs. **Scope** is the scope of the token. **Needs** is the organization role, or the repository grant, that the caller must hold on top of the scope. A token never gets more than its person has.

## People and teams

| Task                                              | Call                                                                                    | Scope         | Needs  |
| ------------------------------------------------- | --------------------------------------------------------------------------------------- | ------------- | ------ |
| Read organization settings                        | `GET /orgs/{org}/settings`                                                              | `repos:admin` | member |
| Change default blocking policy or default channel | `PATCH /orgs/{org}/settings`                                                            | `repos:admin` | admin  |
| List members                                      | `GET /orgs/{org}/members`                                                               | `repos:admin` | member |
| Change a role to admin, member or viewer          | `PATCH /orgs/{org}/members/{user_id}`                                                   | `repos:admin` | admin  |
| Remove a member                                   | `DELETE /orgs/{org}/members/{user_id}`                                                  | `repos:admin` | admin  |
| List, create, cancel invitations                  | `GET`, `POST /orgs/{org}/invitations`, `DELETE /orgs/{org}/invitations/{invitation_id}` | `repos:admin` | admin  |
| List teams                                        | `GET /orgs/{org}/teams`                                                                 | `repos:admin` | member |
| Create, rename, delete a team                     | `POST /orgs/{org}/teams`, `PATCH`, `DELETE /teams/{team_id}`                            | `repos:admin` | admin  |
| Add or remove a team member                       | `PUT`, `DELETE /teams/{team_id}/members/{user_id}`                                      | `repos:admin` | admin  |

## Tokens

| Task                                                   | Call                                   | Scope         | Needs  |
| ------------------------------------------------------ | -------------------------------------- | ------------- | ------ |
| List keys (a member sees their own, an admin sees all) | `GET /orgs/{org}/tokens`               | `repos:admin` | member |
| Create a key. The secret is in the response only.      | `POST /orgs/{org}/tokens`              | `repos:admin` | member |
| Revoke a key                                           | `DELETE /orgs/{org}/tokens/{token_id}` | `repos:admin` | member |

The body of a create has `name`, `type` (`personal` or `service`), `scopes`, `repo_ids` (up to 200, or null for all) and `expires_at` (or null).

## Repositories, grants and policy

| Task                                    | Call                                                                                               | Scope                        | Needs             |
| --------------------------------------- | -------------------------------------------------------------------------------------------------- | ---------------------------- | ----------------- |
| Create a repository                     | `POST /orgs/{org}/repos`                                                                           | `repos:admin`                | member            |
| Change visibility, name or description  | `PATCH /repos/{repo_id}`                                                                           | `repos:admin`                | admin grant       |
| Delete a repository                     | `DELETE /repos/{repo_id}`                                                                          | `repos:admin`                | admin grant       |
| List, set, remove grants                | `GET /repos/{repo_id}/grants`, `PUT`, `DELETE /repos/{repo_id}/grants/{subject_type}/{subject_id}` | `repos:admin`                | admin grant       |
| Read policy                             | `GET /repos/{repo_id}/policy`                                                                      | `skills:read`                | read grant        |
| Change policy                           | `PATCH /repos/{repo_id}/policy`                                                                    | `repos:admin`                | admin grant       |
| Read or set the pinned set (50 at most) | `GET`, `PUT /repos/{repo_id}/pinned`                                                               | `skills:read`, `repos:admin` | read, admin grant |

A grant has a subject type (`org`, `team`, `user` or `token`), a subject identifier and a level (`read`, `write` or `admin`).

## Updater

| Task                                      | Call                                                                    | Scope          | Needs       |
| ----------------------------------------- | ----------------------------------------------------------------------- | -------------- | ----------- |
| List or read sources                      | `GET /repos/{repo_id}/sources`, `GET /sources/{source_id}`              | `skills:write` | write grant |
| Add, change, remove a source              | `POST /repos/{repo_id}/sources`, `PATCH`, `DELETE /sources/{source_id}` | `repos:admin`  | admin grant |
| Bind or unbind the repository's source    | `PUT`, `DELETE /repos/{repo_id}/source`                                 | `repos:admin`  | admin grant |
| Poll a source now                         | `POST /sources/{source_id}/poll`                                        | `skills:write` | write grant |
| List or read proposals                    | `GET /repos/{repo_id}/proposals`, `GET /proposals/{proposal_id}`        | `skills:write` | write grant |
| Apply a proposal, naming channels to move | `POST /proposals/{proposal_id}/apply`                                   | `skills:write` | write grant |
| Dismiss a proposal, with a reason         | `POST /proposals/{proposal_id}/dismiss`                                 | `skills:write` | write grant |

## Snapshots, channels, states and releases

| Task                                                                         | Call                                                                           | Scope                         | Needs                                              |
| ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------ | ----------------------------- | -------------------------------------------------- |
| Take a snapshot, with a note and a channel                                   | `POST /repos/{repo_id}/snapshots`                                              | `skills:write`                | write grant                                        |
| List or read snapshots                                                       | `GET /repos/{repo_id}/snapshots`, `GET /snapshots/{snapshot_id}`               | `skills:read`                 | read grant                                         |
| List repository channels                                                     | `GET /repos/{repo_id}/channels`                                                | `skills:read`                 | read grant                                         |
| Move a repository channel to a snapshot                                      | `PUT /repos/{repo_id}/channels/{channel}`                                      | `repos:admin`                 | admin grant                                        |
| List or move a skill channel                                                 | `GET /skills/{skill_id}/channels`, `PUT /skills/{skill_id}/channels/{channel}` | `skills:read`, `skills:write` | read, write grant                                  |
| Set the state of a skill                                                     | `POST /skills/{skill_id}/state`                                                | `skills:write`                | write grant, admin grant into or out of quarantine |
| List the quarantined skills with the reason, the time, the hold and the case | `GET /orgs/{org}/quarantine`                                                   | `repos:admin`                 | admin role                                         |
| Yank or unyank a release                                                     | `POST`, `DELETE /releases/{release_id}/yank`                                   | `repos:admin`                 | admin grant                                        |
| List the approvals of a release                                              | `GET /releases/{release_id}/approvals`                                         | `skills:read`                 | read grant, commercial license                     |
| Approve a release, for one channel or all                                    | `POST /releases/{release_id}/approvals`                                        | `skills:write`                | write grant, `member` role, commercial license     |
| Revoke an approval, with a reason                                            | `POST /releases/{release_id}/approvals/{approval_id}/revoke`                   | `skills:write`                | write grant, `member` role, commercial license     |
| Read an audit or its findings                                                | `GET /releases/{release_id}/audit`, `GET /releases/{release_id}/findings`      | `skills:read`                 | read grant                                         |
| Waive a finding, with a reason and an expiry                                 | `POST /audits/{audit_id}/findings/{finding_id}/waive`                          | `repos:admin`                 | admin grant, commercial license                    |

## Usage, events, webhooks, plan

| Task                                                  | Call                                                                                                                                     | Scope         | Needs  |
| ----------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | ------------- | ------ |
| Read plan, status, limits and features                | `GET /orgs/{org}/entitlements`                                                                                                           | `repos:admin` | viewer |
| Read metered usage for up to 366 days                 | `GET /orgs/{org}/usage?from=YYYY-MM-DD&to=YYYY-MM-DD`                                                                                    | `repos:admin` | admin  |
| List security events, newest first                    | `GET /orgs/{org}/events`                                                                                                                 | `repos:admin` | admin  |
| List, create, change, delete webhooks                 | `GET`, `POST /orgs/{org}/webhooks`, `GET`, `PATCH`, `DELETE /webhooks/{webhook_id}`                                                      | `repos:admin` | admin  |
| Rotate a webhook secret, list or redeliver deliveries | `POST /webhooks/{webhook_id}/rotate-secret`, `GET /webhooks/{webhook_id}/deliveries`, `POST /webhook-deliveries/{delivery_id}/redeliver` | `repos:admin` | admin  |

A webhook address must use HTTPS. The signing secret is shown once, at creation and at rotation.

## Search insights and the catalog publisher

| Task                                                                  | Call                                                                                                                                                            | Scope                        | Needs         |
| --------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------- | ------------- |
| See whether the organization logs searches, and switch it on or off   | `GET`, `PUT /orgs/{org}/insights/search/settings`                                                                                                               | `repos:admin`                | admin         |
| Read what people search for, and what finds nothing                   | `GET /orgs/{org}/insights/search/queries`, `GET .../search/zero-results`, `GET .../search/daily`, `GET .../search/loads`, `GET .../search/queries/{query_hash}` | `repos:admin`                | admin         |
| List recent releases, and the findings of the current releases        | `GET /orgs/{org}/insights/releases`, `GET /orgs/{org}/insights/findings`                                                                                        | `skills:read`                | read grants   |
| Register the organization as a catalog publisher, and read its review | `POST`, `GET /orgs/{org}/publisher`                                                                                                                             | `repos:admin`, `skills:read` | owner, viewer |
| List abuse reports about the organization's public skills             | `GET /orgs/{org}/reports`                                                                                                                                       | `repos:admin`                | admin         |

Search insights need the `search_analytics` feature. By default the search log keeps a keyed hash and the length in characters of each query and not its text. The text is kept only when an administrator of the organization sets `search_log_query_text` to true in the search settings (`PUT /orgs/{org}/insights/search/settings`, which always carries `search_log_enabled` too; the dashboard has the same switch with three positions, off, hash and length only, and words too), so tell the team before you do, because a query can hold anything a person typed. The same call switches the log off with `search_log_enabled` false, even on a plan without analytics. The log expires entries after the audit log retention of the plan. A query with no hit is the most useful signal: it names a task that no skill covers yet. The read audit trail (`GET /orgs/{org}/insights/read-audit`) is a commercial feature. The graph lens (`GET /orgs/{org}/insights/graph/...`) shows neighbors, paths, dependents, cycles, orphans and collisions, and it needs a graph database.

## Integrations and release signing

| Task                                                                                  | Call                                                                                                                  | Scope         | Needs                                         |
| ------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- | ------------- | --------------------------------------------- |
| List, create, retire and revoke the signing keys of the organization                  | `GET`, `POST /orgs/{org}/signing-keys`, `POST .../{key_id}/retire`, `POST .../{key_id}/revoke`                        | `repos:admin` | admin                                         |
| Read the public keys, with no sign-in                                                 | `GET /orgs/{org}/public-keys`                                                                                         | none          | anyone                                        |
| Let a GitHub Actions workflow publish: list, create, change and delete trust policies | `GET`, `POST /repos/{repo_id}/trust-policies`, `PATCH`, `DELETE .../{policy_id}`                                      | `repos:admin` | admin                                         |
| Exchange a workflow token for a short-lived publish key                               | `POST /orgs/{org}/repos/{repo}/publish-credentials`                                                                   | none          | a token that a policy accepts                 |
| Follow a GitHub repository, and mirror releases to one                                | `GET`, `POST /repos/{repo_id}/github/bindings`, `.../github/mirrors`, `DELETE .../{id}`                               | `repos:admin` | admin                                         |
| List the GitHub App installations of the organization, and link a new one             | `GET /orgs/{org}/github/installations`, `POST /orgs/{org}/github/setup`, `POST .../github/setup/complete`             | `repos:admin` | admin role, a signed-in session for the setup |
| Set the Claude Skills API target, read what was synced, and start a sync              | `PUT`, `DELETE /repos/{repo_id}/claude-sync/target`, `GET /repos/{repo_id}/claude-sync`, `POST .../claude-sync/syncs` | `repos:admin` | admin                                         |

A key from the exchange lives at most 15 minutes, holds `skills:write`, and can publish into that one repository only, including a private one. In the dashboard these have pages: Signing keys under Settings, and Integrations on each repository, which holds the trust policies with a workflow to copy, the Claude Skills sync and the GitHub App. A page that the deployment has not set up says "not set up on this deployment" and what the operator does. Revoking a signing key makes every signature that it made report as made by a revoked key. The mirror and the sync keys are stored sealed, and only their last four characters are shown.

## Billing (commercial license)

| Task                                                                                                                     | Call                                | Scope         | Needs |
| ------------------------------------------------------------------------------------------------------------------------ | ----------------------------------- | ------------- | ----- |
| Start a checkout. The body has `plan` (`pro`, `team` or `business`), `interval` (`month` or `year`) and optional `seats` | `POST /orgs/{org}/billing/checkout` | `repos:admin` | admin |
| Open the customer portal                                                                                                 | `POST /orgs/{org}/billing/portal`   | `repos:admin` | admin |
| Change the seat count                                                                                                    | `PATCH /orgs/{org}/billing/seats`   | `repos:admin` | admin |
| Cancel. The body has `when`: `period_end` or `immediately`                                                               | `POST /orgs/{org}/billing/cancel`   | `repos:admin` | admin |

## Commercial administration

SAML sign-in, SCIM provisioning tokens, custom roles, the audit export and LLM-assisted review sit under `/orgs/{org}/sso`, `/orgs/{org}/scim`, `/orgs/{org}/roles`, `/orgs/{org}/audit/export` and `/orgs/{org}/llm-review`. They need the matching plan feature and a commercial license. A key for model-assisted review is stored encrypted, and only its last four characters are ever shown.
