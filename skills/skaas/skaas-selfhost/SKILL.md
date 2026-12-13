---
name: skaas-selfhost
description: "Run SKaaS self-hosted with Docker Compose: search level, verify.sh, backup and restore, password rotation, upgrades."
version: "1.0.0"
author: SKaaS
license: Apache-2.0
tags: [skaas, self-hosting]
---

# Run SKaaS on your own machine

The Community edition is free, open source under Apache-2.0 and limited to one organization. You run it, and you handle upgrades and backups. Everything for it lives in `deploy/selfhost/` of the repository. This guide covers what is there and what has been checked.

## When to use this guide

- You are starting, checking, backing up, restoring, rotating or upgrading a self-hosted deployment.
- Search returns nothing or only exact matches, and you need to know which level you run.
- A Compose service is unhealthy.

For members, tokens, policy and billing of an organization use `skaas-admin`. To install skills into an assistant use `skaas-use`.

## What exists, and what to check first

| Service   | Role                                                          | Started by         |
| --------- | ------------------------------------------------------------- | ------------------ |
| `mongodb` | MongoDB as a one-member replica set. The system of record.    | Always             |
| `mongot`  | MongoDB Community Search: full-text and vector search.        | Profile `search`   |
| `neo4j`   | Optional graph lens.                                          | Profile `graph`    |
| `skaas`   | The server: REST API, two MCP endpoints, sign-in, job runner. | Profile `app`      |
| `web`     | The web application: the site, the library and the dashboard. | Profile `app`      |
| `scanner` | The optional deep scan of releases.                           | Profile `deepscan` |
| `tools`   | A one-shot container with `mongodump` and `mongorestore`.     | Profile `tools`    |

A plain `docker compose up -d` starts a one-shot `prepare` service and `mongodb`. Everything else is behind a profile.

`bash verify.sh --app` checks the data tier (`mongodb`, `mongot`, `neo4j`, `tools`) and the server and web images, which it builds and starts, and then asks for health, readiness, an unauthenticated request, the OAuth metadata and the MCP challenge. The images are built from `deploy/selfhost/Dockerfile` (targets `server` and `web`, plus `server-commercial` for the licensed edition), and the scanner from `deploy/selfhost/scanner/Dockerfile`. Say to the user what was not run: nobody has built the scanner image or the commercial server image, and the hosted runtime and every real third-party account are untested. `docs/verification-status.md` lists each gap and the command that would close it. The Compose file sets the five capabilities that the scanner worker needs, and passes `SKAAS_ENCRYPTION_KEYS` to the server, so there is nothing to add by hand.

The Compose file pulls official images and does not redistribute them.

## Prerequisites

- Docker Engine with the Compose plugin, version 2.20 or later (the file uses `depends_on` with `required: false`).
- `openssl` on the host. It is used by `setup-env.sh`.
- Linux or macOS, amd64 or arm64. The checks ran on arm64 with Docker Desktop.
- Memory: MongoDB's guidance for a small full-text deployment is 4 to 8 GB of RAM and 2 to 4 cores for `mongot`. Sizing was not measured here.
- Free host ports: 27017 for MongoDB, 7474 and 7687 for Neo4j with `graph`, 8080 for the server and 8081 for the web application with `app`. Each can be changed in `.env`.

## Choose a search level

| Level | Start with                                     | What works                                                                                |
| ----- | ---------------------------------------------- | ----------------------------------------------------------------------------------------- |
| 0     | `docker compose up -d --wait`                  | MongoDB only. Exact match plus in-process keyword ranking. No full-text or vector search. |
| 1     | `docker compose --profile search up -d --wait` | Adds `mongot`: full-text and vector search.                                               |

You can move from Level 0 to Level 1 at any time. Adding the profile starts `mongot` and leaves `mongod` running. To make a level permanent set `COMPOSE_PROFILES` in `.env`, for example `COMPOSE_PROFILES=search,graph`. A server that ran without the graph rebuilds it by itself within a minute of a restart with `SKAAS_NEO4J_URI` set. For a window that predates the markers, run `skaas graph rebuild <organization>` with `SKAAS_OPERATOR_CREDENTIAL` set to one of the server's operator credentials.

Semantic search also needs an embedding provider. With none, every search response says that the semantic channel is disabled. That is a degraded result that says so, not a fault.

## First start

Run these from `deploy/selfhost/`.

```sh
./setup-env.sh
docker compose up -d --wait
```

`setup-env.sh` copies `.env.example` to `.env` and fills every empty secret with a strong random value. `.env` has mode 600 and is ignored by git. Run it again and it fills only what is still empty. Every step of the start is safe to repeat.

In order: `prepare` stages the keyfile and passwords as files in a volume and exits. `mongodb` starts as a one-member replica set with authentication on, initiates the set and creates four users, trying up to three times. The service reports healthy only after that. With `search`, `mongot` starts once `mongodb` is healthy.

If `mongodb` stays unhealthy, read `docker compose logs mongodb`. Your data is untouched.

The users, all in the `admin` database:

| User          | Role                                  | For                                                                  |
| ------------- | ------------------------------------- | -------------------------------------------------------------------- |
| `skaas_admin` | `root`                                | You: backups, rotation, maintenance. Never given to the application. |
| `skaas_app`   | `readWrite` on `skaas`, `skaasSchema` | The application, including its search indexes.                       |
| `skaas_ro`    | `read` on `skaas`                     | Read-only consumers. Can run search, cannot write.                   |
| `mongot_sync` | `searchCoordinator`                   | `mongot` only.                                                       |

The init script creates the role `skaasSchema`. It holds `collMod` on `skaas` only, because the server sets the validator of every collection at each start. A server whose user lacks it stops at start with `not authorized on skaas to execute command { collMod: ... }`.

From the host, connect to the published port with `directConnection=true`. The replica set advertises the name `mongodb`, which resolves only inside the Compose network.

Stop with `docker compose down`. Your data stays in named volumes. **`docker compose down -v` deletes the volumes and all data.** Never run it on a deployment that you want to keep.

## Start the application

```sh
./setup-env.sh
docker compose --profile search --profile app up -d --build --wait
```

Use `--profile app` alone for Level 0. The first build takes several minutes. The web application answers on `http://localhost:8081` and the server on `http://localhost:8080`, with `/mcp` for reading skills and `/mcp-authoring` for drafts.

- `setup-env.sh` generated `SKAAS_AUTH_SECRET`, `SKAAS_ENCRYPTION_KEYS` and the scanner token. **Back up `.env`, in particular `SKAAS_ENCRYPTION_KEYS`.** It seals webhook secrets, release signing keys and model keys, and a value sealed with a lost key cannot be opened again.
- People sign in by an emailed link. The default `SKAAS_MAIL_TRANSPORT=console` writes the mail, link included, to the server log: `docker compose logs --since 5m skaas | grep -A5 "Your sign-in link"`. For anything else set `SKAAS_MAIL_TRANSPORT=http` with `SKAAS_MAIL_URL`, or turn on GitHub or Google sign-in.
- At start the server creates its collections and indexes and, when `mongot` answers, the two search indexes. It then runs the jobs under a lock in the database. `GET /health` answers while the process is up. `GET /ready` answers `200` when the database and, at Level 1, the search indexes are usable.
- A wrong setting stops the server at start with exit status 78 and a log line that names each variable and never a value. Read `docker compose logs skaas`.
- Behind a reverse proxy, publish the two addresses on your own host names, set `SKAAS_BASE_URL` and `SKAAS_API_URL`, and let the proxy overwrite `X-Forwarded-For`.
- The deep scan is `docker compose --profile app --profile deepscan up -d --build`. The commercial edition is `SKAAS_SERVER_TARGET=server-commercial` with `SKAAS_EDITION_MODULE` set to the edition file that the image holds (`deploy/selfhost/README.md` gives its path), built from a checkout that has `ee/`.
- To upgrade a stack that holds data, run `./auto-update.sh` and keep `SKAAS_UPDATE_CHANNEL=release` in `.env`. It backs up, moves the checkout to the newest release tag `vMAJOR.MINOR.PATCH`, rebuilds, waits for `/ready`, and moves the checkout back when that fails. `--check` and `--dry-run` change nothing, and `--install-timer` runs it daily. It does not roll the database back. Its tests use a fake `docker` and a local git remote. `--channel branch` follows the branch and suits only a stack that you can throw away.
- Upgrade with `./auto-update.sh`; do not move a data-holding stack by checking out a tag manually. The updater backs up, checks readiness, and restores the previous checkout if the release fails. `--channel branch` is only for a throwaway stack.

## Embedding providers

Set these in `.env` for the `app` profile.

| Variable                               | Meaning                                                                                                                                |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| `SKAAS_EMBEDDING_PROVIDER`             | `openai-compatible`, `voyage`, `hash` (tests only) or `none`. Default `none`.                                                          |
| `SKAAS_EMBEDDING_BASE_URL`             | For `openai-compatible`: the endpoint, such as an Ollama, LiteLLM or vLLM server.                                                      |
| `SKAAS_EMBEDDING_API_KEY`              | The key, for `openai-compatible` and `voyage`.                                                                                         |
| `SKAAS_TEXT_MODEL_PROVIDER`            | Text model of document summaries and rewrites: `none`, `openai-compatible` or `anthropic`.                                             |
| `SKAAS_TEXT_MODEL_BASE_URL`            | For `openai-compatible`: the API root, such as `http://<host>:11434/v1` for Ollama.                                                    |
| `SKAAS_TEXT_MODEL`                     | The model name, such as `qwen3:14b`.                                                                                                   |
| `SKAAS_TEXT_MODEL_API_KEY`             | The key, for `anthropic` or a server that needs one.                                                                                   |
| `SKAAS_DOCS_MODEL`                     | `false` keeps documents from a private-network model; `true` allows a public provider.                                                 |
| `SKAAS_EMBEDDING_MODEL`                | The model name.                                                                                                                        |
| `SKAAS_EMBEDDING_DIMENSIONS`           | The vector size, which the vector index is created with.                                                                               |
| `SKAAS_EMBEDDING_SIMILARITY_THRESHOLD` | The cosine similarity at which a query matches by meaning, from above 0 to below 1. Search stays silent below it. The default is 0.44. |

One deployment uses one embedding space. Changing the provider or model means a new index and a backfill. Atlas automated embedding is Preview at MongoDB, so bring your own embeddings. The benchmark measured the silence threshold for three local models (0.55 for `nomic-embed-text`, 0.50 for `mxbai-embed-large`, 0.55 for `qwen3-embedding:4b`), and only with the prefixes that their authors document, so choose your own threshold on your own prompts if your setup differs.

## Verify

```sh
bash verify.sh
```

It needs only Docker and `openssl`. It uses its own project name, its own generated secrets and free ports from 37017 up, and never reads your `.env`. It removes every container, network, volume and file it created, also when it fails. Add `--skip-graph` or `--skip-backup` to skip those parts, and `--keep` to leave the stack running. The data tier alone took about three minutes with the images pulled, and with `--app` it took about four.

Add `--app` to also build the server and web images, start them against the stack, and check that both become healthy, that the server is ready, refuses an anonymous request, serves its OAuth metadata and answers an MCP client with a challenge, and that the web application answers. That adds a few minutes and needs a network.

It proves, in order: Level 0 starts and authenticates, the read-only user cannot write, the application user can set a validator and do no more, a transaction commits and an aborted one leaves nothing, and search fails in a way the application can detect. Then adding `mongot` creates a text index and a vector index that become queryable, and writes reach them. Then Neo4j accepts its password, a dump and a restore reproduce identical data, and password rotation works. A pass means those checks passed on that machine: 66 with `--app` on 14 November 2026. It does not cover upgrades between tags, TLS, other hosts or large data.

When the application runs, call the `skills_status` MCP tool. It shows the scope, the counts, whether lexical and semantic search are ready and the embedding space.

## Back up and restore

Use the `tools` profile. It writes to `./backups` on the host. `SKAAS_BACKUP_DIR` changes the place.

```sh
docker compose --profile tools run --rm tools bash -c \
  'mongodump --uri "mongodb://$MONGODB_ADMIN_USER:$MONGODB_ADMIN_PASSWORD@mongodb:27017/?authSource=admin" \
     --db skaas --gzip --archive=/backups/skaas.archive.gz'
```

To restore, run `mongorestore` in the same way with `--gzip --archive=/backups/skaas.archive.gz --nsInclude "skaas.*"`. Add `--drop` to replace existing collections.

- The dump holds documents and ordinary indexes. **Search indexes are not in it.** After every restore, restart the server so that it creates them at start, or create them from the index definitions, then check that a search returns data.
- Dump the application database, not `admin`. The users come back from `.env`, so a restore onto a fresh stack needs `./setup-env.sh` with your saved `.env`.
- Keep `.env` in your backup. Dump files are not encrypted, so protect the backup directory.
- A restore is not proven until you read data back. Run a search and a skill read after it.

## Rotate the database passwords

```sh
./rotate-passwords.sh
```

It authenticates with the current passwords and stops without a change if that fails. Then it changes the administrator, application, read-only and `mongot` passwords, writes them to `.env` at once, rotates Neo4j when it runs, recreates the containers whose environment changed, and restarts `mongot`. Expect a short gap in search and a restart of the application. `--env-file PATH` uses another env file. The replica-set keyfile is not rotated.

If you change `MONGODB_ADMIN_PASSWORD` in `.env` without changing it in MongoDB, `mongodb` starts but stays unhealthy and its log says the password does not match.

## Upgrade

Image tags are pinned in `compose.yaml`. A newer tag changes nothing until you edit the file.

1. Back up, and read the backup back.
2. Edit the tag in `compose.yaml`.
3. Run `docker compose pull`, then `docker compose up -d` with your profiles.
4. Run `bash verify.sh`, then a search and a skill read on your own data.

Patch updates of `mongod` within one series need no extra step. A move to a new series needs the usual `featureCompatibilityVersion` step, and MongoDB's table of supported series for Community Search must list it. Upgrading `mongot` restarts it, and downgrading it across a major version needs a re-sync, so keep the old tag only for a rollback inside one major version. No upgrade between image tags has been verified, so say that when you plan one.

## Security

- Authentication is on. Published ports bind to `127.0.0.1` unless `SKAAS_BIND_ADDRESS` says otherwise.
- Client connections to `mongod` are not encrypted, and TLS is not configured. Do not set `SKAAS_BIND_ADDRESS` to `0.0.0.0` unless a firewall or a reverse proxy that you control sits in front.
- Passwords come from `.env`. Never paste one into a chat, a ticket or a command line. Keep `.env` out of version control.
- MongoDB Community Server and Search are under the SSPL, and Neo4j Community under the GPL. SKaaS talks to them over the network and links neither. Read the licences before you offer the stack to others as a service.

## What the Community edition leaves out

One organization. The commercial features, such as SAML, SCIM, custom roles and the read audit trail, need a license. The auditor rules, routing tests, the updater, the dashboard and the CLI are in it.

## More

Variables, ports and a troubleshooting table are in [operations notes](references/operations.md). Procedures for restoring into a scratch database, rotating the database credentials and the encryption keys, a stuck outbox and a missing search index are the runbooks in `docs/runbooks/` of the repository.

## Check yourself

- Did you check which level you run, and which profiles are on?
- Did you take a backup and read data back before an upgrade or a restore?
- Did you avoid `down -v` unless the user asked to delete the data?
- Did you say which parts were not verified?
