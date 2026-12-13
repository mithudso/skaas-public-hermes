# Application evaluation catalog

A comprehensive extensible operational taxonomy, not an assertion of every possible evaluation technique or a formal compliance standard. Methods overlap deliberately; deduplicate findings by root cause. Selection controls applicability, never evidence quality.

## F01 — Purpose, positioning and product strategy

- **F01.01 Jobs-to-be-done mapping** — Does the app complete the job users acquired it for?
- **F01.02 Value-proposition fit** — Do promises match delivered value?
- **F01.03 Audience and segment fit** — Can each supported segment achieve its stated job?
- **F01.04 Problem-solution traceability** — Does each major capability solve an evidenced problem?
- **F01.05 Differentiation and alternatives** — What makes this preferable to existing alternatives?
- **F01.06 Outcome and guardrail alignment** — Can the app improve its goal without harming constraints?
- **F01.07 Product coherence review** — Do components form a comprehensible complete product?
- **F01.08 Roadmap-to-reality review** — Are committed capabilities usable or misleadingly advertised?

## F02 — User research and needs discovery

- **F02.01 Contextual inquiry** — Where does real work depart from the designed workflow?
- **F02.02 Semi-structured interviews** — What recurring unmet needs explain user workarounds?
- **F02.03 Diary study** — What problems emerge across repeated real use?
- **F02.04 Usability task study** — Can intended users finish representative tasks?
- **F02.05 Survey and satisfaction instruments** — Which reported problems recur in a defined population?
- **F02.06 Support and feedback synthesis** — What needs recur across existing complaints and requests?
- **F02.07 Behavioral cohort research** — Which groups encounter materially different outcomes?
- **F02.08 Lost-customer and nonuser research** — Why do suitable users reject or abandon the app?

## F03 — Capability completeness and feature decisions

- **F03.01 Capability-to-job coverage** — Which supported jobs have missing steps or tools?
- **F03.02 Requirement traceability** — Which explicit requirements lack acceptance evidence?
- **F03.03 Feature adoption and utility** — Which existing features deliver little demonstrated value?
- **F03.04 Missing-state analysis** — What important states lack usable behavior?
- **F03.05 Competitive gap analysis** — Which proven needs are served elsewhere but missing here?
- **F03.06 Feature interaction analysis** — Do individually working capabilities conflict together?
- **F03.07 Default and configuration review** — Do defaults serve supported common jobs safely?
- **F03.08 Opportunity cost and minimum solution** — Could a simpler change solve the same demonstrated need?

## F04 — Simplification, subtraction and consolidation

- **F04.01 Feature pruning review** — Which features can be removed without losing supported jobs?
- **F04.02 Duplicate capability consolidation** — Where do separate capabilities solve the same job inconsistently?
- **F04.03 Value-stream waste analysis** — Where do waiting and handoffs add no user value?
- **F04.04 Choice and configuration reduction** — Which choices expose irrelevant implementation complexity?
- **F04.05 Dependency subtraction** — Which external services or packages create avoidable operating burden?
- **F04.06 Workflow step elimination** — Which steps can be removed without losing control or correctness?
- **F04.07 Deprecation and migration review** — Can a capability retire without stranding users or data?
- **F04.08 Complexity budget review** — Does total product complexity exceed its demonstrated benefit?

## F05 — End-to-end journeys and service handoffs

- **F05.01 Journey mapping** — Where does the full path from entry to result break?
- **F05.02 Service blueprinting** — Which backstage operation prevents a frontstage promise?
- **F05.03 Cross-channel continuity** — Does state survive a move between supported surfaces?
- **F05.04 Handoff and queue analysis** — Where does work wait or lose an accountable owner?
- **F05.05 Exception-path walkthrough** — Can a user recover from predictable failures?
- **F05.06 Cancellation and undo review** — Can users stop or reverse actions where promised?
- **F05.07 Long-running job lifecycle** — Can users see progress, resume and understand terminal states?
- **F05.08 Exit and offboarding journey** — Can users leave with promised data and control?

## F06 — Onboarding, activation and time to value

- **F06.01 Fresh-start walkthrough** — Can a new installation complete the first useful job?
- **F06.02 Time-to-first-value measurement** — Where is first value delayed?
- **F06.03 Progressive disclosure review** — Does onboarding demand choices before they are relevant?
- **F06.04 Sample-data and sandbox review** — Can users learn safely with meaningful examples?
- **F06.05 Permission timing review** — Are permissions requested when users understand their purpose?
- **F06.06 Import and migration onboarding** — Can intended users bring existing work across?
- **F06.07 Activation funnel diagnosis** — Where do users abandon before first value?
- **F06.08 Returning-user reentry** — Can a returning user resume after long absence?

## F07 — Usability and information architecture

- **F07.01 Heuristic evaluation** — Which established usability principles reveal a concrete task problem?
- **F07.02 Cognitive walkthrough** — Can a novice infer and complete each next action?
- **F07.03 Information architecture audit** — Does navigation reflect user jobs and concepts?
- **F07.04 Terminology and mental-model review** — Do names match concepts users must act on?
- **F07.05 Discoverability and affordance review** — Can users identify available actions and their consequences?
- **F07.06 Error-message actionability** — Do failures explain the problem and usable recovery?
- **F07.07 Interaction consistency review** — Do similar actions behave consistently across the app?
- **F07.08 Task-efficiency benchmark** — How much effort does a known job require?

## F08 — Accessibility and inclusive use

- **F08.01 Keyboard and nonpointer access** — Can users complete tasks without a pointer?
- **F08.02 Assistive-technology testing** — Do semantic output and announcements support the task?
- **F08.03 Visual presentation measurement** — Are relevant contrast, sizing and zoom criteria met?
- **F08.04 Cognitive accessibility review** — Do instructions and memory demands exclude supported users?
- **F08.05 Reduced motion and sensory control** — Can users control motion, sound and sensory effects?
- **F08.06 Alternative input and ergonomics** — Do supported touch, voice or switch paths work?
- **F08.07 Inclusive edge-condition walkthrough** — Can users proceed with slow input or constrained environments?
- **F08.08 Accessible output and documentation** — Can users consume generated output and help accessibly?

## F09 — Functional behavior and correctness

- **F09.01 Acceptance and end-to-end testing** — Does each core job meet its acceptance criterion?
- **F09.02 Boundary-value and equivalence testing** — Do valid and invalid input classes behave correctly?
- **F09.03 State-machine testing** — Are transitions valid across operation histories?
- **F09.04 Property and invariant testing** — Do domain invariants hold across varied inputs?
- **F09.05 Fuzz and malformed-input testing** — Can malformed input corrupt or destabilize behavior?
- **F09.06 Differential and reference testing** — Do outputs agree with a trusted reference where required?
- **F09.07 Concurrency and race testing** — Do simultaneous actions preserve intended outcomes?
- **F09.08 Regression and test-effectiveness review** — Would existing tests catch meaningful product failures?

## F10 — Data lifecycle, integrity and portability

- **F10.01 Data lineage and provenance** — Can material results be traced to their inputs?
- **F10.02 Input validation and data quality** — Do bad or missing values receive explicit handling?
- **F10.03 Transactional integrity** — Can partial work create inconsistent state?
- **F10.04 Idempotency and duplicate handling** — Does replay duplicate effects or records?
- **F10.05 Schema evolution and compatibility** — Can old and new data coexist safely?
- **F10.06 Backup and restore verification** — Can the promised data actually be restored?
- **F10.07 Retention and deletion lifecycle** — Does data age and disappear as documented?
- **F10.08 Export and interoperability** — Can users retrieve usable complete data?

## F11 — Integrations and ecosystem contracts

- **F11.01 Contract compatibility testing** — Do producer and consumer agree on payload meaning?
- **F11.02 Authentication and token lifecycle** — Do expiry, revocation and rotation fail safely?
- **F11.03 Webhook and event delivery** — Can events arrive late, duplicated or out of order safely?
- **F11.04 Rate-limit and quota behavior** — Does the app handle upstream limits without collapse?
- **F11.05 Partial dependency outage** — What happens when one integration is unavailable?
- **F11.06 Data reconciliation across systems** — Can disagreement be detected and resolved?
- **F11.07 Version and deprecation readiness** — Will declared upstream changes break a promised job?
- **F11.08 Developer experience and extensibility** — Can intended integrators complete a supported integration?

## F12 — Performance and resource efficiency

- **F12.01 User-perceived latency profiling** — Where does the user wait for a usable result?
- **F12.02 Load and capacity testing** — Can the app serve its supported workload?
- **F12.03 Stress and breaking-point testing** — How does behavior degrade beyond normal capacity?
- **F12.04 Soak and leak testing** — Does long use accumulate resource or reliability problems?
- **F12.05 Startup and cold-path profiling** — What delays a first or cold operation?
- **F12.06 Bottleneck and query profiling** — Which internal step dominates total task cost?
- **F12.07 Network and payload efficiency** — Is unnecessary transfer delaying or pricing out tasks?
- **F12.08 Resource and battery efficiency** — Does useful work waste CPU, memory, disk or battery?

## F13 — Reliability, resilience and recovery

- **F13.01 Failure-mode and effects analysis** — Which failures threaten the primary user outcome?
- **F13.02 Dependency failure and chaos testing** — Can expected dependency failures be contained?
- **F13.03 Recovery-time and recovery-point drill** — Can the app meet its actual recovery commitments?
- **F13.04 Retry and circuit-breaker review** — Can failures amplify or duplicate effects?
- **F13.05 Offline and degraded-mode behavior** — Can supported work continue or fail clearly under loss?
- **F13.06 Restart and crash consistency** — Does restart preserve acknowledged work and ownership?
- **F13.07 Reliability objective and error budget** — Do measured availability and failures match promises?
- **F13.08 Disaster and dependency concentration** — Can one location or vendor failure stop essential jobs?

## F14 — Security, permissions and abuse resistance

- **F14.01 Threat modeling and attack surfaces** — Where can an actor cross a trust boundary?
- **F14.02 Authorization and tenant isolation** — Can one role or tenant access another's resources?
- **F14.03 Authentication and session behavior** — Do sessions establish and end identity as promised?
- **F14.04 Secret and sensitive-data exposure** — Can secrets leak through logs, storage or output?
- **F14.05 Input and output security testing** — Can untrusted data invoke unintended behavior?
- **F14.06 Abuse and adversarial workflow testing** — Can legitimate features be composed into harmful use?
- **F14.07 Dependency and supply-chain review** — Is an applicable exploitable component reachable?
- **F14.08 Security recovery and incident readiness** — Can owners detect, contain and recover an incident?

## F15 — Privacy and data governance

- **F15.01 Data-flow and inventory review** — What sensitive data exists and where does it go?
- **F15.02 Data minimization review** — Which collected fields lack a necessary purpose?
- **F15.03 Consent and preference behavior** — Do choices actually control applicable collection/use?
- **F15.04 Deletion and access-request handling** — Can promised access/deletion propagate correctly?
- **F15.05 Data residency and transfer review** — Do real flows match required location boundaries?
- **F15.06 Telemetry and logging privacy** — Can diagnostics collect unnecessary sensitive content?
- **F15.07 Processor and retention governance** — Do third-party storage and retention match stated terms?
- **F15.08 Privacy threat and misuse analysis** — Can permitted data uses expose people unexpectedly?

## F16 — Trust, transparency and responsible behavior

- **F16.01 Promise and claim verification** — Do labels, marketing and results match evidence?
- **F16.02 Status and uncertainty transparency** — Can users distinguish measured, estimated and unavailable results?
- **F16.03 Dark-pattern and coercion review** — Are choices manipulated against users' stated interests?
- **F16.04 Explainability and provenance review** — Can material results be understood and traced?
- **F16.05 Fairness and exclusion analysis** — Do supported groups face unjustified materially different outcomes?
- **F16.06 User control and recourse** — Can users contest, correct or reverse material outcomes?
- **F16.07 Expectation and surprise testing** — Do actions have visible predictable consequences?
- **F16.08 Reputation and trust-repair readiness** — Can a failure be explained honestly and remedied?

## F17 — Operations and observability

- **F17.01 Service-level indicators** — Can operators measure the promised user outcome?
- **F17.02 End-to-end tracing** — Can a failing job be followed across components?
- **F17.03 Actionable alert review** — Do alerts identify material user harm with an owner?
- **F17.04 Log usefulness and hygiene** — Do logs explain faults without secrets or overwhelming noise?
- **F17.05 Operational toil measurement** — Which repeated manual work consumes material effort?
- **F17.06 Runbook execution** — Can an authorized operator follow recovery instructions?
- **F17.07 Ownership and escalation mapping** — Does each critical dependency have accountable response?
- **F17.08 Cost and anomaly visibility** — Can operators detect harmful spend or usage changes?

## F18 — Support and service quality

- **F18.01 Self-service help task testing** — Can users solve common documented problems unaided?
- **F18.02 Support-ticket root-cause review** — Which repeated support cases reveal fixable product failures?
- **F18.03 Diagnostic bundle usability** — Can users share useful diagnostics safely?
- **F18.04 Support handoff continuity** — Does useful context survive escalation?
- **F18.05 Service commitment verification** — Can actual support behavior meet stated commitments?
- **F18.06 Feedback-to-fix closure** — Are resolved problems communicated and protected from recurrence?
- **F18.07 Documentation task coverage** — Does help cover actual supported tasks and failure paths?
- **F18.08 Community and peer-support health** — Can users find accurate maintained shared help where offered?

## F19 — Deployment, change and lifecycle management

- **F19.01 Installability and first-run verification** — Does the delivered artifact install and start correctly?
- **F19.02 Upgrade and migration testing** — Can an existing user upgrade without losing work?
- **F19.03 Rollback and reversibility** — Can a failed release be reverted safely?
- **F19.04 Deployment reproducibility** — Can the reviewed source produce the delivered artifact?
- **F19.05 Progressive delivery safeguards** — Can material regressions be detected and contained?
- **F19.06 Release acceptance and smoke tests** — Do release checks exercise real primary behavior?
- **F19.07 Version and configuration drift** — Do running nodes match expected source and configuration?
- **F19.08 Change communication and compatibility** — Can users understand material behavior/contract changes?

## F20 — Economics, pricing and monetization

- **F20.01 Unit economics and cost to serve** — What does a successfully served job or customer cost?
- **F20.02 Pricing and value alignment** — Do existing plans map coherently to supported value?
- **F20.03 Billing lifecycle testing** — Do charges, retries, refunds and cancellation behave correctly?
- **F20.04 Entitlement consistency** — Do UI and service enforcement agree on purchased access?
- **F20.05 Conversion-friction diagnosis** — Where does a supported purchase path fail?
- **F20.06 Price sensitivity research** — How does the actual audience evaluate proposed prices?
- **F20.07 Revenue leakage and reconciliation** — Do actual service use and billing records reconcile?
- **F20.08 Total cost and make-or-buy** — Would an alternative reduce supported total operating burden?

## F21 — Acquisition, adoption and distribution

- **F21.01 Channel-to-value journey** — Can a suitable visitor reach the promised first result?
- **F21.02 Search and content discoverability** — Can intended users find accurate relevant public content?
- **F21.03 Distribution and marketplace readiness** — Can intended users acquire a valid supported build?
- **F21.04 Audience eligibility and routing** — Are suitable users routed to the correct product path?
- **F21.05 Acquisition funnel quality** — Which channel brings users who reach actual value?
- **F21.06 Referral and sharing utility** — Does sharing help a real job without abusing contacts?
- **F21.07 Landing promise continuity** — Does post-entry behavior fulfill the entry promise?
- **F21.08 Adoption barrier synthesis** — Which documented barriers explain non-adoption?

## F22 — Engagement, retention and customer lifecycle

- **F22.01 Repeated-value analysis** — Does returning use deliver a real repeatable benefit?
- **F22.02 Retention cohort analysis** — Where do defined cohorts stop returning to value?
- **F22.03 Churn and lapse diagnosis** — What evidence explains loss of an appropriate user?
- **F22.04 Notification and attention quality** — Do existing reminders serve users without overload?
- **F22.05 Habit and dependency ethics** — Does repeated-use design preserve user choice?
- **F22.06 Renewal and account lifecycle** — Do renewal, expiration and downgrade preserve promised access/data?
- **F22.07 Reactivation and stale-state recovery** — Can a lapsed user resume without stale assumptions?
- **F22.08 Customer health and intervention quality** — Do existing health signals reflect actual risk/value?

## F23 — Automation and process orchestration

- **F23.01 Automation opportunity mapping** — Which repeatable steps cause measurable toil or errors?
- **F23.02 Eliminate-before-automate review** — Can the process or duplicate data entry disappear instead?
- **F23.03 Rule and decision automation** — Are repeated decisions stable enough for explicit rules?
- **F23.04 Orchestration and dependency review** — Can steps run in a correct recoverable order?
- **F23.05 Idempotency and retry economics** — Can retries duplicate effects or increase costs unboundedly?
- **F23.06 Human-in-the-loop exceptions** — Can uncertain work reach an accountable human with context?
- **F23.07 Automation observability and ownership** — Can owners detect and stop bad automation?
- **F23.08 Manual fallback and recovery** — Can essential work continue when automation fails?

## F24 — AI and intelligent capabilities

- **F24.01 AI necessity and baseline comparison** — Does intelligence solve the evidenced job better than a simpler baseline?
- **F24.02 Task-specific quality evaluation** — Does the model achieve the actual supported task?
- **F24.03 Grounding and factual reliability** — Can material outputs be traced to credible current inputs?
- **F24.04 Adversarial and prompt-injection evaluation** — Can untrusted content alter authority or tools?
- **F24.05 Tool-use and action safety** — Can model actions exceed scope or repeat ambiguous writes?
- **F24.06 Uncertainty, abstention and fallback** — Does low confidence fail safely and remain useful?
- **F24.07 Model drift, bias and monitoring** — Can quality changes or group disparities be detected?
- **F24.08 Inference economics and latency** — Do model cost and delay improve net task value?

## F25 — Platforms, devices and offline constraints

- **F25.01 Browser and engine compatibility** — Do supported engines preserve core behavior?
- **F25.02 Device and responsive behavior** — Can supported device classes complete jobs?
- **F25.03 Native lifecycle and background behavior** — Does sleep, resume or backgrounding preserve correctness?
- **F25.04 Offline-first and connectivity transitions** — Can promised work survive disconnect/reconnect?
- **F25.05 Synchronization and conflict resolution** — Can edits across devices reconcile without silent loss?
- **F25.06 Storage and environmental constraints** — Does limited disk/memory/permission fail clearly?
- **F25.07 Install variants and packaging compatibility** — Do supported package/runtime variants behave equivalently?
- **F25.08 Input/output modality compatibility** — Do supported terminals, touch or hardware paths work?

## F26 — Internationalization and localization

- **F26.01 Locale and number formatting** — Can users interpret and enter values correctly?
- **F26.02 Time zones and calendar behavior** — Do dates and deadlines preserve intended meaning?
- **F26.03 Unicode and text handling** — Can valid names/content survive storage and search?
- **F26.04 Translation and terminology quality** — Do supported language labels communicate the right action?
- **F26.05 Layout and bidirectional text** — Does supported text direction/expansion remain usable?
- **F26.06 Regional units and conventions** — Do units, currency and addresses match supported regions?
- **F26.07 Language fallback and missing content** — Can users proceed when localized content is absent?
- **F26.08 Localization operations and updates** — Can changes reach all supported locales consistently?

## F27 — Collaboration, administration and enterprise use

- **F27.01 Role and permission model usability** — Can administrators grant exactly the required access?
- **F27.02 Multi-user collaboration** — Can users coordinate shared work without silent loss?
- **F27.03 Tenant lifecycle and isolation** — Can organizations join, operate and leave safely?
- **F27.04 Delegation and ownership transfer** — Can work continue when an owner leaves?
- **F27.05 Auditability and accountability** — Can material administrative actions be reconstructed?
- **F27.06 Enterprise identity lifecycle** — Do supported SSO/provisioning/revocation paths work?
- **F27.07 Bulk and administrative efficiency** — Can legitimate large-scale administration avoid manual errors?
- **F27.08 Governance and policy enforcement** — Do actual controls enforce documented organization policies?

## F28 — Domain risk, safety and applicable obligations

- **F28.01 Hazard and consequence analysis** — Which actions can materially harm users or assets?
- **F28.02 Domain invariant verification** — Do actual decisions obey the domain's essential rules?
- **F28.03 Fail-closed and unknown-state testing** — Do missing critical facts prevent unsafe action?
- **F28.04 Consequential-action preview and control** — Can users understand and control material effects?
- **F28.05 Regulatory applicability review** — Which current obligations actually apply to this app/scope?
- **F28.06 Evidence and audit-readiness review** — Can material decisions/actions be substantiated later?
- **F28.07 Operational safety and kill paths** — Can owners halt harmful activity without losing accountability?
- **F28.08 Domain adversarial scenario testing** — Can unusual but plausible conditions defeat domain controls?

## F29 — Measurement, experimentation and decision quality

- **F29.01 Metric definition and denominator audit** — Do metrics actually measure the intended outcome?
- **F29.02 Instrumentation accuracy testing** — Do recorded events match actual user behavior?
- **F29.03 Baseline and before-after analysis** — Is a claimed improvement based on comparable measurements?
- **F29.04 Controlled experiment design** — Could an authorized experiment isolate the proposed effect?
- **F29.05 Statistical uncertainty and validity** — Do sample limits support the strength of a claim?
- **F29.06 Leading and lagging indicators** — Do proxies remain connected to meaningful outcomes?
- **F29.07 Decision and learning traceability** — Can a feature decision be tied to evidence and an outcome?
- **F29.08 Controlled experiment execution and stopping** — Can an explicitly authorized trial estimate effects and stop safely?

## F30 — Sustainability and long-term product viability

- **F30.01 Resource-waste and idle-work review** — What consumes resources without useful outcomes?
- **F30.02 Storage growth and lifecycle efficiency** — Can avoidable data growth undermine cost or recovery?
- **F30.03 Vendor and platform portability** — Can critical work continue after a foreseeable vendor change?
- **F30.04 Maintenance and obsolescence risk** — Which product dependency has a concrete continuity gap?
- **F30.05 Energy and carbon assessment** — What measured resource demand can be reduced responsibly?
- **F30.06 User independence and data exit** — Can users retain usable work outside the product?
- **F30.07 Operator succession and continuity** — Can another authorized operator sustain the service?
- **F30.08 Long-term scenario resilience** — What plausible cost, demand or platform change breaks viability?
