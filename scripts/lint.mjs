#!/usr/bin/env node
// Checks that the skills, the plugin and the MCP entries of this pack are Hermes-optimized. It
// measures three things:
//
//   1. Native format: every SKILL.md has the frontmatter that Hermes reads, the skills sit where a
//      Hermes tap and a Hermes skills folder find them (skills/<category>/<skill>/SKILL.md), the
//      plugin manifest declares what the plugin registers, and the MCP entries are `mcp_servers`
//      entries without a credential. The formats are the ones of https://hermesagent.com/docs.
//   2. No foreign dependency: no instruction depends on a tool, path or variable that only
//      another agent harness has.
//   3. Small standing cost: Hermes puts the name and the first 60 characters of the description of
//      each skill into the system prompt, so the lint computes that list as Hermes does and holds
//      it under a limit.
//
// Usage: node scripts/lint.mjs [--root <dir>] [--json]
// Exit code 0 when nothing fails, 1 when a check fails, 2 on a usage error or a crash.
import { existsSync, lstatSync, readdirSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";
import {
  isMainModule,
  lineIndex,
  listTree,
  normalizeText,
  printable,
  readJsonObject,
  USER_PATH,
} from "./lib.mjs";
import { parseYaml, splitFrontmatter, YamlError } from "./yaml.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const USAGE =
  "Usage: node scripts/lint.mjs [--root <dir>] [--json]\n" +
  "Checks the skills, the plugin and the MCP entries of a Hermes pack.\n" +
  "Exit code 0: nothing fails. 1: a check fails. 2: a usage error or a crash.\n";

/** The categories of the pack: the folders under `skills/`. Hermes shows them as skill categories. */
export const FAMILIES = ["deep-optimizer", "llms", "research", "skaas"];
/** Frontmatter keys that this pack writes. Hermes also reads `platforms`, `tags` and the rest of them. */
export const SKILL_KEYS = [
  "name",
  "description",
  "version",
  "author",
  "license",
  "platforms",
  "tags",
];
/** The keys that every skill of this pack has. */
export const REQUIRED_KEYS = ["name", "description", "version", "author", "license", "tags"];
/** Hermes accepts these values of `platforms`. */
export const PLATFORMS = ["macos", "linux", "windows"];
/** The licences that the skills of this pack carry. */
export const LICENSES = ["Apache-2.0", "MIT"];
/** Hermes caps a name at 64 characters; `skill_manage` accepts `^[a-z0-9][a-z0-9._-]*$`. */
export const MAX_NAME = 64;
/** Hermes accepts a description of at most 1024 characters. This pack keeps it under 300. */
export const MAX_DESCRIPTION = 300;
/** Hermes shows this many characters of a description in the skill list of the system prompt. */
export const INDEX_DESCRIPTION_CHARS = 60;
/** The most characters one skill may add to the system prompt: `    - name: description\n`. */
export const MAX_STANDING_PER_SKILL = 120;
/** The most characters the whole pack may add to the system prompt. */
export const MAX_STANDING_TOTAL = 3500;
/** The hooks that Hermes calls on a plugin and that this plugin may register. */
export const KNOWN_HOOKS = [
  "pre_llm_call",
  "post_llm_call",
  "on_session_start",
  "on_session_end",
  "on_session_finalize",
  "on_session_reset",
  "post_compaction",
  "pre_tool_call",
  "post_tool_call",
];

/**
 * Hermes cuts a description to the width of the skill list at a word boundary and adds "...".
 * This is the rule of `clip_skill_description` in Hermes (agent/skill_utils.py).
 *
 * @param {string} description
 * @param {number} [limit]
 */
export function clipDescription(description, limit = INDEX_DESCRIPTION_CHARS) {
  if ([...description].length <= limit) return description;
  const chars = [...description];
  const head = chars.slice(0, limit - 2).join("");
  const boundary = /\s\S*$/.exec(head);
  if (boundary === null || boundary.index === 0) return `${chars.slice(0, limit - 3).join("")}...`;
  return `${head.slice(0, boundary.index).replace(/[\s.,;:\-–—(/]+$/, "")}...`;
}

/** The line that Hermes writes into the skill list for one skill. */
export function indexLine(name, description) {
  return `    - ${name}: ${clipDescription(description)}\n`;
}

/** Tool names of another harness that are also words: they count in code marks or before "tool". */
const WORD_TOOLS = "Read|Edit|Write|Bash|Glob|Grep|Agent|Task|Skill";
/** Tool names of another harness that are no words: they count wherever they stand. */
const NAMED_TOOLS =
  "TodoWrite|TaskCreate|TaskUpdate|TaskList|AskUserQuestion|WebFetch|WebSearch|NotebookEdit|MultiEdit|ExitPlanMode|EnterPlanMode|ToolSearch";
const ALIASES = "pdo|cdo|sko|ado|deo|dqo|deso|dso|ldo|lca|ph|phe|ce|dmqo|taa";

/**
 * Text that makes an instruction depend on another harness. Each rule names what to write instead.
 * A file that must quote one of these as its subject (a skill that audits another harness's files,
 * the reference of a command that lists agents) is listed in lint/allow.json with its reason.
 * The instruction files of a project (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`) are not counted: any
 * agent reads them, and several skills of this pack are about them.
 */
export const DENYLIST = [
  {
    id: "tool-name",
    pattern: new RegExp(`\`(?:${WORD_TOOLS})\`|\\b(?:${NAMED_TOOLS})\\b`, "g"),
    fix: "use the Hermes tool (`terminal`, `read_file`, `write_file`, `patch`, `search_files`, `web_search`, `web_extract`, `delegate_task`, `clarify`, `execute_code`, `skill_view`) or plain words",
  },
  {
    id: "tool-phrase",
    pattern: new RegExp(`\\b(?:${WORD_TOOLS}) tool\\b`, "g"),
    fix: "name the Hermes tool or describe the action",
  },
  {
    id: "tool-call",
    pattern: /\b(?:Bash|Skill)\((?=\S)/g,
    fix: "Hermes has no such rule or call: name the command, or the skill, in words",
  },
  {
    id: "openclaw-tool",
    pattern:
      /\b(?:sessions_spawn|sessions_yield|sessions_send)\b|`ask_user`|`web_fetch`|`exec`|\bskaas__[a-z]/g,
    fix: "use the Hermes tool: `delegate_task`, `clarify`, `web_extract`, `terminal`; an MCP tool is `mcp__<server>__<tool>`",
  },
  {
    id: "openclaw-name",
    pattern: /\bopenclaw\b/gi,
    fix: "this pack is for Hermes: name Hermes, or say it in general words",
  },
  { id: "openclaw-variable", pattern: /\{baseDir\}/g, fix: "use `${HERMES_SKILL_DIR}`" },
  {
    id: "home-path",
    pattern: /(?:~|\$HOME|\$\{HOME\})\/\.(?:claude|codex|gemini|cursor|openclaw)\b/g,
    fix: "use `${HERMES_SKILL_DIR}` for the skill's own files, or the Hermes path (`~/.hermes`)",
  },
  {
    id: "project-path",
    pattern:
      /(?<![\w.-])(?<!(?:~|\$HOME|\$\{HOME\})\/)\.(?:claude|codex|cursor|gemini|openclaw)\/(?=[\w.*`'")\s]|$)/gm,
    fix: "Hermes reads a project's `.hermes/skills/` and `.agents/skills/`: name those or say it in general words",
  },
  {
    id: "harness-file",
    pattern:
      /\.claude-plugin\/|(?<![\w/-])\.mcp\.json\b|\bclaude mcp\b|(?<![\w/-])\.cursorrules\b|\bopenclaw\.plugin\.json\b/g,
    fix: "Hermes keeps MCP servers in `mcp_servers` of `config.yaml` (`hermes mcp add`) and a plugin's manifest in `plugin.yaml`",
  },
  {
    id: "harness-variable",
    pattern: /\b(?:CLAUDE|CODEX|CURSOR|GEMINI|OPENCLAW)_[A-Z][A-Z0-9_]*\b|\$\{?PLUGIN_ROOT\b/g,
    fix: "use `${HERMES_SKILL_DIR}`; a hook reads the environment that Hermes gives it",
  },
  {
    id: "harness-key",
    pattern: /\b(?:allowed-tools|argument-hint|subagent_type)\b/g,
    fix: "Hermes has no such key: describe the delegation in words",
  },
  {
    id: "alias",
    pattern: new RegExp(`(?<![\\w/.:-])/(?:${ALIASES})(?![\\w/-]|\\.\\w)`, "g"),
    fix: "Hermes' command is the skill's own name, such as `/prompt-deep-optimizer`",
  },
  {
    id: "user-path",
    pattern: new RegExp(USER_PATH.source, `${USER_PATH.flags}g`),
    fix: "no path of one person's machine: use `${HERMES_SKILL_DIR}`, `~` or a placeholder",
  },
  {
    id: "private-store",
    pattern:
      /\bglobal[-_ ]?ai[-_ ]?hub\b|\bmcl[-_ ]run(?:\.sh)?\b|\bhub[-_](?:route|ask)\b|\bdocset[-_](?:refine|indexer)\b|\bsemantic[-_]ops\b|\bnapmem\b|\bweb[-_]text[-_]mirror\b|\bmemory[-_]central\b/gi,
    message: "names a private tool of the person who wrote the source skill, which no reader has",
    fix: "say it in general words, or drop the passage",
    folded: true,
  },
];

const INVISIBLE =
  // biome-ignore lint/suspicious/noMisleadingCharacterClass: the class lists invisible and combining characters on purpose, to remove them
  /[\u00AD\u034F\u061C\u115F\u1160\u17B4\u17B5\u180B-\u180F\u200B-\u200F\u202A-\u202E\u2060-\u206F\u3164\uFE00-\uFE0F\uFEFF\uFFA0]/gu;

/**
 * The text as a person would read it, for the rules that look for a name: compatibility forms folded
 * (NFKC: full-width letters, ligatures), invisible characters removed, and every kind of hyphen turned
 * into `-`. Line ends stay where they were, so a line number of the folded text is the file's.
 *
 * @param {string} text
 * @returns {string}
 */
export function foldForNames(text) {
  return text
    .normalize("NFKC")
    .replace(INVISIBLE, "")
    .replace(/[\u2010-\u2015\u2212\uFE58\uFE63\uFF0D]/gu, "-");
}

/** A failure names at most this many lines of a file. */
const MAX_LINES_NAMED = 8;
/** A file larger than this is not read as text. */
const MAX_TEXT_BYTES = 4_000_000;

/** @typedef {{ file: string, rule: string, message: string, lines?: number[] }} Failure */

const exists = (path) => existsSync(path);
const isDir = (path) => exists(path) && lstatSync(path).isDirectory();
const read = (path) => readFileSync(path, "utf8");

/** The files under a directory as paths relative to the root, without links. */
function filesUnder(root, dir) {
  return listTree(join(root, dir)).files.map((path) => `${dir}/${path}`);
}

/** The skill directories of the pack: `skills/<family>/<skill>`. */
export function skillDirs(root) {
  const base = join(root, "skills");
  if (!isDir(base)) return [];
  const found = [];
  for (const family of readdirSync(base).sort()) {
    if (!isDir(join(base, family))) continue;
    for (const skill of readdirSync(join(base, family)).sort()) {
      if (isDir(join(base, family, skill)))
        found.push({ family, skill, path: `skills/${family}/${skill}` });
    }
  }
  return found;
}

/** Checks the frontmatter of one SKILL.md. Returns the parsed data, or null when it cannot be read. */
export function checkSkillFile(root, entry, fail) {
  const file = `${entry.path}/SKILL.md`;
  const full = join(root, file);
  if (!exists(full)) {
    fail(file, "skill-file", `${entry.path} has no SKILL.md`);
    return null;
  }
  const parts = splitFrontmatter(read(full));
  if (parts === null) {
    fail(file, "frontmatter", "the file does not start with a frontmatter block between --- lines");
    return null;
  }
  let data;
  try {
    data = parseYaml(parts.front);
  } catch (error) {
    fail(
      file,
      "frontmatter",
      error instanceof YamlError
        ? `the frontmatter does not parse: ${error.message}`
        : String(error),
    );
    return null;
  }
  if (data === null || typeof data !== "object" || Array.isArray(data)) {
    fail(file, "frontmatter", "the frontmatter is not a mapping");
    return null;
  }
  for (const key of Object.keys(data)) {
    if (!SKILL_KEYS.includes(key))
      fail(
        file,
        "frontmatter-key",
        `the key "${key}" is not one that this pack writes (${SKILL_KEYS.join(", ")}); a key of another harness does nothing in Hermes`,
      );
  }
  for (const key of REQUIRED_KEYS)
    if (!(key in data)) fail(file, "frontmatter-key", `the key "${key}" is missing`);
  const text = (key) => (typeof data[key] === "string" ? data[key] : undefined);
  const name = text("name");
  if (name !== undefined) {
    if (name !== entry.skill)
      fail(file, "name", `the name "${name}" differs from the directory "${entry.skill}"`);
    if (name.length > MAX_NAME || !/^[a-z0-9][a-z0-9._-]*$/.test(name))
      fail(
        file,
        "name",
        `the name "${name}" must match ^[a-z0-9][a-z0-9._-]*$ and have at most ${MAX_NAME} characters`,
      );
  } else if ("name" in data) fail(file, "name", "the name is not text");
  const description = text("description");
  if (description !== undefined) {
    if ([...description].length > MAX_DESCRIPTION)
      fail(
        file,
        "description",
        `the description has ${[...description].length} characters; the limit of this pack is ${MAX_DESCRIPTION}`,
      );
    if (!description.trimEnd().endsWith("."))
      fail(file, "description", "the description must end with a period");
    if (/\r|\n/.test(description))
      fail(file, "description", "the description must stay on one line");
    if (
      /\b(?:powerful|comprehensive|seamless|revolutionary|cutting-edge|state-of-the-art)\b/i.test(
        description,
      )
    )
      fail(file, "description", "the description holds a marketing word");
    if (name !== undefined) {
      const line = indexLine(name, description);
      if (line.length > MAX_STANDING_PER_SKILL)
        fail(
          file,
          "standing-cost",
          `the skill adds ${line.length} characters to the system prompt; the limit is ${MAX_STANDING_PER_SKILL}`,
        );
    }
  } else if ("description" in data) fail(file, "description", "the description is not text");
  const version = text("version");
  if (version !== undefined && !/^\d+\.\d+\.\d+$/.test(version))
    fail(file, "version", `the version "${version}" is not MAJOR.MINOR.PATCH`);
  if ("version" in data && version === undefined)
    fail(file, "version", 'the version must be quoted text, as in version: "1.0.0"');
  const license = text("license");
  if (license !== undefined) {
    if (!LICENSES.includes(license))
      fail(file, "license", `the licence "${license}" is not one of ${LICENSES.join(", ")}`);
    const licenseFile = join(root, entry.path, "LICENSE");
    const expected =
      exists(licenseFile) && read(licenseFile).trimStart().startsWith("MIT License")
        ? "MIT"
        : "Apache-2.0";
    if (license !== expected)
      fail(
        file,
        "license",
        `the licence "${license}" differs from the LICENSE file of the skill (${expected})`,
      );
  }
  if (data.platforms !== undefined) {
    const list = data.platforms;
    if (
      !Array.isArray(list) ||
      list.length === 0 ||
      list.some((item) => !PLATFORMS.includes(String(item)))
    )
      fail(file, "platforms", `platforms must be a list of ${PLATFORMS.join(", ")}`);
  }
  const scripts = join(root, entry.path, "scripts");
  const hasScripts = isDir(scripts) && readdirSync(scripts).length > 0;
  if (hasScripts && !(Array.isArray(data.platforms) && !data.platforms.includes("windows"))) {
    fail(
      file,
      "platforms",
      "a skill with helper scripts says platforms: [macos, linux]: the scripts assume a POSIX shell and were not run on Windows",
    );
  }
  if (
    data.tags !== undefined &&
    (!Array.isArray(data.tags) ||
      data.tags.length === 0 ||
      data.tags.some((tag) => typeof tag !== "string" || tag === ""))
  )
    fail(file, "tags", "tags must be a list of text");
  return { data, body: parts.body, file };
}

/** The file names that no skill may hold: a second SKILL.md makes a hub a pile of skills. */
function checkSkillTree(root, entries, fail) {
  const base = join(root, "skills");
  if (!isDir(base)) {
    fail("skills", "layout", "there is no skills/ folder");
    return;
  }
  for (const name of readdirSync(base)) {
    if (name === ".DS_Store") continue; // a file of the desktop, ignored by git
    if (!isDir(join(base, name)))
      fail(`skills/${name}`, "layout", "skills/ holds only the category folders");
    else if (!FAMILIES.includes(name))
      fail(
        `skills/${name}`,
        "layout",
        `"${name}" is not a category of this pack (${FAMILIES.join(", ")})`,
      );
  }
  for (const entry of entries) {
    for (const file of listTree(join(root, entry.path)).files) {
      if (/(^|\/)skill\.md$/i.test(file) && file !== "SKILL.md")
        fail(
          `${entry.path}/${file}`,
          "hub",
          "a hub is one skill: put a guide under references/ as a plain file, never a second SKILL.md",
        );
    }
  }
  for (const link of listTree(base).links)
    fail(
      `skills/${link}`,
      "layout",
      "a link inside skills/ is not followed by a tap: use a real file",
    );
  const names = new Map();
  for (const entry of entries) {
    if (names.has(entry.skill))
      fail(
        entry.path,
        "name",
        `the name "${entry.skill}" is also the name of ${names.get(entry.skill)}: Hermes cannot tell the two apart`,
      );
    names.set(entry.skill, entry.path);
  }
}

/** Reads lint/allow.json: `<file>::<rule>` entries with a reason and the number of hits that they cover. */
function readAllow(root) {
  const file = join(root, "lint", "allow.json");
  if (!exists(file)) return {};
  const { value, error } = readJsonObject(file);
  if (error !== null) throw new Error(`lint/allow.json: ${error}`);
  return value ?? {};
}

/** The text files of the skills and their lines that match a rule of the denylist. */
function checkForeign(root, fail, allow, used) {
  for (const path of filesUnder(root, "skills")) {
    const full = join(root, path);
    let text;
    try {
      if (lstatSync(full).size > MAX_TEXT_BYTES) {
        fail(
          path,
          "file-too-large",
          `is larger than ${MAX_TEXT_BYTES} bytes, so the lint cannot read it: split it, or leave it out of the skill`,
          [],
        );
        continue;
      }
      text = normalizeText(read(full));
    } catch {
      continue;
    }
    if (text.includes("\u0000")) continue;
    const index = lineIndex(text);
    const folded = foldForNames(text);
    const foldedIndex = lineIndex(folded);
    const instructionFile = /(^|\/)(?:AGENTS|CLAUDE|GEMINI)\.md$/.test(path);
    for (const rule of DENYLIST) {
      if (instructionFile && rule.id !== "user-path" && rule.id !== "private-store") continue;
      const lines = [];
      const [source, at] = rule.folded === true ? [folded, foldedIndex] : [text, index];
      for (const match of source.matchAll(rule.pattern)) lines.push(at(match.index));
      if (lines.length === 0) continue;
      const key = `${path}::${rule.id}`;
      const entry = allow[key];
      if (entry !== undefined) {
        used.add(key);
        if (entry.hits === lines.length) continue;
        fail(
          path,
          rule.id,
          `lint/allow.json allows ${entry.hits} hit(s) of this rule here and the file has ${lines.length}: a change of the text needs a review of the entry`,
          lines,
        );
        continue;
      }
      fail(
        path,
        rule.id,
        rule.message === undefined
          ? `depends on another harness; ${rule.fix}`
          : `${rule.message}; ${rule.fix}`,
        lines,
      );
    }
  }
}

/** The variables that Hermes fills in when it loads a skill (agent/skill_preprocessing.py). */
const SKILL_VARIABLES = ["HERMES_SKILL_DIR", "HERMES_SESSION_ID"];

/**
 * Text without its fenced blocks and its code spans, with the line structure kept. A code span may
 * run over a line end, but not over a blank line.
 */
export function withoutCode(text) {
  const lines = [];
  let fence = null;
  for (const line of text.split("\n")) {
    const open = /^\s*(`{3,}|~{3,})/.exec(line);
    if (fence !== null) {
      if (open !== null && open[1][0] === fence[0] && open[1].length >= fence.length) fence = null;
      lines.push("");
    } else if (open !== null) {
      fence = open[1];
      lines.push("");
    } else lines.push(line);
  }
  return lines
    .join("\n")
    .replace(/(`+)(?:(?!\n[ \t]*\n)[\s\S])*?\1/g, (code) => code.replace(/[^\n]/g, " "));
}

/** `a/{b,c}/d` as the list of paths that it stands for. Nested braces are expanded too. */
export function expandBraces(path) {
  const open = path.indexOf("{");
  if (open === -1) return [path];
  let depth = 0;
  let close = -1;
  for (let i = open; i < path.length; i += 1) {
    if (path[i] === "{") depth += 1;
    else if (path[i] === "}") {
      depth -= 1;
      if (depth === 0) {
        close = i;
        break;
      }
    }
  }
  if (close === -1) return [path];
  const parts = [];
  let level = 0;
  let from = open + 1;
  for (let i = open + 1; i < close; i += 1) {
    if (path[i] === "{") level += 1;
    else if (path[i] === "}") level -= 1;
    else if (path[i] === "," && level === 0) {
      parts.push(path.slice(from, i));
      from = i + 1;
    }
  }
  parts.push(path.slice(from, close));
  return parts.flatMap((part) => expandBraces(path.slice(0, open) + part + path.slice(close + 1)));
}

/** True when some file or folder below `base` matches the path, which may hold `*` in a segment. */
function globExists(base, segments) {
  if (segments.length === 0) return true;
  const [head, ...rest] = segments;
  if (!head.includes("*")) return globExists(join(base, head), rest) && exists(join(base, head));
  const pattern = new RegExp(
    `^${head.replace(/[.+?^$()|[\]\\]/g, "\\$&").replace(/\*/g, "[^/]*")}$`,
  );
  let names;
  try {
    names = readdirSync(base);
  } catch {
    return false;
  }
  return names.some((name) => pattern.test(name) && globExists(join(base, name), rest));
}

/** Whether a path below `${HERMES_SKILL_DIR}` names something the skill ships. `{a,b}` and `*` are expanded. */
export function skillPathExists(skillRoot, target) {
  return expandBraces(target).every((one) =>
    globExists(
      skillRoot,
      one.split("/").filter((segment) => segment !== ""),
    ),
  );
}

/**
 * The checks of what a skill points at: the variables that Hermes fills in, the files that
 * `${HERMES_SKILL_DIR}/...` names, and the relative links of Markdown. A path with a placeholder
 * in it (`<name>`, `*`, `{a,b}`, `$`) names no file. A link inside a code span or fence is an example.
 */
function checkReferences(root, fail, allow, used) {
  for (const path of filesUnder(root, "skills")) {
    if (!/\.(?:md|json|jsonl|py|txt)$/.test(path) || /(^|\/)CHANGELOG\.md$/.test(path)) continue;
    const skillDir = path.split("/").slice(0, 3).join("/");
    const full = join(root, path);
    if (lstatSync(full).size > MAX_TEXT_BYTES) continue;
    const text = normalizeText(read(full));
    const index = lineIndex(text);
    const found = {
      "skill-variable": [],
      "skill-variable-unbraced": [],
      "skill-path": [],
      "markdown-link": [],
      "markdown-link-escape": [],
    };
    for (const match of text.matchAll(/\$\{(HERMES_[A-Za-z0-9_]*)\}/g)) {
      if (!SKILL_VARIABLES.includes(match[1])) found["skill-variable"].push(index(match.index));
    }
    // Hermes fills in only the braced form. `$HERMES_SKILL_DIR/x` reaches the model as it is written.
    for (const match of text.matchAll(/\$HERMES_(?:SKILL_DIR|SESSION_ID)\b/g)) {
      found["skill-variable-unbraced"].push(index(match.index));
    }
    for (const match of text.matchAll(/\$\{HERMES_SKILL_DIR\}\/([A-Za-z0-9_./*{},-]+)/g)) {
      const target = match[1].replace(/[.,;:)]+$/, "");
      if (target === "" || target.endsWith("/")) continue;
      if (!skillPathExists(join(root, skillDir), target))
        found["skill-path"].push(index(match.index));
    }
    if (path.endsWith(".md")) {
      // A link in a fenced block or a code span is an example: it is not checked, in either style.
      const prose = withoutCode(text);
      const proseIndex = lineIndex(prose);
      const checkTarget = (raw, at) => {
        const target = raw.split("#")[0].split("?")[0];
        if (
          target === "" ||
          /^[a-z][a-z0-9+.-]*:/i.test(target) ||
          target.startsWith("/") ||
          /[<>*{}$]/.test(target)
        )
          return;
        let decoded;
        try {
          decoded = decodeURIComponent(target);
        } catch {
          found["markdown-link-escape"].push(proseIndex(at));
          return;
        }
        if (!exists(join(root, dirname(path), decoded)))
          found["markdown-link"].push(proseIndex(at));
      };
      for (const match of prose.matchAll(/(?<!!)\[[^\]\n]*\]\(<?([^)\s>]+)>?(?:\s+"[^"]*")?\)/g)) {
        checkTarget(match[1], match.index);
      }
      for (const match of prose.matchAll(/^ {0,3}\[[^\]\n]+\]:[ \t]*<?([^\s>]+)>?/gm)) {
        checkTarget(match[1], match.index);
      }
    }
    const messages = {
      "skill-variable":
        "names a variable that Hermes does not fill in (it fills in HERMES_SKILL_DIR and HERMES_SESSION_ID)",
      "skill-variable-unbraced":
        "writes $HERMES_SKILL_DIR or $HERMES_SESSION_ID without braces, and Hermes fills in only ${HERMES_SKILL_DIR} and ${HERMES_SESSION_ID}",
      "skill-path": "names a file below ${HERMES_SKILL_DIR} that the skill does not ship",
      "markdown-link": "links to a file that does not exist",
      "markdown-link-escape": "has a link with a malformed % escape",
    };
    for (const [rule, lines] of Object.entries(found)) {
      if (lines.length === 0) continue;
      const key = `${path}::${rule}`;
      const entry = allow[key];
      if (entry !== undefined) {
        used.add(key);
        if (entry.hits === lines.length) continue;
        fail(
          path,
          rule,
          `lint/allow.json allows ${entry.hits} hit(s) of this rule here and the file has ${lines.length}: a change of the text needs a review of the entry`,
          lines,
        );
        continue;
      }
      fail(path, rule, messages[rule], lines);
    }
  }
}

/** The sentence that a skill must hold when it uses `${HERMES_SKILL_DIR}`. */
export const SKILL_DIR_SENTENCE = "`${HERMES_SKILL_DIR}` is this skill's own directory.";

/**
 * Hermes fills in `${HERMES_SKILL_DIR}` when it loads SKILL.md and does not fill it in inside a
 * guide that `skill_view` returns. A skill that uses the variable says what it means, and a skill
 * whose guides use it says that too.
 */
function checkSkillDirSentence(root, entries, fail) {
  for (const entry of entries) {
    const files = listTree(join(root, entry.path)).files.filter(
      (file) => /\.md$/.test(file) && !/(^|\/)CHANGELOG\.md$/.test(file),
    );
    const uses = (file) => read(join(root, entry.path, file)).includes("${HERMES_SKILL_DIR}");
    const inSkill = files.includes("SKILL.md") && uses("SKILL.md");
    const inGuides = files.some((file) => file !== "SKILL.md" && uses(file));
    if (!inSkill && !inGuides) continue;
    const skillFile = join(root, entry.path, "SKILL.md");
    const text = exists(skillFile) ? read(skillFile) : "";
    if (!text.includes(SKILL_DIR_SENTENCE))
      fail(
        `${entry.path}/SKILL.md`,
        "skill-dir-defined",
        `the skill uses \${HERMES_SKILL_DIR} and does not say: ${SKILL_DIR_SENTENCE}`,
      );
    else if (inGuides && !/guides under `references\/`/.test(text))
      fail(
        `${entry.path}/SKILL.md`,
        "skill-dir-defined",
        "the guides use ${HERMES_SKILL_DIR} and SKILL.md does not say that Hermes fills it in only in SKILL.md, not in the guides under `references/`",
      );
  }
}

/** A value of an MCP entry that holds a written-out credential. */
const WRITTEN_TOKEN = /(?:bearer|basic)\s+(?!\$\{[A-Za-z_][A-Za-z0-9_]*\}(?:\s|$))\S{8,}/i;
const PLACEHOLDER = /^(?:(?:bearer|basic)\s+)?\$\{[A-Za-z_][A-Za-z0-9_]*\}$/i;
const SENSITIVE_NAME =
  /(?:^|[_-])(?:token|secret|password|passwd|apikey|api[_-]key|authorization|credential|bearer)(?:$|[_-])/i;

/** Checks one `mcp_servers` entry of Hermes: a stdio server or an HTTP server, with no credential written out. */
export function checkMcpServer(name, entry, where, fail) {
  if (entry === null || typeof entry !== "object" || Array.isArray(entry))
    return fail(where, "mcp", `the server "${name}" is not a mapping`);
  const known = [
    "command",
    "args",
    "env",
    "cwd",
    "url",
    "headers",
    "timeout",
    "connect_timeout",
    "enabled",
    "tools",
    "trust",
    "transport",
  ];
  for (const key of Object.keys(entry))
    if (!known.includes(key))
      fail(
        where,
        "mcp",
        `the server "${name}" has the key "${key}", which Hermes does not read in an mcp_servers entry`,
      );
  const stdio = "command" in entry;
  const remote = "url" in entry;
  if (stdio === remote)
    return fail(where, "mcp", `the server "${name}" needs exactly one of command and url`);
  if (stdio) {
    if (typeof entry.command !== "string" || entry.command.trim() === "")
      fail(where, "mcp", `the command of "${name}" is not text`);
    else if (/\s/.test(entry.command))
      fail(
        where,
        "mcp",
        `the command of "${name}" holds a space: Hermes passes one executable and a separate list of arguments, never a shell line`,
      );
    if (
      entry.args !== undefined &&
      (!Array.isArray(entry.args) || entry.args.some((arg) => typeof arg !== "string"))
    )
      fail(where, "mcp", `the args of "${name}" are not a list of text`);
    for (const arg of Array.isArray(entry.args) ? entry.args : []) {
      if (
        /^--?[a-z-]*(?:token|secret|password|key)[a-z-]*=/i.test(String(arg)) ||
        WRITTEN_TOKEN.test(String(arg))
      )
        fail(where, "mcp", `an argument of "${name}" holds a credential`);
    }
  } else {
    let address;
    try {
      address = new URL(String(entry.url).replaceAll("<org>", "example"));
    } catch {
      return fail(where, "mcp", `the url of "${name}" is not an address`);
    }
    if (address.protocol !== "https:") fail(where, "mcp", `the url of "${name}" is not https`);
    if (
      address.username !== "" ||
      address.password !== "" ||
      address.search !== "" ||
      address.hash !== ""
    )
      fail(where, "mcp", `the url of "${name}" holds a credential, a query or a fragment`);
  }
  for (const [section, values] of [
    ["env", entry.env],
    ["headers", entry.headers],
  ]) {
    if (values === undefined || values === null) continue;
    if (typeof values !== "object" || Array.isArray(values)) {
      fail(where, "mcp", `${section} of "${name}" is not a mapping`);
      continue;
    }
    for (const [key, value] of Object.entries(values)) {
      const text = String(value);
      if (
        WRITTEN_TOKEN.test(text) ||
        (SENSITIVE_NAME.test(key) && text !== "" && !PLACEHOLDER.test(text))
      ) {
        fail(
          where,
          "mcp",
          `${section}.${key} of "${name}" holds a written-out credential: use a \${VARIABLE} that Hermes reads from ~/.hermes/.env`,
        );
      }
    }
  }
  return undefined;
}

/** Checks the MCP entry files: `mcp/*.yaml`, each merged into `config.yaml` by hand. */
function checkMcp(root, fail) {
  const dir = join(root, "mcp");
  if (!isDir(dir)) return fail("mcp", "mcp", "there is no mcp/ folder");
  const files = readdirSync(dir)
    .filter((name) => name.endsWith(".yaml"))
    .sort();
  for (const required of ["bridge.yaml", "hosted.yaml", "public.yaml"])
    if (!files.includes(required)) fail(`mcp/${required}`, "mcp", "the file is missing");
  for (const name of readdirSync(dir))
    if (!name.endsWith(".yaml")) fail(`mcp/${name}`, "mcp", "mcp/ holds .yaml files only");
  for (const name of files) {
    const where = `mcp/${name}`;
    let data;
    try {
      data = parseYaml(read(join(dir, name)));
    } catch (error) {
      fail(where, "mcp", `the file does not parse: ${error.message}`);
      continue;
    }
    const servers = data?.mcp_servers;
    if (
      servers === undefined ||
      typeof servers !== "object" ||
      servers === null ||
      Array.isArray(servers) ||
      Object.keys(servers).length === 0
    ) {
      fail(where, "mcp", "the file holds no mcp_servers mapping");
      continue;
    }
    if (Object.keys(data).length !== 1) fail(where, "mcp", "the file holds more than mcp_servers");
    for (const [server, entry] of Object.entries(servers))
      checkMcpServer(server, entry, where, fail);
  }
}

/** Checks the plugin: its manifest, the hooks that its code registers and the settings that it reads. */
function checkPlugin(root, fail) {
  const dir = join(root, "plugins", "skaas");
  const manifestFile = join(dir, "plugin.yaml");
  if (!exists(manifestFile))
    return fail("plugins/skaas/plugin.yaml", "plugin", "the plugin manifest is missing");
  let manifest;
  try {
    manifest = parseYaml(read(manifestFile));
  } catch (error) {
    return fail(
      "plugins/skaas/plugin.yaml",
      "plugin",
      `the manifest does not parse: ${error.message}`,
    );
  }
  const where = "plugins/skaas/plugin.yaml";
  if (manifest.name !== "skaas")
    fail(
      where,
      "plugin",
      'the plugin name must be "skaas": the settings of a plugin live under plugins.entries.<name>',
    );
  for (const key of ["version", "description", "author", "license", "homepage"])
    if (typeof manifest[key] !== "string" || manifest[key] === "")
      fail(where, "plugin", `the manifest has no ${key}`);
  const code = exists(join(dir, "__init__.py")) ? read(join(dir, "__init__.py")) : "";
  if (code === "" || !/def register\(ctx\)/.test(code))
    fail("plugins/skaas/__init__.py", "plugin", "the plugin has no register(ctx) function");
  const registered = [...code.matchAll(/ctx\.register_hook\(\s*"([a-z_]+)"/g)]
    .map((match) => match[1])
    .sort();
  const declared = Array.isArray(manifest.provides_hooks)
    ? [...manifest.provides_hooks].map(String).sort()
    : [];
  if (JSON.stringify(registered) !== JSON.stringify(declared))
    fail(
      where,
      "plugin",
      `provides_hooks (${declared.join(", ")}) differs from the hooks that register() registers (${registered.join(", ")})`,
    );
  for (const hook of registered)
    if (!KNOWN_HOOKS.includes(hook))
      fail(
        "plugins/skaas/__init__.py",
        "plugin",
        `"${hook}" is not a hook that this lint knows from the Hermes documentation`,
      );
  if (/ctx\.register_(?:tool|command|cli_command|skill)\(/.test(code))
    fail(
      "plugins/skaas/__init__.py",
      "plugin",
      "the plugin registers a tool, a command or a skill, and the manifest declares none of them",
    );
  const schema = manifest.config_schema;
  if (schema === null || typeof schema !== "object" || Array.isArray(schema))
    return fail(where, "plugin", "the manifest has no config_schema");
  const core = exists(join(dir, "skaas_core.py")) ? read(join(dir, "skaas_core.py")) : "";
  const read_keys = new Set([...core.matchAll(/read\("([a-z_]+)"/g)].map((match) => match[1]));
  for (const key of read_keys)
    if (!(key in schema))
      fail(
        where,
        "plugin",
        `the code reads the setting "${key}" and config_schema does not declare it`,
      );
  for (const [key, spec] of Object.entries(schema)) {
    if (!read_keys.has(key))
      fail(where, "plugin", `config_schema declares "${key}" and no code reads it`);
    if (
      spec === null ||
      typeof spec !== "object" ||
      !["str", "bool", "int", "float", "list", "dict", "secret"].includes(String(spec.type)) ||
      typeof spec.description !== "string"
    )
      fail(where, "plugin", `the setting "${key}" needs a type and a description`);
  }
  if (schema.work_hooks?.default !== false)
    fail(
      where,
      "plugin",
      "work_hooks must default to false: it can send prompt and session text to a SKaaS service",
    );
  const forbidden =
    /^\s*(?:import|from)\s+(?:socket|ssl|urllib\.request|http\.client|requests|httpx|aiohttp|ftplib|smtplib)\b|\bos\.system\(|\beval\(|\bexec\(|__import__\(|shell\s*=\s*True/m;
  for (const file of ["__init__.py", "skaas_core.py"]) {
    if (exists(join(dir, file)) && forbidden.test(read(join(dir, file))))
      fail(
        `plugins/skaas/${file}`,
        "plugin",
        "the plugin opens a network connection, evaluates text or starts a shell: it only starts the skaas tool, without a shell",
      );
  }
  const pack = exists(join(root, "package.json"))
    ? JSON.parse(read(join(root, "package.json")))
    : {};
  if (pack.version !== undefined && manifest.version !== pack.version)
    fail(
      where,
      "version",
      `the plugin version ${manifest.version} differs from package.json ${pack.version}`,
    );
  return undefined;
}

/** The snapshot that `hermes skills snapshot import` reads: four taps and one identifier per skill. */
export function expectedSnapshot(entries, repo) {
  return {
    taps: FAMILIES.map((family) => ({ repo, path: `skills/${family}/` })),
    skills: entries.map((entry) => ({
      name: entry.skill,
      source: "github",
      identifier: `${repo}/${entry.path}`,
      category: entry.family,
    })),
  };
}

function checkSnapshot(root, entries, fail) {
  const file = join(root, "skaas.snapshot.json");
  if (!exists(file)) return fail("skaas.snapshot.json", "snapshot", "the snapshot file is missing");
  let snapshot;
  try {
    snapshot = JSON.parse(read(file));
  } catch {
    return fail("skaas.snapshot.json", "snapshot", "the snapshot is not JSON");
  }
  const repo = snapshot.taps?.[0]?.repo;
  const expected = expectedSnapshot(entries, repo ?? "mithudso/skaas-public-hermes");
  if (repo !== "mithudso/skaas-public-hermes")
    fail("skaas.snapshot.json", "snapshot", "the tap repo must be mithudso/skaas-public-hermes");
  if (JSON.stringify(snapshot.taps) !== JSON.stringify(expected.taps))
    fail(
      "skaas.snapshot.json",
      "snapshot",
      "taps differ from the four category folders of skills/",
    );
  if (JSON.stringify(snapshot.skills) !== JSON.stringify(expected.skills))
    fail(
      "skaas.snapshot.json",
      "snapshot",
      "skills differ from the skills that the pack ships: run `node scripts/snapshot.mjs`",
    );
  return undefined;
}

/**
 * Runs every check on a pack folder.
 *
 * @param {string} root
 * @returns {{ failures: Failure[], skills: number, standing: number }}
 */
export function lintPack(root) {
  /** @type {Failure[]} */
  const failures = [];
  const fail = (file, rule, message, lines) =>
    failures.push({ file, rule, message, ...(lines ? { lines } : {}) });
  const entries = skillDirs(root);
  checkSkillTree(root, entries, fail);
  let standing = 0;
  for (const entry of entries) {
    const skill = checkSkillFile(root, entry, fail);
    if (
      skill !== null &&
      typeof skill.data.name === "string" &&
      typeof skill.data.description === "string"
    )
      standing += indexLine(skill.data.name, skill.data.description).length;
  }
  if (standing > MAX_STANDING_TOTAL)
    fail(
      "skills",
      "standing-cost",
      `the skills add ${standing} characters to the system prompt; the limit is ${MAX_STANDING_TOTAL}`,
    );
  const allow = readAllow(root);
  const used = new Set();
  checkForeign(root, fail, allow, used);
  checkReferences(root, fail, allow, used);
  checkSkillDirSentence(root, entries, fail);
  for (const key of Object.keys(allow))
    if (!used.has(key))
      fail("lint/allow.json", "allow", `the entry "${key}" allows nothing: remove it`);
  checkPlugin(root, fail);
  checkMcp(root, fail);
  checkSnapshot(root, entries, fail);
  return { failures, skills: entries.length, standing };
}

function print(report, json) {
  if (json) {
    process.stdout.write(`${JSON.stringify(report, null, 2)}\n`);
    return;
  }
  for (const failure of report.failures) {
    const lines = failure.lines
      ? ` (line ${failure.lines.slice(0, MAX_LINES_NAMED).join(", ")}${failure.lines.length > MAX_LINES_NAMED ? ", ..." : ""})`
      : "";
    process.stdout.write(
      `FAIL ${failure.rule}: ${printable(failure.file)}${lines}: ${failure.message}\n`,
    );
  }
  process.stdout.write(
    `lint: ${report.skills} skills, ${report.standing} characters in the system prompt, ${report.failures.length} failure(s)\n`,
  );
}

export function main(argv) {
  let root = resolve(HERE, "..");
  let json = false;
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === "--root" && argv[i + 1] !== undefined) {
      root = resolve(argv[i + 1]);
      i += 1;
    } else if (argv[i] === "--json") json = true;
    else {
      process.stderr.write(USAGE);
      return 2;
    }
  }
  const report = lintPack(root);
  print(report, json);
  return report.failures.length === 0 ? 0 : 1;
}

if (isMainModule(import.meta)) {
  try {
    process.exitCode = main(process.argv.slice(2));
  } catch (error) {
    process.stderr.write(`lint: ${error instanceof Error ? error.stack : String(error)}\n`);
    process.exitCode = 2;
  }
}
