import contextlib
import hashlib
import io
import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ado_tools as ado


class AdoToolsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.agent = self.root / "agent.md"

    def write_agent(self, frontmatter="", body="Return a final report."):
        self.agent.write_text(
            f"---\nname: agent\ndescription: Inspect files\n{frontmatter}---\n{body}\n",
            encoding="utf-8",
        )

    def invoke(self, *args):
        output = io.StringIO()
        with (
            patch.object(sys, "argv", ["ado_tools.py", *map(str, args)]),
            contextlib.redirect_stdout(output),
            self.assertRaises(SystemExit) as raised,
        ):
            ado.main()
        return raised.exception.code, json.loads(output.getvalue())

    def test_missing_strict_parser_does_not_certify(self):
        self.write_agent("tools: Read\n")
        with patch.object(ado, "yaml", None):
            code, result = self.invoke("schema", self.agent, "--project-dir", self.root)
        self.assertEqual(code, 2)
        self.assertIn("yaml-parser-unavailable", {row["check"] for row in result["findings"]})

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_duplicate_quoted_and_nested_keys(self):
        for frontmatter in (
            '"description": Also inspect\n',
            'experimental: {cacheTtl: 5m, "cacheTtl": 1h}\n',
        ):
            with self.subTest(frontmatter=frontmatter):
                self.write_agent(frontmatter)
                code, result = self.invoke("schema", self.agent, "--project-dir", self.root)
                self.assertEqual(code, 2)
                self.assertIn("yaml-parse", {row["check"] for row in result["findings"]})

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_invalid_types_are_reported_without_traceback(self):
        self.write_agent(
            "permissionMode: [plan]\neffort: {level: high}\ncolor: [red]\n"
            "memory: [local]\nexperimental: {cacheTtl: [5m]}\n7: scalar\ntypo: true\n"
        )
        code, result = self.invoke("schema", self.agent, "--project-dir", self.root)
        self.assertEqual(code, 2)
        self.assertTrue({
            "permissionMode-value", "effort-value", "color-value", "memory-value",
            "cacheTtl-value", "unknown-key", "key-type",
        }.issubset({row["check"] for row in result["findings"]}))

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_partial_write_denial_leaves_remaining_writer(self):
        self.write_agent("tools: [Read, Write, Edit]\ndisallowedTools: [Write]\n", "Mode: read-only")
        code, result = self.invoke("schema", self.agent, "--project-dir", self.root)
        self.assertEqual(code, 2)
        self.assertEqual(result["effective_write_tools"], ["Edit"])
        self.assertIn("read-only-with-write-tools", {row["check"] for row in result["findings"]})

    def test_snapshots_preserve_same_basenames_and_original_bytes(self):
        first = self.root / "first dir" / "evals.json"
        second = self.root / "second's dir" / "evals.json"
        for path, content in ((first, b"first"), (second, b"second")):
            path.parent.mkdir()
            path.write_bytes(content)
        with patch.object(ado, "BACKUP_ROOT", self.root / "backups"):
            _, before = self.invoke("backup", first, "--run-id", "run-1")
            _, other = self.invoke("backup", second, "--run-id", "run-1")
            first.write_bytes(b"edit after baseline")
            code, _ = self.invoke("backup", first, "--run-id", "run-1")
        self.assertNotEqual(code, 0)
        self.assertNotEqual(before["backup"], other["backup"])
        self.assertEqual(Path(before["backup"]).read_bytes(), b"first")
        self.assertEqual(Path(other["backup"]).read_bytes(), b"second")
        self.assertEqual(other["sha256"], hashlib.sha256(b"second").hexdigest())
        self.assertEqual(shlex.split(other["restore_command"]), ["cp", other["backup"], str(second)])
        self.assertEqual(Path(before["backup"]).stat().st_mode & 0o777, 0o600)

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_roster_exposes_named_markdown_in_agent_evals(self):
        fixture = self.root / ".claude" / "agents" / "evals" / "fixture.md"
        fixture.parent.mkdir(parents=True)
        fixture.write_text("---\nname: fixture\ndescription: Inspect files\n---\nBody\n")
        with patch.object(ado, "HOME", self.root / "empty-home"):
            code, result = self.invoke("roster", "--project-dir", self.root)
        self.assertEqual(code, 0)
        self.assertEqual(result["markdown_in_evals"], [str(fixture)])

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_same_root_duplicates_have_no_claimed_winner(self):
        self.write_agent()
        folder = self.root / ".claude" / "agents"
        (folder / "second").mkdir(parents=True)
        (folder / "agent.md").write_bytes(self.agent.read_bytes())
        (folder / "second" / "agent.md").write_bytes(self.agent.read_bytes())
        with patch.object(ado, "HOME", self.root / "empty-home"), patch.object(subprocess, "run") as run:
            code, roster = self.invoke("roster", "--project-dir", self.root)
            self.assertEqual(code, 0)
            self.assertIsNone(roster["agents"][0]["winner"])
            self.assertEqual(len(roster["agents"][0]["same_root_ambiguity"]), 2)
            code, result = self.invoke("smoke", "agent", "--cwd", self.root)
        self.assertEqual(code, 1)
        self.assertIn("ambiguous", result["reason"])
        run.assert_not_called()

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_nonstring_description_produces_bound_diagnostics(self):
        self.agent.write_text("---\nname: agent\ndescription: 42\n---\nBody\n")
        digest = hashlib.sha256(self.agent.read_bytes()).hexdigest()
        schema_code, schema = self.invoke("schema", self.agent, "--project-dir", self.root)
        _, tokens = self.invoke("tokens", self.agent, "--project-dir", self.root)
        self.assertEqual(schema_code, 2)
        self.assertEqual(schema["source_sha256"], digest)
        self.assertIn("description-required", {row["check"] for row in schema["findings"]})
        self.assertEqual(tokens["source_sha256"], digest)
        self.assertFalse(tokens["description_valid"])

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_malformed_project_definition_does_not_hide_valid_file_candidate(self):
        self.write_agent()
        project = self.root / "project"
        invalid = project / ".claude" / "agents" / "agent.md"
        invalid.parent.mkdir(parents=True)
        invalid.write_text("---\nname: agent\ndescription: Invalid: scalar\n---\nBody\n")
        valid = self.root / ".claude" / "agents" / "agent.md"
        valid.parent.mkdir(parents=True)
        valid.write_bytes(self.agent.read_bytes())
        with patch.object(ado, "HOME", self.root):
            _, result = self.invoke("roster", "--project-dir", project)
            target = ado.resolve_target("agent", project)
        self.assertEqual(result["agents"][0]["winner"], str(valid))
        self.assertEqual(result["invalid_agent_candidates"][0]["path"], str(invalid))
        self.assertEqual(target["path"], str(valid))

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_effective_tools_and_negated_instructions(self):
        self.write_agent(
            "tools: [Read, Write]\ndisallowedTools: [Read, 'Write(pattern)']\n",
            "First perform a read-only inventory. Then make an authorized revision.",
        )
        code, result = self.invoke("schema", self.agent, "--project-dir", self.root)
        self.assertEqual(code, 2)
        checks = {row["check"] for row in result["findings"]}
        self.assertIn("tools-all-denied", checks)
        self.assertNotIn("read-only-with-write-tools", checks)

        self.write_agent("tools: Read\nbackground: true\n",
                         "Never ask the user. Return status blocked if inputs are missing.")
        code, result = self.invoke("schema", self.agent, "--project-dir", self.root)
        self.assertEqual(code, 0)
        self.assertNotIn("asks-user-in-background", {r["check"] for r in result["findings"]})

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_invalid_fields_and_frontmatter_secret_do_not_echo_values(self):
        marker = "example-sensitive-value"
        self.write_agent(
            f"permissionMode: {{unexpected: {marker}}}\n"
            f"""hooks: {{Start: [{{command: 'token="{marker}"'}}]}}\n"""
            "mcpServers: [&entry {local: *entry}]\n"
        )
        code, result = self.invoke("schema", self.agent, "--project-dir", self.root)
        self.assertEqual(code, 2)
        self.assertNotIn(marker, json.dumps(result))
        self.assertIn("secret-in-frontmatter", {r["check"] for r in result["findings"]})

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_meta_keeps_structural_failures_but_skips_body_only_findings(self):
        self.write_agent("tools: Read\nbackground: true\n", "Ask the user for a path.")
        full_exit, full = self.invoke("schema", self.agent, "--project-dir", self.root)
        meta_exit, meta = self.invoke("schema", self.agent, "--project-dir", self.root, "--meta")
        self.assertEqual(full_exit, 2)
        self.assertIn("asks-user-in-background", {row["check"] for row in full["findings"]})
        self.assertEqual(meta_exit, 0)
        self.assertEqual(meta["mode"], "meta")
        self.write_agent("background: [true]\n")
        meta_exit, meta = self.invoke("schema", self.agent, "--project-dir", self.root, "--meta")
        self.assertEqual(meta_exit, 2)
        self.assertIn("background-type", {row["check"] for row in meta["findings"]})

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_declared_tool_and_preload_collections_require_strings(self):
        self.write_agent("tools: [Read, 7]\ndisallowedTools: {Write: false}\nskills: 9\n")
        code, result = self.invoke("schema", self.agent, "--project-dir", self.root)
        self.assertEqual(code, 2)
        self.assertTrue({"tools-type", "disallowedTools-type", "skills-type"}.issubset(
            {item["check"] for item in result["findings"]}
        ))

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_defective_frontmatter_delimiter_merges_and_hook_shape(self):
        self.write_agent("tools: Read\n")
        self.agent.write_text(self.agent.read_text().replace("\n---\n", "\n---garbage\n"))
        code, result = self.invoke("schema", self.agent, "--project-dir", self.root)
        self.assertEqual(code, 2)
        self.assertIn("frontmatter", {item["check"] for item in result["findings"]})

        for frontmatter, check in (
            ("experimental: {<<: {cacheTtl: 5m}, <<: {cacheTtl: 1h}}\n", "yaml-parse"),
            ("permissionMode: null\n", "null-field"),
            ("hooks: {PreToolUse: 7}\n", "hooks-type"),
        ):
            with self.subTest(check=check):
                self.write_agent(frontmatter)
                code, result = self.invoke("schema", self.agent, "--project-dir", self.root)
                self.assertEqual(code, 2)
                self.assertIn(check, {item["check"] for item in result["findings"]})

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_detected_secret_is_redacted_from_grant_and_finding_outputs(self):
        marker = "ghp_" + ("f" * 36)
        self.write_agent(f"tools: [Read, {marker}]\n")
        code, result = self.invoke("schema", self.agent, "--project-dir", self.root)
        self.assertEqual(code, 2)
        self.assertNotIn(marker, json.dumps(result))
        self.assertIn("[REDACTED]", result["tools"])

    def test_backup_rejects_symlink_destination(self):
        self.write_agent()
        alias = self.root / "loaded.md"
        alias.symlink_to(self.agent)
        with patch.object(ado, "BACKUP_ROOT", self.root / "backups"):
            code, result = self.invoke("backup", alias, "--run-id", "run-1")
        self.assertEqual(code, 1)
        self.assertIn("symlink", result["error"])
        self.assertTrue(alias.is_symlink())

    def test_smoke_plugin_json_is_read_only(self):
        cache = self.root / ".claude" / "plugins" / "cache"
        cache.mkdir(parents=True)
        source = cache / "agents.json"
        source.write_text(json.dumps({"agent": {"prompt": "Fixture prompt"}}))
        with patch.object(ado, "HOME", self.root), patch.object(subprocess, "run") as run:
            code, result = self.invoke("smoke", "agent", "--agents-json", source)
        self.assertEqual(code, 1)
        self.assertIn("plugin targets", result["reason"])
        run.assert_not_called()

    def test_smoke_rejects_duplicate_agent_json_before_dispatch(self):
        source = self.root / "agents.json"
        source.write_text('{"agent":{"prompt":"first"}, "agent":{"prompt":"second"}}')
        with patch.object(subprocess, "run") as run:
            code, result = self.invoke("smoke", "agent", "--agents-json", source)
        self.assertEqual(code, 1)
        self.assertIn("duplicate key", result["reason"])
        run.assert_not_called()

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_plugin_symlink_keeps_scoped_identity_and_cannot_be_smoked(self):
        self.write_agent()
        user_dir = self.root / ".claude" / "agents"
        user_dir.mkdir(parents=True)
        path = user_dir / self.agent.name
        path.write_bytes(self.agent.read_bytes())
        plugin = self.root / ".claude" / "plugins" / "cache" / "market" / "fixture" / "1.0"
        plugin_agents = plugin / "agents"
        plugin_agents.mkdir(parents=True)
        alias = plugin_agents / self.agent.name
        alias.symlink_to(path)
        with patch.object(ado, "HOME", self.root), patch.object(subprocess, "run") as run:
            _, roster = self.invoke("roster", "--project-dir", self.root)
            code, result = self.invoke("smoke", alias)
        self.assertEqual({row["name"] for row in roster["agents"]}, {"agent", "fixture:agent"})
        self.assertEqual(code, 1)
        self.assertIn("plugin targets", result["reason"])
        run.assert_not_called()

    def test_refs_from_subdirectory_scans_tracked_siblings(self):
        subprocess.run(["git", "-C", str(self.root), "init", "-q"], check=True)
        nested = self.root / "subdir"
        nested.mkdir()
        tracked = self.root / "README.md"
        tracked.write_text("Delegate to fixture-agent.")
        subprocess.run(["git", "-C", str(self.root), "add", "README.md"], check=True)
        with patch.object(ado, "HOME", self.root / "empty-home"):
            code, result = self.invoke("refs", "fixture-agent", "--project-dir", nested)
        self.assertEqual(code, 0)
        self.assertEqual([item["path"] for item in result["files"]], [str(tracked)])

    def test_refs_includes_top_level_project_instructions(self):
        for name in ("AGENTS.md", "CLAUDE.md", "README.md"):
            (self.root / name).write_text("Send this work to fixture-agent.")
        with patch.object(ado, "HOME", self.root / "empty-home"):
            code, result = self.invoke("refs", "fixture-agent", "--project-dir", self.root)
        self.assertEqual(code, 0)
        self.assertEqual({Path(row["path"]).name for row in result["files"]}, {"AGENTS.md", "CLAUDE.md", "README.md"})

    def test_smoke_rejects_unresolved_name_before_launch(self):
        with patch.object(ado, "HOME", self.root / "empty-home"), patch.object(subprocess, "run") as run:
            code, result = self.invoke("smoke", "missing-agent", "--cwd", self.root)
        self.assertEqual(code, 1)
        self.assertEqual(result["status"], "blocked")
        run.assert_not_called()

    @unittest.skipUnless(ado.yaml, "PyYAML is required for strict parser tests")
    def test_smoke_binds_body_and_uses_an_isolated_toolless_session(self):
        self.write_agent("tools: [Read, Write]\npermissionMode: bypassPermissions\n")
        original = self.agent.read_bytes()

        def subprocess_probe(command, *, cwd, **kwargs):
            self.assertNotEqual(Path(cwd), self.root)
            self.assertIn("--bare", command)
            self.assertIn("--no-session-persistence", command)
            self.assertIn("--strict-mcp-config", command)
            self.assertEqual(command[command.index("--tools") + 1], "")
            self.assertEqual(command[command.index("--disallowedTools") + 1], "*")
            override = json.loads(Path(command[command.index("--agents") + 1]).read_text())
            probe_name = command[command.index("--agent") + 1]
            self.assertNotEqual(probe_name, "agent")
            probe = override[probe_name]
            self.assertEqual(set(probe), {"description", "prompt"})
            self.assertIn("Return a final report.", probe["prompt"])
            marker = probe["prompt"].splitlines()[-1].split()[-1]
            self.assertNotIn(marker, " ".join(command))
            return subprocess.CompletedProcess(command, 0, json.dumps({"type": "result", "result": marker}), "")

        with patch.object(ado.shutil, "which", return_value="/example/claude"):
            with patch.object(subprocess, "run", side_effect=subprocess_probe):
                code, result = self.invoke("smoke", self.agent, "--cwd", self.root)
            with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, '{"type":"result","result":"READY"}', "")):
                off_code, off = self.invoke("smoke", self.agent, "--cwd", self.root)
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["source_sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(result["scope"], "isolated-prompt")
        self.assertEqual(off_code, 2)
        self.assertEqual(off["status"], "off-script")


if __name__ == "__main__":
    unittest.main()
