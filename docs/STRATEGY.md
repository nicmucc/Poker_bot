# Strategy: how we win the Monte Carlo Cup

## 1. What we know, and what we can infer
- **Event**: Monte Carlo Cup, Quant Finance Club ETH, 11 Dec 2026, 17:00–22:30, ETH HG. "Teams build a strategy, let
  their bot compete against the others." 6,000 CHF total prize money. "No prior knowledge needed."
- **Inference**: 5.5 h total including intro, pizza, the tournament itself and awards → realistically **3–4 hours
  of building**. ~350 registrations → **roughly 100–170 teams**. "No prior knowledge needed" → a simple starter kit
  (most likely Python) and probably a mostly-standard game, maybe with one twist. Rules/API likely revealed on site.
- **Unknown until the day** (ask now, see `QUESTIONS_FOR_ORGANIZERS.md`): language, variant, heads-up vs tables,
  scoring (total chips vs match wins vs elimination), match length, time limits, **whether pre-written code and AI
  assistants are allowed**.

## 2. Where the edge comes from (in order of expected value)
1. **Not losing to ourselves.** In a 3-hour hackathon, a large share of bots will crash, time out, send illegal
   raises, or mis-handle all-ins/side pots. Each of those auto-folds. Our engine, `safety.legalize`, time-boxed MC,
   the crash-smoke hook and the red-team agent exist to make this impossible for us.
2. **Correct basic poker math.** Equity vs *ranges* (not random hands), pot odds, position, sane sizing. Most student
   bots compute equity vs random hands and call off their stack with one pair.
3. **Exploiting the field.** A 100+ team field is dominated by simple bots (call-everything, shove-everything,
   random, naive pot-odds, fixed thresholds). The biggest chip transfers come from punishing these *hard*: value bet
   big into stations, call shovers wide, steal from nits, never bluff people who never fold. Apex does this
   automatically via Bayesian opponent stats → fold probabilities → EV search.
4. **Speed of adaptation.** While other teams write a hand evaluator, we start with a tested evaluator, equity engine,
   simulator, opponent zoo and evaluation harness. Our first hour goes to the *variant*, not to plumbing.
5. **Evaluation discipline.** The classic late-night failure is an untested "improvement" that breaks the bot.
   Champion/challenger gating (`harness/compare.py`) means we only ever ship measured improvements.

## 3. Why not a "real" GTO solver (and what state of the art means here)
Superhuman poker AIs (Libratus, Pluribus, ReBeL) combine an abstracted blueprint strategy computed by Monte Carlo CFR
over enormous compute budgets with real-time subgame solving. That is not reproducible in an evening, a twist in
the rules would invalidate it, and an equilibrium strategy *doesn't maximally punish* weak bots — it just doesn't lose.

State of the art **for this setting** = robust engine + equity vs modelled ranges + Bayesian opponent modelling +
EV-maximizing action selection with guardrails + equilibrium tools where the game is small (push/fold Nash is
precomputed; CFR+ ready for tiny variants or sub-decisions) + a rigorous evaluation loop. That is what this repo is.

## 4. Scoring format playbook (decide within 10 minutes of the rules reveal)
| Format | Implication | Apex knobs / work |
|---|---|---|
| Total chips (bankroll) across many hands | Pure EV maximization; variance irrelevant; exploit hard | defaults; lower `commit_eq` vs stations |
| Match wins (each match W/L), Swiss/round robin | Win *probability* per match matters more than margin; reduce variance when ahead late in a match, add variance when behind | add a "match state" risk knob (backlog item) |
| Elimination tables (sit & go) | Survival has value (ICM); push/fold when short; pressure medium stacks | raise `pre_call_margin`, `commit_eq`; use push/fold charts; re-solve with real blinds/antes |
| Short matches, fresh opponents | Adapt fast | weaker priors (`Stat` strength) |
| Long matches vs same opponent | Adaptation compounds | default priors; trust data after ~100 hands |
| Multi-player tables (6–9) | Tighter preflop by position; bluff much less | Apex already positional; tune `open_scale`, `realize_multi` |

## 5. How we use agents (the workflow edge)
- **Humans are the PMs, agents are the engineers.** Humans choose hypotheses, read results, decide merges, talk to
  organizers. Agents implement, test, measure, report.
- **Parallel isolated work**: one main session for integration; experiments via `strategy-engineer` (runs in its own
  git worktree) or `claude --worktree <name>` sessions. Never two agents editing the same file on the same branch.
- **Context hygiene**: `CLAUDE.md` short; deep knowledge in skills (loaded on demand); live state in `docs/STATUS.md`
  (re-injected automatically on `/clear` and compaction by the SessionStart hook). `/clear` after each finished task.
- **Deterministic guardrails over instructions**: hooks run a syntax check + bot crash-smoke after every edit;
  settings block edits to `champions/`; the compare gate decides merges, not opinions.
- **Write it down**: hypotheses and verdicts go to `docs/LAB_NOTEBOOK.md`; that file is the team's memory.

## 6. Risks and mitigations
| Risk | Mitigation |
|---|---|
| Pre-written code not allowed | Ask now. If disallowed: the repo becomes reference material; the skills/agents/runbook still apply and agents re-implement the core quickly from the docs. Practice that in a fire drill. |
| AI assistants not allowed | Ask now. If disallowed: the humans must know the architecture — both of you read `apex.py` with Claude this week. |
| Official language isn't Python | Keep Python as the lab (simulation, tables). Port only the decision function + tables (JSON) to the target language; ask an agent to translate `apex.py` + `opponent.py` with the tests as spec. |
| No internet / flaky wifi at ETH | Phone hotspot; repo cloned locally on both laptops; tests and harness run offline. |
| Tight per-action time limit | `TimeBudget` + `think`/`hard_cap` params; measure with `--timeout`. |
| Last-minute regression | Champion/challenger gate + code freeze for risky changes at T+150 min; `/ship` checklist. |
| Variant breaks precomputed tables | Apex falls back to MC; `variant-adaptation` skill lists what to regenerate. |
