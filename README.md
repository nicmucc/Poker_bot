# Monte Carlo Cup — poker bot lab

Toolkit + agent workflow for the Monte Carlo Cup (algorithmic poker, ETH Zürich, 11 Dec 2026).
Agents: start with `CLAUDE.md`. Humans: start here, then `docs/STRATEGY.md` and `docs/PREP_PLAN.md`.

## Setup (5 minutes, both laptops)
```bash
cd monte-carlo-cup
git init && git add -A && git commit -m "Monte Carlo Cup kit v0"
# (create a PRIVATE GitHub repo, then:) git remote add origin <url> && git push -u origin main
python3 -m pip install pytest          # the bot itself needs only the standard library
make test                              # ~35 s, all green
make quick                             # 300-hand smoke gauntlet vs the opponent zoo
claude                                 # first run in the repo: accept workspace trust
```
Windows: use `python` instead of `python3` in `.claude/settings.json` hooks and the Makefile (or run in WSL).

## What's inside
| Path | What |
|---|---|
| `pokerbot/` | evaluator (~0.6 µs/hand), equity vs ranges, preflop tables, push/fold Nash, opponent model, engine, **Apex** bot, zoo, adapters |
| `harness/` | duplicate gauntlet with 95% CIs, champion/challenger gate, champion snapshots |
| `configs/` | game configs (`event.json` = placeholder until the rules are revealed) |
| `data/` | precomputed tables (rebuild: `make tables`) |
| `docs/` | STATUS (live), STRATEGY, EVENT_DAY_RUNBOOK, PREP_PLAN, RULES template, LAB_NOTEBOOK, BACKLOG, organizer questions |
| `.claude/` | agent setup: settings + hooks, 6 subagents, 5 skills, 7 slash commands |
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
