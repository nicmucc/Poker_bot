# Poker fundamentals — deeper reference

## Hand rankings (standard, high)
Straight flush > four of a kind > full house > flush > straight > three of a kind > two pair > pair > high card.
Wheel A-2-3-4-5 is the lowest straight. Ties broken by kickers within the best 5 cards; suits never break ties.
Short deck (6+): flush beats full house; A-6-7-8-9 is the lowest straight; trips vs straight ordering varies by ruleset — check!
Omaha: exactly 2 hole + 3 board cards (`evaluator.evaluate_omaha`).

## Outs and draws (one card to come / two cards to come)
Approx equity ≈ outs × 2% (one card) or outs × 4% (two cards, if you'll see both).
Flush draw 9 outs (~35% by river from flop), OESD 8 (~32%), gutshot 4 (~17%), two overcards 6 (~24%), set → boat+ on river 7 outs from the turn (~16%).

## Preflop equity landmarks (heads-up, all-in)
AA vs random 85%; KK 82%; AKs 67%; 72o 35%; 22 50%.
Pair vs two overs (22 vs AKo) ≈ 52/48 ("coin flip"); overpair vs underpair ≈ 81/19; AK vs AQ ≈ 74/26;
dominated hands are the expensive mistakes (AQ vs AK, KJ vs KQ).
All of these are in `data/hu_equity_matrix.json` (169×169) if you need exact class-vs-class numbers.

## Multiway equities (vs random hands, from data/preflop_equity.json)
AA: 85% (1 opp), 73% (2), 49% (5), 34% (8). Hand values compress multiway: suited connectors and small pairs gain
relative value (they make big hands), offsuit broadways lose (dominated, make second-best hands).

## Expected value thinking
EV is additive over decisions. Every action has an EV relative to folding (0). Choose the max. Variance is irrelevant
under bankroll (total chips) scoring; it matters under elimination formats (survival has value — ICM).

### ICM (elimination formats)
In a tournament where chips aren't linear in prize, losing a stack costs more than winning one gains. Practical rule:
require ~3–8% more equity than chip-EV says for calling all-ins that risk your tournament life when you are not the
short stack; the short stack should take more risk; the big stack should pressure medium stacks.
Apex knob: raise `pre_call_margin` and `commit_eq` for elimination formats.

## Game-theory landmarks
- Nash equilibrium in 2-player zero-sum: unexploitable; best response to it gains 0. Multi-player: no such guarantee.
- Indifference principle: a bluffer makes the caller indifferent by bluffing B/(P+2B) of the time on the river;
  a caller makes the bluffer indifferent by calling P/(P+B) (MDF).
- Polarization: the larger the bet, the more polarized (nuts/air) the betting range should be.
- Libratus/Pluribus/ReBeL: blueprint strategy from abstracted self-play (MCCFR) + real-time subgame solving. Not
  reproducible in a 5-hour event; the useful takeaways are abstraction (bucket hands by equity, few bet sizes) and
  re-solving small subgames — see skill `game-theory-solvers`.

## Opponent stats glossary (as tracked in pokerbot/opponent.py)
- VPIP: % hands voluntarily putting money in preflop. PFR: % hands raising preflop. 3bet: % re-raising vs a raise.
- Fold to bet (fvb), raise vs bet (rvb), bet when checked to (bwc), shove frequency, showdown bluff rate.
- Typical humans: TAG VPIP 20–25 / PFR 17–20; LAG 30+/25+; station VPIP 50+ with low PFR and low fold-to-bet.
