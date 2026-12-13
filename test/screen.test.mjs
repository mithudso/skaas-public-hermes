import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdirSync, renameSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import process from "node:process";
import { test } from "node:test";
import {
  ALLOW_FILE,
  batchesOf,
  excludePattern,
  lineKey,
  MAX_LINE_CHARS,
  readLists,
  ScreenError,
  screen,
  splitBatch,
  termPattern,
} from "../scripts/screen.mjs";
import { POSIX_ONLY, ROOT, tempDir, tree, writeTree } from "./helpers.mjs";

const SCREEN = join(ROOT, "scripts", "screen.mjs");
const none = { found: true, blockTerms: [], exclude: [], extra: [] };
const where = (report) =>
  report.findings.map((finding) => `${finding.file}:${finding.line}:${finding.rule}`);
const found = (files, lists = none) => where(screen(tree("screen", files), lists));
const rulesOf = (line, lists = none) =>
  screen(tree("screen", { "a.md": `${line}\n` }), lists).findings.map((finding) => finding.rule);
const NO_CONFIG = join(tempDir("no-config"), "config.json");
/** Runs the command without the lists and the terms file of the person's own machine. */
const run = (args, env = {}) =>
  spawnSync(process.execPath, [SCREEN, "--config", NO_CONFIG, ...args], {
    encoding: "utf8",
    env: { ...process.env, SKAAS_SCREEN_TERMS: "", ...env },
    maxBuffer: 64 * 1024 * 1024,
  });
// Sample values are put together here, so that no file of this repository holds one whole.
const token = (prefix, body) => `${prefix}${body}`;
const LEAK_LINE = `key ${token("ghp_", "c".repeat(36))}`;

// --- the built-in rules ---------------------------------------------------------------------

test("clean text has no finding", () => {
  const text = "Write to dev@example.com or see https://example.com/docs. Run on 127.0.0.1.\n";
  assert.deepEqual(found({ "a.md": text }), []);
});

test("secrets, home paths, addresses of people and private hosts are found by line", () => {
  const lines = [
    `token ${token("ghp_", "a".repeat(36))}`,
    "see /Users/alice/project/x.md",
    "mail bob@acme-corp.com",
    "connect to 192.168.200.20",
    `db at postgres://app:${token("a1", "b2")}@db.example.com/x`,
    "host build01.internal",
    token("-----BEGIN OPENSSH ", "PRIVATE KEY-----"),
  ];
  assert.deepEqual(found({ "a.md": lines.join("\n") }), [
    "a.md:1:secret",
    "a.md:2:user-path",
    "a.md:3:email",
    "a.md:4:private-host",
    "a.md:5:secret",
    "a.md:6:private-host",
    "a.md:7:secret",
  ]);
});

test("the key shapes of common services are secrets", () => {
  const shapes = [
    token("skaas_pat_", "a1".repeat(20)),
    token("skaas_svc_", "a1".repeat(20)),
    token("sk-proj-", "A1b2".repeat(20)),
    token("sk-ant-", "a1B2".repeat(8)),
    token("sk_test_", "a1B2".repeat(6)),
    token("whsec_", "a1B2".repeat(8)),
    token("GOCSPX-", "a1B2".repeat(6)),
    token("ya29.", "a1B2".repeat(6)),
    token("ASIA", "A".repeat(16)),
    token("AKIA", "A".repeat(16)),
    token("AIza", "A".repeat(35)),
    token("npm_", "a".repeat(36)),
    token("hf_", "a".repeat(34)),
    token("glpat-", "a1".repeat(12)),
    token("github_pat_", "a1".repeat(20)),
    token("-----BEGIN PGP ", "PRIVATE KEY BLOCK-----"),
    token("https://hooks.slack.com/services/T", `0001/B0001/${"a1".repeat(12)}`),
    token("eyJ", `${"a".repeat(12)}.eyJ${"b".repeat(12)}.${"c".repeat(12)}`),
    `Authorization: Bearer ${token("abc123", "def456ghi789jkl012")}`,
  ];
  for (const shape of shapes) {
    assert.deepEqual(rulesOf(`key ${shape}`), ["secret"], shape.slice(0, 8));
  }
});

test("a password or key that is written out is a secret, in quotes or in an environment file", () => {
  const written = [
    `password = '${token("Tr0ub4dor", "&3xyz")}'`,
    `"api_key": "${token("k9f2m", "7q1z8x3c5v")}"`,
    `aws_secret_access_key = "${token("wJalrXUtnFEMI", "K7MDENGbPxRfiCY")}"`,
    `DB_PASSWORD=${token("hunter2", "hunter2")}`,
    `export SERVICE_API_KEY=${token("k9f2m7q1", "z8x3c5v")}`,
    // A name that is the word alone, with or without spaces around the sign.
    `PASSWORD=${token("hunter2", "hunter2")}`,
    `TOKEN = ${token("k9f2m7q1", "z8x3")}`,
    `API_KEY="${token("k9f2m7q1", "z8x3")}"`,
    // In front of a command, and with more of the name after the word.
    `TOKEN=${token("k9f2m7q1", "z8x3")} node server.mjs`,
    `export PASSWORD=${token("hunter2", "hunter2")} && ./run.sh`,
    `SECRET_KEY_BASE=${token("k9f2m7q1", "z8x3c5v")} bin/start`,
    // A short value in quotes, under a name that ends in the word.
    `password: "${token("hunt", "er2x")}"`,
    `const dbPassword = '${token("s3cr", "3tpw")}';`,
    // A settings file without quotes.
    `password: ${token("hunter2", "hunter2")}`,
    `  client_secret: ${token("k9f2m7q1", "z8x3c5v")}  # rotate monthly`,
    `aws_secret_access_key = ${token("wJalrXUtnFEMI", "K7MDENGbPxRfiCY1")}`,
    `- token: ${token("k9f2m7q1", "z8x3")}`,
  ];
  for (const line of written) assert.deepEqual(rulesOf(line), ["secret"], line.slice(0, 16));
  const harmless = [
    "password = getpass.getpass()",
    'token = response.headers.get("authorization")',
    "api_key = os.environ['SERVICE_API_KEY']",
    'password: "<your-password>"',
    "DB_PASSWORD=${DB_PASSWORD}",
    "SERVICE_TOKEN=changeme",
    "export SERVICE_API_KEY=your-api-key-here",
    'const API_KEY = "sk_live_EXAMPLE_DO_NOT_USE";',
    "SERVICE_TOKEN=not-a-real-token-1234",
    "MAX_TOKENS=4096",
    // A longer name holds something else, and an address or a path names a place.
    'tokenizer = "cl100k_base"',
    "tokenizer: cl100k_base",
    "TOKENIZER=cl100k_base",
    "token_budget: 128k_tokens",
    "TOKEN_URL=https://login1.example.org/oauth/token",
    "OAUTH_TOKEN_URL=https://auth2.service.test/token",
    "PRIVATE_KEY_FILE=/etc/keys/service1.pem",
    "token: the first 8 characters identify it",
    "password: value1234 is what the form shows",
    "secret = load(vault2)",
  ];
  assert.deepEqual(found({ "a.md": harmless.join("\n") }), []);
});

test("a password or token that is a variable or a placeholder is not a secret", () => {
  const lines = [
    "mongodb://$USER:$PASSWORD@mongodb:27017/",
    "postgres://reporter:EXAMPLE_PASSWORD@db.example.com/sales",
    "https://user:${TOKEN}@example.com/",
    "redis://default:<password>@cache:6379",
    "Authorization: Bearer ${SKAAS_TOKEN}",
    "Authorization: Bearer <your-token-here-1234567890>",
    "Bearer authentication/authorization is described below.",
  ];
  assert.deepEqual(found({ "a.md": lines.join("\n") }), []);
});

test("an address or a home path is found in every usual form", () => {
  const hosts = [
    "Connect to 192.168.200.20.",
    "Connect to 10.1.2.3, then wait.",
    "host db.tailnet-name.ts.net",
    "ssh alices-macbook-pro.local",
    "the tailnet address 100.101.102.103",
    "link-local 169.254.10.2",
  ];
  for (const line of hosts) assert.deepEqual(rulesOf(line), ["private-host"], line);
  const paths = [
    "Then cd /Users/alice",
    'open "c:\\Users\\bob"',
    '{ "path": "C:\\\\Users\\\\bob\\\\x" }',
    "ls /mnt/c/Users/bob",
  ];
  for (const line of paths) assert.deepEqual(rulesOf(line), ["user-path"], line);
  assert.deepEqual(rulesOf("version 110.1.2.3, 10.0.0.0 and 100.63.0.1 are no private hosts"), []);
  // The ranges themselves and the metadata address of every cloud name no host of anyone.
  const known =
    "blocks 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 100.64.0.0/10 and 169.254.169.254";
  assert.deepEqual(rulesOf(known), []);
  assert.deepEqual(rulesOf("our subnet 10.20.30.0/24"), ["private-host"]);
});

test("text that only looks personal is not reported", () => {
  const lines = [
    "git clone git@github.com:example/repo.git",
    "see https://example.com/home/docs/start",
    "the folder /Users/Shared/tools and /home/user/x",
    "mail noreply@anthropic.com or 1234+name@users.noreply.github.com",
    "install @scope/package@1.2.3",
    "the file .env.local and settings.local.json",
    "state = threading.local()",
  ];
  assert.deepEqual(found({ "a.md": lines.join("\n") }), []);
});

test("a no-reply address of an unknown company is still an address of that company", () => {
  assert.deepEqual(rulesOf("mail noreply@acme-corp.com"), ["email"]);
});

test("a secret in wide letters or split by an invisible character is still found", () => {
  const wide = `${String.fromCodePoint(0xff47, 0xff48, 0xff50)}_${"a".repeat(36)}`;
  const split = `gh${String.fromCodePoint(0x200b)}p_${"a".repeat(36)}`;
  assert.deepEqual(rulesOf(`token ${wide}`), ["secret"]);
  assert.deepEqual(rulesOf(`token ${split}`), ["secret"]);
});

test("a copyright notice outside a licence file is reported, and inside one it is not", () => {
  const notice = "Copyright (c) 2019 Someone Else\n";
  assert.deepEqual(
    found({
      LICENSE: notice,
      "skills/x/LICENSE-MIT": notice,
      "NOTICE.txt": notice,
      "src/vendor.js": `// ${notice}`,
      "src/spdx.js": "// SPDX-FileCopyrightText: 2019 Someone Else\n",
      "src/sign.js": `// ${String.fromCodePoint(0xa9)} 2025 Someone Else\n`,
      "src/colon.js": "// Copyright: Someone Else\n",
      "src/prose.md": "The word copyright alone is no notice.\n",
    }),
    [
      "src/colon.js:1:licence-notice",
      "src/sign.js:1:licence-notice",
      "src/spdx.js:1:licence-notice",
      "src/vendor.js:1:licence-notice",
    ],
  );
});

test(
  "a file that is not text, a link and a very long line are for a person to review",
  POSIX_ONLY,
  () => {
    const long = "a-".repeat(MAX_LINE_CHARS);
    const binary = Buffer.from([1, 2, 0, 3]);
    const root = tree("screen", {
      "data.bin": binary.toString("latin1"),
      "long.js": `${long}\nshort line\n`,
      "ok.md": "fine\n",
    });
    symlinkSync(join(root, "ok.md"), join(root, "link.md"));
    symlinkSync(join(root, "gone.md"), join(root, "dangling.md"));
    const report = screen(root, none);
    assert.deepEqual(where(report), [
      "dangling.md:0:file",
      "data.bin:0:by-hand",
      "link.md:0:file",
      "long.js:1:by-hand",
    ]);
    assert.equal(report.mode, "walk");
    assert.equal(report.files, 5);
    // A person who has read the long line and the binary file records that with a reason.
    const binaryKey = report.findings[1].keys[0];
    assert.match(binaryKey, /^data\.bin::by-hand::[a-f0-9]{12}$/);
    writeTree(root, {
      [ALLOW_FILE]: JSON.stringify({
        [`long.js::by-hand::${lineKey(long)}`]: "A sample table.",
        [binaryKey]: "A sample of four bytes.",
      }),
    });
    assert.deepEqual(where(screen(root, none)), ["dangling.md:0:file", "link.md:0:file"]);
    assert.equal(report.findings[0].keys, undefined, "a link can never be allowed");
  },
);

test("after a very long line the rest of the file is still read, across lines too", () => {
  const lists = { ...none, blockTerms: ["Zork Labs"] };
  const long = "a-".repeat(MAX_LINE_CHARS);
  const files = { "a.md": `${long}\nsee /Users/alice/x\nwe met zork\nlabs there\n` };
  assert.deepEqual(found(files, lists), [
    "a.md:1:by-hand",
    "a.md:2:user-path",
    "a.md:3:block-term",
  ]);
});

test("what a binary file holds as plain text is still read", () => {
  const lists = { ...none, blockTerms: ["Zork Labs"] };
  const bytes = Buffer.concat([
    Buffer.from([0x89, 0x50, 0, 1]),
    Buffer.from(`${LEAK_LINE}`),
    Buffer.from([0]),
    Buffer.from("made for Zork Labs"),
    Buffer.from([0, 7]),
  ]);
  assert.deepEqual(found({ "logo.png": bytes.toString("latin1") }, lists), [
    "logo.png:0:by-hand",
    "logo.png:0:secret",
    "logo.png:0:block-term",
  ]);
});

test("long lines without a match are read once, not once for each character", () => {
  const lines = ["a-".repeat(9_000), "x.y@".repeat(4_000), "b".repeat(19_000), "p=".repeat(9_000)];
  const root = tree("screen", { "a.js": `${lines.join("\n")}\n` });
  const started = Date.now();
  screen(root, { ...none, blockTerms: ["Acme Labs"], exclude: ["acme-*"] });
  // A pattern that starts over at every character needs many seconds for these lines.
  assert.ok(Date.now() - started < 3000, `${Date.now() - started} ms`);
});

test("a key or a password on a command line, in a query or as encoded text is a secret", () => {
  const value = token("abc123", "def456ghi");
  const written = [
    `docker run -e API_KEY=${value} image`,
    `FOO=1 TOKEN=${value} ./run.sh`,
    `echo PASSWORD=${token("hunter2", "hunter2")} >> .env`,
    `echo "SERVICE_SECRET_KEY=${value}"`,
    `connect to redis://:${token("Sup3r", "S3cret")}@cache.example.com:6379`,
    `open https://api.example.com/cb?api_key=${value}789&x=1`,
    `open https://api.example.com/cb?x=1&access_token=${value}789`,
    `Authorization: Basic ${token("dXNlcjpwYXNz", "d29yZDEyMw==")}`,
    `//registry.example.com/:_authToken=${value}`,
    `_auth = ${token("dXNlcjpwYXNz", "d29yZA==")}`,
  ];
  for (const line of written) assert.deepEqual(rulesOf(line), ["secret"], line.slice(0, 24));
  const harmless = [
    "docker run -e LOG_LEVEL=debug1234 -e TOKEN_LIMIT=128000 image",
    "docker run -e API_KEY=${API_KEY} -e TOKEN=<token> image",
    "open https://api.example.com/cb?page=2&token=<token>&limit=10",
    "open https://api.example.com/cb?token=${TOKEN}",
    "Basic authentication is described below.",
    "Basic configuration2 of the tool",
    "//registry.example.com/:_authToken=${NPM_TOKEN}",
    "the MAX_TOKENS=4096 setting and TOKENIZER=cl100k_base",
  ];
  assert.deepEqual(found({ "a.md": harmless.join("\n") }), []);
});

test("a name of a file can be an address, a key or a host, and is hidden when it is", () => {
  const key = token("ghp_", "d".repeat(36));
  const report = screen(
    tree("screen", {
      "people/resume-bob@acme-corp.com.txt": "clean\n",
      [`keys/${key}`]: "clean\n",
      "hosts/10.1.2.3.conf": "see /Users/alice/x\n",
      "plain/notes.md": "clean\n",
    }),
    none,
  );
  assert.deepEqual(where(report), [
    "hosts/***:0:private-host",
    "hosts/***:1:user-path",
    "keys/***:0:secret",
    "people/***:0:email",
  ]);
  assert.match(report.findings[0].what, /, in the path$/);
  const printed = JSON.stringify(report);
  assert.equal(/acme|ghp_|10\.1\.2\.3/.test(printed), false, "the name itself is never printed");
  assert.equal(report.findings[1].keys, undefined, "a key would name the file");
});

test("a name that a terminal would act on is printed as visible codes", POSIX_ONLY, () => {
  const esc = String.fromCodePoint(27);
  const report = screen(
    tree("screen", { [`odd${esc}[2K\nNothing found.md`]: "see /Users/alice/x\n" }),
    none,
  );
  assert.equal(report.findings.length, 1);
  assert.equal(/[\p{Cc}]/u.test(report.findings[0].file), false);
  assert.match(report.findings[0].file, /^odd\\x1b\[2K\\x0aNothing found\.md$/);
});

test("a long line of names that look like secrets is read once, not once for each name", () => {
  const line = "passwd_".repeat(2800);
  const root = tree("screen", {
    "a.js": `${Array.from({ length: 240 }, () => line).join("\n")}\n`,
  });
  const started = Date.now();
  assert.deepEqual(where(screen(root, none)), []);
  // Close to five megabytes. A pattern that runs to the end of the line from every name needs
  // about ten seconds for them, and the bounded one a fraction of a second.
  assert.ok(Date.now() - started < 4000, `${Date.now() - started} ms`);
});

// --- the private lists ----------------------------------------------------------------------

test("a block term matches a whole word or phrase, in any case, however its words are joined", () => {
  const lists = { ...none, blockTerms: ["Acme Labs", "zeta"] };
  const hit = (line, terms = lists) => rulesOf(line, terms).length > 0;
  for (const line of [
    "We worked with ACME   labs last year.",
    "repo acme-labs-tools",
    "ACME_LABS_KEY=x",
    "mail someone at acmelabs.example.com",
    "the folder acme/labs/notes",
    `Ac${String.fromCodePoint(0x200b)}me Labs with an invisible character`,
    `${String.fromCodePoint(0xff21)}cme Labs in wide letters`,
    "zeta2 and _zeta_ and zeta.",
    "const client = new ZetaClient()",
    "getZetaToken() and zetaKey",
  ]) {
    assert.equal(hit(line), true, line);
  }
  for (const line of [
    "A zetabyte is large, and pizzeta is a word.",
    "Acme alone is fine, and so is ZETABYTE in capitals.",
    "the word Zetas has a letter more",
  ]) {
    assert.equal(hit(line), false, line);
  }
  assert.equal(new RegExp(termPattern("C++"), "iu").test("we use C++ here"), true);
  // A term that is written with a mark between its words is the same term.
  for (const term of ["acme-labs", "acme_labs", "Acme.Labs", " acme   labs "]) {
    const written = { ...none, blockTerms: [term] };
    for (const line of ["We met Acme Labs.", "repo acme_labs", "the AcmeLabs team", "acme.labs"]) {
      assert.equal(hit(line, written), true, `${term}: ${line}`);
    }
    assert.equal(hit("acme alone, and labs alone", written), false, term);
  }
});

test("a term is a whole word or phrase, as in SKaaS, and a pattern finds a name inside a word", () => {
  const lists = { ...none, blockTerms: ["quokka"] };
  const hit = (line, terms = lists) => rulesOf(line, terms).length > 0;
  for (const line of ["the quokkas", "quokkahq is the org", "github.com/quokkacorp/repo"]) {
    assert.equal(hit(line), false, line);
    assert.equal(hit(line, { ...none, extra: ["quokka"] }), true, `${line}, as a pattern`);
  }
  for (const line of ["quokka-corp", "QuokkaCorp", "quokka.io", "getQuokkaToken()", "the quokka"]) {
    assert.equal(hit(line), true, line);
  }
  // A capital after small letters starts a word, also at the start of the term.
  assert.equal(hit("getQuokka()"), true);
  assert.equal(hit("getquokka()"), false);
});

test("a term in a script that is written without spaces is found inside running text", () => {
  const han = String.fromCodePoint(0x4e07, 0x79d1);
  const around = String.fromCodePoint(0x6211, 0x4eec, 0x548c);
  const lists = { ...none, blockTerms: [han, "Müller"] };
  const hit = (line) => rulesOf(line, lists).length > 0;
  assert.equal(hit(`${around}${han}${around}`), true, "inside a sentence");
  assert.equal(hit(han), true, "alone");
  assert.equal(hit("Herr Müller schreibt"), true);
  assert.equal(hit("die Müllerin"), false, "a script with spaces keeps its whole words");
});

test("two words that are far apart are no phrase", () => {
  const lists = { ...none, blockTerms: ["Acme Labs"] };
  const gap = "\n".repeat(60);
  assert.deepEqual(found({ "a.md": `acme.${gap}labs\n` }, lists), []);
  assert.deepEqual(found({ "a.md": "acme\n\n  //   labs\n" }, lists), ["a.md:1:block-term"]);
  // A long run of marks after a word is read once.
  const root = tree("screen", { "b.md": `${`a${"/".repeat(19_000)}\n`.repeat(50)}` });
  const started = Date.now();
  screen(root, { ...none, blockTerms: ["a / b"] });
  assert.ok(Date.now() - started < 3000, `${Date.now() - started} ms`);
});

test("a phrase is found across a line break, at the line where it starts", () => {
  const lists = { ...none, blockTerms: ["Acme Labs"], extra: ["Zork\\s+Quux"] };
  const files = {
    "wrap.md": "first line\nWe worked with acme\nlabs last year.\n",
    "extra.md": "we met zork\nquux\n",
    "both.md": "Acme Labs here\nand again acme\nlabs there\n",
    // The marks of a comment, a quote and a table at the start of the next line.
    "comment.js": "// we met acme\n// labs there\n",
    "hash.py": "# we met acme\n#   labs there\n",
    "block.c": "/* we met acme\n * labs there */\n",
    "quote.md": "> we met acme\n> labs there\n",
    "table.md": "| acme |\n| labs |\n",
  };
  assert.deepEqual(found(files, lists), [
    "block.c:1:block-term",
    "both.md:1:block-term",
    "both.md:2:block-term",
    "comment.js:1:block-term",
    "extra.md:1:extra-term",
    "hash.py:1:block-term",
    "quote.md:1:block-term",
    "table.md:1:block-term",
    "wrap.md:2:block-term",
  ]);
});

test("an exclude pattern matches a skill name in text and in a path", () => {
  const lists = { ...none, exclude: ["acme-*", "secret-skill"] };
  assert.deepEqual(
    found({ "b.md": "Route it to secret-skill, not to secret-skills-team or macme-x.\n" }, lists),
    ["b.md:1:excluded-skill"],
  );
  for (const text of ["the acme-weekly skill", "acme_weekly_report", "use secret_skill here"]) {
    assert.deepEqual(rulesOf(text, lists), ["excluded-skill"], text);
  }
  assert.equal(new RegExp(excludePattern("acme-**"), "iu").test("the acme-weekly skill"), true);
});

test("a path that holds a private name is reported with that name hidden", () => {
  const lists = { ...none, blockTerms: ["Zork Labs"], exclude: ["acme-*"] };
  const report = screen(
    tree("screen", {
      "skills/acme-reports/SKILL.md": "see /Users/alice/x\n",
      "docs/zork-labs/notes.md": "clean\n",
    }),
    lists,
  );
  assert.deepEqual(where(report), [
    "docs/***/notes.md:0:block-term",
    "skills/***/SKILL.md:0:excluded-skill",
    "skills/***/SKILL.md:1:user-path",
  ]);
  assert.equal(/acme|zork/i.test(JSON.stringify(report)), false, "not even an allow key names it");
});

test("a short term inside a longer one leaves no piece of either in a path", () => {
  for (const blockTerms of [
    ["Zork Labs", "Zork"],
    ["Zork", "Zork Labs"],
  ]) {
    const report = screen(
      tree("screen", {
        "docs/zork/labs/x.md": "clean\n",
        "my-zork-labs-notes/a.md": "clean\n",
      }),
      { ...none, blockTerms },
    );
    assert.deepEqual(
      report.findings.map((finding) => finding.file),
      ["docs/***/x.md", "***/a.md"],
      blockTerms.join(" + "),
    );
    assert.equal(/zork|labs|notes|my-/i.test(JSON.stringify(report)), false);
  }
});

test("no piece of a private name is left in a path, also where two entries overlap", () => {
  const lists = { ...none, blockTerms: ["Zork Labs", "Labs Team"], extra: ["quux-\\d+"] };
  const report = screen(
    tree("screen", {
      "docs/zork-labs-team/a.md": "clean\n",
      "docs/quux-12-zork-labs.md": "clean\n",
      "zork/labs.md": "clean\n",
    }),
    lists,
  );
  assert.deepEqual([...new Set(report.findings.map((finding) => finding.file))].sort(), [
    "***",
    "docs/***",
    "docs/***/a.md",
  ]);
  assert.equal(/zork|labs|team|quux|12/i.test(JSON.stringify(report)), false);
});

test("a finding never carries the text that matched", () => {
  const lists = { ...none, blockTerms: ["Acme Labs"] };
  const secret = token("ghp_", "b".repeat(36));
  const report = screen(tree("screen", { "a.md": `Acme Labs paid with key ${secret}\n` }), lists);
  assert.deepEqual(where(report), ["a.md:1:secret", "a.md:1:block-term"]);
  const printed = JSON.stringify(report);
  assert.equal(/acme/i.test(printed), false);
  assert.equal(printed.includes("ghp_"), false);
});

test("the lists count only when the configuration holds both, as texts, with a block term", () => {
  const config = (value) => JSON.stringify(value);
  const root = tree("screen", {
    "config.json": `${String.fromCodePoint(0xfeff)}${config({ cloud_block_terms: ["Acme Labs ", " "], cloud_exclude: ["acme-*"] })}`,
    "empty.json": "{}",
    "wrong.json": config({ cloud_block_terms: "Acme Labs", cloud_exclude: [] }),
    "half.json": config({ cloud_block_terms: ["Acme Labs"] }),
    "none.json": config({ cloud_block_terms: [], cloud_exclude: [] }),
    "junk.json": config({ cloud_block_terms: ["Acme Labs", 7, null], cloud_exclude: [] }),
    "terms.txt": "# comment\r\nzeta\r\n/z[0-9]+/\r\n/Zork\\s+Quux/i\r\n",
  });
  const lists = readLists(join(root, "config.json"), join(root, "terms.txt"));
  assert.equal(lists.found, true);
  assert.deepEqual(lists.blockTerms, ["Acme Labs"], "white space around a term is cut");
  assert.deepEqual(lists.exclude, ["acme-*"]);
  assert.deepEqual(lists.extra, [termPattern("zeta"), "z[0-9]+", "Zork\\s+Quux"]);
  assert.deepEqual(found({ "a.md": "We met Acme Labs" }, { ...lists, exclude: [] }), [
    "a.md:1:block-term",
  ]);
  for (const file of [
    "missing.json",
    "empty.json",
    "wrong.json",
    "half.json",
    "none.json",
    "junk.json",
  ]) {
    assert.equal(readLists(join(root, file), undefined).found, false, file);
  }
});

test("a bad entry of a list stops the screen without quoting it", () => {
  const root = tree("screen", { "a.md": "ok\n" });
  const bad = (lists, message) =>
    assert.throws(
      () => screen(root, lists),
      (error) =>
        error instanceof ScreenError &&
        message.test(error.message) &&
        !/Zork|Quux/.test(error.message),
    );
  bad(
    { ...none, extra: ["fine", "Zork(Quux"] },
    /^Entry 2 of the extra list is not a valid pattern\.$/,
  );
  bad(
    { ...none, exclude: ["Zork*Quux*-*-*-x"] },
    /^Entry 1 of the exclude list has more than 3 wildcards\.$/,
  );
  // An entry that matches the empty text would report every line of every file.
  bad({ ...none, extra: ["Zork|"] }, /^Entry 1 of the extra list matches the empty text\.$/);
  bad({ ...none, exclude: ["*"] }, /^Entry 1 of the exclude list matches the empty text\.$/);
  bad({ ...none, blockTerms: ["-_."] }, /^Entry 1 of the block list matches the empty text\.$/);
  assert.throws(() => readLists(NO_CONFIG, join(root, "missing.txt")), ScreenError);
});

test("a line of the terms file that is half a pattern stops the screen", () => {
  // Read as a plain term, such a line would be searched for with its slashes and find nothing.
  for (const line of ["/Zork Quux/g", "/Zork Quux", "/Zork Quux/imx", "/"]) {
    const root = tree("screen", { "terms.txt": `zeta\n\n${line}\n` });
    assert.throws(
      () => readLists(NO_CONFIG, join(root, "terms.txt")),
      (error) =>
        error instanceof ScreenError &&
        /^Line 3 of the terms file starts with "\/" and is not written as/.test(error.message) &&
        !/Zork|Quux/.test(error.message),
      line,
    );
  }
});

test("an entry of a person cannot refer to a group of another entry", () => {
  // Joined into one pattern, the second entry's `\1` would point at the first entry's group.
  const lists = { ...none, extra: ["(zork)x", "(quux)\\1"] };
  assert.deepEqual(found({ "a.md": "quuxquux\nquuxzork\n" }, lists), ["a.md:1:extra-term"]);
});

// --- the allow file -------------------------------------------------------------------------

test("an allow entry with a reason hides its line for one rule, wherever that text stands", () => {
  const sample = 'ADDRESSES = ["10.1.2.3"]';
  const files = (allow) => ({
    "t.py": `${sample}\nOTHER = "10.9.8.7"\n`,
    [ALLOW_FILE]: JSON.stringify(allow),
  });
  const key = `t.py::private-host::${lineKey(sample)}`;
  const allowed = screen(tree("screen", files({ [key]: "A sample of a reserved range." })), none);
  assert.deepEqual(where(allowed), ["t.py:2:private-host"], "another line is still found");
  assert.equal(allowed.allowed, 1);
  assert.deepEqual(allowed.findings[0].keys, [
    `t.py::private-host::${lineKey('OTHER = "10.9.8.7"')}`,
  ]);
  assert.deepEqual(where(screen(tree("screen", files({ [key]: " " })), none)), [
    `${ALLOW_FILE}:0:allow`,
    "t.py:1:private-host",
    "t.py:2:private-host",
  ]);
  // The key is the text of the line, so the same line a second time is allowed with it.
  const twice = screen(
    tree("screen", {
      "t.py": `${sample}\n  ${sample}\n`,
      [ALLOW_FILE]: JSON.stringify({ [key]: "A sample of a reserved range." }),
    }),
    none,
  );
  assert.deepEqual(where(twice), []);
  assert.equal(twice.allowed, 2);
});

test("a private phrase, a broken allow file and an unknown rule cannot be allowed", () => {
  const lists = { ...none, blockTerms: ["Acme Labs"] };
  const line = "Acme Labs";
  const phrase = screen(
    tree("screen", {
      "a.md": `${line}\n`,
      [ALLOW_FILE]: JSON.stringify({ [`a.md::block-term::${lineKey(line)}`]: "fine" }),
    }),
    lists,
  );
  assert.deepEqual(where(phrase), [`${ALLOW_FILE}:0:allow`, "a.md:1:block-term"]);
  assert.match(phrase.findings[0].what, /entry 1 names a rule that cannot be allowed/);
  const broken = screen(tree("screen", { "a.md": "ok\n", [ALLOW_FILE]: "{ not json" }), none);
  assert.deepEqual(where(broken), [`${ALLOW_FILE}:0:allow`]);
  const oldForm = screen(
    tree("screen", {
      "a.md": "ok\n",
      [ALLOW_FILE]: JSON.stringify({ "a.md::secret": "whole file" }),
    }),
    none,
  );
  assert.match(oldForm.findings[0].what, /entry 1 is not written as <file>::<rule>::<line key>/);
});

// --- the history ----------------------------------------------------------------------------

// The screen passes these two on to git, so the settings of the person's machine change no test.
process.env.GIT_CONFIG_GLOBAL = "/dev/null";
process.env.GIT_CONFIG_NOSYSTEM = "1";
const GIT_ENV = {
  GIT_CONFIG_GLOBAL: "/dev/null",
  GIT_CONFIG_NOSYSTEM: "1",
  GIT_AUTHOR_NAME: "Test Author",
  GIT_AUTHOR_EMAIL: "author@example.com",
  GIT_COMMITTER_NAME: "Test Author",
  GIT_COMMITTER_EMAIL: "author@example.com",
};

/** Runs git in a test repository, apart from the settings of the person's machine. */
function git(root, ...args) {
  const result = spawnSync("git", args, {
    cwd: root,
    encoding: "utf8",
    env: { ...process.env, ...GIT_ENV },
  });
  assert.equal(result.status, 0, result.stderr);
  return result.stdout;
}

/** A new repository with one commit of the given files. */
function repository(files) {
  const root = tree("history", files);
  git(root, "init", "-q", "-b", "main");
  commit(root, "Add files");
  return root;
}

function commit(root, message) {
  git(root, "add", "-A");
  git(root, "commit", "-q", "--allow-empty", "-m", message);
}

/** Commits files and removes them again in a second commit, so that only the history holds them. */
function addedThenRemoved(root, files, message = "Add a file") {
  writeTree(root, files);
  commit(root, message);
  for (const file of Object.keys(files)) rmSync(join(root, file));
  commit(root, "Remove it");
}

/** The findings of the history, with each identifier of a commit or a version made the same. */
function history(root, lists = none) {
  const report = screen(root, lists, { history: true });
  return where(report).map((line) => line.replace(/(commit|version) [a-f0-9]{7}/, "$1 <sha>"));
}

/** Runs a function with changed environment variables, and puts the old ones back. */
function withEnv(values, action) {
  const before = Object.fromEntries(Object.keys(values).map((name) => [name, process.env[name]]));
  Object.assign(process.env, values);
  try {
    return action();
  } finally {
    for (const [name, value] of Object.entries(before)) {
      if (value === undefined) delete process.env[name];
      else process.env[name] = value;
    }
  }
}

const LEAK = `${LEAK_LINE}\n`;

test(
  "the history check finds what an earlier commit added and a later one removed",
  POSIX_ONLY,
  () => {
    const root = repository({ "kept.py": 'HOSTS = ["10.1.2.3"]\n' });
    writeTree(root, { "leak.md": LEAK });
    commit(root, "Add a file");
    rmSync(join(root, "leak.md"));
    commit(root, "Remove the file, written by bob@acme-corp.com");

    const now = screen(root, none);
    assert.deepEqual(where(now), ["kept.py:1:private-host"]);
    assert.equal(now.mode, "git");

    const all = screen(root, none, { history: true });
    assert.equal(all.commits, 3);
    assert.equal(all.objects, 7, "three commits, two different trees and two files");
    assert.deepEqual(history(root), [
      "kept.py:1:private-host",
      "commit <sha>:0:email",
      "history: leak.md (version <sha>):0:secret",
    ]);
    assert.match(all.findings[1].what, /in the message or the names of a commit$/);
    assert.equal(all.findings[2].what, "a credential of a known service");
    assert.match(all.findings[2].keys[0], /^leak\.md::secret::[a-f0-9]{12}$/);
    assert.equal(JSON.stringify(all).includes("ghp_"), false);
    assert.equal(/acme/i.test(JSON.stringify(all)), false);
  },
);

test(
  "with the history, an allowed line stays allowed and an unused entry is reported",
  POSIX_ONLY,
  () => {
    const sample = 'HOSTS = ["10.1.2.3"]';
    const key = `kept.py::private-host::${lineKey(sample)}`;
    const root = repository({
      "kept.py": `${sample}\n`,
      [ALLOW_FILE]: JSON.stringify({
        [key]: "A sample of a reserved range.",
        "gone.py::secret::000000000000": "Old.",
      }),
    });
    assert.deepEqual(where(screen(root, none)), [], "without the history an entry is not judged");
    const all = screen(root, none, { history: true });
    assert.deepEqual(where(all), [`${ALLOW_FILE}:0:allow`]);
    assert.match(all.findings[0].what, /entry 2 allows nothing: remove it/);
  },
);

test("with the history, a file of the tree is read once", POSIX_ONLY, () => {
  const lists = { ...none, blockTerms: ["Zork Labs"] };
  const root = repository({
    "wrap.md": "we met zork\nlabs there\n",
    "data.bin": Buffer.from([1, 0, 2]).toString("latin1"),
  });
  // What the tree check reports is not reported again as a stored version of the same bytes.
  assert.deepEqual(history(root, lists), ["data.bin:0:by-hand", "wrap.md:1:block-term"]);
});

test(
  "a git setting of the person cannot hide a file or a name from the history check",
  POSIX_ONLY,
  () => {
    const lists = { ...none, blockTerms: ["Zörk Labs"] };
    const root = repository({ "a.md": "fine\n" });
    addedThenRemoved(root, { "leak.md": LEAK, "notes/zörk-labs.md": "clean\n" });
    const settings = join(tempDir("gitconfig"), "config");
    writeFileSync(
      settings,
      "[diff]\n\tnoprefix = true\n\trelative = true\n[color]\n\tui = always\n" +
        "[core]\n\tquotePath = true\n[i18n]\n\tlogOutputEncoding = latin1\n",
    );
    const seen = withEnv({ GIT_CONFIG_GLOBAL: settings }, () => history(root, lists));
    assert.deepEqual(seen, [
      "history: leak.md (version <sha>):0:secret",
      "history: notes/***:0:block-term",
    ]);
  },
);

test("a file that git holds for binary is read in the history all the same", POSIX_ONLY, () => {
  const root = repository({ ".gitattributes": "* -diff\n", "a.md": "fine\n" });
  addedThenRemoved(root, { "leak.md": LEAK });
  addedThenRemoved(root, { "mixed.dat": `${LEAK}${String.fromCodePoint(0)}tail\n` });
  assert.deepEqual(history(root), [
    "history: leak.md (version <sha>):0:secret",
    "history: mixed.dat (version <sha>):0:by-hand",
    "history: mixed.dat (version <sha>):0:secret",
  ]);
});

test("the name of a file that once existed is screened, also of an empty one", POSIX_ONLY, () => {
  const lists = { ...none, blockTerms: ["Zork Labs"] };
  const root = repository({ "a.md": "fine\n" });
  addedThenRemoved(root, {
    "notes/zork-labs.txt": "",
    "zork-labs.bin": Buffer.from([1, 0, 2]).toString("latin1"),
  });
  const seen = history(root, lists);
  assert.deepEqual(seen, [
    "history: ***:0:block-term",
    "history: *** (version <sha>):0:by-hand",
    "history: notes/***:0:block-term",
  ]);
  const report = screen(root, lists, { history: true });
  assert.equal(/zork/i.test(JSON.stringify(report)), false);
  assert.equal(report.findings[1].keys, undefined, "a key would name the file");
});

test(
  "a name is screened wherever it stood: renamed, copied or with a line end in it",
  POSIX_ONLY,
  () => {
    const lists = { ...none, blockTerms: ["Zork Labs"] };
    const hidden = ["history: ***:0:block-term"];
    // A file that was only renamed keeps its content, so git stores no second version of it.
    const renamed = repository({ "a.md": "fine\n", "zork-labs.md": "the same text\n" });
    renameSync(join(renamed, "zork-labs.md"), join(renamed, "plain.md"));
    commit(renamed, "Rename a file");
    assert.deepEqual(history(renamed, lists), hidden);
    // Two files with the same content are one stored version with two names.
    const copied = repository({
      "a.md": "the same text\n",
      "zork-labs-copy.md": "the same text\n",
    });
    rmSync(join(copied, "zork-labs-copy.md"));
    commit(copied, "Remove the copy");
    assert.deepEqual(history(copied, lists), hidden);
    // A whole directory that was renamed, with its files unchanged.
    const moved = repository({ "a.md": "fine\n", "zork-labs/deep/x.md": "text\n" });
    renameSync(join(moved, "zork-labs"), join(moved, "plain"));
    commit(moved, "Rename a directory");
    assert.deepEqual(history(moved, lists), [
      "history: ***:0:block-term",
      "history: ***/deep:0:block-term",
    ]);
    // A line end inside a name.
    const broken = repository({ "a.md": "fine\n" });
    addedThenRemoved(broken, { "zork\nlabs.md": "text\n" });
    assert.deepEqual(history(broken, lists), hidden);
  },
);

test(
  "a phrase that is divided between a directory and a file is seen under every name",
  POSIX_ONLY,
  () => {
    const lists = { ...none, blockTerms: ["Zork Labs"] };
    // Both directories hold the same files, so git stores them as one tree with two names.
    const root = repository({ "a.md": "fine\n" });
    addedThenRemoved(root, { "other/labs.md": "text\n", "zork/labs.md": "text\n" });
    assert.deepEqual(history(root, lists), ["history: ***:0:block-term"]);
  },
);

test(
  "a phrase across a line end is found in a commit message and in a removed file",
  POSIX_ONLY,
  () => {
    const lists = { ...none, blockTerms: ["Zork Labs"] };
    const root = repository({ "a.md": "fine\n" });
    addedThenRemoved(root, { "wrap.md": "we met zork\nlabs there\n" }, "Work for Zork\nLabs again");
    const report = screen(root, lists, { history: true });
    assert.deepEqual(
      where(report).map((line) => line.replace(/(commit|version) [a-f0-9]{7}/, "$1 <sha>")),
      ["commit <sha>:0:block-term", "history: wrap.md (version <sha>):0:block-term"],
    );
    assert.match(report.findings[0].what, /across lines, in the message or the names of a commit$/);
    assert.match(report.findings[1].what, /across lines$/);
  },
);

test("an object that was replaced is read as git stores and pushes it", POSIX_ONLY, () => {
  const root = repository({ "a.md": "fine\n" });
  addedThenRemoved(root, { "leak.md": LEAK });
  const leak = git(root, "rev-parse", "HEAD~1:leak.md").trim();
  const clean = git(root, "rev-parse", "HEAD:a.md").trim();
  git(root, "replace", leak, clean);
  assert.equal(git(root, "cat-file", "-p", leak), "fine\n", "git now shows the other content");
  assert.deepEqual(history(root), ["history: leak.md (version <sha>):0:secret"]);
  // A commit whose message was replaced is still read with the message that a push sends.
  const messages = repository({ "a.md": "fine\n" });
  writeTree(messages, { "b.md": "more\n" });
  commit(messages, "Written by bob@acme-corp.com");
  const old = git(messages, "rev-parse", "HEAD").trim();
  git(messages, "commit", "-q", "--amend", "-m", "A clean message");
  const amended = git(messages, "rev-parse", "HEAD").trim();
  git(messages, "update-ref", "refs/heads/main", old);
  git(messages, "replace", old, amended);
  assert.deepEqual(history(messages), ["commit <sha>:0:email"]);
});

test("a repository with a grafts file is not screened", POSIX_ONLY, () => {
  const root = repository({ "a.md": "fine\n" });
  writeTree(root, { "b.md": "more\n" });
  commit(root, "Second");
  const head = git(root, "rev-parse", "HEAD").trim();
  mkdirSync(join(root, ".git", "info"), { recursive: true });
  writeFileSync(join(root, ".git", "info", "grafts"), `# hidden parents\n${head}\n`);
  assert.throws(
    () => screen(root, none, { history: true }),
    (error) => error instanceof ScreenError && /has a grafts file/.test(error.message),
  );
  writeFileSync(join(root, ".git", "info", "grafts"), "# only a comment\n\n");
  assert.deepEqual(history(root), []);
});

test(
  "what the index holds for the next commit is read, also after the file changed",
  POSIX_ONLY,
  () => {
    const root = repository({ "a.md": "fine\n" });
    writeTree(root, { "leak.md": LEAK });
    git(root, "add", "leak.md");
    writeTree(root, { "leak.md": "clean now\n" });
    assert.deepEqual(where(screen(root, none)), [], "the file itself is clean");
    assert.deepEqual(history(root), ["history: leak.md (version <sha>):0:secret"]);
  },
);

test("a tag on a single file is read, and a file that nothing points at is not", POSIX_ONLY, () => {
  const root = repository({ "a.md": "fine\n" });
  const store = (text) => {
    const result = spawnSync("git", ["hash-object", "-w", "--stdin"], {
      cwd: root,
      encoding: "utf8",
      env: { ...process.env, ...GIT_ENV },
      input: text,
    });
    assert.equal(result.status, 0, result.stderr);
    return result.stdout.trim();
  };
  // A push never sends an object that no branch, tag or index reaches.
  store(`unreachable ${LEAK}`);
  assert.deepEqual(history(root), []);
  git(root, "tag", "sample", store(`tagged ${LEAK}`));
  assert.deepEqual(history(root), ["history: a file without a name (version <sha>):0:secret"]);
});

test("a file name that is not written in UTF-8 is for a person to review", POSIX_ONLY, () => {
  const root = repository({ "a.md": "fine\n" });
  const blob = git(root, "rev-parse", "HEAD:a.md").trim();
  const entry = Buffer.concat([
    Buffer.from(`100644 blob ${blob}\tname-`),
    Buffer.from([0xff, 0xfe]),
    Buffer.from(".md\0"),
  ]);
  const added = spawnSync("git", ["update-index", "-z", "--index-info"], {
    cwd: root,
    env: { ...process.env, ...GIT_ENV },
    input: entry,
  });
  assert.equal(added.status, 0, String(added.stderr));
  git(root, "commit", "-q", "-m", "Add a name in another encoding");
  const report = screen(root, none, { history: true });
  assert.deepEqual(where(report), ["history: file names:0:by-hand"]);
  assert.match(report.findings[0].keys[0], /^names::by-hand::[a-f0-9]{12}$/);
});

test(
  "a very long line in the history is for a person to review, like one in the tree",
  POSIX_ONLY,
  () => {
    const root = repository({ "a.md": "fine\n" });
    addedThenRemoved(root, {
      "big.js": `${"a-".repeat(MAX_LINE_CHARS)}${LEAK}see /Users/alice/x\n`,
    });
    assert.deepEqual(history(root), [
      "history: big.js (version <sha>):0:by-hand",
      "history: big.js (version <sha>):0:user-path",
    ]);
  },
);

test("what only a merge brought is read", POSIX_ONLY, () => {
  const root = repository({ "a.md": "fine\n" });
  git(root, "checkout", "-q", "-b", "side");
  writeTree(root, { "side.md": "from the side\n" });
  commit(root, "Work on the side");
  git(root, "checkout", "-q", "main");
  writeTree(root, { "main.md": "from main\n" });
  commit(root, "Work on main");
  git(root, "merge", "-q", "--no-ff", "--no-commit", "side");
  writeTree(root, { "evil.md": LEAK });
  commit(root, "Merge the side");
  rmSync(join(root, "evil.md"));
  commit(root, "Remove it");
  git(root, "branch", "-q", "-D", "side");
  assert.deepEqual(history(root), ["history: evil.md (version <sha>):0:secret"]);
});

test("the names and messages of branches and tags are screened", POSIX_ONLY, () => {
  const lists = { ...none, blockTerms: ["Zork Labs"] };
  const root = repository({ "a.md": "fine\n" });
  git(root, "tag", "-a", "v1", "-m", "Release for bob@acme-corp.com");
  git(root, "branch", "zork-labs-feature");
  const report = screen(root, lists, { history: true });
  assert.deepEqual(where(report).sort(), [
    "branches and tags:0:block-term",
    "branches and tags:0:email",
  ]);
  for (const finding of report.findings) {
    assert.match(finding.what, /in the name or the message of a branch or a tag$/);
  }
  assert.equal(/zork|acme/i.test(JSON.stringify(report)), false);
});

test(
  "a control character in a commit message cannot hide the rest of the message",
  POSIX_ONLY,
  () => {
    const root = repository({ "a.md": "fine\n" });
    writeTree(root, { "b.md": "more\n" });
    const marks = String.fromCodePoint(3, 1, 2);
    commit(root, `harmless${marks} then bob@acme-corp.com`);
    assert.deepEqual(history(root), ["commit <sha>:0:email"]);
  },
);

test("a variable of the caller cannot point the screen at another repository", POSIX_ONLY, () => {
  const other = repository({ "other.md": "see /Users/alice/x\n" });
  const root = repository({ "mine.md": "mail bob@acme-corp.com\n" });
  const seen = withEnv(
    {
      GIT_DIR: join(other, ".git"),
      GIT_WORK_TREE: other,
      GIT_INDEX_FILE: join(other, ".git", "index"),
      GIT_OBJECT_DIRECTORY: join(other, ".git", "objects"),
    },
    () => where(screen(root, none, { history: true })),
  );
  assert.deepEqual(seen, ["mine.md:1:email"]);
});

test("a setting that a variable of the caller carries cannot hide a new file", POSIX_ONLY, () => {
  const root = repository({ "a.md": "fine\n" });
  writeTree(root, { "new.md": "see /Users/alice/x\n" });
  const ignore = join(tempDir("ignore"), "ignore");
  writeFileSync(ignore, "new.md\n");
  const carried = {
    GIT_CONFIG_COUNT: "1",
    GIT_CONFIG_KEY_0: "core.excludesFile",
    GIT_CONFIG_VALUE_0: ignore,
  };
  assert.deepEqual(
    withEnv(carried, () => where(screen(root, none))),
    ["new.md:1:user-path"],
  );
});

test("the history is read from the top directory of a repository only", POSIX_ONLY, () => {
  const root = repository({ "a.md": "fine\n", "sub/b.md": "more\n" });
  assert.throws(
    () => screen(join(root, "sub"), none, { history: true }),
    (error) =>
      error instanceof ScreenError && /top directory of the repository/.test(error.message),
  );
  assert.deepEqual(where(screen(join(root, "sub"), none)), [], "the tree check reads a part");
});

test("a repository that git cannot read is not screened as a plain folder", POSIX_ONLY, () => {
  // Reading every file instead would pass over what git ignores and what it would publish.
  const root = tree("screen", { "a.md": "see /Users/alice/x\n", ".git": "not a repository\n" });
  assert.throws(
    () => screen(root, none),
    (error) => error instanceof ScreenError && /git ls-files failed/.test(error.message),
  );
  assert.equal(run(["--root", root]).status, 2);
});

test(
  "the tree check reads what git lists: not an ignored file, not a deleted one",
  POSIX_ONLY,
  () => {
    const root = repository({ ".gitignore": "ignored.md\n", "kept.md": "fine\n", "gone.md": LEAK });
    writeTree(root, { "ignored.md": LEAK, "new.md": "see /Users/alice/x\n" });
    rmSync(join(root, "gone.md"));
    const report = screen(root, none);
    assert.deepEqual(where(report), ["new.md:1:user-path"]);
    assert.equal(report.mode, "git");
    assert.equal(report.files, 3, "the ignore file, the kept file and the new file");
  },
);

test("the history of a directory that is no git work tree cannot be read", () => {
  const root = tree("history", { "a.md": "ok\n" });
  assert.throws(() => screen(root, none, { history: true }), ScreenError);
});

test(
  "a tracked file that a sparse checkout leaves out is reported, not passed over",
  POSIX_ONLY,
  () => {
    const root = repository({ "kept.md": "fine\n", "left-out.md": LEAK });
    git(root, "sparse-checkout", "set", "--no-cone", "kept.md");
    const report = screen(root, none);
    assert.deepEqual(where(report), ["left-out.md:0:file"]);
    assert.match(report.findings[0].what, /a tracked file that is not checked out/);
    assert.equal(report.findings[0].keys, undefined, "it cannot be allowed");
    assert.deepEqual(history(root), [
      "left-out.md:0:file",
      "history: left-out.md (version <sha>):0:secret",
    ]);
  },
);

test("a file with a conflict in the index is one file", POSIX_ONLY, () => {
  const root = repository({ "a.md": "base\n" });
  git(root, "checkout", "-q", "-b", "side");
  writeTree(root, { "a.md": "side\n" });
  commit(root, "Side");
  git(root, "checkout", "-q", "main");
  writeTree(root, { "a.md": "see /Users/alice/x\n" });
  commit(root, "Main");
  const merged = spawnSync("git", ["merge", "-q", "side"], {
    cwd: root,
    env: { ...process.env, ...GIT_ENV },
  });
  assert.notEqual(merged.status, 0, "the merge stops at the conflict");
  const report = screen(root, none);
  assert.equal(report.files, 1);
  assert.equal(report.findings.length, 1);
});

test(
  "what a stash, a note, a link to another repository and the index hold is read",
  POSIX_ONLY,
  () => {
    const lists = { ...none, blockTerms: ["Zork Labs"] };
    const stashed = repository({ "a.md": "fine\n" });
    writeTree(stashed, { "a.md": LEAK });
    git(stashed, "stash", "-q");
    assert.deepEqual(history(stashed), ["history: a.md (version <sha>):0:secret"]);

    const noted = repository({ "a.md": "fine\n" });
    git(noted, "notes", "add", "-m", "Reviewed by bob@acme-corp.com", "HEAD");
    const notes = history(noted);
    assert.equal(notes.length, 1);
    assert.match(notes[0], /^history: [a-f0-9]+ \(version <sha>\):0:email$/);

    const linked = repository({ "a.md": "fine\n" });
    const head = git(linked, "rev-parse", "HEAD").trim();
    git(linked, "update-index", "--add", "--cacheinfo", `160000,${head},zork-labs-module`);
    git(linked, "commit", "-q", "-m", "Link another repository");
    assert.deepEqual(history(linked, lists), ["history: ***:0:block-term"]);

    const staged = repository({ "a.md": "fine\n" });
    writeTree(staged, { "zork-labs-plan.md": "clean\n" });
    git(staged, "add", "zork-labs-plan.md");
    rmSync(join(staged, "zork-labs-plan.md"));
    assert.deepEqual(history(staged, lists), ["history: ***:0:block-term"]);
  },
);

test("a repository that names its objects with SHA-256 is read the same way", POSIX_ONLY, () => {
  const root = tree("history", { "kept.md": "see /Users/alice/x\n" });
  git(root, "init", "-q", "-b", "main", "--object-format=sha256");
  commit(root, "Add files");
  addedThenRemoved(root, { "leak.md": LEAK });
  const report = screen(root, none, { history: true });
  // The file of the tree is read once: its stored version has the same identifier.
  assert.deepEqual(
    where(report).map((line) => line.replace(/version [a-f0-9]{7}/, "version <sha>")),
    ["kept.md:1:user-path", "history: leak.md (version <sha>):0:secret"],
  );
});

test("a large file in the history is for a person to review, with a key", POSIX_ONLY, () => {
  const root = repository({ "a.md": "fine\n" });
  addedThenRemoved(root, { "big.bin": "x".repeat(5 * 1024 * 1024 + 1) });
  const report = screen(root, none, { history: true });
  assert.equal(report.findings.length, 1);
  assert.match(report.findings[0].file, /^history: big\.bin \(version [a-f0-9]{7}\)$/);
  assert.equal(report.findings[0].rule, "by-hand");
  assert.match(report.findings[0].keys[0], /^big\.bin::by-hand::[a-f0-9]{12}$/);
});

test(
  "the objects are read in parts, and every part is the one that was asked for",
  POSIX_ONLY,
  () => {
    const files = Object.fromEntries(
      Array.from({ length: 10 }, (_, at) => [`f${at}.md`, at === 7 ? LEAK : `file ${at}\n`]),
    );
    const root = repository({ "a.md": "fine\n" });
    addedThenRemoved(root, files);
    const whole = history(root);
    assert.deepEqual(whole, ["history: f7.md (version <sha>):0:secret"]);
    for (const chunk of [{ count: 3 }, { count: 1 }, { bytes: 16 }, { bytes: 1, count: 2 }]) {
      const report = screen(root, none, { history: true, chunk });
      assert.equal(report.findings.length, 1, JSON.stringify(chunk));
      assert.equal(report.objects, screen(root, none, { history: true }).objects);
    }
    // The groups themselves: so many objects, so many bytes, and a large object alone.
    const sized = [5, 5, 5, 5, 30, 1].map((size, at) => ({ id: String(at), size }));
    const groups = (chunk) =>
      [...batchesOf(sized, chunk)].map((batch) => batch.map((o) => o.id).join(""));
    assert.deepEqual(groups({ count: 3, bytes: 1000 }), ["012", "345"]);
    assert.deepEqual(groups({ count: 100, bytes: 10 }), ["01", "23", "4", "5"]);
    assert.deepEqual(groups({ count: 2, bytes: 12 }), ["01", "23", "4", "5"]);
    assert.deepEqual(groups({}), ["012345"]);
    const asked = [
      { id: "a".repeat(40), type: "blob", size: 3 },
      { id: "b".repeat(40), type: "blob", size: 2 },
    ];
    const answer = (text) => Buffer.from(text, "latin1");
    const good = answer(`${"a".repeat(40)} blob 3\nabc\n${"b".repeat(40)} blob 2\nde\n`);
    assert.deepEqual(
      [...splitBatch(good, asked)].map((object) => object.bytes.toString()),
      ["abc", "de"],
    );
    const wrong = [
      `${"a".repeat(40)} blob 3\nabc\n${"c".repeat(40)} blob 2\nde\n`,
      `${"a".repeat(40)} blob 4\nabcd\n${"b".repeat(40)} blob 2\nde\n`,
      `${"a".repeat(40)} tree 3\nabc\n${"b".repeat(40)} blob 2\nde\n`,
      `${"a".repeat(40)} missing\n${"b".repeat(40)} blob 2\nde\n`,
      `${"a".repeat(40)} blob 3\nabc\n${"b".repeat(40)} blob 2\nd`,
      "",
    ];
    for (const text of wrong) {
      assert.throws(
        () => [...splitBatch(answer(text), asked)],
        ScreenError,
        JSON.stringify(text.slice(40, 60)),
      );
    }
  },
);

test("a shallow clone is read, and the report says that it is one", POSIX_ONLY, () => {
  const source = repository({ "a.md": "fine\n" });
  writeTree(source, { "b.md": "more\n" });
  commit(source, "Second");
  const holder = tempDir("shallow");
  git(holder, "clone", "-q", "--depth", "1", `file://${source}`, "copy");
  const report = screen(join(holder, "copy"), none, { history: true });
  assert.equal(report.shallow, true);
  assert.equal(report.commits, 1);
  assert.equal(screen(source, none, { history: true }).shallow, false);
  const told = run(["--history", "--json", "--root", join(holder, "copy")]);
  assert.match(told.stderr, /^Note: this is a shallow clone/m);
  const json = JSON.parse(told.stdout);
  assert.deepEqual([json.shallow, json.commits, json.ok], [true, 1, true]);
  assert.ok(json.objects >= 3, "a commit, a tree and the files");
});

// --- the command ----------------------------------------------------------------------------

test("the command exits with 0 when nothing is found and 1 on a finding", () => {
  const clean = run(["--root", tree("screen", { "a.md": "fine\n" })]);
  assert.equal(clean.status, 0);
  assert.match(
    clean.stdout,
    /^1 files screened \(every file: no git work tree\)\. Lists: private lists not read, 0 extra terms\. Nothing found by the built-in rules\.$/m,
  );
  assert.match(clean.stderr, /^Note: the private lists were not read/, "a partial screen says so");
  const dirty = run(["--keys", `--root=${tree("screen", { "a.md": "see /Users/alice/x\n" })}`]);
  assert.equal(dirty.status, 1);
  assert.match(dirty.stdout, /^FAIL a\.md:1 \[user-path\] a home directory of one person$/m);
  assert.match(dirty.stdout, /^ {2}KEY a\.md::user-path::[a-f0-9]{12}$/m);
  assert.match(dirty.stdout, /1 finding: user-path 1\.$/m);
  const json = JSON.parse(run(["--json", "--root", tree("screen", { "a.md": "fine\n" })]).stdout);
  assert.deepEqual(
    {
      ok: json.ok,
      complete: json.complete,
      files: json.files,
      mode: json.mode,
      commits: json.commits,
      objects: json.objects,
      lists: json.lists,
    },
    {
      ok: true,
      // Nothing was found, and the private lists were not read: no release is screened this way.
      complete: false,
      files: 1,
      mode: "walk",
      commits: null,
      objects: null,
      lists: { found: false, blockTerms: 0, exclude: 0, extra: 0 },
    },
  );
});

test("the command reads the lists and the terms, and says how much it screened with", () => {
  const root = tree("screen", {
    "a.md": "We met Acme Labs and zork.\n",
    "config.json": JSON.stringify({ cloud_block_terms: ["Acme Labs"], cloud_exclude: ["acme-*"] }),
    "terms.txt": "zork\n",
  });
  const lists = ["--config", join(root, "config.json"), "--require-lists"];
  const named = run(["--root", root, ...lists, "--terms", join(root, "terms.txt")]);
  assert.equal(named.status, 1);
  assert.match(named.stdout, /^FAIL a\.md:1 \[block-term\] a phrase of the block list$/m);
  assert.match(named.stdout, /^FAIL a\.md:1 \[extra-term\] a term of the extra list$/m);
  assert.match(named.stdout, /Lists: 1 block terms, 1 exclude patterns, 1 extra terms\./);
  assert.equal(named.stderr, "");
  const whole = JSON.parse(run(["--json", "--root", root, ...lists]).stdout);
  assert.equal(whole.complete, true, "with both private lists the screen is whole");
  assert.equal(/acme|zork/i.test(named.stdout.replace(/a\.md/g, "")), false);
  const fromVariable = run(["--root", root, ...lists], {
    SKAAS_SCREEN_TERMS: join(root, "terms.txt"),
  });
  assert.match(fromVariable.stdout, /1 extra terms\./, "the variable names the terms file");
});

test("the command exits with 2 when nothing could be screened", () => {
  const root = tree("screen", {
    "a.md": "fine\n",
    "empty.json": "{}",
    "none.json": JSON.stringify({ cloud_block_terms: [], cloud_exclude: [] }),
    "terms.txt": "/Zork(Quux/\n",
  });
  const check = (args, message) => {
    const result = run(args);
    assert.equal(result.status, 2, args.join(" "));
    assert.match(result.stderr, message);
    assert.match(result.stderr, /Nothing was screened: do not publish\./);
    assert.equal(
      /Zork|Quux/.test(result.stdout + result.stderr),
      false,
      "a pattern is never echoed",
    );
  };
  const unknown = /does not hold a block list with entries and an exclude list/;
  check(["--root", root, "--require-lists"], unknown);
  check(["--root", root, "--config", join(root, "empty.json"), "--require-lists"], unknown);
  check(["--root", root, "--config", join(root, "none.json"), "--require-lists"], unknown);
  check(
    ["--root", root, "--terms", join(root, "terms.txt")],
    /Entry 1 of the extra list is not a valid pattern/,
  );
  check(
    ["--root", root, "--terms", join(root, "missing.txt")],
    /The terms file could not be read \(ENOENT\)/,
  );
  check(["--root", tempDir("empty")], /The tree holds no file/);
  check(["--root", join(root, "missing")], /The root is not a directory/);
  check(["--root", root, "--history"], /this is not a git work tree/);
  const repo = tree("screen", { "a.md": "fine\n" });
  spawnSync("git", ["init", "-q", "-b", "main"], { cwd: repo });
  const counted = run(["--history", "--root", repo]);
  assert.equal(counted.status, 0);
  assert.match(
    counted.stdout,
    /^1 files screened \(the files that git lists\), and the history: 0 commits, 0 stored objects\. /m,
  );
  const failed = JSON.parse(run(["--json", "--root", root, "--require-lists"]).stdout);
  assert.equal(failed.ok, false);
});

test("the command names a wrong argument and prints its usage", () => {
  const unknown = run(["--nope"]);
  assert.equal(unknown.status, 2);
  assert.match(
    unknown.stderr,
    /^An argument is not one that the screen knows\.\nUsage: node scripts\/screen\.mjs/,
  );
  assert.match(run(["--root"]).stderr, /^--root needs a value\./);
  // The next option is no value: taken as one, `--require-lists` would be lost without a word.
  const swallowed = run(["--config", "--require-lists"]);
  assert.equal(swallowed.status, 2);
  assert.match(swallowed.stderr, /^--config needs a value\./);
  assert.match(run(["--terms", "--history"]).stderr, /^--terms needs a value\./);
  const help = run(["--help"]);
  assert.equal(help.status, 0);
  assert.match(help.stdout, /^Usage: node scripts\/screen\.mjs/);
  for (const option of [
    "--root",
    "--config",
    "--terms",
    "--require-lists",
    "--history",
    "--keys",
    "--json",
  ]) {
    assert.ok(help.stdout.includes(option), `the usage names ${option}`);
  }
});

test("a large report is not cut when it goes to a pipe", () => {
  const lines = Array.from({ length: 6000 }, (_, at) => `see /Users/alice/file-${at}`);
  const root = tree("screen", { "a.md": `${lines.join("\n")}\n` });
  const report = run(["--json", "--root", root]);
  assert.equal(report.status, 1);
  assert.equal(JSON.parse(report.stdout).findings.length, 6000, "the whole report arrives");
});

test("the command still screens when it is started through a linked path", POSIX_ONLY, () => {
  const holder = tempDir("link");
  symlinkSync(ROOT, join(holder, "pack"));
  const root = tree("screen", { "a.md": "see /Users/alice/x\n" });
  const result = spawnSync(
    process.execPath,
    [join(holder, "pack", "scripts", "screen.mjs"), "--root", root, "--config", NO_CONFIG],
    { encoding: "utf8", env: { ...process.env, SKAAS_SCREEN_TERMS: "" } },
  );
  assert.equal(result.status, 1, "a run that prints nothing and exits 0 would pass a leak");
});

test("a file or a root that cannot be read is reported, never passed over", POSIX_ONLY, (t) => {
  if (process.getuid?.() === 0) return t.skip("root reads every file");
  const root = tree("screen", { "a.md": "see /Users/alice/x\n", "locked.md": "x\n" });
  spawnSync("chmod", ["000", join(root, "locked.md")]);
  assert.deepEqual(where(screen(root, none)), ["a.md:1:user-path", "locked.md:0:file"]);
  const closed = tree("screen", { "inner/a.md": "fine\n" });
  spawnSync("chmod", ["000", closed]);
  const result = run(["--root", join(closed, "inner")]);
  spawnSync("chmod", ["700", closed]);
  assert.equal(result.status, 2);
  assert.match(result.stderr, /Nothing was screened: do not publish\./);
  assert.equal(result.stderr.includes(closed), false, "the message names no path");
});
