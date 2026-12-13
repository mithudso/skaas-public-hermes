// What the scripts of this pack share: reading a tree of files, reading JSON without a crash,
// the pattern for a path of one person's machine, and the check that a file is the one node
// was started with. No dependency.
import { existsSync, readdirSync, readFileSync, realpathSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import process from "node:process";
import { pathToFileURL } from "node:url";

/**
 * A home directory of one person, with or without a path after it: `/Users/<name>` and
 * `/home/<name>`, the Windows forms `C:\Users\<name>`, `C:/Users/<name>` and the doubled
 * backslashes of a JSON text, and `/mnt/c/Users/<name>` and `/c/Users/<name>` as Linux tools on
 * Windows write them. A placeholder name such as `/Users/example`, `/home/user` or
 * `/home/<name>` does not match, nor the account of a tool such as `/home/ubuntu` or
 * `/home/node`, and neither does `/home/` inside a web address or a lowercase `/users/` as in
 * the path of an API.
 */
export const USER_PATH =
  /(?<![\p{L}\p{N}_.~%-])(?:\/Users\/|\/home\/|\/(?:mnt\/)?[a-z]\/Users\/|[A-Za-z]:(?:\\{1,2}|\/)(?i:Users)(?:\\{1,2}|\/))(?!(?i:example|you|user|me|name|runner|shared|guest|public|default|username|your[-_]?name|ubuntu|node|vscode|linuxbrew|circleci|git|root)(?![\p{L}\p{N}._-])|<|\$|\{|%)[\p{L}\p{N}._-]+/u;

/** A text as a literal inside a regular expression. */
export function escapeRegExp(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * A text with the characters that a terminal acts on or hides written as visible codes: control
 * characters, line separators and the marks that change the direction of text.
 */
export function printable(text) {
  const unseen = /[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/gu;
  return String(text).replace(unseen, (char) => {
    const code = char.codePointAt(0).toString(16);
    return code.length <= 2 ? `\\x${code.padStart(2, "0")}` : `\\u${code.padStart(4, "0")}`;
  });
}

/** A text without a byte order mark and with `\n` line ends, as every check expects it. */
export function normalizeText(text) {
  return text.replace(/^\u{FEFF}/u, "").replace(/\r\n?/g, "\n");
}

/**
 * A function that gives the line, counted from 1, of a character index in a text. The line
 * ends are found once, so that many lookups in one long text stay fast.
 *
 * @param {string} text
 * @returns {(index: number) => number}
 */
export function lineIndex(text) {
  const ends = [];
  for (let at = text.indexOf("\n"); at !== -1; at = text.indexOf("\n", at + 1)) ends.push(at);
  return (index) => {
    let low = 0;
    let high = ends.length;
    while (low < high) {
      const middle = (low + high) >> 1;
      if (ends[middle] < index) low = middle + 1;
      else high = middle;
    }
    return low + 1;
  };
}

/**
 * Every regular file and every link under a directory, as sorted paths relative to it. Links and
 * special files are listed apart and never followed.
 *
 * @param {string} dir
 * @param {{ skipDirs?: ReadonlySet<string>, byteCode?: boolean }} [options] `skipDirs` names
 *   directories to leave out, such as `.git`. Byte code that a Python test run leaves behind is
 *   left out unless `byteCode` is true.
 * @returns {{ files: string[], links: string[] }}
 */
export function listTree(dir, options = {}) {
  const { skipDirs = new Set(), byteCode = false } = options;
  const files = [];
  const links = [];
  const walk = (at) => {
    for (const entry of readdirSync(at, { withFileTypes: true })) {
      if (skipDirs.has(entry.name)) continue;
      const full = join(at, entry.name);
      const path = relative(dir, full).split(sep).join("/");
      // A link is listed whatever its name: only a real file or directory can be byte code.
      if (entry.isSymbolicLink()) {
        links.push(path);
        continue;
      }
      const compiled = entry.isDirectory()
        ? entry.name === "__pycache__"
        : entry.name.endsWith(".pyc");
      if (compiled && !byteCode) continue;
      if (entry.isDirectory()) walk(full);
      else if (entry.isFile()) files.push(path);
      else links.push(path);
    }
  };
  if (statSync(dir, { throwIfNoEntry: false })?.isDirectory()) walk(dir);
  const byName = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  return { files: files.sort(byName), links: links.sort(byName) };
}

/**
 * Reads a JSON file that must hold an object.
 *
 * @param {string} file
 * @returns {{ value: Record<string, unknown> | null, error: string | null }} `value` and `error`
 *   are both null when the file does not exist. The error text never quotes the file's content.
 */
export function readJsonObject(file) {
  if (!existsSync(file)) return { value: null, error: null };
  let text;
  try {
    text = normalizeText(readFileSync(file, "utf8"));
  } catch (error) {
    return { value: null, error: `the file could not be read (${error?.code ?? "error"})` };
  }
  let parsed;
  try {
    parsed = JSON.parse(text);
  } catch {
    return { value: null, error: "the file is not valid JSON" };
  }
  if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
    return { value: null, error: "the file must hold one JSON object" };
  }
  return { value: parsed, error: null };
}

/**
 * True when node was started with this module, also through a linked path, and false when
 * another module imports it.
 *
 * @param {ImportMeta} meta the module's `import.meta`
 * @returns {boolean}
 */
export function isMainModule(meta) {
  if (typeof meta.main === "boolean") return meta.main;
  // A node without `import.meta.main`: compare the real path of the script with this module.
  try {
    return meta.url === pathToFileURL(realpathSync(process.argv[1] ?? "")).href;
  } catch {
    return false;
  }
}
