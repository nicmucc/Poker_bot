---
name: poker-fundamentals
description: Poker math and strategy reference for designing or reviewing bot logic - pot odds, equity, EV of bets and calls, MDF, bluff ratios, SPR, position, preflop ranges, push/fold, sizing. Use when reasoning about what the bot should do in a spot or checking that a strategy change is theoretically sound.
---

# Poker fundamentals for bot builders

Code pointers: equity `pokerbot/equity.py`, ranges `pokerbot/ranges.py`, preflop tables `pokerbot/preflop.py`,
EV logic `pokerbot/bots/apex.py::_postflop`. Deeper material: [reference.md](reference.md).

## The five formulas that matter
Let P = pot **before** the bet, B = bet size, C = amount to call (C = B for a single bettor).

| Quantity | Formula | Examples |
|---|---|---|
| Equity needed to call | C / (P + B + C) | call pot-size bet: 33%; half-pot: 25%; 2x pot: 40% |
| Fold % a pure bluff needs | B / (P + B) | half-pot: 33%; pot: 50%; 2x pot: 67% |
| Min defense frequency (MDF) | P / (P + B) | vs pot bet defend 50%; vs half-pot 67% |
| River bluff share of a balanced bet | B / (P + 2B) | pot bet: 1/3 bluffs; half-pot: 1/4 |
| EV of betting B | f·P + (1-f)·(eq_c·(P+2B) − B) | f = fold prob, eq_c = equity vs **calling** range |

EV(call) ≈ eq·R·(P+B+C) − C, where R = equity realization (≈1 on the river or all-in; ~0.85–0.95 in
position, ~0.75–0.9 out of position on earlier streets; lower multiway). This is exactly what Apex computes.

## Equity is always vs a RANGE, never vs a random hand
The #1 bug in hackathon bots: equity vs random hands. A player who bets big on the river does not hold a
random hand. Narrow ranges by action (`pokerbot/opponent.py::narrow`), *then* compute equity.
Combinatorics: pair = 6 combos, suited = 4, offsuit = 12, total 1326. Our hole cards remove combos (card removal).

## Position and structure
- Heads-up: button = small blind, acts **first preflop, last postflop**. Being last postflop is a big edge.
- 6-max opening ranges (100bb, unopened): UTG ~15%, HJ ~19%, CO ~27%, BTN ~45%, SB ~40% (raise-or-fold).
- HU: button opens ~80% (2–2.5bb); BB defends ~60–70% vs a 2.5bb open (mostly calls, ~12% 3-bets).
- Don't open-limp (except special formats); raise or fold. BB checks its option with weak hands.

## Stack depth (SPR = effective stack / pot when the flop comes)
- SPR < 3: top pair is a stack-off hand; bet-commit or check-give-up. SPR 4–8: top pair good not great.
- SPR > 10: stacking off needs two pair+ / strong draws; pot control with one-pair hands.
- Effective stack ≤ ~12bb heads-up: **push/fold** (Nash charts in `data/pushfold_hu.json`): 10bb SB shoves ~58%,
  BB calls ~37%. Pushing first is worth more than calling (fold equity).

## Sizing heuristics (what our EV search should rediscover)
- Value vs players who call too much: bet **bigger**, never bluff. Value vs folders: bet smaller, bluff more.
- Polarized range (nuts or air) → large bets/overbets; merged range (many medium hands) → small bets.
- Dry boards (K72 rainbow) → small c-bets work; wet boards (JT9 two-tone) → bigger or check.
- Multiway: fold probability multiplies across players → bluff much less, value bet tighter.

## Exploit > equilibrium (at this event)
Equilibrium (GTO) guarantees not losing much; it does **not** maximally punish bad bots. Against a field of
student bots, the money is in identifying leaks (never folds, always shoves, folds too much) and deviating
hard — while keeping guardrails so a smart bot can't counter-exploit (e.g. Apex's `commit_eq` guard, capped
model influence via priors). See skill `opponent-exploitation`.

## Quick sanity checks for any bot change
1. Does it ever fold when checking is free? (must not)
2. Does it call off huge bets with equity computed vs random? (must not)
3. Does it bluff into players who never fold? (must not)
4. Does its raise amount respect min/max and "raise TO" semantics? (`safety.legalize` enforces)
5. Is every Monte Carlo time-boxed?
