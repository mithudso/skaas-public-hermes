# Reviews, waivers and the other audit tiers

## The three tiers

| Tier                | What it is                                                                                                     | Where it runs                                                                                                                    |
| ------------------- | -------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| Static              | The ten rule families in `skaas audit`. Fast, offline and deterministic.                                       | Your machine, and on every release in the service.                                                                               |
| Deep scan           | Open-source scanners run as an asynchronous job and merged into the report.                                    | The Team plan and above on the hosted service. A Compose profile (`deepscan`) when you self-host.                                |
| LLM-assisted review | A model reads the guide and scripts with the organization's own key and reports findings with quoted evidence. | Commercial edition, with a plan that has the feature. A finding from the model alone never blocks a release. It raises a review. |

A finding has a status: `open`, `waived`, or `resolved` when a later release no longer has it.

The deep scan runs after the commit, so it never holds a release back. When one of its findings is at or above the repository policy, `deep_scan_action` decides: `notify` (the default) tells the administrators and `yank` also withdraws the release from new installs. A scan that could not examine the whole release is stored as incomplete, and never as clean. The model tier raises a review for a finding at Medium or above, and it keeps a finding only when the quoted evidence appears in the file.

## The publish gate

A repository policy decides which findings stop a release:

- `critical`: block on Critical.
- `high`: block on High and Critical. This is the default.
- `never`: never block.

An organization sets a default, and a repository can override it. A blocked publish names the finding that stopped it. The CLI reads the policy of the target repository, and `--block-on` changes it for one command.

## Waivers

A waiver marks one finding as accepted. It carries a reason and an expiry, and it is written to the event log. Waivers are part of the commercial edition. Waiving needs admin access to the repository (an owner or administrator of the organization has it, and a member only through an admin grant on that repository) and, for a key, the `repos:admin` scope. Past that check, by default a Critical finding can be waived only by an owner, for at most 7 days, a High one by an admin for 30, a Medium one by an admin for 90, a Low one by a member for 180 and an Info one by a member for 365. The reason has at least 12 visible characters. Use one only for a finding that is true and accepted, or false and understood. An example is a security guide that quotes an attack phrase on purpose. Say so in the text of the skill, then waive it, and do not change the text of the guide to avoid the match.

Never waive a secret. Rotate it.

## Approvals

When a repository requires approval, a release enters a snapshot only after a person approves it. The repository sets how many different people must approve (`min_approvals`). A reviewer cannot count their own approval toward that number when they published the release. An approval can be scoped to one channel, and a revocation needs a reason.

## What a clean report means

It means that the known patterns were not found. It does not mean that the skill is safe. Read what a skill asks an agent to run, pin the release that you reviewed, and read the diff before you update.
