# Monte Carlo Cup — algorithmic poker bot (ETH Zürich, 11 Dec 2026, 17:00–22:30)

Team of 2 humans + Claude agents. Goal: **win**. Teams build a bot, bots play each other, best result wins (6,000 CHF pool).
Official rules, engine and API are revealed **at the event**. Until then, `configs/event.json` = HU no-limit hold'em placeholder.

**Live state lives in `docs/STATUS.md` (phase, champion, rules status, who does what). Read it first; update it when state changes.**

## What wins this event (read `docs/STRATEGY.md` once)
1. **Never crash, never time out, never act illegally.** One exception = auto-fold or DQ. Robustness beats brilliance.
2. **Exploit the field.** Student bots are mostly: always-call, always-shove, random, naive pot-odds. Punish them maximally.
3. **Solid baseline** (position-aware preflop, equity vs *ranges*, sane sizing) so strong bots can't exploit us.
4. **Adapt fast** to the revealed variant (`/ingest-rules`, skill `variant-adaptation`).
5. **Evidence, not intuition.** A change ships only if the harness says so (`harness/compare.py` ACCEPT).

## Repo map
- `pokerbot/` — the bot library. **Core must stay pure standard library** (judges may not allow numpy).
  - `cards.py` ints 0..51 (`rank*4+suit`) · `evaluator.py` ~0.6µs/7-card eval · `equity.py` MC/exact equity vs ranges, time-boxed
  - `ranges.py` weighted 2-card ranges · `preflop.py` precomputed tables + HU push/fold Nash · `opponent.py` Bayesian stats + range narrowing
  - `config.py` **GameConfig: every variant rule** · `engine.py` reference engine (side pots, NL/PL/limit, 2–10 players)
  - `interface.py` **Observation/Action contract** (raise = "raise TO" total street bet) · `safety.py` legalize/fallback/time budget
  - `bots/apex.py` **the champion bot** (EV maximiser) · `bots/zoo.py` opponent archetypes · `bots/__init__.py` registry
  - `solver/` CFR+ (validated on Kuhn) and HU push/fold solver · `adapters/` official-API glue (templates until event day)
- `harness/` — `gauntlet.py` (hero vs zoo, duplicate, CIs) · `compare.py` (challenger vs champion gate) · `champion.py` (freeze snapshots) · `match.py`
- `champions/<tag>/` frozen snapshots — **never edit** (blocked by settings). `configs/` game configs. `data/` precomputed tables.
- `docs/` STATUS (live), STRATEGY, EVENT_DAY_RUNBOOK, PREP_PLAN, RULES (fill on event day), LAB_NOTEBOOK (experiment log), BACKLOG.

## Commands
```bash
make test            # fast suite (~35s). Must be green before any commit.
make test-all        # + slow exhaustive evaluator check
make quick           # 300-hand gauntlet smoke test (~1-2 min)
make gauntlet        # 1000 hands/opponent, think=10ms (~4 min on 2 cores)
make compare CH="apex:think=0.01" CP="champion:v0:think=0.01"
make freeze TAG=v1 NOTE="what changed"
python -m harness.gauntlet --hero "apex:bluff_scale=0.8" --opponents station,allin --hands 2000
POKERBOT_DEBUG=1 python -m harness.gauntlet --hero apex --opponents tag --hands 20 --procs 1   # see decisions
```
Use `think=0.01` in harness runs for speed; real play uses the default (40ms) or the official clock.

## The loop (every strategy change)
1. **One hypothesis per branch/worktree**, written down first in `docs/LAB_NOTEBOOK.md` ("I expect X vs Y because Z").
2. Implement the smallest change. Prefer a parameter in `Apex.DEFAULTS` over new code paths.
3. `make test` → `make quick` (no errors/timeouts) → `python -m harness.compare --challenger ... --champion champion:<current>`.
4. ACCEPT → merge, `make freeze TAG=vN`, update STATUS + notebook. REJECT/INCONCLUSIVE → log it, revert, move on.
5. Report results as **numbers with 95% CIs** (bb/100). Never write "should be better" without data.

## Hard rules for agents
- Don't change `interface.py` semantics or `engine.py` rules without updating `docs/RULES.md` + a test in `tests/test_engine.py`.
- Never weaken/delete a test to make it pass. Never edit `champions/`. Never commit `results/`.
- Every bot action goes through `safety.legalize`. Every computation in `act()` is time-boxed (`TimeBudget`).
- New opponent behaviour seen in logs → add a zoo archetype (`bots/zoo.py`) + register it; the champion must beat it.
- Variance is huge: 300 hands proves nothing except "doesn't crash". Use duplicate mode (default) and enough hands.
- Keep `CLAUDE.md` short. Put durable knowledge in skills/docs; put live state in `docs/STATUS.md`.

## Agents & skills (delegate to keep the main context clean)
Subagents (`.claude/agents/`): **rules-analyst** (official rules → RULES.md + event.json + adapter spec) · **adapter-engineer**
(official API glue + submission) · **strategy-engineer** (one hypothesis, isolated worktree, returns verdict) · **evaluator**
(runs/reads harness, verdicts only) · **red-team** (breaks the bot, writes exploit bots + edge tests) · **log-analyst**
(tournament logs → opponent profiles → targeted fixes).
Skills (`.claude/skills/`, load on demand): `poker-fundamentals`, `variant-adaptation`, `bot-evaluation`,
`opponent-exploitation`, `game-theory-solvers`.
Commands: `/ingest-rules`, `/challenger`, `/gauntlet`, `/sweep`, `/postmortem`, `/ship`, `/status`.

## Event day
Follow `docs/EVENT_DAY_RUNBOOK.md`. Order: rules → adapter + safe bot submitted (T+60 min) → improve with gated changes → freeze & ship.
