# The six deepening questions

Ask all six of the claims that still stand at the start of a pass. A pass that asks one or two questions across the whole list is thin. A genuine pass touches most claims with at least one question and follows the answer to a new atomic fact, written as a claim with `"question": <number>` and `"deepens": "<claim id>"`.

| # | Question | What it surfaces |
| --- | --- | --- |
| 1 | Why is this true? | The mechanism underneath a stated fact |
| 2 | What happens at the boundary or limit? | Edge cases, failure modes, where the claim stops holding |
| 3 | What is the exception? | Cases that the general claim does not cover |
| 4 | Who disagrees, and on what basis? | Expert disagreement, competing models |
| 5 | What did the primary source actually say, in its own words? | Drift between the original and the paraphrase |
| 6 | What changed over time in how this was understood? | Historical evolution, superseded models |

Mix the questions across passes. A second quiet pass that uses a different subset of the six is the corroboration that the first quiet pass was exhaustion and not an unlucky angle.

## Answering a question

An answer is not a thought, it is a claim. For each question that you follow:

1. Search for the source that would settle it: the specification or paper for 5, a changelog or a history section for 6, an issue tracker or a postmortem for 2 and 3, two named competing positions for 4.
2. Pin the source and read the saved text. Quote the passage.
3. Write the claim, one assertion, with the question number and the id of the claim it deepens.
4. If the answer is a restatement of a standing claim, write nothing. A restatement is not new, and `rounds` will not count it.

## Worked example: genuine deepening

This is an illustration of the shape, not a set of sourced claims. In a real run each answer needs a pinned source and a quote.

Standing claim: "TCP uses slow start to grow its congestion window."

- Question 1, why: the window grows gradually and not straight to the receiver's advertised window, because an abrupt burst could overflow a bottleneck queue before any feedback arrives.
- Question 2, boundary: growth is exponential only until a threshold; past it the growth is linear. That is a new mechanism, not a rephrasing.
- Question 3, exception: a loss that is detected by duplicate acknowledgments does not send the sender back to slow start the way a timeout does.
- Question 4, disagreement: different congestion control algorithms disagree on which signal should trigger the response to congestion, loss or delay.
- Question 5, primary source: the paper that introduced the algorithm frames it as a fix for congestion collapse, not as a general speedup.
- Question 6, history: the original design assumed that loss means congestion; later designs reject that assumption.

Six questions, five new atomic claims. The first answer restates more than it adds, which is fine: not every question pays.

## Worked example: fake deepening (reject it)

Standing claim: "TCP is a reliable, connection-oriented protocol."

Pass output: "TCP is dependable and connection-based, ensuring reliable delivery of data over a connection." The same claim in three sentences, no new atomic fact. A pass whose output looks like this across most of the list is padding. The script treats it as one: a claim that rests on a passage an earlier pass already used is `reused`, not new, and an identical statement fails the gate as `duplicate_statement`. Score a pass at its true rate, which is near zero, and do not credit it for volume.

## Adjacent is not deeper

When an answer is about a different concept (a sibling, the parent field, a neighbor), it is not a deeper fact about this one. Write it as a claim with `"scope": "adjacent"` if it is worth keeping, list the neighbor as a hand-off, and do not follow it. A pass whose new claims are mostly adjacent has not deepened anything: it has started to map a family. Two such passes in a row make `rounds` print `BOUNDARY-BREACH`.
