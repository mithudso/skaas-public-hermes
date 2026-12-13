# The saturation test

A program measures it. You do not decide that a concept is exhausted because a pass felt unproductive.

## New-information rate

After each pass, run:

```
python3 ${HERMES_SKILL_DIR}/scripts/dr_gate.py rounds research/<slug> --ignore-concepts --through <number of the pass you just ran>
```

`--through` matters: a pass that wrote no claim leaves no trace in the claim files, and `--through` is what makes it a round with rate 0. For every round the script prints the number of new passages, the claims on them, the claims that rest on a passage an earlier round already used (`reused`), the number of adjacent claims, the total of new passages so far, and the rate:

```
new_information_rate = new gated passages this pass / all new gated passages after this pass
```

Only claims that passed the gate count. A passage is a sentence of the saved text (a sentence ends at a full stop followed by a space, at the full stop of other scripts, at a blank line, after a line of fewer than 50 characters, before a line that does not go on in lower case, and before a list item, a table row or a heading; a stretch of more than 400 characters is cut; a text is known by its hash, so one page pinned under several addresses is one text). A claim is new when its quote reaches a sentence that no claim of an earlier pass reached, and it has scope `in`; the new passages of a pass are the distinct new sentences that its claims reach, at most 3 for one claim. A claim that fails the gate is not counted, and while one exists the verdict stays `CONTINUE`: fix it or drop it. So ten claims on one fresh sentence, or one sentence cut into disjoint quotes, are one new passage, and a quote that adds a new sentence to an old one is new. A claim that restates a standing claim in other words rests on sentences that were already reached, so it is `reused` and does not count; the same statement written twice fails the gate. Record the rate of every pass: the sequence across passes (for example 0.62, 0.31, 0.14, 0.03, 0.01) is the evidence that the report cites, not a single end number.

## Stop condition

Stop after two consecutive passes that each have a rate under 0.05, on a base of at least 5 new passages in all (`--min-passages`). The script prints `SATURATED`. Two in a row, not one: a single low pass can be an unlucky angle, and the second low pass, run with a different subset of the six questions, is the corroboration. Do not stop early because a pass felt unproductive: read the rate. Do not go on past two quiet passes in the hope that the next one gets lucky: that is how fake deepening looks from the outside, more words and the same facts.

The thresholds can be changed for a run with `--threshold` and `--consecutive`; say so in the report when you do.

## Saturation or a boundary breach

If the rate stays high but the new claims are increasingly about another concept (a sibling, the parent field, an adjacent field), nothing has been deepened: the run has quietly become a breadth-first map, which is the job of `cfe`. The script marks such claims when you write them with `"scope": "adjacent"`, counts them apart, and prints `BOUNDARY-BREACH` after two rounds in a row with at least 3 adjacent claims and more than twice as many adjacent claims as new passages. Check this before you credit a high rate: a pass whose new claims are mostly about a neighbor has not deepened the concept.

On a breach, stop. Report the verdict `BOUNDARY-BREACH`, list the adjacent concepts for the user as the neighbors for a `cfe` map (the user runs `cfe` with the parent field as its subject), and close the run with `finish --status BOUNDARY-BREACH`. Do not force a fake depth loop to continue.

## The budget is a separate stop

`maxPasses` (default 6) or the time or token budget is a soft stop. Report it as `BUDGET_EXHAUSTED`, never as saturation, and give the rate of the last pass: a high rate means the cap cut off a line of inquiry that was still productive, and a rate near the 0.05 floor means the cap landed close to natural saturation. List the questions you had not yet asked.

## Verdicts

| verdict | when | `finish --status` |
| --- | --- | --- |
| `SATURATED-DEPTH` | `rounds` prints `SATURATED` and the final gate passes | `COMPLETED`, which also needs the floor (three independent origins and one primary claim from a fetched page, or `--waive-floor 'reason'`), a reviewer label on every verdict and `--prose-reviewed 'label'` |
| `BUDGET_EXHAUSTED` | pass or time cap reached first | `BUDGET_EXHAUSTED` |
| `BOUNDARY-BREACH` | `rounds` prints `BOUNDARY-BREACH` | `BOUNDARY-BREACH` |
| `INSUFFICIENT-AUTHORITY` | no primary source can be reached for the concept | `INSUFFICIENT-AUTHORITY` |
| `BLOCKED` | a tool or the network fails and no route exists | `BLOCKED` |
