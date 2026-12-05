---
description: Refresh docs/STATUS.md - the live team whiteboard (phase, champion, rules status, plan, owners, opponent notes).
---

Update `docs/STATUS.md` from the actual repo state:
- `python -m harness.champion list` (current champion = newest accepted), latest `results/` gauntlet/compare files,
  `git log --oneline -10`, `configs/event.json` (PLACEHOLDER or real?), open items in the Plan section.
Keep it under 60 lines, factual, with times. Then print a 5-line summary: phase, champion, last result, next action, blockers.
