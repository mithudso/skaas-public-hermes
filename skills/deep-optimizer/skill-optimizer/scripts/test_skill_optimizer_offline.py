"""Tests of the offline pre-lint and its text heuristics; stdlib only, no model calls.
Run: python3 -B -m unittest -q test_skill_optimizer_offline"""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # the linter imports its sibling helper modules
SPEC = importlib.util.spec_from_file_location("skill_optimizer_offline", HERE / "skill_optimizer_offline.py")
lint = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(lint)
import text_heuristics as th  # noqa: E402  (HERE is on sys.path)


def skill(description_yaml):
    return f"---\nname: demo\n{description_yaml}\ncategory: custom\n---\n# Demo\n\nTRIGGER: demo.\n"


class DescriptionCap(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name) / "demo"
        self.dir.mkdir()
        original = lint.yaml
        self.addCleanup(lambda: setattr(lint, "yaml", original))

    def findings(self, description_yaml):
        (self.dir / "SKILL.md").write_text(skill(description_yaml), encoding="utf-8")
        return [f["finding"] for f in lint.audit(str(self.dir))[1] if f["severity"] == "high"]

    def test_fallback_reads_every_scalar_form(self):
        cases = {
            "description: plain text here": "plain text here",
            'description: "quoted: text"': "quoted: text",
            "description: >-\n  folded line one\n  line two": "folded line one line two",
            "description: |\n  literal one\n  literal two": "literal one\nliteral two",
            "description: plain first\n  continued": "plain first continued",
        }
        for block, expected in cases.items():
            with self.subTest(block=block):
                self.assertEqual(lint.fallback_description(f"name: demo\n{block}\ncategory: custom"), expected)
        self.assertIsNone(lint.fallback_description("name: demo"))

    def test_boundary_without_a_yaml_parser(self):
        lint.yaml = None
        self.assertEqual(self.findings("description: " + "a" * 1000), [])
        over = self.findings("description: >-\n  " + "a" * 1001)
        self.assertEqual(len(over), 1)
        self.assertIn("1001 chars, over the 1000-char hard cap", over[0])

    def test_boundary_with_a_yaml_parser(self):
        if lint.yaml is None:
            self.skipTest("PyYAML not installed")
        self.assertEqual(self.findings('description: "' + "a" * 1000 + '"'), [])
        self.assertEqual(len(self.findings('description: "' + "a" * 1001 + '"')), 1)

    def test_packaged_over_cap_fixture_is_flagged(self):
        # The fixture is stored under another file name, so that a service which finds skills
        # by their entry file does not take it for a skill. The validator reads a file as given.
        fixture = HERE.parent / "evals" / "fixtures" / "over-cap" / "SKILL.fixture.md"
        flagged = [f for f in lint.audit(str(fixture))[1] if "hard cap" in f["finding"]]
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0]["severity"], "high")


def make_skill(root, dirname, frontmatter, body="# T\n\nUse it.\n"):
    directory = Path(root) / dirname
    directory.mkdir()
    (directory / "SKILL.md").write_text("---\n" + frontmatter + "---\n" + body, encoding="utf-8")
    return str(directory)


def block_description(length):
    return "description: >-\n  TRIGGER: x. " + "a" * length + "\n"


class FrontmatterChecks(unittest.TestCase):
    def audit(self, dirname, frontmatter, body="# T\n\nUse it.\n"):
        with tempfile.TemporaryDirectory() as root:
            return lint.audit(make_skill(root, dirname, frontmatter, body))[1]

    def test_name_directory_mismatch_is_high(self):
        if lint.yaml is None:
            self.skipTest("PyYAML not installed: the value-level name check does not run")
        findings = self.audit("demo", "name: other\n" + block_description(20))
        self.assertTrue([f for f in findings if "!= directory name" in f["finding"] and f["severity"] == "high"])

    def test_duplicate_key_reported(self):
        findings = self.audit("demo", "name: demo\nname: demo\n" + block_description(20))
        self.assertTrue([f for f in findings if "duplicate" in f["finding"].lower()])

    def test_missing_description_is_critical(self):
        findings = self.audit("demo", "name: demo\n")
        self.assertTrue([f for f in findings if f["severity"] == "critical" and "description" in f["finding"]])


class PassKTerms(unittest.TestCase):
    def terms(self, text):
        return sorted({m.group(0).lower() for m in lint.PASS_K_BANNED_RE.finditer(text)})

    def test_inflected_forms_match(self):
        self.assertEqual(self.terms("It runs seamlessly and leverages the cache."), ["leverages", "seamlessly"])

    def test_every_listed_phrase_matches(self):
        listed = ["delve", "delving", "leverage", "leveraging", "robust", "paradigm", "seamless", "seamlessly",
                  "it's important to note", "it's worth noting", "in today's market", "unleash",
                  "harness the power of", "cutting-edge", "state-of-the-art", "comprehensive guide",
                  "comprehensive overview", "a wide range of", "a myriad of", "tapestry", "landscape of",
                  "realm of", "at the heart of", "crucial role", "pivotal role", "transformative"]
        for phrase in listed:
            with self.subTest(phrase=phrase):
                self.assertEqual(self.terms(f"We say {phrase} here."), [phrase])

    def test_plain_prose_is_clean(self):
        self.assertEqual(self.terms("Read the file, then run the check."), [])

    def test_audit_reports_term_outside_code_only(self):
        with tempfile.TemporaryDirectory() as root:
            body = "# T\n\nThis is robust.\n\n```\nrobust in code\n```\n\nSee `leverage` too.\n"
            findings = lint.audit(make_skill(root, "demo", "name: demo\n" + block_description(20), body))[1]
        hits = [f for f in findings if "Pass K banned" in f["finding"]]
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["severity"], "medium")
        self.assertEqual(hits[0]["detail"], ["robust"])


class TextHeuristics(unittest.TestCase):
    def test_sentence_case_kept_when_replacing(self):
        out = th.fix_fillers_and_banned_terms("Furthermore, we utilize it.")
        self.assertTrue(out.startswith("Also,"))
        self.assertIn("we use it", out)

    def test_inline_code_untouched(self):
        out = th.fix_fillers_and_banned_terms("Call `utilize` now and utilize it.")
        self.assertIn("`utilize`", out)
        self.assertIn("and use it", out)

    def test_secret_patterns_cover_current_key_shapes(self):
        samples = [
            "sk-" + "proj-" + "x" * 30,
            "sk-" + "ant-api03-" + "Z" * 40,
            "sk-" + "a" * 24,
            "ghp_" + "a" * 36,
            "xoxb-" + "1" * 12 + "-abc",
            "AIza" + "B" * 35,
            "-----BEGIN RSA " + "PRIVATE KEY-----\nabc\n-----END RSA " + "PRIVATE KEY-----",
        ]
        for sample in samples:
            with self.subTest(sample=sample[:8]):
                redacted, counts = th.redact_secrets("token " + sample + " end")
                self.assertNotIn(sample[:12], redacted)
                self.assertTrue(counts)

    def test_hyphenated_slug_is_not_a_secret(self):
        text = "see sk-" + "optimizer-offline-checks for details"
        redacted, counts = th.redact_secrets(text)
        self.assertEqual(redacted, text)
        self.assertFalse(counts)


if __name__ == "__main__":
    unittest.main()
