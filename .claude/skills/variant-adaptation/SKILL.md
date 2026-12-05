---
name: variant-adaptation
description: Protocol for adapting the poker bot, engine, evaluator and tables to the competition's revealed rules or a non-standard poker variant (short deck, Omaha, auctions, card swaps, bounties, limit, elimination formats). Use as soon as official rules are known, or when any rule differs from heads-up no-limit hold'em.
---

# Variant adaptation protocol

Goal: a **legal, crash-free bot submitted within ~60 minutes** of the rules reveal, then improvements.
Never start a big rewrite before a safe version is submitted.

## Step 1 — classify every rule difference (5 min)
| Class | Examples | Where it lands | Cost |
|---|---|---|---|
| A. Parameters | stack depth, blinds, antes, #players, limit/pot-limit, raise caps, stacks reset vs carry over | `configs/event.json` only | minutes |
| B. Card structure | 3–4 hole cards, different board sizes/streets, deck subset (short deck) | config (`hole_cards`, `board_cards`, `min_rank`); Apex uses its non-hold'em path | minutes–1h |
| C. Hand ranking | short-deck ranking, Omaha 2+3 rule, lowball, hi-lo split, wildcards | `pokerbot/evaluator.py` (+tests FIRST) | 30–90 min |
| D. New decisions | auction/bid for a card, discard/draw, card swap, side bets, bounties, reveal choices | engine + `interface.py` + bot module + adapter | 1–3 h |
| E. Format/scoring | bankroll vs elimination vs Swiss/ELO, match length, #matches, time bank | strategy params (risk, adaptation speed) | minutes |

## Step 2 — make our simulator play the real game (class A/B: 10 min, C/D: longer)
1. Write `configs/event.json` (rules-analyst does this). Run `make test` and
   `python -m harness.gauntlet --hero apex --quick --config configs/event.json`.
2. If the official engine is available locally, **it** is the ground truth: diff a few hands vs ours.
3. Class C: change the evaluator behind a flag in GameConfig (e.g. `ranking="shortdeck"`), add tests with
   hand-built examples for every ordering change, keep the fast path for standard rules.
4. Class D: extend `Observation` with the new fields and `Action` with the new action kind; add the decision to
   the engine; give every zoo bot a trivial policy for it (random/median) so the harness keeps working.

## Step 3 — what becomes invalid (regenerate or disable)
- `data/preflop_equity.json`, `data/hu_equity_matrix.json`: valid only for 52-card, 2-hole-card hold'em.
  Short deck / other hole counts → regenerate with `scripts/build_tables.py` after adapting it, or rely on MC.
- `data/pushfold_hu.json`: valid only for HU, SB=0.5bb/BB=1bb, no ante. Re-solve with `pokerbot.solver.pushfold.solve(..., ante=...)`.
- Apex preflop logic (`_preflop`) runs only when `_is_holdem` is true (2 cards, standard deck, preflop street 0, not Omaha).
  Otherwise Apex uses MC equity vs random hands with "virtual opponents" for aggression — playable but crude.
  If the variant has 2-card ranges, extend `_is_holdem`/ranges instead.
- Opponent priors in `OpponentModel` assume hold'em-like frequencies; widen them for very different games.

## Step 4 — strategy implications by variant (starting points, then measure)
- **More hole cards (3-card hold'em, Omaha)**: equities run much closer; draws everywhere; value-bet thinner
  ranges tighter; pot-limit Omaha → nut-oriented, avoid non-nut flushes.
- **Short deck**: equities closer preflop (AKo vs pairs flips more); sets and flushes rarer/more valuable per rules.
- **Shallow stacks (≤ 25bb)**: push/fold dominates; re-solve push/fold with the real blinds/antes. Deep (≥ 200bb): implied odds, pot control.
- **Antes / bigger blinds**: steal and defend wider (more dead money).
- **Limit**: no sizing decisions; value-bet aggressively, call more on the river (pot odds are big), raise-cap aware.
- **Auction for an extra card / information**: bid ≈ value of the item = pot share gained. Estimate by MC:
  EV(with item) − EV(without). Second-price auction → bid true value; first-price → shade down; all-pay → much lower.
- **Bounties / side rewards for specific hands**: add the bounty to the pot when computing EV for hands that can win it.
- **Elimination/ICM**: higher `pre_call_margin`, `commit_eq`; exploit the short stacks' forced aggression; survive.
- **Many short matches with fresh opponents**: faster adaptation → lower prior strength in `opponent.py`.
- **One long match per opponent**: adaptation pays; keep priors but trust data after ~100 hands.
- **Multi-table/6-max**: tighten opens by position (already in Apex), bluff less multiway.

## Step 5 — ship order (see docs/EVENT_DAY_RUNBOOK.md)
safe bot via adapter → submit → class A/E tuning (params) → class B/C correctness → class D decision modules → exploits from logs.

More variant notes and MIT-style examples: [variants.md](variants.md).
