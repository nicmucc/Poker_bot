# Lab notebook (append-only; newest at the bottom)

Format: see skill `bot-evaluation` → "Report format". One block per experiment. Hypothesis BEFORE running.

---

### 2026-12-05 19:30 — Baseline: Apex v0 vs zoo (HU NLHE 200bb, duplicate)
spec: `apex:think=0.01` · config: configs/hu_nlhe.json · 1000 duplicate hands per opponent · seed 3

| opponent | Apex result (95% CI) |
|---|---|
| nit | +90.6 ± 56.4 bb/100 |
| tag | +111.1 ± 72.0 |
| lag | +212.3 ± 135.2 |
| trapper | +394.1 ± 162.4 |
| random | +728.9 ± 196.3 |
| potodds | +1132.6 ± 227.5 |
| allin | +1759.8 ± 404.2 |
| maniac | +2147.2 ± 372.0 |
| station | +4492.1 ± 327.7 |

zoo average +1229.8 bb/100 · errors 0 · timeouts 0 · think avg 7.6 ms / max 43 ms.
6-max tables (4 tables × 150 hands × 6 rotations, random zoo seats): +257.8 ± 129.6 bb/100, 0 errors.
Interpretation: significantly beats every archetype. Closest matchups (nit, tag) are where strategy work pays off;
the weak-bot matchups are already large. Frozen as `champion:v0`.

### 2026-12-05 19:55 — bluff_scale 0.8 (fewer bluffs) vs v0
Hypothesis: trusting modelled fold probabilities less (×0.8) avoids bluffing into sticky bots; expect small zoo gain.
Run 1 (unpaired zoo stats, h2h 1000 / zoo 400): h2h −54.5 ± 50.4 → REJECT.
Run 2 (paired zoo stats, h2h 500 / zoo 400): h2h +46.1 ± 70.3, zoo avg diff +0.6 ± 77.2 → INCONCLUSIVE.
Interpretation: effect size is far below what ~500–1000 hands can resolve; the two h2h runs disagree in sign — that
is what noise looks like. Keep default 1.0. Lesson: small parameter tweaks need ≥ 5k h2h hands; spend compute on
bigger ideas first. (Paired zoo comparison is now the default in compare.py: ~2.4× tighter CIs.)
