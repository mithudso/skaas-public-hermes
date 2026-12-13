#!/usr/bin/env node
// Screens the pack before it is published: secrets, personal data, paths and hosts of one
// person's machine, private phrases and licence notices. Run it before every push.
//
//   node scripts/screen.mjs [--root <dir>] [--config <file>] [--terms <file>]
//                           [--require-lists] [--history] [--keys] [--json]
//
// It reads the files of the working tree that git lists (tracked, and new ones that are not
// ignored). Two lists come from the maintainer's own machine and are never stored here:
//   - `cloud_block_terms` and `cloud_exclude` of the SKaaS configuration file
//     (`~/.skaas/config.json`, or the file that --config names);
//   - one extra term or /regular expression/ on each line of the file that --terms names, or
//     that the variable SKAAS_SCREEN_TERMS names.
// With --require-lists the screen stops when the configuration file does not hold both lists,
// which is how a release is screened. Without it, only the built-in rules and the extra terms
// run, and the screen says so.
// With --history it also reads what a push can send beside the files. It takes every object
// that a branch, a tag or the index reaches straight from the store of git: every stored
// version of every file, every commit and tag with its message and names, and every name of a
// file or a directory. It reads the names of branches and tags too. What was pushed once
// stays public.
//
// A finding names the file, the line and the rule. It never prints the text that matched, and
// a part of a path that holds a private phrase is printed as `***`.
//
// Exit code 0 when nothing is found and 1 on a finding. Exit code 2 means that nothing was
// screened: a usage error, lists that cannot be read, a tree without files, or a crash.
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { closeSync, lstatSync, openSync, readFileSync, readSync, statSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join, resolve } from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";
import {
  escapeRegExp,
  isMainModule,
  lineIndex,
  listTree,
  normalizeText,
  printable,
  readJsonObject,
  USER_PATH,
} from "./lib.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const USAGE =
  "Usage: node scripts/screen.mjs [options]\n" +
  "Looks for secrets, personal data and private phrases in the files that git lists.\n" +
  "  --root <dir>     the tree to screen (default: this repository)\n" +
  "  --config <file>  the SKaaS configuration file with the private lists\n" +
  "                   (default: ~/.skaas/config.json)\n" +
  "  --terms <file>   one extra term or /regular expression/ on each line\n" +
  "                   (default: the file that the variable SKAAS_SCREEN_TERMS names)\n" +
  "  --require-lists  stop when the configuration file does not hold both private lists\n" +
  "  --history        also read every stored version of every file, every commit and tag,\n" +
  "                   every name of a file, and the names of branches and tags\n" +
  "  --keys           print the allow key of each finding that lint/screen-allow.json may allow\n" +
  "  --json           print the report as JSON, always with the allow keys\n" +
  "A private term is found as a whole word or phrase, as in SKaaS itself. A name that must be\n" +
  "found inside longer words goes into the terms file as a pattern: /name/\n" +
  "Exit code 0: nothing found. 1: a finding. 2: nothing was screened.\n";

const SKIP_DIRS = new Set([".git", "node_modules"]);
/** Where a tree keeps the reasons for the findings that it allows. */
export const ALLOW_FILE = "lint/screen-allow.json";
/** A larger file is not read: a person reviews it. */
export const MAX_FILE_BYTES = 5 * 1024 * 1024;
/** A longer line is not matched against the rules: a person reviews it. */
export const MAX_LINE_CHARS = 20_000;
/** The most `*` that one entry of the exclude list may hold. */
const MAX_GLOB_STARS = 3;
/** The longest text that one `*` of the exclude list stands for: a skill name. */
const MAX_NAME_CHARS = 64;
/** The most output of one git command that the screen reads. */
const GIT_BUFFER = 256 * 1024 * 1024;
/** The most bytes and the most objects that one call of git hands over. */
const READ_CHUNK_BYTES = 32 * 1024 * 1024;
const READ_CHUNK_COUNT = 2000;
/** How many characters of an object identifier a finding shows. */
const SHORT_ID = 7;
/** How many characters of a hash an allow key holds. */
const KEY_CHARS = 12;
/** How git writes the kind of an entry of a tree: a directory, and a commit of another repository. */
const TREE_MODE = "40000";
const LINK_TO_REPOSITORY_MODE = "160000";
const OBJECT_ID = /^(?:[0-9a-f]{40}|[0-9a-f]{64})$/;
/**
 * The variables of git that the screen passes on: they only name the files of the person's
 * settings. Every other one could point git at another repository, another index or other
 * objects.
 */
const KEPT_GIT_VARIABLES = new Set([
  "GIT_CONFIG_GLOBAL",
  "GIT_CONFIG_SYSTEM",
  "GIT_CONFIG_NOSYSTEM",
]);
/**
 * The rules that an entry of the allow file may allow, for one line or one file. A private
 * phrase, an excluded name and a link can never be allowed.
 */
export const ALLOWABLE = new Set([
  "secret",
  "user-path",
  "private-host",
  "email",
  "licence-notice",
  "by-hand",
]);

/** A problem with the lists or the tree. Its message never holds a term, a pattern or a path. */
export class ScreenError extends Error {}

/** Addresses that belong to nobody: example domains and the no-reply addresses of known hosts. */
const ALLOWED_EMAIL =
  /^(?:.+@(?:[a-z0-9-]+\.)*(?:example\.(?:com|org|net)|noreply\.github\.com)|no-?reply@(?:[a-z0-9-]+\.)*(?:anthropic\.com|github\.com))$/i;
const LICENCE_FILE = /(^|\/)(?:LICENSE|LICENCE|NOTICE|COPYING)(?:[.-][A-Za-z0-9.]+)?$/i;
const EMAIL = /(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g;
// The sign is built from its number, so that this file does not look like a notice itself.
const SIGN = String.fromCodePoint(0xa9);
const COPYRIGHT = new RegExp(
  String.raw`copyright(?:\s+|text:\s*)(?:\(c\)|${SIGN}|\d{4})|\(c\)\s+\d{4}|${SIGN}|\bcopyright\s*[:,]`,
  "i",
);
const LETTER = /^\p{L}$/u;
/** How a value starts when it stands for a secret and is not one. */
const PLACEHOLDER_START = "[$<{*%]|x{3,}|your";
/** A word that says the same anywhere in the value. */
const SAMPLE_WORD =
  "example|placeholder|redacted|changeme|dummy|sample|fake|do[_-]?not[_-]?use|not[_-]?a[_-]?real";
/** The words in a name that say its value is a secret. */
const SECRET_NAME =
  "pass(?:word|wd|phrase)?|secret(?:[_-]?key)?|api[_-]?key|access[_-]?key|private[_-]?key|token";
/** How a value starts when it is an address or a path: it names a place and is no secret. */
const PLACE_START = String.raw`[a-z][a-z0-9+.-]*:\/\/|[.~]?\/`;
/** What comes before a value: it starts like no placeholder and like no place. */
const NOT_A_VALUE = `(?!${PLACEHOLDER_START}|${PLACE_START})`;
/** Where a name starts inside a longer one: after no letter, or where small letters end. */
const NAME_START = "(?:(?<![A-Za-z])|(?<=(?-i:[a-z]))(?=(?-i:[A-Z])))";
/**
 * The ranges themselves and one address that every cloud uses for its metadata service. They
 * are public knowledge, written in documentation about private addresses, and name no host.
 */
const KNOWN_ADDRESS = String.raw`(?:10\.0\.0\.0(?:\/8)?|172\.16\.0\.0\/12|192\.168\.0\.0\/16|100\.64\.0\.0\/10|169\.254\.0\.0\/16|169\.254\.169\.254)(?![\d.])`;
/**
 * What may stand between two words of a private term: space, a line end, and the marks of a
 * name, a path, a comment, a quote or a table. The run is bounded, so that two words that are
 * paragraphs apart are no phrase and a long run of marks is read once.
 */
const WORD_JOINER = String.raw`[\s_.\-/*#>|+]{0,40}`;
/** Scripts that are written without spaces between words: a term stands inside running text. */
const NO_SPACE_SCRIPT =
  /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Thai}\p{Script=Lao}\p{Script=Khmer}\p{Script=Myanmar}]/u;

/**
 * Built-in rules. Each pattern is tested on one line, and each starts at a fixed point of a
 * word or of the line, so that a long line without a match is read once and not once for each
 * character. A value counts as written out when it holds a letter and a digit: a word alone
 * is more often a name than a secret.
 */
export const RULES = [
  {
    id: "secret",
    what: "a private key block",
    pattern: /-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----/,
  },
  {
    id: "secret",
    what: "a credential of a known service",
    pattern:
      /\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|(?:AKIA|ASIA)[0-9A-Z]{16}|AIza[A-Za-z0-9_-]{35}|GOCSPX-[A-Za-z0-9_-]{20,}|ya29\.[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|sk-ant-[A-Za-z0-9_-]{20,}|sk-(?:proj|svcacct|admin)-[A-Za-z0-9_-]{20,}|[sr]k_(?:live|test)_[A-Za-z0-9]{16,}|whsec_[A-Za-z0-9]{24,}|sk-[A-Za-z0-9]{32,}|skaas_(?:pat|svc)_[A-Za-z0-9_-]{16,}|npm_[A-Za-z0-9]{36}|hf_[A-Za-z0-9]{30,}|glpat-[A-Za-z0-9_-]{20,})/,
  },
  {
    id: "secret",
    what: "a webhook address with its key",
    pattern: /https:\/\/hooks\.slack\.com\/services\/T[A-Z0-9]+\/B[A-Z0-9]+\/[A-Za-z0-9]{16,}/,
  },
  {
    id: "secret",
    what: "a signed token",
    pattern: /\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}/,
  },
  {
    id: "secret",
    what: "an address with a password",
    pattern:
      /(?<![a-z0-9+.-])[a-z][a-z0-9+.-]*:\/\/[^\s/:@]*:(?!\$|<|\{|\*|pass(?:word)?\b|secret\b|x{3,}|changeme\b|[A-Za-z_]*(?:EXAMPLE|PLACEHOLDER|REDACTED)[A-Za-z_]*\b)[^\s/@]{4,}@[^\s]+/i,
  },
  {
    id: "secret",
    what: "a bearer token",
    pattern: /\bBearer\s+(?![$<{%])(?=[A-Za-z0-9._~+/-]*\d)[A-Za-z0-9._~+/-]{20,}/,
  },
  {
    id: "secret",
    what: "a password or key that is written out in quotes",
    pattern: new RegExp(
      // A name that ends in such a word needs a short value only. A longer name, such as
      // `tokenizer`, more often holds something else, so its value must be longer.
      String.raw`${NAME_START}(?:${SECRET_NAME})(?:["']?\s*[:=]\s*["']${NOT_A_VALUE}(?![^\s"']*(?:${SAMPLE_WORD}))(?=[^\s"']*[A-Za-z])(?=[^\s"']*\d)[^\s"']{8,}["']|\w{0,40}["']?\s*[:=]\s*["']${NOT_A_VALUE}(?![^\s"']*(?:${SAMPLE_WORD}))[^\s"']{12,}["'])`,
      "i",
    ),
  },
  {
    id: "secret",
    what: "a password or key that is set in an environment file",
    pattern: new RegExp(
      String.raw`^\s*(?:export\s+)?[A-Z0-9_]*(?:PASSWORD|PASSWD|PASSPHRASE|SECRET|TOKEN|API_?KEY|ACCESS_?KEY|PRIVATE_?KEY)(?:_[A-Z0-9_]*)?[ \t]*=[ \t]*["']?(?!(?i:${PLACEHOLDER_START}|${PLACE_START}))(?![^\s"'#]*(?i:${SAMPLE_WORD}))(?=[^\s"'#]*[A-Za-z])(?=[^\s"'#]*\d)[^\s"'#(]{8,}`,
    ),
  },
  {
    // `password: value` of a YAML file and `secret_key = value` of an INI file, without quotes.
    // The name ends in the word and the value is the rest of the line, so `tokenizer: x`, a
    // sentence and a call of a function do not match.
    id: "secret",
    what: "a password or key that is written out in a settings file",
    pattern: new RegExp(
      String.raw`^\s*(?:-\s+)?[\w.-]*(?:${SECRET_NAME})\s*[:=]\s*${NOT_A_VALUE}(?![^\s"'#]*(?:${SAMPLE_WORD}))(?=[^\s"'#]*[A-Za-z])(?=[^\s"'#]*\d)[^\s"'#(){}<>$[\],;]{8,}\s*(?:#.*)?$`,
      "i",
    ),
  },
  {
    // `docker run -e API_KEY=value`, `FOO=1 TOKEN=value command` and `echo PASSWORD=value`:
    // the name is not at the start of the line.
    id: "secret",
    what: "a password or key that is set on a command line",
    pattern: new RegExp(
      String.raw`(?<![\w.-])(?:[A-Z][A-Z0-9_]*_)?(?:PASSWORD|PASSWD|PASSPHRASE|SECRET|TOKEN|API_?KEY|ACCESS_?KEY|PRIVATE_?KEY)(?:_[A-Z0-9_]*)?=["']?(?!(?i:${PLACEHOLDER_START}|${PLACE_START}))(?![^\s"'&;#]*(?i:${SAMPLE_WORD}))(?=[^\s"'&;#]*[A-Za-z])(?=[^\s"'&;#]*\d)[^\s"'&;#(]{8,}`,
    ),
  },
  {
    id: "secret",
    what: "a password or key in the query of an address",
    pattern: new RegExp(
      String.raw`[?&](?:access_?token|api_?key|token|secret|password|passwd|sig|signature|client_secret)=(?![$<{%*])(?![^\s&"'#]*(?:${SAMPLE_WORD}))(?=[^\s&"'#]*[A-Za-z])(?=[^\s&"'#]*\d)[^\s&"'#]{12,}`,
      "i",
    ),
  },
  {
    id: "secret",
    what: "a name and a password as one encoded text",
    pattern:
      /\bBasic\s+(?=[A-Za-z0-9+/]*\d)(?=[A-Za-z0-9+/]*[A-Za-z])[A-Za-z0-9+/]{16,}={0,2}(?![A-Za-z0-9+/=])/,
  },
  {
    id: "secret",
    what: "a token in the settings of a package registry",
    pattern: /(?:^|[\s:])_(?:authToken|auth|password)\s*=\s*(?![$<{])[^\s"']{8,}/,
  },
  { id: "user-path", what: "a home directory of one person", pattern: USER_PATH },
  {
    id: "private-host",
    what: "an address in a private range",
    pattern: new RegExp(
      String.raw`(?<![\d.])(?!${KNOWN_ADDRESS})(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}|169\.254\.\d{1,3}\.\d{1,3})(?!\d|\.\d)`,
    ),
  },
  {
    id: "private-host",
    what: "a host name of a private network",
    pattern:
      /(?<![a-z0-9-])[a-z0-9][a-z0-9-]*\.(?:internal|corp|lan|intranet|home\.arpa|ts\.net)\b(?!\.)/i,
  },
  {
    // A machine names itself on a home network with a name that ends in `.local`. A file name
    // such as `.env.local` or `settings.local.json` and a call such as `local()` are not hosts.
    id: "private-host",
    what: "a host name of a home network",
    pattern: /(?<![a-z0-9.-])[a-z0-9][a-z0-9-]*\.local\b(?![.\w(])/i,
  },
];

/** A text with compatibility forms folded and invisible format characters removed. */
function fold(text) {
  return text.normalize("NFKC").replace(/\p{Cf}/gu, "");
}

/**
 * One private term as a pattern for folded text. Its words are what white space, `-`, `_` and
 * `.` divide. In a text they may be written together, or with white space, a line end or the
 * marks of a name, a path, a comment or a table between them. A letter may touch an end only
 * where the case changes from small to capital, so the term is found in `acme_labs_key` and
 * `getAcmeToken`, and not in a longer word such as `acmelabsinc`. That is the rule of SKaaS
 * itself for these terms: a whole word or phrase. A name that must be found inside longer
 * words goes into the terms file as a pattern, `/name/`.
 *
 * @param {string} term
 * @returns {string}
 */
export function termPattern(term) {
  const words = fold(term)
    .split(/[\s_.-]+/u)
    .filter((word) => word !== "");
  const first = [...(words[0] ?? "")][0] ?? "";
  const last = [...(words.at(-1) ?? "")].at(-1) ?? "";
  const caseChange = "(?<=(?-i:\\p{Ll}))(?=(?-i:\\p{Lu}))";
  // A script that is written without spaces has no word to be whole in.
  const edge = (char) => LETTER.test(char) && !NO_SPACE_SCRIPT.test(char);
  const before = edge(first) ? `(?:(?<!\\p{L})|${caseChange})` : "";
  const after = edge(last) ? `(?:(?!\\p{L})|${caseChange})` : "";
  return `${before}${words.map(escapeRegExp).join(WORD_JOINER)}${after}`;
}

/**
 * A skill-name pattern of `cloud_exclude` (`name` or `prefix-*`) as a pattern for any text. A
 * `-` of the pattern also stands for `_`, as in the name of a variable.
 *
 * @param {string} glob
 * @returns {string}
 */
export function excludePattern(glob) {
  const body = glob
    .replace(/\*+/g, "*")
    .split("*")
    .map((part) => escapeRegExp(part).replace(/[-_]/g, "[-_]"))
    .join(`[a-z0-9_-]{0,${MAX_NAME_CHARS}}`);
  return `(?<![\\p{L}\\p{N}_-])${body}(?![\\p{L}\\p{N}_])`;
}

/** The key of a line in the allow file: a short hash of its text without the indent. */
export function lineKey(text) {
  return createHash("sha256").update(text.trim()).digest("hex").slice(0, KEY_CHARS);
}

/** The key of a file that a person reviews as a whole: a short hash of its bytes. */
function contentKey(bytes) {
  return createHash("sha256").update(bytes).digest("hex").slice(0, KEY_CHARS);
}

/**
 * Reads the maintainer's lists.
 *
 * @param {string} configFile the SKaaS configuration file
 * @param {string} [termsFile] a file with one extra term on each line. A line that is written
 *   as `/pattern/` or `/pattern/i` is a regular expression. Every entry ignores case.
 * @returns {{ found: boolean, blockTerms: string[], exclude: string[], extra: string[] }} `found`
 *   is true only when the configuration file holds both lists, every entry is a text, and the
 *   block list is not empty. `extra` holds patterns.
 * @throws {ScreenError} when the terms file cannot be read or a line of it is half a pattern
 */
export function readLists(configFile, termsFile) {
  const lists = { found: false, blockTerms: [], exclude: [], extra: [] };
  const config = readJsonObject(configFile).value;
  const words = (entry) =>
    Array.isArray(entry) && entry.every((item) => typeof item === "string")
      ? entry.map((item) => item.trim()).filter((item) => item !== "")
      : null;
  const blockTerms = words(config?.cloud_block_terms);
  const exclude = words(config?.cloud_exclude);
  // A file without both lists, or with an empty block list, says nothing about what is private.
  if (blockTerms !== null && exclude !== null && blockTerms.length > 0) {
    lists.found = true;
    lists.blockTerms = blockTerms;
    lists.exclude = exclude;
  }
  if (termsFile === undefined) return lists;
  let text;
  try {
    text = normalizeText(readFileSync(termsFile, "utf8"));
  } catch (error) {
    throw new ScreenError(`The terms file could not be read (${error?.code ?? "error"}).`);
  }
  text.split("\n").forEach((line, at) => {
    const entry = line.trim();
    if (entry === "" || entry.startsWith("#")) return;
    if (!entry.startsWith("/")) {
      lists.extra.push(termPattern(entry));
      return;
    }
    // A line that starts like a pattern and is none would be searched for as a plain term,
    // and would find nothing.
    const regex = /^\/(.+)\/([A-Za-z]*)$/.exec(entry);
    if (regex === null || /[^iu]/.test(regex[2])) {
      throw new ScreenError(
        `Line ${at + 1} of the terms file starts with "/" and is not written as /pattern/ or /pattern/i.`,
      );
    }
    lists.extra.push(regex[1]);
  });
  return lists;
}

/**
 * One list as patterns. Each entry is checked on its own: the message of the engine would
 * quote a bad pattern, and an entry that matches the empty text would report every line.
 * `joined` makes one pattern of the entries, which is only safe for entries that this file
 * wrote itself: an entry of a person could hold a reference to a group of another entry.
 */
function compileList(kind, rule, what, sources, joined) {
  sources.forEach((source, at) => {
    let pattern;
    try {
      pattern = new RegExp(source, "iu");
    } catch {
      throw new ScreenError(`Entry ${at + 1} of the ${kind} list is not a valid pattern.`);
    }
    if (pattern.test("")) {
      throw new ScreenError(`Entry ${at + 1} of the ${kind} list matches the empty text.`);
    }
  });
  if (sources.length === 0) return null;
  const groups = joined ? [sources.map((source) => `(?:${source})`).join("|")] : sources;
  return {
    rule,
    what,
    tests: groups.map((source) => new RegExp(source, "iu")),
    all: groups.map((source) => new RegExp(source, "giu")),
    // One pattern for each entry: two entries can match texts that overlap.
    each: sources.map((source) => new RegExp(source, "giu")),
  };
}

function compileLists(lists) {
  lists.exclude.forEach((glob, at) => {
    if ((glob.replace(/\*+/g, "*").match(/\*/g) ?? []).length > MAX_GLOB_STARS) {
      throw new ScreenError(
        `Entry ${at + 1} of the exclude list has more than ${MAX_GLOB_STARS} wildcards.`,
      );
    }
  });
  const block = compileList(
    "block",
    "block-term",
    "a phrase of the block list",
    lists.blockTerms.map(termPattern),
    true,
  );
  const excluded = compileList(
    "exclude",
    "excluded-skill",
    "a skill name of the exclude list",
    lists.exclude.map(excludePattern),
    true,
  );
  const extra = compileList("extra", "extra-term", "a term of the extra list", lists.extra, false);
  return {
    all: [block, excluded, extra].filter((list) => list !== null),
    // A phrase can span a line break. A skill name cannot.
    acrossLines: [block, extra].filter((list) => list !== null),
  };
}

/** No private list: what the built-in rules alone are tested with. */
const NO_LISTS = Object.freeze({ all: [], acrossLines: [] });

/** True when a text holds an address of a person or a company. */
function holdsAddress(text) {
  for (const [address] of text.matchAll(EMAIL)) {
    // `git@host:owner/repo.git` is the address of a repository, not of a person.
    if (!ALLOWED_EMAIL.test(address) && !/^git@/i.test(address)) return true;
  }
  return false;
}

/** The rules that one line breaks, as `{ rule, what }`, each rule once. */
function lineHits(line, licence, compiled) {
  // The folded form finds what is written in wide letters or split by an invisible character.
  const folded = fold(line);
  const forms = folded === line ? [line] : [line, folded];
  /** @type {Map<string, string>} */
  const hits = new Map();
  const hit = (rule, what) => {
    if (!hits.has(rule)) hits.set(rule, what);
  };
  for (const rule of RULES) {
    if (forms.some((form) => rule.pattern.test(form))) hit(rule.id, rule.what);
  }
  if (forms.some(holdsAddress)) hit("email", "an address of a person or a company");
  if (!licence && forms.some((form) => COPYRIGHT.test(form))) {
    hit("licence-notice", "a copyright notice outside a LICENSE or NOTICE file");
  }
  for (const list of compiled.all) {
    if (list.tests.some((pattern) => pattern.test(folded))) hit(list.rule, list.what);
  }
  return [...hits].map(([rule, what]) => ({ rule, what }));
}

/**
 * @typedef {object} Hit one broken rule in a text
 * @property {number} line the line, counted from 1, or 0 for the text as a whole
 * @property {string} rule
 * @property {string} what
 * @property {string} [text] the line, for a rule that is tested on one line
 * @property {string} [key] the allow key of a text that a person reviews as a whole
 */

/**
 * Screens a text: every line against every rule, and the whole text for a private phrase that
 * is written across a line end. A very long line is for a person to review, and the rest of
 * the text is still read.
 *
 * @param {string} text
 * @param {boolean} licence true for a licence file, which may hold a copyright notice
 * @param {(hit: Hit) => void} report
 */
function screenText(text, licence, compiled, report) {
  const read = [];
  text.split("\n").forEach((line, at) => {
    if (line.length > MAX_LINE_CHARS) {
      const what = `a line over ${MAX_LINE_CHARS} characters: review it by hand`;
      report({ line: at + 1, rule: "by-hand", what, text: line });
      read.push("");
      return;
    }
    read.push(line);
    for (const hit of lineHits(line, licence, compiled))
      report({ line: at + 1, ...hit, text: line });
  });
  if (compiled.acrossLines.length === 0) return;
  const folded = fold(read.join("\n"));
  const lineOf = lineIndex(folded);
  for (const list of compiled.acrossLines) {
    for (const pattern of list.all) {
      for (const match of folded.matchAll(pattern)) {
        if (!match[0].includes("\n")) continue;
        report({ line: lineOf(match.index), rule: list.rule, what: `${list.what}, across lines` });
      }
    }
  }
}

/**
 * Screens the bytes of a file. A file that is not text is for a person to review. What it
 * holds as plain text is read all the same: a key inside a binary file is still a key.
 *
 * @param {Buffer} bytes
 * @param {boolean} licence
 * @param {(hit: Hit) => void} report
 */
function screenBytes(bytes, licence, compiled, report) {
  if (!bytes.includes(0)) {
    screenText(normalizeText(bytes.toString("utf8")), licence, compiled, report);
    return;
  }
  report({
    line: 0,
    rule: "by-hand",
    what: "a binary file: review it by hand",
    key: contentKey(bytes),
  });
  for (const part of bytes.toString("utf8").split(/[\0\r\n]/)) {
    if (part.length > MAX_LINE_CHARS) continue;
    for (const hit of lineHits(part, licence, compiled)) report({ line: 0, ...hit, text: part });
  }
}

/**
 * Runs git for a check. The settings of the person and the variables of a caller must not
 * change what the screen reads: every `GIT_` variable but the ones that name the settings
 * files is removed, an object that was replaced is read as it is stored, and every option
 * that shapes the output is given on the command line.
 *
 * @param {string} root
 * @param {string[]} args
 * @param {{ input?: string, bytes?: boolean }} [options] `bytes` returns the output as a Buffer
 */
function git(root, args, options = {}) {
  const env = {};
  for (const [name, value] of Object.entries(process.env)) {
    const upper = name.toUpperCase();
    if (!upper.startsWith("GIT_") || KEPT_GIT_VARIABLES.has(upper)) env[name] = value;
  }
  // Without quotePath git writes a name with other than ASCII letters as escaped bytes.
  const fixed = ["--no-replace-objects", "-C", root, "-c", "core.quotePath=false"];
  return spawnSync("git", [...fixed, ...args], {
    // Without an encoding the output comes back as bytes.
    ...(options.bytes === true ? {} : { encoding: "utf8" }),
    env,
    input: options.input === undefined ? undefined : Buffer.from(options.input, "utf8"),
    maxBuffer: GIT_BUFFER,
  });
}

/** The output of a git command that the history check cannot do without. */
function gitText(root, args, what, options) {
  const answer = git(root, args, options);
  if (answer.status !== 0 || typeof answer.stdout !== "string") {
    throw new ScreenError(`The history could not be read: ${what} failed.`);
  }
  return answer.stdout;
}

/** True when a path exists. A path below a file, or a file that is gone, does not. */
function exists(path) {
  try {
    return lstatSync(path, { throwIfNoEntry: false }) !== undefined;
  } catch (error) {
    return error?.code !== "ENOTDIR";
  }
}

/** True when a directory, or one above it, holds a git repository. */
function insideRepository(root) {
  for (let dir = resolve(root); ; dir = dirname(dir)) {
    if (exists(join(dir, ".git"))) return true;
    if (dirname(dir) === dir) return false;
  }
}

/**
 * The files to screen: the ones git lists, or every file when this is no git work tree.
 *
 * @throws {ScreenError} when this is a git work tree and git cannot list it
 */
function listFiles(root) {
  // `-v` puts a letter before each tracked file: `S` for one that git keeps out of the tree.
  const tracked = git(root, ["ls-files", "-z", "-v", "--cached"]);
  const others = git(root, ["ls-files", "-z", "--others", "--exclude-standard"]);
  const listed = (answer) => answer.status === 0 && typeof answer.stdout === "string";
  if (listed(tracked) && listed(others)) {
    const names = new Set(others.stdout.split("\0"));
    const absent = new Set();
    for (const record of tracked.stdout.split("\0")) {
      if (record.length < 3) continue;
      const file = record.slice(2);
      names.add(file);
      // A sparse checkout leaves a tracked file out of the tree. A push still sends it.
      if (record[0].toUpperCase() === "S") absent.add(file);
    }
    names.delete("");
    const files = [...names]
      // A file that is deleted and not yet committed is listed and does not exist. A link whose
      // target is gone does exist, and is reported as a link below.
      .filter((file) => absent.has(file) || exists(join(root, file)))
      .sort();
    return { mode: "git", files, absent };
  }
  // Reading every file instead would also read what git ignores, and miss nothing loudly.
  if (insideRepository(root)) {
    throw new ScreenError("The files could not be listed: git ls-files failed.");
  }
  const tree = listTree(root, { skipDirs: SKIP_DIRS, byteCode: true });
  return { mode: "walk", files: [...tree.files, ...tree.links].sort(), absent: new Set() };
}

/** The identifier that git gives a file with these bytes. */
function blobId(bytes, format) {
  return createHash(format).update(`blob ${bytes.length}\0`).update(bytes).digest("hex");
}

/** The allow key of a file too large to read at once, and its identifier in git. */
function hashLargeFile(full, size, format) {
  const content = createHash("sha256");
  const blob = format === null ? null : createHash(format).update(`blob ${size}\0`);
  const descriptor = openSync(full, "r");
  try {
    const buffer = Buffer.allocUnsafe(1024 * 1024);
    for (;;) {
      const count = readSync(descriptor, buffer, 0, buffer.length, null);
      if (count === 0) break;
      const part = buffer.subarray(0, count);
      content.update(part);
      blob?.update(part);
    }
  } finally {
    closeSync(descriptor);
  }
  return { key: content.digest("hex").slice(0, KEY_CHARS), id: blob?.digest("hex") };
}

/**
 * Reads one file of the tree.
 *
 * @param {string} full
 * @param {"sha1" | "sha256" | null} format how the repository names an object, when the
 *   history is read too
 * @returns {{ bytes: Buffer, id?: string } | { rule: string, problem: string, key?: string, id?: string }}
 */
function readTreeFile(full, format) {
  try {
    const stat = lstatSync(full);
    if (!stat.isFile()) {
      return { rule: "file", problem: "a link or special file: publish regular files only" };
    }
    if (stat.size > MAX_FILE_BYTES) {
      const problem = `a file over ${MAX_FILE_BYTES} bytes: review it by hand`;
      return { rule: "by-hand", problem, ...hashLargeFile(full, stat.size, format) };
    }
    const bytes = readFileSync(full);
    return { bytes, id: format === null ? undefined : blobId(bytes, format) };
  } catch {
    return { rule: "file", problem: "a file that could not be read" };
  }
}

/**
 * What every part of the screen shares: the findings, the allow file and the way a path is
 * shown.
 */
function openBook(root, compiled) {
  const findings = [];
  const seen = new Set();
  // Every line that broke a rule in the tree, so that the history does not report it again.
  const treeKeys = new Set();
  const used = new Set();
  let allowed = 0;

  // The allow file: "<file>::<rule>::<key>" with the reason why that line may break that rule.
  const allowFile = readJsonObject(join(root, ALLOW_FILE));
  const allow = allowFile.value ?? {};
  const allowProblem = (what) => findings.push({ file: ALLOW_FILE, line: 0, rule: "allow", what });
  if (allowFile.error !== null) allowProblem(allowFile.error);
  Object.entries(allow).forEach(([key, reason], at) => {
    const parts = key.split("::");
    if (parts.length !== 3) {
      allowProblem(`entry ${at + 1} is not written as <file>::<rule>::<line key>`);
    } else if (!ALLOWABLE.has(parts[1])) {
      allowProblem(`entry ${at + 1} names a rule that cannot be allowed`);
    } else if (typeof reason !== "string" || reason.trim() === "") {
      allowProblem(`entry ${at + 1} has no reason`);
    }
  });

  const isAllowed = (rule, key) => {
    const reason = allow[key];
    if (!ALLOWABLE.has(rule) || typeof reason !== "string" || reason.trim() === "") return false;
    used.add(key);
    allowed += 1;
    return true;
  };

  /** The built-in rules that one part of a path breaks: a name can be an address or a key. */
  const partHits = (part) => lineHits(part, true, NO_LISTS);

  /**
   * A path as a finding shows it: every part hidden that holds a private phrase or name, or
   * that breaks a built-in rule, and no character that a terminal acts on.
   */
  const mask = (path) => {
    const folded = fold(path);
    const spans = [];
    let from = 0;
    for (const part of folded.split("/")) {
      if (partHits(part).length > 0) spans.push([from, from + part.length]);
      from += part.length + 1;
    }
    for (const list of compiled.all) {
      for (const pattern of list.each) {
        for (const match of folded.matchAll(pattern)) {
          if (match[0] === "") continue;
          // The whole part between two `/` is hidden: a piece of it could still say too much.
          const start = folded.lastIndexOf("/", match.index) + 1;
          const end = folded.indexOf("/", match.index + match[0].length);
          spans.push([start, end === -1 ? folded.length : end]);
        }
      }
    }
    if (spans.length === 0) return printable(path);
    spans.sort((a, b) => a[0] - b[0]);
    let shown = "";
    let at = 0;
    for (const [start, end] of spans) {
      if (end <= at) continue;
      if (start >= at) shown += `${folded.slice(at, start)}***`;
      at = end;
    }
    return printable(shown + folded.slice(at));
  };

  /** What a path breaks: the private lists, and with each of its parts the built-in rules. */
  const pathHits = (path) => {
    const folded = fold(path);
    /** @type {Map<string, string>} */
    const hits = new Map();
    for (const list of compiled.all) {
      if (list.tests.some((pattern) => pattern.test(folded))) hits.set(list.rule, list.what);
    }
    for (const part of path.split("/")) {
      for (const hit of partHits(part)) if (!hits.has(hit.rule)) hits.set(hit.rule, hit.what);
    }
    return [...hits].map(([rule, what]) => ({ rule, what: `${what}, in the path` }));
  };

  /**
   * Records one finding of the tree.
   *
   * @param {string} [shortKey] the last part of the allow key, for a finding that may be allowed
   */
  const add = (file, line, rule, what, shortKey) => {
    const key = shortKey === undefined ? undefined : `${file}::${rule}::${shortKey}`;
    if (key !== undefined) {
      treeKeys.add(key);
      if (isAllowed(rule, key)) return;
    }
    const id = `${file}:${line}:${rule}`;
    if (seen.has(id)) return;
    seen.add(id);
    const shown = mask(file);
    // The key of a file with a private phrase in its path would print that phrase.
    const keys = key !== undefined && ALLOWABLE.has(rule) && shown === file ? { keys: [key] } : {};
    findings.push({ file: shown, line, rule, what, ...keys });
  };

  /** Reports every entry of the allow file that allowed nothing. */
  const reportUnused = () => {
    Object.keys(allow).forEach((key, at) => {
      if (key.split("::").length === 3 && !used.has(key)) {
        allowProblem(`entry ${at + 1} allows nothing: remove it`);
      }
    });
  };

  return {
    findings,
    treeKeys,
    isAllowed,
    mask,
    pathHits,
    add,
    reportUnused,
    allowed: () => allowed,
  };
}

/** The allow key of a hit: the one it brings, or the key of its line. */
function shortKeyOf(hit) {
  return hit.key ?? (hit.text === undefined ? undefined : lineKey(hit.text));
}

/**
 * Screens the files of the working tree.
 *
 * @returns {{ mode: "git" | "walk", files: string[], blobIds: Set<string> }} `blobIds` names
 *   the files as git stores them, so that the history does not read the same bytes again
 */
function screenTree(root, book, compiled, format) {
  const { mode, files, absent } = listFiles(root);
  const blobIds = new Set();
  for (const file of files) {
    for (const hit of book.pathHits(file)) book.add(file, 0, hit.rule, hit.what);
    if (absent.has(file)) {
      const what = "a tracked file that is not checked out: check it out, or read the history too";
      book.add(file, 0, "file", what);
      continue;
    }
    const read = readTreeFile(join(root, file), format);
    if (read.id !== undefined) blobIds.add(read.id);
    if (read.bytes === undefined) {
      book.add(file, 0, read.rule, read.problem, read.key);
      continue;
    }
    screenBytes(read.bytes, LICENCE_FILE.test(file), compiled, (hit) =>
      book.add(file, hit.line, hit.rule, hit.what, shortKeyOf(hit)),
    );
  }
  return { mode, files, blobIds };
}

/**
 * Checks that the history can be read as it is stored, and says how the repository names an
 * object.
 *
 * @returns {{ format: "sha1" | "sha256", shallow: boolean }} `shallow` is true for a clone
 *   that holds only the newest part of its history
 * @throws {ScreenError} when this is no git work tree, not its top directory, or a repository
 *   with a grafts file
 */
function historyFormat(root) {
  const prefix = git(root, ["rev-parse", "--show-prefix"]);
  if (prefix.status !== 0 || typeof prefix.stdout !== "string") {
    throw new ScreenError("The history could not be read: this is not a git work tree.");
  }
  if (prefix.stdout.trim() !== "") {
    throw new ScreenError(
      "The history could not be read: start the screen in the top directory of the repository.",
    );
  }
  // A grafts file gives a commit other parents than the ones that a push sends.
  const grafts = gitText(root, ["rev-parse", "--git-path", "info/grafts"], "git rev-parse").trim();
  let grafted = "";
  try {
    grafted = readFileSync(resolve(root, grafts), "utf8");
  } catch {
    // No grafts file, which is the usual case.
  }
  if (grafted.split("\n").some((line) => line.trim() !== "" && !line.trim().startsWith("#"))) {
    throw new ScreenError(
      "The history could not be read: the repository has a grafts file, which changes the parents that git reads. Remove it first.",
    );
  }
  const said = (args) => {
    const answer = git(root, ["rev-parse", ...args]);
    return typeof answer.stdout === "string" ? answer.stdout.trim() : "";
  };
  return {
    format: said(["--show-object-format"]) === "sha256" ? "sha256" : "sha1",
    shallow: said(["--is-shallow-repository"]) === "true",
  };
}

/**
 * Every object that a push can send: what the branches, the tags and the other references
 * reach, and what the index holds for the next commit.
 *
 * @returns {{ id: string, type: "blob" | "tree" | "commit" | "tag", size: number }[]}
 */
function reachableObjects(root) {
  const listed = gitText(
    root,
    ["rev-list", "--all", "--objects", "--indexed-objects", "--no-object-names"],
    "git rev-list",
  );
  const ids = [...new Set(listed.split("\n").filter((line) => OBJECT_ID.test(line)))];
  if (ids.length === 0) return [];
  const checked = gitText(root, ["cat-file", "--batch-check"], "git cat-file", {
    input: `${ids.join("\n")}\n`,
  });
  const objects = [];
  for (const line of checked.split("\n")) {
    if (line === "") continue;
    const [id, type, size] = line.split(" ");
    const known = ["blob", "tree", "commit", "tag"].includes(type) && /^\d+$/.test(size ?? "");
    if (!OBJECT_ID.test(id) || !known) {
      throw new ScreenError(
        "The history could not be read: git names an object that it does not hold.",
      );
    }
    objects.push({ id, type, size: Number(size) });
  }
  return objects;
}

/**
 * Reads objects from the store of git, some at a time, as `{ id, type, size, bytes }`.
 *
 * @param {{ bytes?: number, count?: number }} [chunk] the most bytes and the most objects of
 *   one call of git
 */
function* readObjects(root, objects, chunk = {}) {
  for (const batch of batchesOf(objects, chunk)) yield* readBatch(root, batch);
}

/**
 * Divides objects into the groups that one call of git reads each: a group holds at most so
 * many objects and so many bytes, and an object that is larger than that stands alone.
 *
 * @template {{ size: number }} T
 * @param {Iterable<T>} objects
 * @param {{ bytes?: number, count?: number }} [chunk]
 * @returns {Generator<T[]>}
 */
export function* batchesOf(objects, chunk = {}) {
  const mostBytes = chunk.bytes ?? READ_CHUNK_BYTES;
  const mostCount = chunk.count ?? READ_CHUNK_COUNT;
  let batch = [];
  let bytes = 0;
  for (const object of objects) {
    const full = bytes + object.size > mostBytes || batch.length >= mostCount;
    if (batch.length > 0 && full) {
      yield batch;
      batch = [];
      bytes = 0;
    }
    batch.push(object);
    bytes += object.size;
  }
  if (batch.length > 0) yield batch;
}

function* readBatch(root, batch) {
  const input = `${batch.map((object) => object.id).join("\n")}\n`;
  const answer = git(root, ["cat-file", "--batch"], { input, bytes: true });
  if (answer.status !== 0 || !Buffer.isBuffer(answer.stdout)) {
    throw new ScreenError("The history could not be read: git cat-file failed.");
  }
  yield* splitBatch(answer.stdout, batch);
}

/**
 * Divides what `git cat-file --batch` wrote into the objects that were asked for. Each object
 * must come back under its own identifier, kind and size: an answer that is shifted by one
 * byte would be screened as other text than git holds.
 *
 * @param {Buffer} out
 * @param {{ id: string, type: string, size: number }[]} batch
 * @throws {ScreenError} when an answer is not the one that was asked for
 */
export function* splitBatch(out, batch) {
  let at = 0;
  for (const object of batch) {
    const end = out.indexOf(10, at);
    const header = end === -1 ? "" : out.toString("latin1", at, end);
    if (header !== `${object.id} ${object.type} ${object.size}`) {
      throw new ScreenError(
        "The history could not be read: git cat-file gave an answer that was not asked for.",
      );
    }
    const start = end + 1;
    if (start + object.size > out.length) {
      throw new ScreenError("The history could not be read: git cat-file ended too early.");
    }
    yield { ...object, bytes: out.subarray(start, start + object.size) };
    at = start + object.size + 1;
  }
}

/**
 * The entries of a tree object: for each the kind, the name and the identifier.
 *
 * @param {Buffer} bytes
 * @param {number} idBytes how many bytes an identifier takes
 * @returns {{ mode: string, name: string, raw: Buffer, id: string }[]}
 */
function parseTree(bytes, idBytes) {
  const entries = [];
  let at = 0;
  while (at < bytes.length) {
    const space = bytes.indexOf(32, at);
    const zero = space === -1 ? -1 : bytes.indexOf(0, space + 1);
    if (zero === -1 || zero + 1 + idBytes > bytes.length) {
      throw new ScreenError(
        "The history could not be read: a tree object is not written as git writes one.",
      );
    }
    const raw = bytes.subarray(space + 1, zero);
    entries.push({
      mode: bytes.toString("latin1", at, space),
      name: raw.toString("utf8"),
      raw,
      id: bytes.toString("hex", zero + 1, zero + 1 + idBytes),
    });
    at = zero + 1 + idBytes;
  }
  return entries;
}

/**
 * Walks every tree from the top directories down and calls `visit` with each entry and its
 * path. A tree is walked once, under the first path that leads to it. Under every other name
 * of it, `pair` gets that name with each entry, so that a phrase that is divided between the
 * name of a directory and the name of a file in it is still seen.
 *
 * @param {Map<string, ReturnType<typeof parseTree>>} trees
 * @param {(entry: ReturnType<typeof parseTree>[number], path: string) => void} visit
 * @param {(path: string) => void} pair
 */
function walkTrees(trees, visit, pair) {
  /** @type {Map<string, Set<string>>} the names of each tree that is a directory of another */
  const names = new Map();
  for (const entries of trees.values()) {
    for (const entry of entries) {
      if (entry.mode !== TREE_MODE) continue;
      names.set(entry.id, (names.get(entry.id) ?? new Set()).add(entry.name));
    }
  }
  const queue = [];
  for (const id of trees.keys()) if (!names.has(id)) queue.push({ id, prefix: "", name: null });
  const seen = new Set(queue.map((item) => item.id));
  for (let at = 0; at < queue.length; at += 1) {
    const { id, prefix, name } = queue[at];
    const entries = trees.get(id) ?? [];
    for (const entry of entries) {
      const path = `${prefix}${entry.name}`;
      visit(entry, path);
      if (entry.mode === TREE_MODE && !seen.has(entry.id)) {
        seen.add(entry.id);
        queue.push({ id: entry.id, prefix: `${path}/`, name: entry.name });
      }
    }
    for (const other of names.get(id) ?? []) {
      if (other === name) continue;
      for (const entry of entries) pair(`${other}/${entry.name}`);
    }
  }
}

/**
 * Screens what a push can send beside the files of the tree. Every object is read as git
 * stores it, so that no setting, no renamed file and no replaced object can hide one.
 *
 * @param {ReturnType<typeof screenTree>} tree
 * @returns {{ commits: number, objects: number }}
 */
function screenHistory(root, book, compiled, tree, chunk) {
  const objects = reachableObjects(root);
  const read = (wanted) => readObjects(root, wanted, chunk);
  const ofType = (...types) => objects.filter((object) => types.includes(object.type));
  const idBytes = (objects[0]?.id.length ?? 40) / 2;

  /** @type {Map<string, { file: string, rule: string, what: string, count: number, keys: Set<string> }>} */
  const groups = new Map();
  /**
   * Counts one hit of the history.
   *
   * @param {string} place what the finding names, such as `commit 1a2b3c4`
   * @param {string} keyFile the file part of the allow key
   * @param {boolean} showKey false when the key would print a private part of a path
   * @param {Hit} hit
   * @param {string} [what] the description, when it says more than the hit does
   */
  const note = (place, keyFile, showKey, hit, what = hit.what) => {
    const shortKey = shortKeyOf(hit);
    const key = shortKey === undefined ? undefined : `${keyFile}::${hit.rule}::${shortKey}`;
    if (key !== undefined && (book.treeKeys.has(key) || book.isAllowed(hit.rule, key))) return;
    const id = `${place}\0${hit.rule}`;
    const group = groups.get(id) ?? {
      file: place,
      rule: hit.rule,
      what,
      count: 0,
      keys: new Set(),
    };
    group.count += 1;
    if (key !== undefined && showKey && ALLOWABLE.has(hit.rule)) group.keys.add(key);
    groups.set(id, group);
  };

  // The paths that the tree check has read: every file, and every directory above one.
  const treePaths = new Set();
  for (const file of tree.files) {
    for (let cut = file.length; cut !== -1; cut = file.lastIndexOf("/", cut - 1)) {
      treePaths.add(file.slice(0, cut));
    }
  }
  const pathsRead = new Set();
  const notePath = (path) => {
    if (treePaths.has(path) || pathsRead.has(path)) return;
    pathsRead.add(path);
    for (const hit of book.pathHits(path)) {
      const file = `history: ${book.mask(path)}`;
      const id = `${file}\0${hit.rule}\0path`;
      if (groups.has(id)) continue;
      groups.set(id, { file, rule: hit.rule, what: hit.what, count: 0, keys: new Set() });
    }
  };

  // 1. Every name of a file or a directory, from the trees themselves and from the index.
  /** @type {Map<string, string>} one path for each stored file */
  const pathOf = new Map();
  const trees = new Map();
  for (const object of read(ofType("tree"))) {
    trees.set(object.id, parseTree(object.bytes, idBytes));
  }
  walkTrees(
    trees,
    (entry, path) => {
      if (!Buffer.from(entry.name, "utf8").equals(entry.raw)) {
        const what = "a file name that is not written in UTF-8: review it by hand";
        note("history: file names", "names", true, {
          line: 0,
          rule: "by-hand",
          what,
          key: contentKey(entry.raw),
        });
      }
      notePath(path);
      const file = entry.mode !== TREE_MODE && entry.mode !== LINK_TO_REPOSITORY_MODE;
      if (file && !pathOf.has(entry.id)) pathOf.set(entry.id, path);
    },
    notePath,
  );
  const staged = gitText(root, ["ls-files", "-s", "-z"], "git ls-files");
  for (const record of staged.split("\0")) {
    const tab = record.indexOf("\t");
    if (tab === -1) continue;
    const [, id] = record.slice(0, tab).split(" ");
    const path = record.slice(tab + 1);
    notePath(path);
    if (!pathOf.has(id)) pathOf.set(id, path);
  }

  // 2. Every commit and every tag: its message, and the names and addresses in it.
  for (const object of read(ofType("commit", "tag"))) {
    const short = object.id.slice(0, SHORT_ID);
    const text = normalizeText(object.bytes.toString("utf8"));
    screenText(text, false, compiled, (hit) => {
      if (object.type === "commit") {
        const what = `${hit.what}, in the message or the names of a commit`;
        note(`commit ${short}`, `commit:${short}`, true, hit, what);
      } else {
        const what = `${hit.what}, in the name or the message of a branch or a tag`;
        note("branches and tags", "refs", true, hit, what);
      }
    });
  }

  // 3. The names of branches and tags. A name is one line.
  for (const name of gitText(
    root,
    ["for-each-ref", "--format=%(refname)"],
    "git for-each-ref",
  ).split("\n")) {
    for (const hit of lineHits(name, false, compiled)) {
      const what = `${hit.what}, in the name or the message of a branch or a tag`;
      note("branches and tags", "refs", true, { line: 0, ...hit, text: name }, what);
    }
  }

  // 4. Every stored version of every file, but the ones that the tree check has read.
  const place = (object) => {
    const path = pathOf.get(object.id) ?? "a file without a name";
    const shown = book.mask(path);
    const file = `history: ${shown} (version ${object.id.slice(0, SHORT_ID)})`;
    return { path, file, showKey: shown === path };
  };
  const versions = ofType("blob").filter((object) => !tree.blobIds.has(object.id));
  for (const object of versions.filter((version) => version.size > MAX_FILE_BYTES)) {
    const { path, file, showKey } = place(object);
    const what = `a file over ${MAX_FILE_BYTES} bytes: review it by hand`;
    const key = object.id.slice(0, KEY_CHARS);
    note(file, path, showKey, { line: 0, rule: "by-hand", what, key });
  }
  for (const object of read(versions.filter((version) => version.size <= MAX_FILE_BYTES))) {
    const { path, file, showKey } = place(object);
    screenBytes(object.bytes, LICENCE_FILE.test(path), compiled, (hit) =>
      note(file, path, showKey, hit),
    );
  }

  const byPlace = (a, b) => (a.file < b.file ? -1 : a.file > b.file ? 1 : a.rule < b.rule ? -1 : 1);
  for (const group of [...groups.values()].sort(byPlace)) {
    const lines = group.count < 2 ? "" : `, in ${group.count} lines`;
    const keys = group.keys.size === 0 ? {} : { keys: [...group.keys].sort() };
    book.findings.push({
      file: group.file,
      line: 0,
      rule: group.rule,
      what: `${group.what}${lines}`,
      ...keys,
    });
  }
  return { commits: ofType("commit").length, objects: objects.length };
}

/**
 * Screens every file under a directory and, when asked, the history that git would push.
 *
 * @param {string} root
 * @param {{ found: boolean, blockTerms: string[], exclude: string[], extra: string[] }} lists
 * @param {{ history?: boolean, chunk?: { bytes?: number, count?: number } }} [options] `chunk`
 *   sets how much one call of git hands over, for a test
 * @returns {{
 *   findings: { file: string, line: number, rule: string, what: string, keys?: string[] }[],
 *   files: number, commits: number, objects: number, allowed: number, mode: "git" | "walk",
 *   shallow: boolean,
 * }} `keys` holds the allow keys of a finding that the allow file may allow. `commits` and
 *   `objects` count what the history check read. `shallow` is true for a clone that holds
 *   only the newest part of its history.
 * @throws {ScreenError} when a list holds a bad entry, or the files or the history cannot be read
 */
export function screen(root, lists, options = {}) {
  const compiled = compileLists(lists);
  const history = options.history === true;
  const repository = history ? historyFormat(root) : null;
  const format = repository?.format ?? null;
  const book = openBook(root, compiled);
  const tree = screenTree(root, book, compiled, format);
  let read = { commits: 0, objects: 0 };
  if (history) {
    read = screenHistory(root, book, compiled, tree, options.chunk);
    // Only with the history is every use of an entry known.
    book.reportUnused();
  }
  return {
    findings: book.findings,
    files: tree.files.length,
    ...read,
    allowed: book.allowed(),
    mode: tree.mode,
    shallow: repository?.shallow === true,
  };
}

function parseArgs(argv, env) {
  const options = {
    root: resolve(HERE, ".."),
    config: join(homedir(), ".skaas", "config.json"),
    terms: (env.SKAAS_SCREEN_TERMS ?? "").trim() === "" ? undefined : env.SKAAS_SCREEN_TERMS.trim(),
    requireLists: false,
    history: false,
    keys: false,
    json: false,
    help: false,
  };
  const flags = {
    "--require-lists": "requireLists",
    "--history": "history",
    "--keys": "keys",
    "--json": "json",
  };
  const values = { "--root": "root", "--config": "config", "--terms": "terms" };
  for (let at = 0; at < argv.length; at += 1) {
    const arg = argv[at];
    const cut = arg.indexOf("=");
    const name = cut === -1 ? arg : arg.slice(0, cut);
    if (arg === "-h" || arg === "--help") options.help = true;
    else if (flags[arg] !== undefined) options[flags[arg]] = true;
    else if (values[name] !== undefined) {
      if (cut === -1) at += 1;
      const value = cut === -1 ? argv[at] : arg.slice(cut + 1);
      // The next option is no value: `--config --require-lists` would lose the second one.
      const missing = value === undefined || value === "" || (cut === -1 && value.startsWith("-"));
      if (missing) return { error: `${name} needs a value.` };
      options[values[name]] = resolve(value);
    } else return { error: "An argument is not one that the screen knows." };
  }
  return { options };
}

/** The last line of the report: how much was screened, with what, and the result. */
function summaryLine(report, lists, counts, history) {
  const listed = lists.found
    ? `${lists.blockTerms.length} block terms, ${lists.exclude.length} exclude patterns`
    : "private lists not read";
  const nothing = lists.found ? "Nothing found." : "Nothing found by the built-in rules.";
  const total = report.findings.length;
  const rules = Object.entries(counts)
    .map(([rule, count]) => `${rule} ${count}`)
    .join(", ");
  const found = total === 0 ? nothing : `${total} finding${total === 1 ? "" : "s"}: ${rules}.`;
  const source =
    report.mode === "git" ? "the files that git lists" : "every file: no git work tree";
  const read = history
    ? `, and the history: ${report.commits} commit${report.commits === 1 ? "" : "s"}, ${report.objects} stored objects`
    : "";
  const allowedNote = report.allowed > 0 ? `${report.allowed} allowed with a reason. ` : "";
  return (
    `${report.files} files screened (${source})${read}. ` +
    `Lists: ${listed}, ${lists.extra.length} extra terms. ${allowedNote}${found}`
  );
}

/**
 * Runs the screen for a command line.
 *
 * @param {readonly string[]} argv the arguments after the script
 * @param {Record<string, string | undefined>} [env]
 * @returns {number} the exit code
 */
export function main(argv, env = process.env) {
  const parsed = parseArgs(argv, env);
  if (parsed.error !== undefined) {
    process.stderr.write(`${parsed.error}\n${USAGE}`);
    return 2;
  }
  const { options } = parsed;
  if (options.help) {
    process.stdout.write(USAGE);
    return 0;
  }
  const stop = (message) => {
    if (options.json) {
      process.stdout.write(`${JSON.stringify({ ok: false, error: message }, null, 2)}\n`);
    }
    process.stderr.write(`${message} Nothing was screened: do not publish.\n`);
    return 2;
  };
  let lists;
  let report;
  try {
    if (!statSync(options.root, { throwIfNoEntry: false })?.isDirectory()) {
      return stop("The root is not a directory.");
    }
    lists = readLists(options.config, options.terms);
    if (options.requireLists && !lists.found) {
      return stop(
        "The SKaaS configuration file could not be read, or it does not hold a block list with entries and an exclude list, so what is private is unknown.",
      );
    }
    report = screen(options.root, lists, { history: options.history });
  } catch (error) {
    // Only a ScreenError has a message that is safe to print.
    return stop(
      error instanceof ScreenError
        ? error.message
        : `The screen failed (${error?.code ?? error?.name ?? "error"}).`,
    );
  }
  if (report.files === 0) return stop("The tree holds no file.");

  const counts = {};
  for (const finding of report.findings) counts[finding.rule] = (counts[finding.rule] ?? 0) + 1;
  if (!lists.found) {
    process.stderr.write(
      "Note: the private lists were not read, so only the built-in rules and the extra terms ran. Screen a release with --require-lists.\n",
    );
  }
  if (report.shallow) {
    process.stderr.write(
      "Note: this is a shallow clone, so only the part of the history that is here was read.\n",
    );
  }
  const ok = report.findings.length === 0;
  if (options.json) {
    const summary = {
      ok,
      // False when the private lists were not read: the built-in rules alone screen no release.
      complete: lists.found,
      files: report.files,
      mode: report.mode,
      commits: options.history ? report.commits : null,
      objects: options.history ? report.objects : null,
      shallow: report.shallow,
      lists: {
        found: lists.found,
        blockTerms: lists.blockTerms.length,
        exclude: lists.exclude.length,
        extra: lists.extra.length,
      },
      allowed: report.allowed,
      counts,
      findings: report.findings,
    };
    process.stdout.write(`${JSON.stringify(summary, null, 2)}\n`);
    return ok ? 0 : 1;
  }
  const out = [];
  for (const finding of report.findings) {
    const where = finding.line > 0 ? `${finding.file}:${finding.line}` : finding.file;
    out.push(`FAIL ${where} [${finding.rule}] ${finding.what}`);
    if (options.keys) for (const key of finding.keys ?? []) out.push(`  KEY ${key}`);
  }
  out.push(summaryLine(report, lists, counts, options.history));
  process.stdout.write(`${out.join("\n")}\n`);
  return ok ? 0 : 1;
}

if (isMainModule(import.meta)) {
  // The exit code is set and the process ends by itself, so that output to a pipe is not cut.
  try {
    process.exitCode = main(process.argv.slice(2));
  } catch (error) {
    process.stderr.write(
      `The screen failed (${error?.code ?? error?.name ?? "error"}). Nothing was screened: do not publish.\n`,
    );
    process.exitCode = 2;
  }
}
