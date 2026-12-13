import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { test } from "node:test";
import { ROOT } from "./helpers.mjs";

// Checks of the research family (skills/research) that no other test makes: the files that two
// skills share, the way a command is written, the evals, and what the scripts may import.

const RESEARCH = join(ROOT, "skills", "research");
const SKILLS = ["dr", "rabbithole", "cfe", "full-suite"];

/** Every file under a directory, as paths relative to it. */
function files(dir, base = dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? files(path, base) : [relative(base, path)];
  });
}

const text = (...parts) => readFileSync(join(RESEARCH, ...parts), "utf8");
const json = (...parts) => JSON.parse(text(...parts));

test("the research family is one folder of four skills, each a directory with a SKILL.md", () => {
  assert.deepEqual(readdirSync(RESEARCH).sort(), [...SKILLS].sort());
  for (const name of SKILLS) {
    assert.ok(text(name, "SKILL.md").startsWith(`---\nname: ${name}\n`), name);
    assert.match(
      text(name, "SKILL.md"),
      /^platforms: \[macos, linux\]$/m,
      `${name}: its scripts assume a POSIX shell`,
    );
  }
});

test("dr and rabbithole carry the same gate script and the same evidence contract, byte for byte", () => {
  // Each skill is served and installed alone, so each holds its own copy. A copy that drifts
  // would make two skills check claims by two different rules.
  for (const shared of ["scripts/dr_gate.py", "references/evidence-contract.md"]) {
    assert.equal(text("rabbithole", shared), text("dr", shared), shared);
  }
});

test("dr, rabbithole and full-suite carry the same page script, byte for byte", () => {
  // The script saves a page in the document that dr_gate.py pins. Each skill is installed alone.
  for (const [skill, shared] of [
    ["rabbithole", "scripts/hermes_page.py"],
    ["full-suite", "scripts/hermes_page.py"],
  ]) {
    assert.equal(text(skill, shared), text("dr", "scripts/hermes_page.py"), `${skill}/${shared}`);
  }
});

test("a command template puts an address, a name or a query in single quotes", () => {
  // The values come from search results and pages. A shell reads them before any program does:
  // `;`, `&`, `|`, `$(...)` and backticks run commands, even inside double quotes.
  const OPTION =
    /--(?:url|concept|concepts|topic|query|reviewer|note|stop-reason|title|file|holder|hub|waive-floor|prose-reviewed|no-prose|skill|summary|match)[ =](?!')/;
  const COMMAND = /dr_gate\.py|cvs_check\.py|llms_probe\.py/;
  const bad = [];
  for (const name of SKILLS) {
    for (const file of files(join(RESEARCH, name)).filter((path) => path.endsWith(".md"))) {
      text(name, file)
        .split("\n")
        .forEach((line, index) => {
          if (COMMAND.test(line) && OPTION.test(line)) bad.push(`${name}/${file}:${index + 1}`);
        });
    }
  }
  assert.deepEqual(bad, []);
  const contract = text("dr", "references", "evidence-contract.md");
  assert.ok(contract.includes("## Shell safety"));
  assert.ok(contract.includes("`%27`"));
});

test("the guides that the research skills hand work to single-quote their flag values too", () => {
  // full-suite sends the agent into these guides, so a template there is a template of the family.
  const GUIDES = join(ROOT, "skills", "llms", "llms-txt-tooling", "references");
  const OPTION = /--(?:concept|summary|match|topic|query)[ =]"/;
  const bad = [];
  for (const file of files(GUIDES).filter((path) => path.endsWith(".md"))) {
    readFileSync(join(GUIDES, file), "utf8")
      .split("\n")
      .forEach((line, index) => {
        if (OPTION.test(line)) bad.push(`${file}:${index + 1}`);
      });
  }
  assert.deepEqual(bad, []);
});

test("the two scripts that guess the registrable domain of an address use the same lists", () => {
  // dr_gate.py counts independent origins and llms_probe.py picks the hosts to probe. A list that
  // drifts would make one of them see two origins where the other sees one.
  const lists = (...script) => {
    const source = text(...script);
    return Object.fromEntries(
      ["MULTIPART_SUFFIXES", "SHARED_HOSTS"].map((name) => {
        const block = new RegExp(`${name} = \\{([^}]*)\\}`).exec(source);
        assert.ok(block, `${name} in ${script.join("/")}`);
        return [name, [...block[1].matchAll(/"([^"]+)"/g)].map((match) => match[1]).sort()];
      }),
    );
  };
  assert.deepEqual(
    lists("dr", "scripts", "dr_gate.py"),
    lists("full-suite", "scripts", "llms_probe.py"),
  );
});

test("every research skill states the shell rule or points to it", () => {
  for (const name of SKILLS) {
    const all = files(join(RESEARCH, name))
      .filter((path) => path.endsWith(".md"))
      .map((path) => text(name, path))
      .join("\n");
    assert.match(all, /Shell safety|single quotes/, name);
  }
});

test("the scripts use the standard library only and neither reach the network nor run programs", () => {
  // The README and SECURITY.md say so. This is the check behind the sentence.
  const FORBIDDEN =
    /^\s*(?:import|from)\s+(?:socket|ssl|urllib\.request|urllib3|http\.client|http\.server|requests|aiohttp|httpx|subprocess|ftplib|smtplib|telnetlib|ctypes|pty)\b|\bos\.(?:system|popen|exec\w*|spawn\w*)\(|\b(?:eval|exec)\(|__import__\(/m;
  const scripts = SKILLS.flatMap((name) =>
    files(join(RESEARCH, name))
      .filter((path) => /^scripts\/[^/]+\.py$/.test(path) && !/(^|\/)test_/.test(path))
      .map((path) => `${name}/${path}`),
  );
  assert.deepEqual(scripts.sort(), [
    "cfe/scripts/cvs_check.py",
    "dr/scripts/dr_gate.py",
    "dr/scripts/hermes_page.py",
    "full-suite/scripts/hermes_page.py",
    "full-suite/scripts/llms_probe.py",
    "rabbithole/scripts/dr_gate.py",
    "rabbithole/scripts/hermes_page.py",
  ]);
  for (const script of scripts) {
    assert.doesNotMatch(readFileSync(join(RESEARCH, script), "utf8"), FORBIDDEN, script);
  }
});

test("every page of the research family is saved by hermes_page.py inside execute_code, never typed or piped", () => {
  // The default way to pin a page in the OpenClaw pack pipes a fetch into the gate. Hermes has no
  // such command: a page that a model copies into a file by hand is not the page.
  for (const name of SKILLS) {
    const all = files(join(RESEARCH, name))
      .filter((path) => path.endsWith(".md") || path.endsWith(".json"))
      .map((path) => text(name, path))
      .join("\n");
    assert.doesNotMatch(all, /--fetch -|infer web (?:fetch|search)/, name);
  }
  const method = text("dr", "SKILL.md");
  assert.match(method, /hermes_page import save_listed/);
  assert.match(method, /source add research\/<slug> --fetch 'research\/<slug>\/fetch\//);
});

test("every research skill ships trigger and behavior evals in the shape of the other skills", () => {
  for (const name of SKILLS) {
    const triggers = json(name, "evals", "trigger-eval.json");
    assert.ok(Array.isArray(triggers) && triggers.length >= 10, `${name}: at least ten queries`);
    for (const entry of triggers) {
      assert.equal(typeof entry.query, "string", name);
      assert.equal(typeof entry.should_trigger, "boolean", name);
    }
    assert.ok(triggers.filter((entry) => entry.should_trigger).length >= 3, `${name}: positives`);
    assert.ok(triggers.filter((entry) => !entry.should_trigger).length >= 3, `${name}: negatives`);
    assert.equal(new Set(triggers.map((entry) => entry.query)).size, triggers.length, name);

    const evals = json(name, "evals", "evals.json");
    assert.equal(evals.skill_name, name);
    assert.match(evals.version, /^\d+\.\d+\.\d+$/);
    assert.equal(evals.version, /^version: "([^"]+)"/m.exec(text(name, "SKILL.md"))[1], name);
    assert.ok(evals.evals.length >= 5, `${name}: at least five behavior evals`);
    const ids = evals.evals.map((entry) => entry.id);
    assert.deepEqual(
      ids,
      [...ids.keys()].map((index) => index + 1),
      `${name}: ids count up`,
    );
    for (const entry of evals.evals) {
      for (const field of ["name", "prompt", "expected_output"]) {
        assert.equal(typeof entry[field], "string", `${name} ${entry.id} ${field}`);
      }
      assert.ok(Array.isArray(entry.assertions) && entry.assertions.length > 0, name);
      for (const assertion of entry.assertions) {
        assert.ok(["content", "structural", "negative", "deterministic"].includes(assertion.type));
        assert.equal(typeof assertion.check, "string");
      }
    }
  }
});

test("the full-suite skill replaces the old guide of the llms hub, and the hub no longer routes to a file that is gone", () => {
  const hub = readFileSync(join(ROOT, "skills", "llms", "llms-txt-tooling", "SKILL.md"), "utf8");
  const guides = new Set(
    readdirSync(join(ROOT, "skills", "llms", "llms-txt-tooling", "references")),
  );
  assert.ok(!guides.has("full-suite.md"));
  assert.ok(!hub.includes("references/full-suite.md"));
  for (const [, reference] of hub.matchAll(/`references\/([A-Za-z0-9._/-]+\.md)`/g)) {
    assert.ok(
      statSync(join(ROOT, "skills", "llms", "llms-txt-tooling", "references", reference), {
        throwIfNoEntry: false,
      }),
      `the hub routes to ${reference}`,
    );
  }
});
