# Command and application-task evaluation catalog

Use a group for every relevant aspect of the task. Within it, cover each applicable check and give a reason for unavailable or inapplicable checks. The catalog has 126 checks in 18 groups. Select by the task and its risks, never to fit a preferred candidate.

## C01 — Outcome and consumer

- **C01.1** State the exact job and the success condition as an observable result.
- **C01.2** Distinguish the requested job from an implementation the user happens to use.
- **C01.3** Identify who or what consumes the result and how it consumes it.
- **C01.4** Label required data, precision, order and effects separately from preferences.
- **C01.5** Identify the true workflow boundary, including preparation, parsing and cleanup.
- **C01.6** Specify what result differences the caller explicitly accepts.
- **C01.7** Record uncertain assumptions that could change the safe recommendation.

## C02 — Execution identity

- **C02.1** Identify the host OS and release, architecture and execution boundary.
- **C02.2** Identify the exact shell and version, including invocation mode and startup files.
- **C02.3** Resolve names to built-ins, aliases, functions, shims, wrappers or executables.
- **C02.4** Record the executable path and version, or the app's build and edition.
- **C02.5** Capture relevant working directory, locale, environment, configuration and TTY state.
- **C02.6** Identify the effective identity, permissions and relevant filesystem capabilities.
- **C02.7** Distinguish the target from a local proxy, container, remote shell or compatibility layer.

## C03 — Inputs and data boundaries

- **C03.1** Check argument types, defaults, cardinality and interpretation of omitted values.
- **C03.2** Test empty, zero-match, minimum and ordinary inputs.
- **C03.3** Check whitespace, quotes, glob characters, leading hyphens and separators.
- **C03.4** Check Unicode, encodings, line endings, filenames and multiline records as applicable.
- **C03.5** Test duplicates, ordering, missing fields, nulls and zero as separate cases.
- **C03.6** Bound input size and account for large or streaming input, truncation and pagination.
- **C03.7** Identify path, schema, snapshot, time-zone and freshness assumptions.

## C04 — Results and equivalence

- **C04.1** Match stdout bytes when exact bytes are contractual, including newlines.
- **C04.2** Compare typed values and schema when the consumer explicitly allows normalization.
- **C04.3** Preserve scope, filtering, hidden records, symlink policy and traversal behavior.
- **C04.4** Preserve multiplicity, sorting, collation, grouping and ties.
- **C04.5** Match units, rounding, precision, locale and boundary inclusivity.
- **C04.6** Preserve exit codes, error detection and retry signals that matter to callers.
- **C04.7** Compare side effects, intermediate states and required metadata separately.

## C05 — Effects and authorization

- **C05.1** Identify reads, writes, network calls, messages, charges and service changes.
- **C05.2** Classify effects of each pipeline stage, substitution, hook, plugin or child process.
- **C05.3** Confirm that authority covers the specific environment, operation and effects.
- **C05.4** Prefer a controlled fixture or sanctioned read-only query for verification.
- **C05.5** Check privilege escalation, untrusted input boundaries and credential handling.
- **C05.6** Consider reversibility, idempotence, duplicate effects and recovery after partial success.
- **C05.7** Account for polluters such as caches, hidden writes, keyrings, log entries and rate limits.

## C06 — Human-readable output

- **C06.1** Check legibility of headings, labels, units, time zones and important values.
- **C06.2** Compare useful detail with irrelevant noise, progress or duplicate text.
- **C06.3** Assess truncation, column width, paging and narrow terminals.
- **C06.4** Preserve enough context to explain warnings, failures and next steps.
- **C06.5** Compare color, symbols and monochrome readability in terminal and saved output.
- **C06.6** Check sort order and whether the most important information is easy to find.
- **C06.7** Compare full, summary and verbose modes for the actual human task.

## C07 — Machine-readable output

- **C07.1** Prefer a documented schema or native object output where the consumer can read it.
- **C07.2** Verify quoting, delimiters and framing, including newline-containing filenames.
- **C07.3** Check field types, stable keys, encoding, missing values and schema version.
- **C07.4** Separate stdout data from stderr diagnostics, banners and progress. Check shell-specific streams, including PowerShell warnings.
- **C07.5** Test no-result, partial-result, malformed-result and paginated responses.
- **C07.6** Validate parsing and round-trip preservation against the real downstream consumer.
- **C07.7** Account for output bytes, parser allocations, buffering, and streaming needs.

## C08 — Failure and recovery

- **C08.1** Check missing and unreadable input, permissions, invalid options and unavailable tools.
- **C08.2** Check pipeline stage status and shell-specific error propagation.
- **C08.3** Distinguish empty success, incomplete success and failure.
- **C08.4** Verify timeout scope, cancellation, child termination and interrupted writes.
- **C08.5** Review retry conditions, backoff, ambiguous commits and replay behavior.
- **C08.6** Check that stderr, status and partial artifacts are observable by the caller.
- **C08.7** Define a safe fallback and explain which failures require a stop.

## C09 — Availability and procurement

- **C09.1** Check that each candidate exists on the intended target or in the app's edition.
- **C09.2** Prefer regular built-ins or already-installed tools when interchangeable.
- **C09.3** Include dependency versions, architecture compatibility and transitive requirements.
- **C09.4** Count setup, privileges, credentials, outbound access and approval friction.
- **C09.5** Include licensing, quotas, paid usage, maintenance and update costs.
- **C09.6** Assess install footprint, cache storage, initialization and warm-up costs.
- **C09.7** State the marginal improvement needed to justify an extra dependency.

## C10 — Workflow simplification

- **C10.1** Remove redundant conversions, intermediate files or steps.
- **C10.2** Compare a single native operation with a pipeline or repeated app clicks.
- **C10.3** Reuse an authoritative existing result after checking scope and age.
- **C10.4** Compare direct state inspection with collecting and parsing an entire report.
- **C10.5** Move the filter or projection earlier when it preserves results.
- **C10.6** Combine work into fewer calls when ordering, errors and effects still match.
- **C10.7** Compare explicit flags or app settings with brittle display parsing or UI automation.

## C11 — Algorithm and data movement

- **C11.1** Identify the amount of data touched by each operation.
- **C11.2** Compare streaming, materializing, sorting and bounded aggregation.
- **C11.3** Consider a supported index, direct lookup, early exit or bounded query.
- **C11.4** Remove unnecessary serialization, copying, traversal or decompression.
- **C11.5** Check whether batching or caching changes freshness, ordering or failure isolation.
- **C11.6** Compare local and remote execution where authorized, including transferred bytes.
- **C11.7** Verify any complexity claim on the actual algorithm or a defensible model.

## C12 — Latency and throughput

- **C12.1** Measure wall time at the boundary the consumer actually waits for.
- **C12.2** Separate first run, steady state, startup, parsing and application launch.
- **C12.3** Compare identical workloads, identities, outputs and executable versions.
- **C12.4** Interleave runs to reduce time-order bias, keeping warm and cold cases separate.
- **C12.5** Record repetitions and variability. Choose statistics the sample supports.
- **C12.6** Check throughput and time to first useful record independently where relevant.
- **C12.7** Check amortization break-even and avoid extrapolating a toy workload.

## C13 — System load and cost

- **C13.1** Measure user and system CPU or explicitly state that they were unavailable.
- **C13.2** Compare peak memory, process tree footprint and temporary storage where relevant.
- **C13.3** Count actual or evident process starts, pipes and expensive context boundaries.
- **C13.4** Measure disk bytes or operations and note cache conditions.
- **C13.5** Measure network calls or bytes and record egress or service usage costs.
- **C13.6** Consider contention, energy and background impact for repeated work.
- **C13.7** Separate direct measurements from proxy counts and estimates.

## C14 — Scale and concurrency

- **C14.1** Compare small, typical and boundary sizes with a known input mix.
- **C14.2** Check memory and disk growth, stream backpressure and output volume.
- **C14.3** Verify batching and concurrency preserve ordering and effect isolation.
- **C14.4** Check quotas, parallelism caps, connection pools and command-line length.
- **C14.5** Look for race conditions, locking, repeated directory scans and resource leaks.
- **C14.6** Compare degradation and recovery when downstream work stalls or fails.
- **C14.7** Segment results by workload when the preferred candidate changes.

## C15 — Platform and compatibility

- **C15.1** Distinguish POSIX, GNU, BSD and BusyBox command and option semantics.
- **C15.2** Distinguish Bash, zsh, fish, cmd.exe and PowerShell syntax and pipelines.
- **C15.3** Check Windows PowerShell 5.1 versus PowerShell 7, native argument passing and status behavior.
- **C15.4** Check path separators, case sensitivity, quoting, globs and symlinks.
- **C15.5** Check line endings, locale defaults, collation and terminal encodings.
- **C15.6** Distinguish host, remote, VM, WSL and container capabilities.
- **C15.7** Give separate versions or alternatives when support varies. Qualify every unrun platform.

## C16 — Application tasks

- **C16.1** Observe the exact task from its true starting state to verified completion.
- **C16.2** Bind user role, feature availability, version, permissions and the data scope.
- **C16.3** Compare menus, shortcuts, saved views, batch actions or native exports.
- **C16.4** Compare a supported CLI or API where its capability and permissions match.
- **C16.5** Count interaction effort, waiting, data entry, learning and downstream cleanup.
- **C16.6** Check accessibility, keyboard operation, discoverability and error recovery.
- **C16.7** Verify preservation of output, state, and receipt or history across interfaces.

## C17 — Maintenance and composition

- **C17.1** Compare readability, debuggability and maintainability for the next operator.
- **C17.2** Check configuration drift, version pinning and upgrade sensitivity.
- **C17.3** Check input and output adaptability without breaking current callers.
- **C17.4** Make scope, ownership, required permissions and rollback easy to identify.
- **C17.5** Assess useful observability without logging secrets or private records.
- **C17.6** Compare a one-off command with a reusable, reviewed wrapper at realistic repetition.
- **C17.7** Record controls and retained evidence needed to repeat the decision.

## C18 — Evidence and decision

- **C18.1** Bind evidence to the exact candidates, versions, workload and environment.
- **C18.2** Verify a positive result, a relevant boundary and a failure before promotion.
- **C18.3** Reject normalization that erases a contractual difference.
- **C18.4** Rank only eligible candidates, grounded in the caller's constraints and goals.
- **C18.5** Distinguish measured, fixture-verified, documented and untested claims.
- **C18.6** Invalidate affected evidence after changes and recheck the relevant cases.
- **C18.7** Report a retained baseline, a conditional route, or a stopping reason when warranted.
