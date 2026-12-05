---
description: Analyze tournament/scrimmage logs between rounds - opponent profiles, our leaks, and safe exploit changes to ship next.
argument-hint: "<path to logs / hand histories / leaderboard>"
disable-model-invocation: true
---

Logs: $ARGUMENTS

1. Delegate to the **log-analyst** subagent with the logs. Ask for: per-opponent stats and archetypes, our biggest
   leaks, and proposed changes ranked by expected value and risk, plus clone bots for unknown styles.
2. For the top proposals that are **parameter-only** (safe mid-tournament), run `/challenger`-style gating quickly:
   `python -m harness.compare --challenger "apex:think=0.01,<params>" --champion "champion:<current>:think=0.01" --hands 2000 --zoo-hands 600`
   including the new clone bots via `--opponents` if they exist.
3. Summarize: what to ship now (with numbers), what to try if there's more time, what to ignore (variance).
4. Update `docs/STATUS.md` (opponent notes section) and `docs/LAB_NOTEBOOK.md`.
