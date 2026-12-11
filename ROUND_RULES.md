# Rules released during play

Permanent rules are in AGENTS.md. Replace each "pending" only after reading
that round's official box. Each new rule is specific to its round, not
necessarily cumulative. Never reuse a stale optional state key.

| Round | Weight | Rule | Affected fields/logic | Owner and test |
|---|---:|---|---|---|
| 1 | 20% | Bazaar, simultaneous pick for second hole card | pick; market, my_pick, opp_pick, clash | Pick + Equity; verify fixed card and dead cards |
| 2 | 30% | Pending at workspace check | | |
| 3 | 50% | Pending at workspace check | | |

Case 1: pot=40, to_call=10, equity=.25 -> Call EV +2.5.
Case 2: raise-to=50, hero already 10, villain already 20 -> costs 40 and 30.
Case 3: raise-to above max_raise -> rejected by legality validator.
Case 4: policy cannot assume optional rule fields exist in subsequent rounds.

R1 extra fixtures:
- No clash: selected opponent market card is fixed in all trials.
- Clash: both opponent cards unseen, no market card may be drawn.
- Pick input has only one private card and no stack or clock keys.
