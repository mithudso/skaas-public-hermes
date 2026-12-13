---
name: sko-eval-style-skill
description: "Rewrite a commit message the user pastes into Conventional Commits form. TRIGGER: fix this commit message; make this a conventional commit. SKIP: write release notes -> writing-expert."
version: 1.0.0
category: custom
updated: "2026-12-10"
---
# Commit message formatter

Take the commit message the user pastes in the same turn and return it in Conventional Commits form.

1. Pick the type (`feat`, `fix`, `docs`, `refactor`, `test`, `chore`) from the pasted text.
2. Write a subject of at most 50 characters in the imperative mood.
3. Keep the body only when it explains why the change was made.
4. Return the message in one fenced block and change nothing else.
