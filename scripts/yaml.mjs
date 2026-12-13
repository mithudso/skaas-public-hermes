// A reader for the small part of YAML that this pack uses: the frontmatter of a skill, the plugin
// manifest and the MCP entries. It has no dependency, so the lint runs where only Node is installed.
//
// It reads: comments, `key: value` pairs, mappings nested by indentation, block lists (`- item`
// and `- key: value`), flow lists (`[a, "b"]`), plain and quoted text, booleans, integers and null.
// It refuses what it does not read (block scalars, anchors, flow mappings, tabs) with an error, so
// that a file in a shape that Hermes reads and this reader does not is a failure and not a pass.

/** @typedef {string | number | boolean | null | YamlList | YamlMap} YamlValue */
/** @typedef {YamlValue[]} YamlList */
/** @typedef {{ [key: string]: YamlValue }} YamlMap */

export class YamlError extends Error {
  /** @param {string} message @param {number} line */
  constructor(message, line) {
    super(`line ${line}: ${message}`);
    this.line = line;
  }
}

/** Removes a comment that starts outside quotes. */
function stripComment(text) {
  let quote = "";
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (quote) {
      if (char === "\\" && quote === '"') i += 1;
      else if (char === quote) quote = "";
    } else if (char === '"' || char === "'") quote = char;
    else if (char === "#" && (i === 0 || /\s/.test(text[i - 1]))) return text.slice(0, i);
  }
  return text;
}

/** One scalar: quoted text, a boolean, an integer, null, or plain text. */
function scalar(text, line) {
  const value = text.trim();
  if (value === "") return null;
  if (value.startsWith('"')) {
    if (value.length < 2 || !value.endsWith('"'))
      throw new YamlError("a quote is not closed", line);
    try {
      return JSON.parse(value);
    } catch {
      throw new YamlError(
        "a double-quoted text holds an escape that this reader does not know",
        line,
      );
    }
  }
  if (value.startsWith("'")) {
    if (value.length < 2 || !value.endsWith("'"))
      throw new YamlError("a quote is not closed", line);
    return value.slice(1, -1).replaceAll("''", "'");
  }
  if (/^[|>&*!{]/.test(value))
    throw new YamlError(`"${value[0]}" starts a YAML form that this reader does not read`, line);
  if (value.startsWith("[")) return flowList(value, line);
  if (value === "true") return true;
  if (value === "false") return false;
  if (value === "null" || value === "~") return null;
  if (/^-?\d+$/.test(value)) return Number(value);
  return value;
}

function flowList(text, line) {
  if (!text.endsWith("]")) throw new YamlError("a list is not closed on its line", line);
  const inner = text.slice(1, -1);
  const items = [];
  let current = "";
  let quote = "";
  for (let i = 0; i < inner.length; i += 1) {
    const char = inner[i];
    if (quote) {
      current += char;
      if (char === "\\" && quote === '"') {
        i += 1;
        current += inner[i] ?? "";
      } else if (char === quote) quote = "";
    } else if (char === '"' || char === "'") {
      quote = char;
      current += char;
    } else if (char === ",") {
      items.push(current);
      current = "";
    } else current += char;
  }
  if (quote) throw new YamlError("a quote is not closed", line);
  if (current.trim() !== "") items.push(current);
  return items.map((item) => scalar(item, line));
}

/** Splits `key: rest` at the first colon that ends a key. */
function splitKey(text) {
  const match = /^((?:"(?:[^"\\]|\\.)*"|'[^']*'|[^\s:#'"][^:]*?))\s*:(?:\s+(.*))?$/.exec(text);
  if (match === null) return null;
  const key = match[1].startsWith('"') || match[1].startsWith("'") ? scalar(match[1], 0) : match[1];
  return [String(key), match[2] ?? ""];
}

/**
 * Parses YAML text.
 *
 * @param {string} source
 * @returns {YamlValue}
 * @throws {YamlError} for a form that this reader does not read
 */
export function parseYaml(source) {
  const rows = [];
  source.split(/\r?\n/).forEach((raw, index) => {
    if (raw.includes("\t") && /^\s*\t/.test(raw))
      throw new YamlError("a tab indents a line", index + 1);
    const text = stripComment(raw).replace(/\s+$/, "");
    if (text.trim() === "" || text.trim() === "---") return;
    rows.push({
      indent: text.length - text.trimStart().length,
      text: text.trim(),
      line: index + 1,
    });
  });
  let position = 0;

  function block(indent) {
    const first = rows[position];
    if (first.text.startsWith("- ") || first.text === "-") return list(first.indent);
    return mapping(indent);
  }

  function list(indent) {
    const items = [];
    while (
      position < rows.length &&
      rows[position].indent === indent &&
      (rows[position].text.startsWith("- ") || rows[position].text === "-")
    ) {
      const row = rows[position];
      const rest = row.text.slice(1).trim();
      position += 1;
      if (rest === "") {
        if (position < rows.length && rows[position].indent > indent)
          items.push(block(rows[position].indent));
        else items.push(null);
      } else if (splitKey(rest) !== null && !rest.startsWith('"') && !rest.startsWith("[")) {
        // `- key: value` opens a mapping whose other keys are indented under the key.
        const inner = indent + 2;
        rows.splice(position, 0, { indent: inner, text: rest, line: row.line });
        items.push(mapping(inner));
      } else items.push(scalar(rest, row.line));
    }
    return items;
  }

  function mapping(indent) {
    /** @type {YamlMap} */
    const map = {};
    while (position < rows.length && rows[position].indent === indent) {
      const row = rows[position];
      if (row.text.startsWith("- ")) break;
      const pair = splitKey(row.text);
      if (pair === null)
        throw new YamlError(`expected "key: value", found "${row.text.slice(0, 40)}"`, row.line);
      const [key, rest] = pair;
      if (Object.hasOwn(map, key)) throw new YamlError(`the key "${key}" stands twice`, row.line);
      position += 1;
      if (rest.trim() === "") {
        const next = rows[position];
        if (
          next !== undefined &&
          (next.indent > indent || (next.indent === indent && next.text.startsWith("- ")))
        ) {
          map[key] = next.indent === indent ? list(indent) : block(next.indent);
        } else map[key] = null;
      } else map[key] = scalar(rest, row.line);
    }
    if (position < rows.length && rows[position].indent > indent) {
      throw new YamlError("a line is indented more than its key allows", rows[position].line);
    }
    return map;
  }

  if (rows.length === 0) return {};
  const result = block(rows[0].indent);
  if (position < rows.length)
    throw new YamlError(
      "a line is indented less than the line before it allows",
      rows[position].line,
    );
  return result;
}

/**
 * Splits a Markdown file into its frontmatter text and its body.
 *
 * @param {string} source
 * @returns {{ front: string, body: string, frontLines: number } | null} null without frontmatter
 */
export function splitFrontmatter(source) {
  const match = /^---\r?\n([\s\S]*?)\r?\n---[ \t]*(?:\r?\n|$)/.exec(source);
  if (match === null) return null;
  return {
    front: match[1],
    body: source.slice(match[0].length),
    frontLines: match[0].split("\n").length - 1,
  };
}
