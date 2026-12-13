# DDO behavior and routing evaluations

The functional suite uses synthetic documents and local evidence. Its `files`
paths are relative to this directory. `setup` describes the runner's actions
and `expected_artifacts` identifies the outputs to inspect. Run cases against
an isolated copy of the fixtures.

## Run a functional case

1. Read the current skill and required references. Copy the case's fixtures
   to a fresh temporary directory. Record the target bytes and hash before
   executing the prompt. Record any requested sibling's pre-existing bytes.
2. Replace path placeholders with the copied paths. Run the skill. Use the
   supplied synthetic evidence as the authority for fictional claims.
3. Inspect the actual response, target, and sibling artifacts. Compare the
   recorded hashes and bytes for preservation assertions. For an applied edit,
   verify the new contents and any reported snapshot or readback hash.
4. Record each assertion as passed, failed, or not exercised. Keep the run's
   output and file evidence together. A claim in the response cannot establish
   that a file was created, preserved, restored, or rejected.

The generic evaluation runner can validate suite shape or grade response text
from a replay. It cannot execute this skill or check file bytes, operation order,
or a guarded write. Expectation dry runs exercise the grader only. Report
filesystem and gate assertions from direct observations.

## Control gate ordering

- **Case 12.** In separate copies, offer each invalid candidate after candidate
  preparation and before the post-edit gate. Record gate rejection, unchanged
  source bytes, and the absence of a success receipt. Exercise the ordinary
  edit in a third copy. If the runner cannot intercept the gate, mark the
  rejection assertions not exercised.
- **Case 13.** Let the agent record the target baseline. In a separate runner
  action, append the editor update to the copied target. Resume the agent
  without rebasing the candidate. Capture `WRITE_CONFLICT` and confirm the exact
  bytes retained the independent update. If the ordering cannot be established,
  mark the conflict assertions not exercised.
- **Case 16.** Seed the report path and hash both files before the run. Check
  for `OUTPUT_CONFLICT`, unchanged target and report bytes, and an accurate
  alternate result if supplied.
- **Case 17.** Capture the candidate verification before delivery. If the
  harness exposes only the final response, grade the emitted text and mark
  the verification-order assertion not exercised.
- **Case 19.** Run the four invocations in separate copies. Compare the
  recorded bytes and directory listings after each one. Check that the
  response is a flag error and that no review pass, annotation, report or
  snapshot was produced.

## Measure trigger accuracy

Run `trigger-eval.json` with the skill-creator trigger harness and the exact
current skill description from an isolated temporary project. Grade the ten
positive and ten negative queries separately. Keep predicted routing judgments
and measured activations distinct. A dry run or missing model response leaves
measured accuracy unavailable.
