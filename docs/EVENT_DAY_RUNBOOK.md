# Event-day runbook: Friday 11 Dec 2026, ETH HG, 17:00–22:30 (team of 4)

Times are relative to **T0 = the moment the official rules/starter kit are available**. Adjust to the real schedule.
Seats (details, file ownership and git flow in `docs/TEAM.md`):
**P1 Captain/Integrator** · **P2 Rules & Adapter** · **P3 Strategy** · **P4 Engine, Red team & Opponents**.

## Setup (every laptop, 5 min)
- [ ] `git clone git@github.com:nicmucc/Poker_bot.git && cd Poker_bot`, then `python -m pip install pytest`.
- [ ] `python -m pytest` green (~45 s). `python -m harness.gauntlet --hero "apex:think=0.01" --quick` runs.
- [ ] `claude` in the repo root, accept workspace trust. First message: *"I am P<n> (<role>). Read docs/TEAM.md."*
- [ ] Names filled in `docs/STATUS.md` (each person fills their own row) and `docs/TEAM.md` (P1).
- [ ] Find the organizers: AI allowed (yes), pre-written code allowed?, scoring, format, deadline, submission method.

## T0 → T+20 min: understand the game (everyone reads; P2 leads)
- **P2**: put the starter kit in `official/` (commit it to main), then `/ingest-rules official/` (+ rules URL).
- **P1, P3, P4**: read the rules yourselves in parallel. Each writes down: scoring, format, time limits, deadline(s),
  submission method, anything that differs from HU NLHE. Humans catch different things than agents.
- **T+15, all four (5 min)**: compare notes, pick the scoring-format playbook row from `docs/STRATEGY.md §4`,
  P1 writes the plan + deadline into STATUS.md. P2 asks organizers about every AMBIGUOUS item.

## T+20 → T+60: safe bot submitted (non-negotiable)
- **P2** (branch `p2/official-adapter`): "Use the adapter-engineer subagent to implement pokerbot/adapters/official.py
  per docs/RULES.md, write tests/test_adapter.py, and build the submission." PR as soon as tests are green.
- **P4** (branch `p4/variant-engine`): make `config.py`/`engine.py`/`evaluator.py` play the official variant exactly
  (tests first, in `tests/test_engine.py`). Then a red-team pass for crashes/timeouts under `configs/event.json`.
- **P3** (branch `p3/variant-params`): baseline Apex parameters that make sense for the variant (stack depth, number of
  players, betting structure). Quick gauntlet only; no fine-tuning yet.
- **P1**: reviews and merges PRs in this order: adapter → engine fixes → params. Runs `/ship`, **uploads**,
  verifies the upload, tags `ship-HHMM`, updates STATUS. If the variant is exotic and Apex misbehaves, ship Apex
  with conservative params anyway (legal and safe), improve later.

## T+60 → T+150: improve (gated, in parallel)
- **P3**: 1–2 experiments at a time via `/challenger <hypothesis>`. Sources, in order: (1) format/scoring implications,
  (2) variant-specific play, (3) `docs/BACKLOG.md`. Time box: 20–30 min per experiment.
- **P4**: red-team the champion every ~45 min; turn any new opponent behaviour (scrimmage logs, leaderboard) into a
  zoo archetype via `/postmortem <logs>`; keep the engine honest.
- **P2**: submission pipeline hardening (clean-copy test, timing under the official runner), then a second strategy
  line (e.g. exploits against the archetypes P4 adds) on its own branch.
- **P1**: merges ACCEPTED PRs only, freezes `vN` after each, re-submits when a new champion passes `/ship` (if multiple
  submissions are allowed). Runs the 45-min sync. Kills experiments that overrun their time box.

## T+150 → deadline: freeze
- **Code freeze for logic changes.** Parameter tweaks only, and only through the compare gate.
- 30 min before the deadline: P1 runs the final `/ship`, uploads, verifies (download it back / check the dashboard).
  A second person double-checks the upload independently.
- Nobody touches the submission after the final upload unless something is broken.

## During the tournament
- P4 + P2 watch logs/leaderboard and run `/postmortem`. If resubmission is allowed between rounds: parameter changes
  only, gated with a quick compare (`--hands 2000 --zoo-hands 600`), merged and shipped by P1.
- Others: talk to the sponsors and other teams; you're done coding.

## Prompt cookbook (copy-paste)
```
/ingest-rules official/
Use the adapter-engineer subagent to implement pokerbot/adapters/official.py per docs/RULES.md, write tests/test_adapter.py, and build the submission. Report risks.
/ship
/challenger widen BB defense vs small opens: defend_scale 1.15
/sweep open_scale 0.8,0.9,1.0,1.1,1.2
/gauntlet apex:think=0.01 --hands 1500
Use the red-team subagent on configs/event.json: crashes, illegal actions and timeouts only. Report findings ranked by severity.
/postmortem official/logs/
/status
```

## Failure drills (what to do when…)
| Situation | Action |
|---|---|
| Bot crashes in the official runner | Read the traceback; the adapter's try/except should return check/fold — if not, fix the adapter first. Resubmit the last good version immediately if needed. |
| Timeouts | Lower `think` and `hard_cap` (`Apex(think=0.01, hard_cap=0.05)`), pass `time_left` from the API. |
| Our engine disagrees with theirs | Theirs is right. Fix ours + add a test; re-run the gauntlet. |
| Agent stuck / going in circles | `Esc`, `/clear`, restate the task with the exact file and acceptance check. Time-box: 15 min then re-plan. |
| Wifi dies | Hotspot. Everything except Claude runs offline. |
| Variant too exotic for Apex | Ship a minimal equity-threshold bot (MC equity vs random, call if equity > pot odds + margin, raise if > 0.7) wrapped in `safety`, then improve. |
