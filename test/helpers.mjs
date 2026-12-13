// What the tests share: temporary directories that are removed after the run, small trees of
// files, and stand-ins for the `skaas` tool.
import { chmodSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import process from "node:process";
import { after } from "node:test";
import { fileURLToPath } from "node:url";

/** The root of this repository. */
export const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");

/** Tests that start a `/bin/sh` script are skipped on Windows. */
export const POSIX_ONLY = { skip: process.platform === "win32" ? "needs /bin/sh" : false };

const made = [];
after(() => {
  for (const dir of made) rmSync(dir, { recursive: true, force: true });
});

/** A new empty directory that is removed when the test file ends. */
export function tempDir(name) {
  const dir = mkdtempSync(join(tmpdir(), `skaas-hermes-${name}-`));
  made.push(dir);
  return dir;
}

/**
 * Writes files into a directory. A value of null leaves the file out.
 *
 * @param {string} root
 * @param {Record<string, string | null>} files paths below the root, with their content
 * @returns {string} the root
 */
export function writeTree(root, files) {
  for (const [file, content] of Object.entries(files)) {
    if (content === null) continue;
    mkdirSync(dirname(join(root, file)), { recursive: true });
    writeFileSync(join(root, file), content);
  }
  return root;
}

/** A new temporary directory with the given files. */
export function tree(name, files) {
  return writeTree(tempDir(name), files);
}

/**
 * Writes an executable shell script.
 *
 * @param {string} dir an existing directory
 * @param {string} name the file name, such as `skaas`
 * @param {string} body the commands after the `#!/bin/sh` line
 * @returns {string} the full path of the script
 */
export function script(dir, name, body) {
  mkdirSync(dir, { recursive: true });
  const file = join(dir, name);
  writeFileSync(file, `#!/bin/sh\n${body}\n`);
  chmodSync(file, 0o755);
  return file;
}

/** A promise that resolves after the given milliseconds. */
export function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
