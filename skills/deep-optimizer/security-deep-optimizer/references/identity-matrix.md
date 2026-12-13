# Identity and access matrix

Build this from the intended access policy and the real server entry points.
Use synthetic identities and resources in isolated first-party fixtures.
Express expectations as product policy assertions at the service, policy
adapter or integration-test boundary. Capture the decision and verify
permitted or forbidden side effects where relevant.

## Axes

| Axis | Representative cells |
| --- | --- |
| Subject | Anonymous, normal user, owner, same-tenant peer, other-tenant member, delegated user, support, administrator, workload identity |
| Subject state | Invited, active, step-up required, recently reauthenticated, suspended, revoked, deleted, expired session |
| Resource | Public, private, tenant-owned, shared, sensitive field, deleted, export, derived record, background result |
| Operation | View, list/search, create, update, delete, share, export, approve, change role, administer |
| Relationship | Owner, same tenant, different tenant, group member, inherited share, explicitly delegated, expired grant |
| Entry point | Browser, direct service method, first-party API handler, resolver, job, webhook consumer, realtime channel, administrative interface |
| Policy context | Organization membership, audience and scope, assurance level, device condition, approval state, region, support grant |
| Transition | Accept invite, change tenant, elevate, revoke access, disable account, recover account, rotate session, sign out |

Start with every materially distinct policy and enforcement point. Sample
equivalent routes only after proving that they share enforcement and contextual
inputs. Include explicit deny, default deny and authorized controls. Trace
tenant scoping through lists, individual records, aggregates, files, caches,
async jobs and logs. Test each materially different relationship to a resource.
Cross the axes where guarantees depend on interactions, including stale
sessions after role change and delegated access after membership revocation.

## Example policy cells

| Cell | Intended decision | Evidence |
| --- | --- | --- |
| invoice.member.own.read | Allow access to the synthetic invoice in the tenant with an active read grant | Policy and integration assertions plus allowed-field contract |
| invoice.member.peer-tenant.read | Deny access to the synthetic invoice in a separate tenant | Policy decision plus unchanged state and absence of invoice data |
| invoice.member.export | Deny export without the distinct export permission | Job admission plus absence of a queued export |
| invoice.support.grant-expired | Deny after the time-bound support grant expires | Controlled clock and policy assertions, using a previously permitted fixture as a control |
| session.suspended.refresh | Reject refresh of a synthetic suspended account | Identity adapter and session-store assertions without production credentials |

Distinguish the identity proof from the access decision and from persistence or
disclosure. Record how sessions, access tokens and cached grants converge on
revocation, with an explicit propagation expectation. For federation, review
identity mapping, trusted provider configuration and issuer/audience binding
against the effective configuration and test fixtures. Do not equate hiding a
control in the browser with authorization, a configured MFA option with its
enforcement, or login success with permission to access any resource.
