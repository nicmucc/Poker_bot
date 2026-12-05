---
name: bot-evaluation
description: How to measure whether a poker bot change is better - running the gauntlet and champion/challenger compare, duplicate matches, sample sizes, confidence intervals, sweeps, and common statistical traps. Use before accepting, rejecting or reporting any bot change.
---

# Evaluating poker bots without fooling yourself

## Tools
| Command | Purpose |
|---|---|
| `python -m harness.gauntlet --hero SPEC [--opponents a,b] [--hands N] [--seed S]` | hero vs each zoo bot, HU duplicate, CIs; JSON in `results/` |
| `python -m harness.gauntlet --hero SPEC --players 6 --tables 12` | hero at 6-max tables with random zoo opponents (duplicate = all seat rotations) |
| `python -m harness.compare --challenger SPEC --champion champion:TAG` | **the gate**: head-to-head + paired zoo comparison → ACCEPT/REJECT/INCONCLUSIVE |
| `python -m harness.champion freeze TAG --note "..."` / `list` | snapshot the current bot so it can be beaten later |
| `--config configs/event.json` | always evaluate under the real event rules once known |
| `--clock 30 --timeout 1.0` | simulate time bank / per-action limit |

Bot SPEC: `apex`, `apex:param=value,...`, `station` (zoo), `champion:v2`, `champion:v2:think=0.01`.
Use `think=0.01` on both sides for speed and fairness, unless think time is what you are testing.

## Variance: the numbers you need in your head
- Results are in **bb/100** (big blinds won per 100 hands). Per-hand std in deep HU NLHE ≈ 8–15 bb (bigger vs maniacs).
- 95% CI half-width ≈ 1.96 × std / √n × 100. Non-duplicate, 1,000 hands: ±50–90 bb/100 → only huge effects visible.
- Duplicate mode (default) cancels card luck → 2–5× less variance. Still: small edges (<20 bb/100) need 5k–20k hands.
- `harness/stats.py::hands_needed(edge, std)` tells you how many hands an experiment needs. Budget accordingly.

## Decision rules
1. **Errors/timeouts > 0 → REJECT.** Always.
2. A change must not significantly lose to any zoo opponent (regression check). Weak bots are most of the field.
3. ACCEPT if head-to-head vs the champion is significantly positive, or the zoo average improves beyond its noise
   with no significant head-to-head loss.
4. INCONCLUSIVE → either run more hands (new seed) or keep the simpler version. Don't keep complexity on hope.
5. After a sweep over k values, the "best" is biased upward; **re-test the winner on a fresh seed** before accepting.

## Experiment hygiene
- One hypothesis per run; write it down in `docs/LAB_NOTEBOOK.md` before running.
- Paired comparisons: same `--seed` for challenger and champion runs (compare.py does this).
- Don't evaluate only against yourself (self-play is a narrow test); don't evaluate only against the zoo (overfitting).
  Use both, and add log-derived clones once you see real opponents.
- Don't change two things at once unless the first is already accepted.
- Keep match lengths realistic (`--chunk` ≈ the official match length): adaptation speed matters if matches are short.
- Check `avg think` / `max think` in every report against the official limits.

## Report format (paste into LAB_NOTEBOOK)
```
### <time> — <hypothesis in one line>
spec: apex:think=0.01,<params>   vs champion:vN   config: configs/event.json   hands: h2h 3000, zoo 1000/opp
h2h: +x.x ± y.y bb/100 | zoo avg diff: +x.x ± y.y | regressions: none | errors 0 | think 8/45 ms
VERDICT: ACCEPT/REJECT/INCONCLUSIVE — one-line interpretation — next step
```
