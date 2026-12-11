# Team protocol: 4 humans, 4+ Claude sessions, 1 repo

Goal: four people working in parallel all evening without breaking `main` or overwriting each other's work.
Fill the names in the table below (and in `docs/STATUS.md`) as soon as you sit down.

## Roles
| Seat | Role | Owns (files they or their agent may change freely) | First-hour deliverable |
|---|---|---|---|
| **P1** (name: ____) | **Captain / Integrator** | `main` branch, merges, `champions/` (freezes), `docs/STATUS.md` layout, `CLAUDE.md`, `.claude/`, submissions | Plan agreed, roles confirmed, safe bot **uploaded** by T+60 (with P2) |
| **P2** (name: ____) | **Rules & Adapter** | `official/`, `docs/RULES.md`, `configs/event.json`, `pokerbot/adapters/`, `tests/test_adapter*.py`, `scripts/bundle_single_file.py` | Rules ingested, `adapters/official.py` + tests, submission package that runs in their runner |
| **P3** (name: ____) | **Strategy** | `pokerbot/bots/apex.py`, `preflop.py`, `ranges.py`, `equity.py`, `solver/`, `data/` | Variant-correct baseline params, then gated `/challenger` experiments |
| **P4** (name: ____) | **Engine, Red team & Opponents** | `pokerbot/engine.py`, `config.py`, `evaluator.py`, `cards.py`, `safety.py`, `opponent.py`, `bots/zoo.py`, `harness/`, `tests/test_engine.py` | Our engine matches the official variant (so the harness measures the real game), timeouts and illegal actions ruled out |

- Everyone may append to `docs/LAB_NOTEBOOK.md` and edit **their own row** in `docs/STATUS.md`.
- Need to change a file someone else owns? Tell them first (one line in chat), or ask them to do it.
- **Shared contract files** need a heads-up to all four before changing: `pokerbot/interface.py` (Observation/Action),
  `pokerbot/bots/apex.py::DEFAULTS` names, `configs/event.json`.
- If the rules make a role pointless (e.g. no adapter needed), that person joins Strategy (P3) on a separate hypothesis.

## Git workflow
- **`main` is always green and always shippable.** CI (`.github/workflows/ci.yml`) runs the tests and a smoke
  gauntlet on every push and PR.
- One branch per task: `<initials>/<topic>`, e.g. `nm/official-adapter`, `p3/bb-defense`. Keep it short-lived
  (under 45 min). Update it often: `git pull --rebase origin main`.
- **Getting code into main**: `make test` green → push the branch → open a PR (`gh pr create --fill`) → CI green →
  **P1 merges** (squash). Strategy PRs must paste the `harness.compare` verdict (ACCEPT, numbers with 95% CIs).
- **Direct pushes to `main`** are allowed only for: `docs/STATUS.md` (your own row), `docs/LAB_NOTEBOOK.md`
  (append-only), and `docs/RULES.md` (P2). Run `git pull --rebase` first. On a conflict in these files, keep both sides.
- **Champions**: only P1 freezes, on `main`, right after merging an ACCEPTED change: `make freeze TAG=vN NOTE=...`,
  then commit and push. Tags are sequential (`v1`, `v2`, ...). Everyone compares against the newest champion on
  `main` (`git pull` first, then `python -m harness.champion list`).
- **Submissions**: only P1 uploads, after `/ship` passes. Tag: `git tag ship-HHMM && git push --tags`.
- Never: force-push, rewrite `main`'s history, commit `results/`, commit secrets (put API keys and tokens in `.env`,
  which is gitignored).

## Running Claude in parallel
- Each person runs Claude Code in **their own clone**. For a second experiment on the same laptop, use
  `claude --worktree <name>` (the strategy-engineer subagent already uses its own worktree).
- Every agent reads `CLAUDE.md` + `docs/STATUS.md` at session start (the hook prints STATUS automatically).
- Tell your agent your seat at the start: *"I am P3 (Strategy). Follow docs/TEAM.md."* It will then stay inside your
  files and use your branch prefix.
- CPU is the bottleneck: a 1000-hand gauntlet keeps every core busy. Don't run two heavy evaluations on one laptop at
  the same time. If one laptop is much faster, make it the **eval box**: others push branches, it runs `compare`.

## Communication
- `docs/STATUS.md` is the single source of truth: phase, champion, what each seat is doing, the deadline.
- Team chat for anything quick: "merging X", "touching interface.py", "submitted ship-1930".
- **Sync every 45 min (2 minutes, standing)**: each seat says what it merged, what's blocked, what's next. P1 updates STATUS.
- Escalation: stuck for more than 15 min → say it out loud. Two people stuck on the same thing → P1 re-plans.
