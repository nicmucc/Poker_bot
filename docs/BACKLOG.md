# Improvement backlog (prioritized). Each item = one `/challenger` experiment.

Score = expected impact at a student event × confidence ÷ effort. Re-prioritize once the real rules are known.

## P1 — likely big wins
1. **Draw-aware range narrowing.** `opponent.narrow` ranks combos by *made-hand* strength only, so callers/bettors
   with flush/straight draws get under-weighted. Rank by equity-vs-random on the current board (cheap MC per combo
   bucket, or count outs) instead. Affects every postflop decision.
2. **Match-state risk knob** (for match-win scoring): when ahead by > X bb late in a match, raise `commit_eq` /
   `call_margin`; when behind, lower them. Only matters if scoring is per-match wins.
3. **Faster archetype lock-in.** After ~15 hands with extreme stats (shove_pre > 0.6, fvb < 0.1), switch to hard-coded
   counter-strategies (e.g. vs all-in bot: call top 50% HU, never open-limp/raise small). Compare vs current
   smooth adaptation.
4. **Multiway tuning.** 6-max preflop thresholds, `realize_multi`, and bluff frequency multiway. Use
   `--players 6 --tables 16 --config configs/6max_nlhe.json`.
5. **River bluff-catching from showdown data.** Use `bluff_shown` per opponent and bet size to set the floor in
   `narrow` for big river bets (players who bluff a lot keep more air in range).

## P2 — solid
6. **Size tells**: learn per-opponent bet size → strength from showdowns (many bots bet bigger with stronger hands).
7. **Implied odds for draws** on flop/turn when stacks are deep (currently one-street EV only).
8. **Check-raise option**: when OOP with strong hands vs aggressive opponents (high bwc), compare EV(check-raise line)
   vs EV(bet) using the opponent's bet-when-checked frequency.
9. **Preflop 3-bet bluffs vs high fold-to-3bet** opponents (needs a fold_vs_3bet stat).
10. **Elimination format**: push/fold for multiway short stacks (precompute or simple Sklansky-Chubukov-like rules).

## P3 — engineering
11. **Speed**: numpy-vectorized equity (if numpy allowed) → more samples per ms; or cache flop equities by board texture.
12. **Time bank strategy**: spend more time on big pots, less on trivial folds (`TimeBudget.for_decision(weight=...)`).
13. **Opponent memory across matches** keyed by team name, if the API exposes identities.
14. **Log parser** for the official format (log-analyst will create `harness/logs/`).

## Done
- v0: Apex baseline (ranges + Bayesian stats + EV search + push/fold + safety).
- Paired statistics in compare.py.
