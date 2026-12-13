#!/usr/bin/env node
// Writes skaas.snapshot.json, the file that `hermes skills snapshot import` reads: the four taps of
// this repository (a Hermes tap walks one level under its path, and the skills sit one level lower
// in a category folder) and one identifier for each skill. `npm run lint` checks that the file is
// current.
//
// Usage: node scripts/snapshot.mjs [--root <dir>]
import { writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";
import { expectedSnapshot, skillDirs } from "./lint.mjs";

const root =
  process.argv[2] === "--root"
    ? resolve(process.argv[3])
    : resolve(dirname(fileURLToPath(import.meta.url)), "..");
const snapshot = {
  hermes_version: "2026.9.24",
  ...expectedSnapshot(skillDirs(root), "mithudso/skaas-public-hermes"),
};
writeFileSync(join(root, "skaas.snapshot.json"), `${JSON.stringify(snapshot, null, 2)}\n`);
process.stdout.write(`snapshot: ${snapshot.skills.length} skills, ${snapshot.taps.length} taps\n`);
