---
name: game-theory-solvers
description: When and how to use equilibrium solvers in the poker bot - CFR+ on small or abstracted games, HU push/fold Nash re-solving for different blinds or antes, closed-form river toy games, and Monte Carlo EV for new decision types like auctions. Use when a sub-decision is small enough to solve, or a toy variant (Kuhn/Leduc-like) appears.
---

# Solvers: use them surgically

Full no-limit hold'em equilibrium is out of reach in a 5-hour event. Solvers pay off when the game or sub-decision
is **small**: tiny variants, push/fold, sealed bids, river spots with bucketed hands. Don't start a solver project
after T+2h on event day.

## What we have
- `pokerbot/solver/cfr.py` — generic CFR+ (alternating updates, linear averaging) over a `Game` protocol;
  validated on Kuhn poker (value −1/18). Implement: `initial_state, is_terminal, utility, is_chance,
  chance_outcomes, current_player, infoset_key, legal_actions, next_state`. ~10^4–10^5 infosets is fine in Python.
- `pokerbot/solver/pushfold.py` — HU shove/fold Nash via fictitious play on the 169×169 equity matrix.
  `solve(stack_bb, classes, eq, npairs, sb=0.5, bb=1.0, ante=0.0)`; `main()` rewrites `data/pushfold_hu.json`.
  Re-solve if the event's blinds/antes differ (takes ~3 s per stack depth).
- `scripts/build_tables.py` — regenerates equity tables (needs adapting for non-standard decks/hole counts).

## Recipes
**Tiny variant (Kuhn, Leduc, 1-card poker, short fixed betting)** → encode the full game, run CFR+ for a few
thousand iterations, export `average_strategy()` as a dict, play it with sampling. Check exploitability by computing
best-response value if time allows. This beats any heuristic bot.

**Abstracted subgame** (e.g. river decision): bucket each player's hands into ~8–20 equity buckets on that board,
allow 2–3 bet sizes, solve with CFR+, map our real hand to its bucket. Only worth it if the spot is frequent and big.

**Push/fold with antes or different blinds** → call `solve(...)` with the real numbers for stacks 1–25bb, write a new json,
and point `preflop.pushfold` at it.

**New simultaneous/sealed decisions (auctions, bids)** → usually you don't need CFR: compute value by Monte Carlo
(EV with item − EV without), then apply auction theory: second-price → bid true value; first-price → shade
(≈ (n−1)/n of value against n bidders with uniform values); all-pay → much lower. If the payoff structure is weird,
do iterated best response on a discretized bid grid against the modelled opponent bid distribution.

## Closed-form toy results (sanity checks for heuristics)
- River, polarized bettor vs bluff-catcher, bet B into P: bettor bluffs B/(P+2B) of his betting range; caller calls P/(P+B).
- Clairvoyance game value: the bettor's edge grows with bet size until stacks run out → polarized ranges overbet.
- Kuhn poker: player 1's equilibrium value is −1/18 per hand; the Jack bluffs ~1/3 as often as the King value-bets.

## When NOT to use
- Against weak bots, equilibrium leaves money on the table; exploitation (skill `opponent-exploitation`) earns more.
- When the official clock is tight: precompute offline and embed tables; never solve inside `act()` without a time box.
