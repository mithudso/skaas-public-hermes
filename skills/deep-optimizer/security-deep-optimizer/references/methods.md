# Defensive evaluation methods

Each row is a pass. The last column names the control outcome to corroborate
using scoped evidence. A meaningful failure becomes a finding when the run
contract's severity threshold is met. Compare with the target's policy and the
linked standard for the family before selecting repairs. See the run contract
for evidence codes and accepted sources.

## SCP — Scope and architecture

[OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) · [NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| SCP01 | Asset and ownership census | S | Repositories, services, domains, data and control owners reconcile with authoritative manifests. |
| SCP02 | Trust boundaries and data-flow review | S | Each crossing identifies its source, destination, trust assumption and enforcement point. |
| SCP03 | Entry-point and interface census | S | Public, protected, internal, administrative, async and legacy entry points have an owner and access policy. |
| SCP04 | Security requirements and exceptions | S | Required controls, accepted risks, compensating controls, expiry and authority are traceable. |
| SCP05 | Build and environment provenance | O | Environment observations resolve to the recorded artifact, release and effective configuration. |

## LIFE — Account lifecycle

[NIST SP 800-63A-4](https://pages.nist.gov/800-63-4/sp800-63a.html) · [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| LIFE01 | Registration and identity proofing | S+T | Enrollment establishes the assurance required by the system and does not grant privileges before eligibility is verified. |
| LIFE02 | Verification, invites and activation | S+T | Activation links the intended identity and organization, expires and has one permitted use. |
| LIFE03 | Contact and identity changes | S+T | Sensitive changes require current proof, verify the new destination and notify through approved channels. |
| LIFE04 | Account recovery and support resets | S+T | Recovery meets the system's assurance policy and clears affected authenticators or sessions as specified. |
| LIFE05 | Provisioning and deprovisioning | S+T | Joins, transfers, suspension and offboarding update grants and access on the required timetable. |

## AUTHN — Authentication and authenticators

[NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html) · [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| AUTHN01 | Credential verifiers and password handling | S+T | Accepted credentials meet policy and passwords use the approved one-way verifier and parameter policy. |
| AUTHN02 | MFA enrollment, enforcement and removal | S+T | Factor enrollment, use and removal consistently uphold assurance and require authorized transitions. |
| AUTHN03 | Passkeys and security keys | S+T | WebAuthn relying-party and user-verification policy match the intended origins and assurance. |
| AUTHN04 | Login throttling and failure privacy | S+T | Local policy tests establish bounded attempts and the intended uniformity of sensitive failure responses. |
| AUTHN05 | Step-up and recent authentication | S+T | Sensitive operations require the configured assurance and recency across supported entry points. |

## FED — Federation, delegated identity and machine credentials

[NIST SP 800-63C-4](https://pages.nist.gov/800-63-4/sp800-63c.html) · [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| FED01 | OAuth client and consent policy | S+T | Clients use approved flow, redirect registration, transaction binding and narrowly scoped consent. |
| FED02 | OIDC and SAML verifier configuration | S+T | Provider trust, signature, issuer, audience and freshness match the intended assertion contract. |
| FED03 | Identity linking and federation mappings | S+T | Account linking, provider discovery, group mapping and organization assignment require trusted proof. |
| FED04 | Token verifier and key rotation | S+T | Validation enforces the token profile, intended recipient, lifetime and trusted key lifecycle. |
| FED05 | Workload, service and API credential identity | S+T | Nonhuman principals use scoped identities with issuance, inventory, rotation and revocation. |

## SESS — Sessions and revocation

[NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html) · [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| SESS01 | Browser session credential settings | S+D | The session design and observed approved evidence agree on cookie scope, transport, script access and lifetime. |
| SESS02 | Session identifier renewal | S+T | Identity and privilege transitions rotate sessions or equivalent credentials per policy. |
| SESS03 | Idle, absolute and refresh lifetimes | S+T | Time-bound local tests establish expiry, refresh limits and controlled clock behavior. |
| SESS04 | Logout and revocation propagation | S+T | Logout, credential reset and revocation take effect across stores, clients and regions within the stated window. |
| SESS05 | Active session inventory and controls | S+T | Principals can inspect and revoke the sessions they are entitled to manage. |

## AUTHZ — Access policy

[OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) · [OWASP API Security](https://owasp.org/www-project-api-security/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| AUTHZ01 | Default deny and policy coverage | S+T | Protected operations require a server-side rule and deny when context, grants or policy are absent. |
| AUTHZ02 | Function and role permissions | S+T | Roles and contextual policy grant individual operations, including separate permissions for elevated actions. |
| AUTHZ03 | Object and ownership permissions | S+T | Object access follows the subject-resource relationship across read, write, sharing and deletion. |
| AUTHZ04 | Field and property permissions | S+T | Input and output fields are constrained by policy for each operation and context. |
| AUTHZ05 | Delegation and impersonation | S+T | Acting on behalf of another principal requires an attributable, limited, time-bound grant. |

## TEN — Tenancy and enforcement consistency

[OWASP API Security](https://owasp.org/www-project-api-security/) · [NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| TEN01 | Tenant-context derivation | S+T | Trusted identity and membership evidence establish an immutable effective tenant for each operation. |
| TEN02 | Tenant scoping in storage and queries | S+T | Direct lookups, list/search, aggregates, bulk writes and derived records preserve tenant boundaries. |
| TEN03 | Cross-entry-point policy consistency | S+T | Equivalent routes, resolvers, jobs, realtime events and admin adapters enforce the same intended policy. |
| TEN04 | Revoked grants and cached permissions | S+T | Role and membership changes propagate to cached, concurrent and asynchronous decisions within policy. |
| TEN05 | Service failure and access defaults | S+T | Unavailable identity providers, policy stores or caches preserve the safe behavior specified for protected flows. |

## WEB — Browser isolation and response policy

[W3C Content Security Policy](https://www.w3.org/TR/CSP3/) · [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| WEB01 | Content Security Policy and script integrity | S+D | Served policy and script provenance match the intended execution boundaries. |
| WEB02 | Framing, opener and isolation policy | S+D | Served framing, opener and isolation policies protect the covered document classes while preserving approved embeds. |
| WEB03 | Cross-origin resource policy | S+D | Effective cross-origin and credentials settings restrict resource visibility to intended origins. |
| WEB04 | Browser request intent and CSRF controls | S+T | State changes require the application's expected request-intent proof under its cookie and origin model. |
| WEB05 | Browser privacy and permissions headers | S+D | Content-type, referrer and permissions directives meet the policy for the relevant page and asset types. |

## EDGE — Transport, routing and deployed configuration

[Mozilla TLS recommendations](https://wiki.mozilla.org/Security/Server_Side_TLS) · [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| EDGE01 | TLS policy and certificate lifecycle | D+O | Served certificate and effective transport policy meet the service baseline, with renewal ownership. |
| EDGE02 | HTTPS, HSTS and mixed content | S+D | Ordinary browsing and redirects maintain the agreed HTTPS guarantees across covered pages. |
| EDGE03 | DNS, domain and edge ownership | O | Approved inventories reconcile domain delegation, service bindings, DNS changes and retirement ownership. |
| EDGE04 | Proxy and origin trust | S+D | Trusted proxy, host and origin policies derive from effective configuration and align across routing layers. |
| EDGE05 | CDN, browser and application caching | S+D | Private response policy and cache segregation agree across origin, CDN and client storage. |

## INP — Untrusted data and interpreter boundaries

[OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) · [CWE](https://cwe.mitre.org/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| INP01 | Schema and canonicalization | S+T | Boundary schemas enforce type, shape, length, normalization and rejection rules before use. |
| INP02 | Database and query construction | S | Data access uses parameterized APIs or validated query constructors with a restricted operator surface. |
| INP03 | Commands, templates and expression evaluation | S | Untrusted data stays separate from executable syntax and uses safe APIs or fixed templates. |
| INP04 | HTML, DOM and output encoding | S | Untrusted text reaches only contextual encoding, safe DOM interfaces or reviewed sanitizers. |
| INP05 | Parsers, serialization and native memory | S | Parsers enforce an allowed format and resource bounds, and unsafe/native boundaries have explicit invariants. |

## FILE — Files, network egress and content processing

[OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) · [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| FILE01 | Upload acceptance and quarantine | S+T | File type, quotas, ownership, quarantine and approved content processing are enforced by policy. |
| FILE02 | Downloads and object links | S+T | File serving, attachment handling and signed URLs obey scope, expiry and content policy. |
| FILE03 | Filesystem and archive containment | S | Paths and archive processing stay within selected roots and enforce extraction limits. |
| FILE04 | Server egress and outbound destinations | S | URL handling and outbound service access use approved destinations and isolation boundaries. |
| FILE05 | Media conversion and document isolation | S | Converters use least privilege, isolation, bounded resources and approved active-content handling. |

## API — Interfaces and protocol controls

[OWASP API Security](https://owasp.org/www-project-api-security/) · [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| API01 | API inventory and version retirement | S+O | Documented interfaces reconcile with deployed routes, versions, owners and deprecation. |
| API02 | Serialization and error contracts | S+T | Response schemas and errors disclose approved fields and omit internal or private details. |
| API03 | Graph and RPC policy | S+T | Resolver or RPC policies enforce per-operation access, introspection settings and resource limits. |
| API04 | Webhook source and delivery consistency | S+T | The receiver checks source authenticity, freshness and idempotency before effecting a state change. |
| API05 | Realtime channel policy | S+T | Connection, subscription, message and revocation policies constrain channel access through its lifetime. |

## LOGIC — Business rules and resource controls

[OWASP API Security](https://owasp.org/www-project-api-security/) · [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| LOGIC01 | Workflow and approval state transitions | S+T | Operations follow allowed server-side transitions, prerequisites and separation of duty. |
| LOGIC02 | Retry, concurrency and idempotency | S+T | Bounded deterministic tests preserve invariants across retries and interacting state changes. |
| LOGIC03 | Financial and entitlement invariants | S+T | Prices, limits, credits, plan entitlements and resource ownership derive from trusted data. |
| LOGIC04 | Quotas, bounds and degradation | S+T | Local policy tests show bounded work, identity-aware limits and the approved behavior on overload. |
| LOGIC05 | Async and scheduled operation ownership | S+T | Jobs inherit or refresh intended access and preserve identity, tenant and affected-resource state. |

## DATA — Data protection and privacy

[NIST Privacy Framework](https://www.nist.gov/privacy-framework) · [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| DATA01 | Classification and data minimization | S+O | Data maps identify sensitivity, purpose, owner, downstream copies and the minimum necessary fields. |
| DATA02 | Retention and verifiable deletion | S+O | Retention and deletion policies cover primary, derived, cached and backed-up copies with documented exceptions. |
| DATA03 | Sensitive data in responses and client storage | S+D | Public assets, analytics and ordinary browser behavior match disclosure and storage policy. |
| DATA04 | Exports, portable copies and transfers | S+T | Export and sharing paths apply access checks, field minimization, expiry and approved destinations. |
| DATA05 | Test and support data handling | S+O | Lower environments, diagnostics and support tooling use approved data handling and redaction. |

## CRYP — Cryptography and secret lifecycle

[NIST SP 800-57 Part 1 Rev. 5](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final) · [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| CRYP01 | Cryptographic libraries and algorithm policy | S | Approved primitives and libraries are used for the specific purpose and compatible key sizes. |
| CRYP02 | Randomness, signing and encryption design | S | Randomness and authenticated encryption/signing use documented source, context and lifecycle guarantees. |
| CRYP03 | Encryption at rest and key access | S+O | Databases, blobs and backups use the specified keys, isolated usage grants and auditable ownership. |
| CRYP04 | Secret storage and leak review | S+O | Redacted local scan evidence and release records confirm secrets are handled by approved stores and processes. |
| CRYP05 | Rotation, migration and recovery | S+O | Owners can rotate and recover keys without granting unnecessary access or breaking approved continuity. |

## SUP — Dependencies and supply chain

[NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final) · [SLSA](https://slsa.dev/spec/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| SUP01 | Dependency and runtime inventory | S | Manifests, lockfiles and resolved artifacts account for transitive dependencies and runtime versions. |
| SUP02 | Advisory and reachability triage | S+O | Advisory findings match the shipped versions, actual usage and documented dispositions. |
| SUP03 | Package sources and build inputs | S | Dependencies, images and actions resolve from authorized sources with reproducible or fixed inputs. |
| SUP04 | SBOM, provenance and release integrity | O | Shipped artifacts link to inventory, producer identity, integrity and release approval evidence. |
| SUP05 | Third-party browser, vendor and integration trust | S+O | Integrations have scope, update ownership, validation and a retirement plan aligned with their privileges. |

## REL — Repository, build and release controls

[NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final) · [SLSA](https://slsa.dev/spec/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| REL01 | Branch, review and maintainer governance | O | Effective review and protected-release settings match ownership and approval policy. |
| REL02 | Workflow identity and job separation | S+O | Build jobs, untrusted contributions and deployment jobs receive only their approved credentials and permissions. |
| REL03 | Runner, cache and artifact isolation | S+O | Runners and shared artifacts keep trust levels, caches and environment credentials separate. |
| REL04 | Static analysis quality and suppression | S+O | Applicable rules cover maintained and generated code where relevant, with traceable triage and suppression. |
| REL05 | Release rollout and rollback safety | O | Promotion, smoke, rollback and migration records bind to the artifact and include security acceptance. |

## INF — Infrastructure, cloud and runtime

[NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) · [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| INF01 | Infrastructure policy and configuration drift | S+O | Infrastructure definitions and redacted effective state connect changes to approved baselines. |
| INF02 | Cloud, database and storage permissions | S+O | Role exports, service principals and public-access controls reflect least privilege and intended exposure. |
| INF03 | Network segmentation and workload egress | S+O | Effective ingress and egress relationships match service and administration boundaries. |
| INF04 | Container, worker and host hardening | S+O | Workload identity, image, filesystem, privilege and resource controls meet the applicable runtime baseline. |
| INF05 | Development, staging and production separation | S+O | Identities, secrets, networks and data use maintain explicit environment boundaries. |

## ADM — Administrative and privileged operations

[NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final) · [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| ADM01 | Administrative access and step-up | S+T | Administrative commands require scoped accounts and the intended step-up policy server-side. |
| ADM02 | Privileged grant approval and expiry | S+O | Elevated access records show justification, approval, expiry and revocation. |
| ADM03 | Emergency access | O | Break-glass ownership, safeguards, use logging and tabletop evidence meet the incident policy. |
| ADM04 | Support tools and bulk operations | S+T | Sensitive support and bulk operations enforce tenant, role, approval and side-effect policy. |
| ADM05 | Periodic entitlement review | O | Access recertification covers human, machine, dormant and temporary roles with tracked revocation. |

## OBS — Auditability, detection and incident response

[NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) · [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| OBS01 | Security event and attribution coverage | S+T | Synthetic events produce the required actor, outcome, scope and correlation fields with sensitive values redacted. |
| OBS02 | Log retention, integrity and access | S+O | Effective logging controls protect retention, access, clock consistency and audit integrity. |
| OBS03 | Alert coverage and notification delivery | O | Approved test receipts show relevant signals reach a named owner within policy. |
| OBS04 | Incident containment and recovery readiness | O | Tabletop and response records demonstrate ownership, safe containment, recovery and evidence handling. |
| OBS05 | Vulnerability intake and remediation | O | Disclosure and follow-up records show triage, ownership, deadlines and verified closure. |

## RES — Resilience and recovery

[NIST SP 800-34 Rev. 1](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final) · [NIST CSF 2.0](https://www.nist.gov/cyberframework)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| RES01 | Backup coverage and isolation | O | Essential data and trust material have protected, inventoried backups aligned with retention policy. |
| RES02 | Restore validation and access continuity | O | Prior isolated restore records show integrity and restoration of grants and security settings. |
| RES03 | Dependency failures and circuit breaking | S+T | Bounded fixture tests confirm safe handling when identity, database or external services fail. |
| RES04 | Capacity and emergency controls | S+O | Capacity limits, incident owner controls and continuity procedures have recent evidence. |
| RES05 | Failover, rollback and policy reconciliation | O | Approved exercises demonstrate that security state survives rollback and regional failover. |

## PUB — Public exposure and served artifacts

[OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) · [NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| PUB01 | Public routes and assets | S+D | Intended publication manifests align with ordinary page output and referenced asset behavior. |
| PUB02 | Source maps and debug output | S+D | Public build artifacts and error settings expose only approved diagnostics. |
| PUB03 | Public documents and structured metadata | S+D | Linked downloads, page metadata, feeds and sitemaps contain only authorized public content. |
| PUB04 | Service workers and offline cache | S+T | Offline behavior, updates and logout preserve intended privacy and cache cleanup. |
| PUB05 | Brand domains and retired surfaces | O | Owners reconcile live and retiring domains, integrations and bindings with change records. |

## AGT — AI, agents and extensibility

[OWASP GenAI Security Project](https://genai.owasp.org/) · [NIST AI RMF](https://www.nist.gov/itl/ai-risk-management-framework)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| AGT01 | Untrusted input, model output and trust | S+T | Components treat prompts, retrieval and model output as data and keep authorization external to the model. |
| AGT02 | Tool and connector permissions | S+T | Credentials, resource reads, actions and approvals follow a bounded first-party policy. |
| AGT03 | Retrieval and cross-tenant context | S+T | Document ingestion, retrieval, embeddings and stored history inherit tenant and resource access. |
| AGT04 | Plugin, extension and execution isolation | S+O | Extension grants, execution boundaries, provenance and approved update sources are reviewable. |
| AGT05 | Model data handling and operating limits | S+O | Storage, logging, provider transfers, moderation and cost caps follow the product's policy. |

## ASS — Assessment quality and governance

[OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) · [NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final) · [FIRST CVSS v4.0](https://www.first.org/cvss/v4.0/)

| ID | Method | Evidence | Control outcome |
| --- | --- | --- | --- |
| ASS01 | Security test coverage and regression quality | S+T | Relevant policy logic has isolated, stable tests with successful and denied controls and verified side effects. |
| ASS02 | Findings and scanner reconciliation | O | Findings from static analysis, dependency review, incident history and manual review have evidence-based dispositions. |
| ASS03 | Secure defaults and documentation | S | Sample configurations and integration guidance match supported secure defaults and explain required decisions. |
| ASS04 | Exception and remediation tracking | O | Open and accepted risks have owner, due date, scope and documented acceptance authority. |
| ASS05 | Independent review and release evidence | O | A fresh review on the final scope and revision records agreement, remaining gaps and dissent. |
