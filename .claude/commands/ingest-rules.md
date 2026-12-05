---
description: Ingest the official competition rules/starter kit and adapt the whole project to them (RULES.md, event config, adapter plan, gap list).
argument-hint: "<path-or-url to rules / starter kit / engine>"
disable-model-invocation: true
---

The official material is at: $ARGUMENTS

Run this as a coordinated, time-boxed operation (target: 20 minutes to a clear plan):

1. Delegate to the **rules-analyst** subagent with the material above. It must produce `docs/RULES.md`,
   `configs/event.json` (no PLACEHOLDER left), the gap list, the adapter spec and organizer questions.
2. While it works, do nothing that depends on the rules. When it returns, read its summary and `docs/RULES.md`.
3. Run `make test` and `python -m harness.gauntlet --hero "apex:think=0.01" --quick --config configs/event.json`.
   Report whether our engine can simulate the real game and whether Apex runs without errors.
4. Produce a prioritized plan in `docs/STATUS.md` (replace the "Plan" section):
   - P0: adapter + safe submission (owner: adapter-engineer) — must be done by T+60 min.
   - P1: correctness gaps (evaluator/engine/decision types) in order of how often they occur in play.
   - P2: strategy changes implied by format/scoring (list with expected impact).
   Assign owners (human A, human B, which subagent) and time boxes.
5. Print the top 5 strategy implications of these rules and the questions we should ask the organizers right now.
