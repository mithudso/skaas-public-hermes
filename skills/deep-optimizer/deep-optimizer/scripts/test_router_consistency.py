"""The router's member table, its sweep routes and its frontmatter must agree with
sweep.py and with the members that exist beside this package."""
import re
import unittest
from pathlib import Path

import sweep as S

PACKAGE = Path(__file__).resolve().parents[1]
TEXT = (PACKAGE / "SKILL.md").read_text(encoding="utf-8")
FRONT, BODY = TEXT.split("\n---\n", 1)[0], TEXT.split("\n---\n", 1)[1]
ROW = re.compile(r"^\| `([a-z0-9-]+)`[^|]*\|[^|]*\| `([^`]+)` \|", re.M)
# Packages beside this one that are optimizers a plan could name.
SIBLINGS = ("application-deep-optimizer", "command-deep-optimizer", "code-deep-optimizer", "ddo",
            "prompt-deep-optimizer", "skill-optimizer", "agent-deep-optimizer", "deep-query-optimizer",
            "design-deep-optimizer", "ui-deep-optimizer", "security-deep-optimizer", "seo-deep-optimizer")


class Consistency(unittest.TestCase):
    def test_every_table_row_is_a_known_member_with_the_same_alias(self):
        rows = dict(ROW.findall(BODY))
        self.assertGreaterEqual(len(rows), 15)
        for member, alias in rows.items():
            self.assertIn(member, S.MEMBERS, member)
            self.assertEqual(S.MEMBERS[member], alias, member)

    def test_every_member_in_sweep_has_a_table_row(self):
        rows = dict(ROW.findall(BODY))
        # document-critique has no slash alias ("load by skill ID"), so the row pattern skips it.
        self.assertIn("| `document-critique` |", BODY)
        for member in S.MEMBERS:
            if member != "document-critique":
                self.assertIn(member, rows, f"{member} is in sweep.py but not in the member table")

    def test_every_member_is_named_in_the_routing_list_or_the_sweep_notes(self):
        routing = BODY.split("## Routing", 1)[1].split("## Cross-hub map", 1)[0]
        for member in S.MEMBERS:
            self.assertIn(member, routing, member)

    def test_members_a_plan_never_picks_are_declared_in_the_skill(self):
        sweep_part = BODY.split("## Sweep mode", 1)[1]
        for member in S.SCOPE_MEMBERS:
            self.assertIn(member if member != "deep-mongodb-mql-query-optimizer" else "deep-mongodb-mql-query-optimizer", sweep_part)

    def test_every_route_the_script_can_return_is_a_member(self):
        samples = ["SKILL.md", "evals/evals.json", "evals/trigger-eval.json", "llms.txt", "x.llms/a.md",
                   ".codex/agents/a.toml", "agents/a.md", "strategy_cards/a.md", "q.sql", "prompts/a.md",
                   "a.png", "a.html", "a.py", "a.md", "a.docx", "a.pdf"]
        for rel in samples:
            member, _ = S.route(rel)
            self.assertIn(member, S.ROUTED, rel)
        self.assertEqual(S.route("a.md", "findings")[0], "document-critique")
        self.assertIsNone(S.route("data.bin")[0])

    def test_skill_documents_the_routes_the_script_uses_for_documents(self):
        self.assertIn("`.docx` and `.pdf`", BODY)
        self.assertEqual(S.route("a.docx")[0], "document-critique")
        self.assertIn("evals/trigger-eval.json", BODY)

    def test_description_names_each_family_member_or_hub_that_the_router_reaches(self):
        section = BODY.split("## Triggers and scope", 1)[1].split("\n## ", 1)[0]
        flat = " ".join(line.strip() for line in section.splitlines())
        for member in ("application-deep-optimizer", "security-deep-optimizer", "seo-deep-optimizer",
                       "command-deep-optimizer", "code-deep-optimizer", "prompt-deep-optimizer",
                       "skill-optimizer", "agent-deep-optimizer", "deep-eval-optimizer",
                       "deep-query-optimizer", "deep-mongodb-mql-query-optimizer", "ui-deep-optimizer",
                       "design-deep-optimizer", "llms-deep-optimizer", "deep-strategy-optimizer"):
            self.assertIn(member, flat, member)

    def test_frontmatter_uses_only_keys_that_hermes_reads(self):
        allowed = {"name", "description", "version", "author", "license", "platforms", "tags"}
        keys = set(re.findall(r"^([A-Za-z][A-Za-z0-9_-]*):", FRONT, re.M))
        self.assertTrue(keys, "no frontmatter keys found")
        self.assertLessEqual(keys, allowed, sorted(keys - allowed))

    def test_sibling_packages_in_the_repository_are_all_members(self):
        repo = PACKAGE.parent
        found = [name for name in SIBLINGS if (repo / name / "SKILL.md").is_file()]
        if not found:
            self.skipTest("no sibling optimizer packages beside this one")
        for name in found:
            self.assertIn(name, S.MEMBERS, name)
        for path in repo.glob("*-deep-optimizer/SKILL.md"):
            self.assertIn(path.parent.name, S.MEMBERS, f"{path.parent.name} exists but is not routed")


if __name__ == "__main__":
    unittest.main()
