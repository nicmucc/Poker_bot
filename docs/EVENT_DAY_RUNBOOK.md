# Event-day runbook — Friday 11 Dec 2026, ETH HG, 17:00–22:30

Times are relative to **T0 = the moment the official rules/starter kit are available**. Adjust to the real schedule
the organizers announce. Two humans: **A = Captain** (integration, submissions, final say on merges) and
**B = Analyst** (rules lawyer, organizer contact, experiment queue, opponent analysis).

## Before leaving home
- [ ] Both laptops: charger, repo cloned & up to date, `make test` green, `make quick` runs, Claude Code logged in.
- [ ] Python version noted (`python3 --version`); if the organizers announced a version, install it.
- [ ] Phone hotspot ready (wifi backup). Power strip if you have one.
- [ ] `docs/QUESTIONS_FOR_ORGANIZERS.md` answers recorded in `docs/RULES.md` if you got any.
- [ ] Last champion frozen (`make freeze TAG=event-baseline`), STATUS.md says "phase: event".

## On site, before T0
- Sit near a power outlet. Connect to wifi, test `claude` and `git pull`.
- A opens terminal 1 (main session at repo root). B opens terminal 2 (main session too, for rules reading).
- Find the organizers, ask the open questions in person (AI allowed? pre-written code? scoring?).

## T0 → T+20 min: understand the game
- **A**: put the starter kit in `official/` (commit it). In terminal 1: `/ingest-rules official/` (+ rules URL).
- **B**: read the rules yourself in parallel (humans catch different things). Write down: scoring, format,
  time limits, deadline(s), submission method. Ask organizers about every AMBIGUOUS item the rules-analyst flags.
- Together (2 min): pick the scoring-format playbook row from `docs/STRATEGY.md §4`. Agree on the plan in STATUS.md.

## T+20 → T+60: safe bot submitted (non-negotiable)
- **A / terminal 1**: "Use the adapter-engineer subagent to implement pokerbot/adapters/official.py per docs/RULES.md,
  write tests/test_adapter.py, and build the submission." Then `/ship`. **Submit.** Update STATUS.md.
- **B / terminal 2** (`claude --worktree variant`): fix correctness gaps from the gap list (evaluator, engine, new
  decision types) — tests first. Merge into main only when `make test` is green.
- If the variant is exotic and Apex misbehaves: ship Apex with conservative params anyway (it is legal and safe);
  improvement comes after.

## T+60 → T+150: improve (gated)
- Run 2–3 experiments in parallel, each via `/challenger <hypothesis>` (strategy-engineer works in its own worktree).
  Source of hypotheses, in order: (1) format/scoring implications, (2) variant-specific play, (3) `docs/BACKLOG.md`.
- B keeps the experiment queue in STATUS.md and kills experiments that run over their time box (20–30 min each).
- If there are scrimmages / a leaderboard / logs: `/postmortem <logs>` after each, ship parameter-only exploits.
- Re-submit whenever a new champion is ACCEPTED and `/ship` passes (if multiple submissions are allowed).
- Every ~45 min: red-team pass on the current champion (`Use the red-team subagent on configs/event.json, crashes and timeouts only`).

## T+150 → deadline: freeze
- **Code freeze for logic changes.** Parameter tweaks only, and only through the compare gate.
- 30 min before the deadline: final `/ship`, upload, verify the upload (download it back / check the dashboard).
- Don't touch the submission after the final upload unless something is broken.

## During the tournament
- Watch logs/leaderboard. `/postmortem` if logs are available. If resubmission is allowed between rounds: parameter
  changes only, gated with a quick compare (`--hands 2000 --zoo-hands 600`).
- Talk to the sponsors and other teams; you're done coding.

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
