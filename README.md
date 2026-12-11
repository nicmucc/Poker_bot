# Monte Carlo Cup — poker bot lab

Toolkit + agent workflow for the Monte Carlo Cup (algorithmic poker, ETH Zürich, 11 Dec 2026).
Agents: start with `CLAUDE.md`. Humans: start here, then `docs/STRATEGY.md` and `docs/PREP_PLAN.md`.

## Team of 4: start here
1. Read `docs/TEAM.md` (seats P1–P4, file ownership, git flow) and `docs/EVENT_DAY_RUNBOOK.md` (timeline).
2. Fill in your name in your row of `docs/STATUS.md`.

## Setup (5 minutes, every laptop)
```bash
git clone git@github.com:nicmucc/Poker_bot.git && cd Poker_bot
python -m pip install pytest           # the bot itself needs only the standard library
python -m pytest                       # ~45 s, all green
python -m harness.gauntlet --hero "apex:think=0.01" --quick   # 300-hand smoke gauntlet vs the opponent zoo
claude                                 # accept workspace trust, then: "I am P<n> (<role>). Read docs/TEAM.md."
```
macOS/Linux: `python3` and `make test` / `make quick` work too. Windows: no `make` needed; the hooks pick
`python3` or `python` automatically. Don't create a virtualenv in the repo root (use `.venv/`).

## What's inside
| Path | What |
|---|---|
| `pokerbot/` | evaluator (~0.6 µs/hand), equity vs ranges, preflop tables, push/fold Nash, opponent model, engine, **Apex** bot, zoo, adapters |
| `harness/` | duplicate gauntlet with 95% CIs, champion/challenger gate, champion snapshots |
| `configs/` | game configs (`event.json` = placeholder until the rules are revealed) |
| `data/` | precomputed tables (rebuild: `make tables`) |
| `docs/` | TEAM (roles + git flow), STATUS (live), STRATEGY, EVENT_DAY_RUNBOOK, PREP_PLAN, RULES template, LAB_NOTEBOOK, BACKLOG, organizer questions |
| `.claude/` | agent setup: settings + hooks, 6 subagents, 5 skills, 7 slash commands |
| `official/` | organizers' starter kit, rules, logs (unmodified) |
| `.github/` | CI (tests + smoke gauntlet on every PR) and PR template |
| `scripts/` | table builder, single-file bundler |
| `tests/` | 90+ tests incl. engine fuzzing, adapter equivalence, bundle |

## The workflow in one picture
```
hypothesis ─▶ /challenger ─▶ strategy-engineer (own worktree) ─▶ harness.compare ─▶ ACCEPT? ─▶ merge + freeze vN
     ▲                                                                                │
     └──────────── LAB_NOTEBOOK.md  ◀── evaluator / log-analyst / red-team findings ◀─┘
```

## Commands
`make test | test-all | quick | gauntlet | gauntlet6 | compare CH=.. CP=.. | freeze TAG=.. NOTE=.. | tables | bundle`
