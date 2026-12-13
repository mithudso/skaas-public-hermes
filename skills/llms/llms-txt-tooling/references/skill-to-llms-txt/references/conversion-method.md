# Conversion method — worked example

Source: `add-xylazine-wound-care.md`, a real spoke in the `health` hub. Chosen
because it already scores well on legibility (it has headers and a "Related
Concepts" section), which makes it a good test: if the pipeline still finds real
gaps here, it will find more on the average dump.

Headers below cite the SKILL.md step(s) they demonstrate directly, since the
diagnostic (SKILL.md §1) and the nine pipeline steps (SKILL.md §3) don't share one
numbering scheme.

## Diagnose (SKILL.md §1)

Score against the five signs:

1. No index: true. Six headers, no way to know "does this cover the antidote
   question?" without reading the whole file.
2. Undifferentiated provenance: true. `CDC 2022`, `Owusu-Antwi et al., AJAD`, and
   `DEA declared it an "emerging threat" in 2023` are cited; "Xylazine half-life in
   humans ~3-5 hours" and "atipamezole... not yet human-approved" are asserted with
   no source. Same bullet style for both.
3. One size only: true. 49 lines, no digest, no flat fact list.
4. Prose links, not a graph: true. "Related Concepts" is five lines of
   `skill-name — one clause`, not facet-level anchors (it links to whole files, not
   to the specific unit that motivated the link).
5. Scope drift: false. Everything in the file is downstream of one concept:
   xylazine adulteration's clinical/wound consequences. No split needed.

Score: 4/5 → convert. Sign 5 already says the file is single-concept; pipeline step 2
(next) confirms that reading during segmentation rather than re-deciding it cold.

## Pipeline step 2 — scope-check

Segmenting the file (next section) turned up nothing sign 5 missed: every unit is
downstream of one concept, **xylazine adulteration: mechanism, clinical
presentation, and management**. One llms family, not several.

## Pipeline steps 1 & 3 — segment + essentialize

Each original bullet becomes one atomic unit. A few representative transformations:

| Original bullet | Atomic unit (essentialized) |
|---|---|
| "Naloxone (an opioid receptor antagonist) does NOT reverse xylazine's CNS/respiratory depression — xylazine acts on adrenergic, not opioid, receptors" | "Naloxone does not reverse xylazine's CNS/respiratory depression; xylazine acts on adrenergic receptors, not opioid receptors." |
| "**Alpha-2 agonism (central):** Activates presynaptic alpha-2 adrenergic receptors in locus coeruleus → sedation, bradycardia, hypotension, respiratory depression; these effects are NOT naloxone-reversible" | "Central alpha-2 agonism (locus coeruleus) drives sedation, bradycardia, hypotension, and respiratory depression — none of which naloxone reverses." |
| "Xylazine detected in 26% of overdose deaths in 10 US jurisdictions (CDC 2022 data); DEA declared it an "emerging threat" in 2023" | Split into two units — a rate claim and a regulatory-status claim; the original bullet fused two unrelated facts that happen to share a source sentence. |

Splitting fused bullets is as much a part of essentializing as trimming prose:
"one idea per unit" cuts both directions.

## Pipeline step 4 — anchor

| Unit | Tag |
|---|---|
| Xylazine detected in 26% of overdose deaths in 10 US jurisdictions | `[cited: CDC 2022]` |
| No evidence-based antidote or treatment protocol exists (through 2024) | `[cited: Owusu-Antwi et al. 2025, AJAD]` |
| Xylazine half-life in humans ~3-5 hours | `[asserted — estimated from animal/limited human data, no primary citation in source]` |
| Atipamezole reverses xylazine-fentanyl effects in animal studies | `[asserted — animal-study claim, source not named in original]` |

Note the two `[asserted]` tags are not weaker facts, just unsourced ones in the
original file; the tag reports that honestly instead of either inventing a
citation or hiding the gap.

## Pipeline step 5 — cross-link

Check all three sources, not just whichever is easiest to read:

- **Source (a), the frontmatter SKIP line.** The original names
  `add-opioid-receptor-pharmacology` and `add-fentanyl-analogue-pharmacokinetics`.
  Both check out below — source (a) is confirmed, not skipped, even though this
  particular file's SKIP line and its "Related Concepts" prose happen to agree.
- **Source (b), sibling spokes' own TRIGGER lines.** A keyword sweep of the
  `health` hub's spokes (not the hub file's own routing prose, which only names
  prefix families) surfaces one link the original missed: `meth-supply-fentanyl-contamination`.
- **Source (c), the parent hub file.** `health.md` itself is the hub link every
  unit implicitly carries; it isn't cited per unit.

Resolved links:

- `add-opioid-receptor-pharmacology`: anchors the naloxone-non-reversal unit
  (shares the mu/kappa/delta mechanism this unit assumes).
- `add-fentanyl-analogue-pharmacokinetics`: anchors the fentanyl-synergy unit.
- `add-buprenorphine-ceiling-effect`: dropped. None of this file's units actually
  depend on ceiling-effect pharmacology; this link was prose-only cruft in the
  original. Not every existing "related concept" survives the graph; only the ones
  a specific unit actually needs.
- `nc-drug-rehabilitation-treatment`: anchors the harm-reduction unit (syringe
  service programs, naloxone standing orders).
- `meth-neurotoxicity-mechanisms`: dropped. The original file's "Related Concepts"
  named it as a bare "parallel skill on adulterant-related neurotoxicity
  mechanisms" — the same thematic-pointer shape as the ceiling-effect link above,
  with no unit in this file making a claim that specifically needs it.
- `meth-supply-fentanyl-contamination`: added. The fentanyl-synergy unit and this
  hub sibling both describe the same supply-adulteration trend from different
  drugs; the original file's author linked the neurotoxicity-mechanism sibling
  instead, which the previous verdict just dropped for the same "no unit needs
  it" reason.

All five of the original file's cross-references got an explicit verdict above —
three kept, two dropped — not just the ones that were easy to carry forward.

## Pipeline step 6 — compile

Files land in `add-xylazine-wound-care.llms/`, per SKILL.md §2's export-directory
convention, not loose alongside the source.

**`llms.txt`** (index):

```
# Xylazine Adulteration: Wound Care & Naloxone Limitations

Xylazine is a non-opioid veterinary sedative adulterating the illicit fentanyl
supply since ~2019; its alpha-2 mechanism causes wounds and sedation that
naloxone cannot reverse. This family covers mechanism, clinical presentation,
and evidence-based management.

- [Mechanism](llms-full.txt#mechanism) — alpha-2 agonism, direct cytotoxicity, fentanyl synergy
- [Clinical picture](llms-full.txt#clinical) — wound presentation, overdose signs, complications
- [Management](llms-full.txt#management) — sedation care, wound care, harm reduction
- [Open gaps](llms-full.txt#gaps) — no antidote, no treatment-guideline consensus as of 2024
```

**`llms-full.txt`** (excerpt, one facet):

```
## mechanism

- Xylazine is a veterinary alpha-2 adrenergic agonist (non-opioid); not
  FDA-approved for human use. [asserted]
- Naloxone does not reverse xylazine's CNS/respiratory depression; xylazine acts
  on adrenergic receptors, not opioid receptors. [asserted — pharmacological
  consequence of the receptor-class distinction above]
  → add-opioid-receptor-pharmacology (why naloxone is opioid-specific)
- Central alpha-2 agonism (locus coeruleus) drives sedation, bradycardia,
  hypotension, and respiratory depression — none of which naloxone reverses.
  [asserted]
- Peripheral alpha-2 agonism causes arteriolar vasoconstriction → ischemia →
  skin necrosis, independent of injection site. [asserted]
- Xylazine shows direct cytotoxicity (ROS increase, DNA fragmentation) that
  accelerates necrosis beyond ischemia alone. [asserted]
- Xylazine and fentanyl potentiate respiratory depression additively; most
  street fentanyl in the Philadelphia/northeastern-US supply now contains
  xylazine (>90% of samples in some surveillance data). [asserted — surveillance
  data, source not named in original]
  → meth-supply-fentanyl-contamination (parallel supply-adulteration pattern)
- Atipamezole (an alpha-2 antagonist) reverses xylazine-fentanyl effects in
  animal studies when combined with naloxone; not yet human-approved.
  [asserted — animal-study claim, source not named in original]
```

**`llms-small.txt`** (whole file, budget-capped):

```
Xylazine: non-opioid veterinary alpha-2 agonist adulterating fentanyl supply
since ~2019. Naloxone does NOT reverse its sedation/respiratory depression
(wrong receptor class). Causes necrotic wounds (XAWs) via peripheral
vasoconstriction + direct cytotoxicity, often at non-injection sites. No
FDA-approved antidote; management is supportive (benzodiazepines/dexmedetomidine
for sedation, debridement + harm-reduction wound care). Still give naloxone —
it reverses any co-occurring opioid component. [cited: CDC 2022] 26% of
overdose deaths in 10 US jurisdictions involved xylazine. [cited: Owusu-Antwi
et al. 2025] No evidence-based treatment protocol exists as of lit through 2024.
```

This example is illustrative prose, well under the ≤2,000-token cap; a real run
still measures it (bytes ÷ 4, per SKILL.md §2) rather than assuming it fits.

**`llms-facts.txt`** (excerpt):

```
Naloxone does not reverse xylazine's CNS/respiratory depression. [asserted]
Xylazine acts on adrenergic receptors, not opioid receptors. [asserted]
26% of overdose deaths in 10 US jurisdictions involved xylazine. [cited: CDC 2022]
No evidence-based antidote or treatment protocol for xylazine toxicity exists
  as of literature through 2024. [cited: Owusu-Antwi et al. 2025, AJAD]
Xylazine half-life in humans is approximately 3-5 hours. [asserted — estimated
  from animal/limited human data]
Xylazine is not a federally controlled substance as of 2024. [asserted]
```

## Pipeline step 7 — completeness gate

Every original bullet (49 lines, ~28 discrete claims after merging headers/
sub-bullets) must map to at least one compiled unit. Tally before closing the
conversion:

- 28 source claims → 31 compiled units (3 fused bullets split into 2 units each,
  net +3).
- 0 source claims dropped.
- 5 original cross-references, all given a verdict: 3 kept, 2 dropped
  (`add-buprenorphine-ceiling-effect`, `meth-neurotoxicity-mechanisms`: no unit
  actually needed either).
- 1 link added (`meth-supply-fentanyl-contamination`: found via the TRIGGER sweep).

That tally, not a vibe check, is what "comprehensive" means here.

## Pipeline step 8 — verify

Hand the four files to `llms-deep-optimizer`. Expect it to check: does the index's
link list match the full file's actual anchors (yes, four facets, four links); does
every `llms-facts.txt` line have a provenance tag (yes); is `llms-small.txt` under
budget (measure it; this worked example is illustrative prose, not a token count).
If it can't converge, stop there — SKILL.md §3 step 8 says not to wire back a family
that didn't pass.

## Pipeline step 9 — wire back

Since this skill is consumed only by agents (no separate public-docset audience),
snapshot the source first, then replace its body with the compiled `llms.txt` index
content, keeping the original frontmatter untouched so the hub router's TRIGGER/SKIP
behavior doesn't change. The `llms-full.txt` / `llms-small.txt` / `llms-facts.txt`
files live in `add-xylazine-wound-care.llms/` alongside the index, as siblings it
links to.
