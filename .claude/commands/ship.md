---
description: Pre-submission checklist - verify, freeze and package the bot for the official judge. Run before EVERY submission.
argument-hint: "[champion tag to ship, default: current working tree]"
disable-model-invocation: true
---

Ship target: "$ARGUMENTS" (if empty: the current working tree)

Go through every step; stop and report at the first failure.

1. `git status` clean (commit first). `make test` green.
2. `python -m harness.gauntlet --hero apex --quick --config configs/event.json --timeout <per-action limit from RULES.md>`
   → 0 errors, 0 timeouts; max think < 30% of the per-action limit (or the time-bank math in RULES.md holds).
3. Delegate a 5-minute **red-team** pass focused on crashes/illegal actions under the event config (not strategy).
4. Adapter tests: `python -m pytest tests/test_adapter.py -q` (must exist once the API is known).
5. If an official local runner exists: run our bot vs their example bot for ≥ 300 hands; zero exceptions.
6. Build the submission exactly per `docs/RULES.md` (file layout, entrypoint, dependencies). Test it from a clean
   copy: copy the submission to a temp dir, run it there with the official runner or a minimal harness. Check that
   `data/*.json` files the bot needs are included (or that it degrades gracefully without them).
7. Freeze: `python -m harness.champion freeze ship-<HHMM> --note "submitted"`; tag git: `git tag ship-<HHMM>`.
8. Update `docs/STATUS.md`: submitted version, time, what changed since last submission.
9. Tell the humans exactly which file to upload / command to run, and remind them of the deadline.
