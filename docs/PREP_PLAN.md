# Prep plan: Sat 5 Dec → Fri 11 Dec

Principle: by Friday, the toolkit should be boring (no surprises), both humans should know the architecture, and
the event-day protocol should have been rehearsed twice under a timer.

## Sat 5 Dec (tonight) — set up
- [ ] Unzip, `git init`, first commit (see README). Push to a private GitHub repo shared by both of you.
- [ ] Both laptops: Python ≥ 3.10, `pip install pytest`, Claude Code installed and logged in, run `claude` once in the
      repo to accept workspace trust (needed for `claude --worktree`).
- [ ] `make test`, `make quick` on both laptops.
- [ ] **Send the organizer questions now** (Luma → "Contact the Host"): `docs/QUESTIONS_FOR_ORGANIZERS.md`.
      The two critical ones: is pre-written code allowed, and are AI assistants allowed.
- [ ] Both read `docs/STRATEGY.md` and this plan (15 min).

## Sun 6 Dec — learn the machine
- [ ] Each human: in Claude, "Explain pokerbot/bots/apex.py's decision pipeline with one worked example per street."
- [ ] Each human runs one `/challenger` experiment from `docs/BACKLOG.md` end to end (feel the loop).
- [ ] Red-team pass #1: "Use the red-team subagent: write 3 exploit bots targeting Apex and report."
- [ ] Freeze the best result as `v1`.

## Mon 7 Dec — fire drill #1 (60 min, timer on)
- B secretly writes a fake "official rules + starter kit" for a twist variant (e.g. 6-max, 50bb, short deck, a
  Python class API with raise-BY semantics, 1 s per action). A runs the event-day protocol from T0.
- Target: our engine plays the variant and a safe bot is "submitted" (adapter + tests) by T+60.
- Debrief 15 min: what was slow? Fix the skill/command/doc that caused friction (commit the fix).

## Tue 8 Dec — strategy work
- [ ] 3–5 gated experiments from the BACKLOG (multiway, draw-aware narrowing, river bluff-catching, sizing).
- [ ] Add 2–3 clone bots of "typical student bots" you can imagine (e.g. hand-strength thresholds only).
- [ ] 6-max gauntlet: `python -m harness.gauntlet --hero apex --players 6 --tables 16 --config configs/6max_nlhe.json`.

## Wed 9 Dec — fire drill #2 + robustness
- Swap roles. Different API shape (stdin/stdout JSON) + elimination format + pot-limit or 3 hole cards.
- [ ] Time-limit test: `--timeout 0.2 --clock 20`. Profile worst-case decision time.
- [ ] Single-file submission rehearsal: `python scripts/bundle_single_file.py` → test `dist/bot_single.py`.

## Thu 10 Dec — freeze & rest
- [ ] Long final gauntlets (HU 3000 hands/opponent; 6-max 24 tables). Freeze `event-baseline`.
- [ ] Dry-run `/ship` once. Update STATUS.md: "phase: event". Charge laptops. Sleep.

## Fri 11 Dec — event
- Morning: `git pull`, `make test`. No new features. Follow `docs/EVENT_DAY_RUNBOOK.md`.

## If the organizers publish the starter kit early
Drop everything: `/ingest-rules <kit>`, build the adapter, then spend all remaining days on the real game.
