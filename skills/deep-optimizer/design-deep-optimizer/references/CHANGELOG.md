# Changelog

2026-12-10 v1.4.3->1.4.4 — deep-optimizer self-run. Contrast severity in SKILL.md now defers to the P3 exception analysis (an applicable failure is a Blocker; weak-but-passing contrast is Medium); P5 cites SC 2.4.3, 2.4.7 and 2.4.11 correctly; the flag table lists --dry-run/--structural-only and the /design-deep-optimizer hint adds --context; the verify gate runs references/shared/evidence_gate.py before a CLEAN claim; related_skills no longer carries a merged entry; backups resolve to OPTIMIZER_STATE_DIR; evals gain injection, verify-gate regression, out-of-scope photo and live-URL cases; trigger-corpus.jsonl restored beside project_triggers.py; the convergence loop now gives the full python3 references/shared/convergence_check.py command. No measured activation. Follow-up in the same release: `evals/project_triggers.py` is the family-wide projector (exit 1 for a stale projection, exit 2 for a missing or invalid corpus); corpus rows gain `observed_at`; the README states the exit codes. Family-shared files re-synced from the family's shared source: `convergence_check.py` bounds its diff work, validates its counts and `--threshold`, and exits 2 on an unreadable file (`test_convergence_check.py` ships beside it); `convergence-and-severity.md` and `champion-challenger.md` carry one text in every package.
2026-12-01 v1.4.2->1.4.3 — package-relative resources and the active harness for optimizer runs (#188).
2026-11-30 v1.4.1->1.4.2 — reconcile the maintained package with the curated public release (#185).

2026-11-11 final SKO run: A–P and bounded independent rechecks recorded; exploratory predicted triggers; scoped operational exit DEGRADED. Raw dissent and focused correction receipts remain in the repository review ledger. No measured activation, semantic refresh or empirical promotion.

2026-11-11 v1.4.1 — bounded blind-review repairs; offline regression evidence recorded; final fresh recheck pending.
2026-11-11 sko 1.3.2->1.4.0 — content/routing audit and evaluation evidence; predicted results only; blind acceptance pending.

2026-06-23 v1.1.0->1.2.0 — Empirical mode now default-on (gated auto-promote + persist) per § Default policy in the shared contract — for code-backed designs with held-out metrics + must-pass checks the gate auto-runs and persists the champion across runs (prior archived for rollback); mandatory holdout rotation/budget/noise vs reusable-holdout overfitting; honest guarantee = monotonically non-decreasing on the held-out metric, not "better every run"; opt out --dry-run/--no-promote/--structural-only; image/URL/spec inputs stay critique-only. Per operator request.
2026-06-23 v1.0.1->1.1.0 — added Empirical mode (champion–challenger held-out loop) section citing the new shared contract references/shared/champion-challenger.md; calibration: score = held-out a11y/aesthetic metric (axe pass rate, contrast pass count, computational-aesthetic score), must-pass veto = WCAG AA contrast on all text + no axe criticals + brand-token parity. Per operator request.
2026-06-16 v1.0.0 — created via concept-family-explorer Phase B + skill-creator. Orchestrates
the 6 visual-design knowledge spokes built in the same run. Input-adaptive: auto-fix
convergence loop for code-backed designs, critique-only for image/URL/spec. Pending
skill-optimizer pass.
