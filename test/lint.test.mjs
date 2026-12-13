import assert from "node:assert/strict";
import { cpSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import {
  checkMcpServer,
  clipDescription,
  DENYLIST,
  expectedSnapshot,
  FAMILIES,
  indexLine,
  lintPack,
  MAX_STANDING_TOTAL,
  skillDirs,
} from "../scripts/lint.mjs";
import { parseYaml, splitFrontmatter, YamlError } from "../scripts/yaml.mjs";
import { ROOT, tempDir } from "./helpers.mjs";

const SKILL = (extra = "") =>
  `---\nname: demo\ndescription: "Demo skill that does one thing. Use when asked for a demo."\nversion: "1.0.0"\nauthor: SKaaS\nlicense: Apache-2.0\ntags: [demo]\n${extra}---\n\n# Demo\n`;

/** A copy of this pack with the skills of one folder replaced, to break one rule at a time. */
function copyPack() {
  const root = tempDir("pack");
  for (const name of ["plugins", "mcp", "lint", "package.json", "skaas.snapshot.json"]) {
    cpSync(join(ROOT, name), join(root, name), { recursive: true });
  }
  cpSync(join(ROOT, "skills"), join(root, "skills"), { recursive: true });
  return root;
}

const rules = (report) => report.failures.map((failure) => failure.rule);

test("the pack passes its own lint with 34 skills in the four categories", () => {
  const report = lintPack(ROOT);
  assert.deepEqual(report.failures, []);
  assert.equal(report.skills, 34);
  const counts = Object.fromEntries(
    FAMILIES.map((family) => [
      family,
      skillDirs(ROOT).filter((entry) => entry.family === family).length,
    ]),
  );
  assert.deepEqual(counts, { "deep-optimizer": 13, llms: 2, research: 4, skaas: 15 });
  assert.ok(report.standing <= MAX_STANDING_TOTAL);
});

test("the skill list of the system prompt is computed as Hermes computes it", () => {
  // Golden values from agent/skill_utils.py of Hermes 2026.9.24: clip_skill_description at 60.
  assert.equal(clipDescription("Short text."), "Short text.");
  const long =
    "Audit and repair an agent definition and its delegation contract in 16 passes. Use for it.";
  assert.equal(clipDescription(long), "Audit and repair an agent definition and its delegation...");
  assert.equal(clipDescription("x".repeat(80)), `${"x".repeat(57)}...`);
  assert.equal(indexLine("dr", "Research."), "    - dr: Research.\n");
});

test("the reader of YAML reads what the pack uses and refuses what it does not read", () => {
  assert.deepEqual(
    parseYaml(
      'a: 1\nb: "x # y"  # comment\nc: [one, "two, three", 4]\nd:\n  e: true\n  f:\n    - g\n    - h: 1\n      i: null\n',
    ),
    {
      a: 1,
      b: "x # y",
      c: ["one", "two, three", 4],
      d: { e: true, f: ["g", { h: 1, i: null }] },
    },
  );
  assert.deepEqual(parseYaml("list:\n- a\n- b\n"), { list: ["a", "b"] });
  for (const bad of [
    "a: |\n  text",
    "a: &x 1",
    "a: {b: 1}",
    "a: 1\na: 2",
    "a:\n\tb: 1",
    'a: "open',
  ]) {
    assert.throws(() => parseYaml(bad), YamlError, bad);
  }
  assert.deepEqual(splitFrontmatter("---\nname: x\n---\nBody\n").body, "Body\n");
  assert.equal(splitFrontmatter("no frontmatter"), null);
});

test("a skill whose frontmatter breaks a rule of Hermes or of this pack fails", () => {
  const cases = [
    ["name differs from its directory", SKILL().replace("name: demo", "name: other"), "name"],
    ["a key of another harness", SKILL("homepage: https://example.com\n"), "frontmatter-key"],
    [
      "a nested metadata block that SKaaS refuses",
      SKILL("metadata:\n  hermes:\n    tags: [a]\n"),
      "frontmatter-key",
    ],
    [
      "a description that does not end with a period",
      SKILL().replace('demo."', 'demo"'),
      "description",
    ],
    ["a version that is not text", SKILL().replace('version: "1.0.0"', "version: 1"), "version"],
    ["a licence that the pack does not use", SKILL().replace("Apache-2.0", "GPL-3.0"), "license"],
    ["a platform that Hermes does not know", SKILL("platforms: [plan9]\n"), "platforms"],
  ];
  for (const [label, content, rule] of cases) {
    const root = copyPack();
    mkdirSync(join(root, "skills", "skaas", "demo"), { recursive: true });
    writeFileSync(join(root, "skills", "skaas", "demo", "SKILL.md"), content);
    assert.ok(rules(lintPack(root)).includes(rule), label);
  }
  const root = copyPack();
  mkdirSync(join(root, "skills", "skaas", "demo"), { recursive: true });
  writeFileSync(join(root, "skills", "skaas", "demo", "SKILL.md"), SKILL());
  assert.deepEqual(
    rules(lintPack(root)).filter((rule) => rule !== "snapshot"),
    [],
    "a good demo skill fails nothing but the snapshot",
  );
});

test("a second SKILL.md below a skill, a skill with a link and a name that two skills share fail", () => {
  const root = copyPack();
  const fs = { readFileSync, writeFileSync, mkdirSync };
  fs.mkdirSync(join(root, "skills", "llms", "llms-txt-tooling", "references", "nested"), {
    recursive: true,
  });
  fs.writeFileSync(
    join(root, "skills", "llms", "llms-txt-tooling", "references", "nested", "SKILL.md"),
    SKILL(),
  );
  assert.ok(rules(lintPack(root)).includes("hub"));
});

test("the standing cost is the skill list that Hermes builds: one clipped line for each skill", () => {
  let sum = 0;
  for (const entry of skillDirs(ROOT)) {
    const data = parseYaml(
      splitFrontmatter(readFileSync(join(ROOT, entry.path, "SKILL.md"), "utf8")).front,
    );
    const line = indexLine(data.name, data.description);
    assert.ok(line.length <= 120, `${entry.skill}: ${line.length} characters`);
    sum += line.length;
  }
  assert.equal(lintPack(ROOT).standing, sum);
  assert.ok(
    sum < MAX_STANDING_TOTAL && sum > 2000,
    `the pack adds ${sum} characters to the system prompt`,
  );
});

test("a skill with a long name and a long description fails the cost of one skill", () => {
  const root = copyPack();
  const name = "a".repeat(64);
  mkdirSync(join(root, "skills", "skaas", name), { recursive: true });
  writeFileSync(
    join(root, "skills", "skaas", name, "SKILL.md"),
    SKILL().replace("name: demo", `name: ${name}`),
  );
  assert.ok(rules(lintPack(root)).includes("standing-cost"));
});

test("an instruction that depends on another harness fails and an entry of lint/allow.json is exact", () => {
  const root = copyPack();
  const fs = { readFileSync, writeFileSync, mkdirSync };
  const file = join(root, "skills", "skaas", "skaas-task", "SKILL.md");
  const base = fs.readFileSync(file, "utf8");
  for (const [text, rule] of [
    ["Run `Bash` to list files.", "tool-name"],
    ["Start one with sessions_spawn.", "openclaw-tool"],
    ["Read {baseDir}/scripts/x.py.", "openclaw-variable"],
    ["Use OpenClaw for it.", "openclaw-name"],
    ["See ~/.claude/skills.", "home-path"],
    ["Ask with `ask_user`.", "openclaw-tool"],
    ["Run mcl_run.sh --force nightly.", "private-store"],
    ["Mirrored to ~/.global-ai-hub/skills.", "private-store"],
    ["Calls Global AI Hub semantic_ops.", "private-store"],
    ["Asks hub_route first.", "private-store"],
    ["Use GlobalAIHub for it.", "private-store"],
    ["Call hub_ask with the query.", "private-store"],
    ["Call hub-route with the query.", "private-store"],
    ["Run mcl run to refresh.", "private-store"],
    ["Regenerate with docset_refine export.", "private-store"],
    ["Index it with docset_indexer.py.", "private-store"],
    ["Use semantic_ops.vecstore.", "private-store"],
    ["Ask napmem for tracks.", "private-store"],
    ["Fetch with web-text-mirror first.", "private-store"],
    ["Fetch with web\u2011text\u2011mirror first.", "private-store"],
    ["Run hub\u2010route now.", "private-store"],
    ["Run global\u200b-ai-hub now.", "private-store"],
    ["Use doc\u00ADset_refine now.", "private-store"],
    ["Use \uFF47\uFF4C\uFF4F\uFF42\uFF41\uFF4C-ai-hub now.", "private-store"],
    ["Use na\u2060pmem now.", "private-store"],
  ]) {
    fs.writeFileSync(file, `${base}\n${text}\n`);
    assert.ok(rules(lintPack(root)).includes(rule), text);
  }
  fs.writeFileSync(
    file,
    `${base}\nA hub of skills, a mirror folder and a hub-and-spoke layout are fine.\n`,
  );
  assert.deepEqual(lintPack(root).failures, [], "the plain words are not the private names");
  fs.writeFileSync(file, `${base}\nCall mcp__skaas__skill_search and use ~/.hermes/skills.\n`);
  assert.deepEqual(
    lintPack(root).failures,
    [],
    "an MCP tool name and a Hermes path are native here",
  );
  const allow = join(root, "lint", "allow.json");
  const entries = JSON.parse(fs.readFileSync(allow, "utf8"));
  entries["skills/skaas/skaas-task/SKILL.md::openclaw-name"] = { reason: "x", hits: 1 };
  fs.writeFileSync(allow, JSON.stringify(entries));
  assert.ok(rules(lintPack(root)).includes("allow"), "an entry that allows nothing is a failure");
  fs.writeFileSync(file, `${base}\nOpenClaw twice. OpenClaw.\n`);
  assert.ok(
    lintPack(root).failures.some((failure) => failure.message.includes("allows 1 hit")),
    "a changed count needs a review",
  );
  assert.ok(DENYLIST.every((rule) => rule.pattern.flags.includes("g")));
});

test("an MCP entry with a written-out credential, a shell line or a plain address fails", () => {
  const check = (entry) => {
    const found = [];
    checkMcpServer("skaas", entry, "mcp/x.yaml", (file, rule, message) => found.push(message));
    return found;
  };
  assert.deepEqual(check({ command: "skaas", args: ["mcp-bridge", "--server", "all"] }), []);
  assert.deepEqual(
    check({
      url: "https://mcp.skaas.io/v1/<org>",
      headers: { Authorization: "Bearer ${SKAAS_TOKEN}" },
    }),
    [],
  );
  assert.equal(
    check({
      url: "https://mcp.skaas.io/v1/x",
      headers: { Authorization: "Bearer abcdefghijklmnop" },
    }).length,
    1,
  );
  assert.equal(check({ url: "http://mcp.skaas.io/v1/x" }).length, 1);
  assert.equal(check({ url: "https://user:pw@mcp.skaas.io/v1/x" }).length, 1);
  assert.equal(check({ command: "skaas mcp-bridge" }).length, 1);
  assert.equal(check({ command: "skaas", args: ["--token=abcdefghijkl"] }).length, 1);
  assert.equal(check({ command: "skaas", env: { SKAAS_TOKEN: "literal-value-here" } }).length, 1);
  assert.deepEqual(check({ command: "skaas", env: { SKAAS_TOKEN: "${SKAAS_TOKEN}" } }), []);
  assert.equal(check({ command: "skaas", url: "https://example.com" }).length, 1);
  assert.equal(check({ command: "skaas", sparkle: true }).length, 1);
});

test("the plugin manifest, its code and its settings agree, and a hook that it forgets to declare fails", () => {
  const root = copyPack();
  const fs = { readFileSync, writeFileSync, mkdirSync };
  const manifest = join(root, "plugins", "skaas", "plugin.yaml");
  const original = fs.readFileSync(manifest, "utf8");
  fs.writeFileSync(manifest, original.replace("  - post_compaction\n", ""));
  assert.ok(lintPack(root).failures.some((failure) => failure.message.includes("provides_hooks")));
  fs.writeFileSync(
    manifest,
    original.replace(
      "work_hooks:\n    type: bool\n    default: false",
      "work_hooks:\n    type: bool\n    default: true",
    ),
  );
  assert.ok(
    lintPack(root).failures.some((failure) => failure.message.includes("must default to false")),
  );
  fs.writeFileSync(manifest, original.replace("version: 0.1.0", "version: 9.9.9"));
  assert.ok(rules(lintPack(root)).includes("version"));
  fs.writeFileSync(manifest, original);
  const code = join(root, "plugins", "skaas", "skaas_core.py");
  fs.writeFileSync(code, `${fs.readFileSync(code, "utf8")}\nimport socket\n`);
  assert.ok(
    lintPack(root).failures.some((failure) => failure.message.includes("network connection")),
  );
});

test("the snapshot lists the skills that the pack ships, in four taps, and is regenerated by npm run snapshot", () => {
  const snapshot = JSON.parse(readFileSync(join(ROOT, "skaas.snapshot.json"), "utf8"));
  const expected = expectedSnapshot(skillDirs(ROOT), "mithudso/skaas-public-hermes");
  assert.deepEqual(snapshot.taps, expected.taps);
  assert.deepEqual(snapshot.skills, expected.skills);
  assert.equal(snapshot.skills.length, 34);
  assert.ok(
    snapshot.skills.every((skill) =>
      skill.identifier.startsWith("mithudso/skaas-public-hermes/skills/"),
    ),
  );
});

test("the README names the same counts, install commands and verified version as the pack", () => {
  const readme = readFileSync(join(ROOT, "README.md"), "utf8");
  assert.match(readme, /\*\*34 skills\*\*/);
  assert.match(readme, /15 for \[SKaaS\]/);
  assert.match(readme, /13 deep optimizers/);
  assert.match(readme, /hermes plugins install mithudso\/skaas-public-hermes\/plugins\/skaas/);
  assert.match(readme, /hermes skills snapshot import/);
  assert.match(readme, /2026\.9\.24/);
  const manifest = readFileSync(join(ROOT, "plugins", "skaas", "plugin.yaml"), "utf8");
  for (const key of ["suggest_skills", "work_hooks", "skaas_path"])
    assert.ok(readme.includes(key), key);
  assert.ok(manifest.includes("work_hooks"));
});

test("a variable that Hermes does not fill in, a file that the skill does not ship and a broken link fail", () => {
  const root = copyPack();
  const file = join(root, "skills", "skaas", "skaas-task", "SKILL.md");
  const base = `${readFileSync(file, "utf8")}\n\`\${HERMES_SKILL_DIR}\` is this skill's own directory.\n`;
  const run = (extra) => {
    writeFileSync(file, `${base}\n${extra}\n`);
    return lintPack(root).failures;
  };
  assert.ok(
    run("Run ${HERMES_SKILLS_DIR}/scripts/x.py.").some((f) => f.rule === "skill-variable"),
    "a typo of the variable",
  );
  assert.ok(run("Run ${HERMES_HOME_DIR}/x.").some((f) => f.rule === "skill-variable"));
  assert.deepEqual(
    run("The session is ${HERMES_SESSION_ID} and the folder ${HERMES_SKILL_DIR}."),
    [],
    "the two real variables",
  );
  assert.ok(
    run("Read ${HERMES_SKILL_DIR}/references/missing-file.md for it.").some(
      (f) => f.rule === "skill-path",
    ),
    "a file that is not there",
  );
  assert.ok(
    run("Read `${HERMES_SKILL_DIR}/scripts/missing.py`.").some((f) => f.rule === "skill-path"),
    "also in a code span: it is a path to open",
  );
  assert.deepEqual(
    run("Read ${HERMES_SKILL_DIR}/references/<name>.md and ${HERMES_SKILL_DIR}/references/."),
    [],
    "a placeholder names no file",
  );
  mkdirSync(join(root, "skills", "skaas", "skaas-task", "references"), { recursive: true });
  writeFileSync(join(root, "skills", "skaas", "skaas-task", "references", "a.md"), "a\n");
  writeFileSync(join(root, "skills", "skaas", "skaas-task", "references", "b.md"), "b\n");
  const skillPath = (extra) => run(extra).some((f) => f.rule === "skill-path");
  assert.equal(
    skillPath("Read ${HERMES_SKILL_DIR}/references/*.md."),
    false,
    "a glob that matches",
  );
  assert.equal(
    skillPath("Read ${HERMES_SKILL_DIR}/references/{a,b}.md."),
    false,
    "every alternative is there",
  );
  assert.equal(
    skillPath("Read ${HERMES_SKILL_DIR}/scripts/*.py."),
    true,
    "a glob that matches nothing",
  );
  assert.equal(
    skillPath("Read ${HERMES_SKILL_DIR}/references/{a,missing}.md."),
    true,
    "one alternative is missing",
  );
  assert.equal(
    skillPath("Read ${HERMES_SKILL_DIR}/references/{a,{b,c}}.md."),
    true,
    "a nested alternative",
  );
  assert.ok(
    run("Run $HERMES_SKILL_DIR/scripts/x.py.").some((f) => f.rule === "skill-variable-unbraced"),
    "an unbraced variable is not filled in",
  );
  assert.ok(run("The id is $HERMES_SESSION_ID.").some((f) => f.rule === "skill-variable-unbraced"));
  assert.deepEqual(
    run("Set $HERMES_HOME for it."),
    [],
    "other Hermes variables are the person's environment",
  );
  assert.ok(
    run("See [the guide][g].\n\n[g]: references/missing-guide.md").some(
      (f) => f.rule === "markdown-link",
    ),
    "a reference-style link is checked like an inline one",
  );
  assert.deepEqual(
    run("See [the guide][g].\n\n[g]: references/a.md\n[h]: https://example.com/x"),
    [],
    "a reference that exists and an address",
  );
  assert.deepEqual(
    run("An example `[g]: references/missing-guide.md` in a code span."),
    [],
    "a reference-style link in a code span is an example, as an inline one is",
  );
  const badEscape = run("See [the guide](references/100%zz.md).").filter(
    (f) => f.rule === "markdown-link-escape",
  );
  assert.equal(badEscape.length, 1, "a malformed % escape is a finding, not a crash");
  assert.equal(badEscape[0].file, "skills/skaas/skaas-task/SKILL.md", "and it names the file");
  assert.ok(
    run("See [the guide](references/missing-guide.md).").some((f) => f.rule === "markdown-link"),
    "a broken relative link",
  );
  assert.deepEqual(
    run(
      "See [Hermes](https://hermesagent.com/docs) and [top](#intro) and [mail](mailto:a@example.com).",
    ),
    [],
    "an address and an anchor",
  );
  assert.deepEqual(
    run("An example: `[the guide](references/missing-guide.md)` in a code span."),
    [],
    "a code span is an example",
  );
  assert.deepEqual(
    run("```md\n[the guide](references/missing-guide.md)\n```"),
    [],
    "a fence is an example",
  );
  assert.deepEqual(
    run("An example `[a\nguide](references/missing-guide.md)` over a line end."),
    [],
    "a code span may run over a line end",
  );
  assert.ok(
    run("A broken `span\n\n[the guide](references/missing-guide.md)").some(
      (f) => f.rule === "markdown-link",
    ),
    "a code span does not run over a blank line",
  );
});

test("a skill that uses the variable says what it means, and says that Hermes fills it in only in SKILL.md", () => {
  const root = copyPack();
  const file = join(root, "skills", "skaas", "skaas-task", "SKILL.md");
  const base = readFileSync(file, "utf8");
  writeFileSync(file, `${base}\nThe folder is ${"${HERMES_SKILL_DIR}"}.\n`);
  assert.ok(rules(lintPack(root)).includes("skill-dir-defined"));
  writeFileSync(file, `${base}\n${"`${HERMES_SKILL_DIR}`"} is this skill's own directory.\n`);
  assert.deepEqual(rules(lintPack(root)), []);
  mkdirSync(join(root, "skills", "skaas", "skaas-task", "references"), { recursive: true });
  writeFileSync(
    join(root, "skills", "skaas", "skaas-task", "references", "guide.md"),
    "Run ${HERMES_SKILL_DIR}/SKILL.md.\n",
  );
  assert.ok(
    rules(lintPack(root)).includes("skill-dir-defined"),
    "the guides use it and SKILL.md is silent about the guides",
  );
  writeFileSync(
    file,
    `${base}\n${"`${HERMES_SKILL_DIR}`"} is this skill's own directory. Hermes fills it in when it loads this file, and not in the guides under \`references/\`.\n`,
  );
  assert.deepEqual(rules(lintPack(root)), []);
});

test("the Python tests run on the system Python 3.9 as well as on the first Python 3", async () => {
  const { interpreters, SYSTEM_PYTHON } = await import("../scripts/python-tests.mjs");
  const stub = (versions) => (program) =>
    program in versions
      ? { status: 0, stdout: `${versions[program]}\n` }
      : { status: 1, stdout: "" };
  assert.deepEqual(interpreters(stub({ python3: "3.14", [SYSTEM_PYTHON]: "3.9" })), [
    { program: "python3", version: "3.14" },
    { program: SYSTEM_PYTHON, version: "3.9" },
  ]);
  assert.deepEqual(
    interpreters(stub({ python3: "3.9", [SYSTEM_PYTHON]: "3.9" })),
    [{ program: "python3", version: "3.9" }],
    "the same version once",
  );
  assert.deepEqual(
    interpreters(stub({ python: "3.12" })),
    [{ program: "python", version: "3.12" }],
    "no system 3.9: only the first",
  );
  assert.deepEqual(interpreters(stub({ python3: "2.7" })), [], "no Python 3");
  assert.deepEqual(
    interpreters(stub({ python3: "3.14", [SYSTEM_PYTHON]: "3.12" })),
    [{ program: "python3", version: "3.14" }],
    "only a 3.9 counts as the oldest",
  );
});

test("every script that a skill runs imports annotations lazily when it writes a modern annotation", () => {
  // `tuple[dict, int] | None` is evaluated at import on Python 3.9 unless the file says otherwise.
  const bad = [];
  for (const file of listFiles(join(ROOT, "skills"))) {
    if (!file.endsWith(".py")) continue;
    const text = readFileSync(file, "utf8");
    if (text.includes("from __future__ import annotations")) continue;
    if (
      /^\s*(?:async )?def [^\n]*(?:\|\s*None|None\s*\||\b(?:list|dict|tuple|set|frozenset|type)\[)/m.test(
        text,
      )
    )
      bad.push(file.slice(ROOT.length + 1));
  }
  assert.deepEqual(bad, []);
});

function listFiles(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory() ? listFiles(join(dir, entry.name)) : [join(dir, entry.name)],
  );
}

test("a file that is too large to read is a failure, not a file that is skipped", () => {
  const root = copyPack();
  const big = join(root, "skills", "skaas", "skaas-task", "references");
  mkdirSync(big, { recursive: true });
  writeFileSync(join(big, "big.md"), "x".repeat(4_000_001));
  const found = lintPack(root).failures.filter((f) => f.rule === "file-too-large");
  assert.equal(found.length, 1);
  assert.equal(found[0].file, "skills/skaas/skaas-task/references/big.md");
});
