#!/usr/bin/env node
// Runs the tests of the skills' helper scripts and of the plugin: every directory under skills/ (and
// test/plugin) that git tracks a `test_*.py` file in, with
// `python -I -m unittest discover -s . -p 'test_*.py' -q` in that directory. The scripts promise
// Python 3.9, which macOS ships, so every directory runs on each interpreter that this machine has:
// the first `python3` or `python` on the PATH and, when it is installed and not the same program,
// the 3.9 of `/usr/bin/python3`. The push workflow runs the same tests.
//
// Usage: node scripts/python-tests.mjs
// Exit code 0 when every directory passes on every interpreter, 1 when one fails, 2 when no Python
// or git is found.
import { spawnSync } from "node:child_process";
import { dirname, join, resolve } from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";
import { isMainModule } from "./lib.mjs";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
/** The oldest Python that the scripts of the skills support, and where macOS keeps it. */
export const OLDEST = "3.9";
export const SYSTEM_PYTHON = "/usr/bin/python3";

/** `3.9` for an interpreter, or null when it does not run. */
function versionOf(program, run) {
  const probe = run(program, ["-c", "import sys; print('%d.%d' % sys.version_info[:2])"]);
  return probe.status === 0 ? probe.stdout.trim() : null;
}

/**
 * The interpreters to test with, as `{ program, version }`: the first Python 3 on the path, and
 * the system Python 3.9 when it exists and is another program than the first.
 *
 * @param {(program: string, args: string[]) => { status: number | null, stdout: string }} run
 */
export function interpreters(
  run = (program, args) => spawnSync(program, args, { encoding: "utf8" }),
) {
  const found = [];
  for (const program of ["python3", "python"]) {
    const version = versionOf(program, run);
    if (version?.startsWith("3.")) {
      found.push({ program, version });
      break;
    }
  }
  const system = versionOf(SYSTEM_PYTHON, run);
  if (system === OLDEST && !found.some((entry) => entry.version === OLDEST)) {
    found.push({ program: SYSTEM_PYTHON, version: system });
  }
  return found;
}

/** The directories that hold a tracked `test_*.py` under skills/ or in the tests of the plugin, sorted. */
function testDirectories() {
  const listed = spawnSync(
    "git",
    ["ls-files", "-z", "--", "skills/**/test_*.py", "test/plugin/test_*.py", "test/py39/test_*.py"],
    {
      cwd: ROOT,
      encoding: "utf8",
    },
  );
  if (listed.status !== 0) return null;
  const dirs = new Set(
    listed.stdout
      .split("\0")
      .filter((path) => path !== "")
      .map((path) => dirname(path)),
  );
  return [...dirs].sort();
}

function main() {
  const pythons = interpreters();
  if (pythons.length === 0) {
    console.error("python-tests: no Python 3 found (tried python3 and python).");
    return 2;
  }
  const dirs = testDirectories();
  if (dirs === null) {
    console.error("python-tests: git ls-files failed; run this inside the repository.");
    return 2;
  }
  let failed = 0;
  for (const { program, version } of pythons) {
    for (const dir of dirs) {
      const run = spawnSync(
        program,
        ["-I", "-m", "unittest", "discover", "-s", ".", "-p", "test_*.py", "-q"],
        {
          cwd: join(ROOT, dir),
          stdio: "inherit",
          env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" },
        },
      );
      if (run.status !== 0) {
        failed += 1;
        console.error(`python-tests: FAIL ${dir} on Python ${version}`);
      }
    }
    console.log(`python-tests: Python ${version}: ${dirs.length} directories run`);
  }
  if (!pythons.some((entry) => entry.version === OLDEST)) {
    console.log(
      `python-tests: Python ${OLDEST} is not installed here, so the oldest supported version was not run.`,
    );
  }
  console.log(`python-tests: ${failed} failure(s) in ${dirs.length * pythons.length} runs`);
  return failed === 0 ? 0 : 1;
}

if (isMainModule(import.meta)) process.exit(main());
