# Incident steps

Work in this order. Contain first, then investigate, then repair. Write down what you did and when. Every action below is a security event in the log.

## A token leaked

1. Revoke the token. A revoked token is refused from then on.
2. Create a replacement with the narrowest scopes and repositories it needs, and an expiry.
3. Read the event log for the window since the leak. Look for token creation, membership changes, policy changes and publishes you do not recognize.
4. If it was a service key, find the automation that used it and give it the new key through that system's secret store, never through a chat or a file in a repository.
5. Say who was told, and what could have been read or changed.

Other credentials need other steps. A directory (SCIM) token is revoked under `/orgs/{org}/scim/tokens`. A webhook secret is rotated with `rotate-secret`, and the receiver must take the new one. The key for the Claude Skills API and the model key are revoked at the provider first, and then replaced or deleted here. A signing key is revoked with a reason, and a new one is created. A key from a trusted-publishing exchange lives at most 15 minutes, so tighten or disable the trust policy instead. The database and the encryption keys belong to whoever runs the deployment.

## A published skill is bad

Decide how bad.

| Situation                                                                             | Action                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| ------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A mistake: wrong text, a broken step. Nothing harmful.                                | Yank the release. New installs are refused, and a pinned read still works. Publish a fixed release and move `stable` to it.                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Harmful content: an instruction that deletes data, leaks a secret or hides an action. | Security-yank the release, with a reason. Every read is refused. Then look for a copy in other repositories and in installed lockfiles.                                                                                                                                                                                                                                                                                                                                                                                                                           |
| The whole skill must stop being served while you investigate.                         | Set its state to `quarantined`. It leaves search and every read is refused. This needs the admin grant. Lift it when you are done. A skill that an operator of the public library took down carries a hold that only an operator can lift, so an admin of the owning organization cannot set it back to `active`: write to the operator and quote the case reference. The list of quarantined skills (`GET /orgs/{org}/quarantine`, or the Quarantine page under Settings) shows the reason, the time, whether an operator holds each one and the case reference. |
| A skill is out of date but safe.                                                      | Set its state to `deprecated`, and name its replacement. Reads carry the notice.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |

After the action, check that a search no longer returns it and that a read now fails with the expected code.

## A bad update from an upstream

1. Dismiss the proposal with a reason. Do not apply it.
2. If it was already applied, move the channel back to the earlier release, or the repository channel to the earlier snapshot. Releases never change, so nothing is lost.
3. Pause the source until you have read what changed.
4. If `auto_update` is on, turn it off until the cause is understood.

## A bad snapshot is live

Move the repository channel to the previous snapshot. List the snapshots first and check its date and note. Assistants that read the channel pick up the change when their cached answer expires.

## A finding that cannot be waived

A secret in a release is never a waiver case. Remove the value, rotate it at its issuer, publish a clean release, and security-yank the old one so its text is not served.

## A member who should not have access

1. Remove the membership, or lower the role.
2. Revoke their personal tokens and check their grants on private repositories. Remove a grant to the person, and keep a grant to a team that they left.
3. Check whether they created service keys or webhooks, and decide who owns them now.

## After any incident

Record what happened, what you changed and what you will change so it does not recur. If the cause was a skill that passed the audit, say so plainly. A clean audit never proved that the skill was safe.
