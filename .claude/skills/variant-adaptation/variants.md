# Variant catalogue (what student competitions have used, and how to handle each)

Student pokerbot competitions love a twist so that nobody can download a solver. MIT Pokerbots changes its variant
every year (e.g. 2024 "Auction Hold'em": after the flop both players bid for a third hole card). Expect something
similar — or plain hold'em if the organizers want accessibility ("no prior knowledge needed" suggests a simple
core game with maybe one twist).

| Variant | Engine/config | Evaluator | Bot changes | Notes |
|---|---|---|---|---|
| HU NLHE (stacks reset) | default | std | none | ACPC-style bankroll scoring; duplicate fair |
| 6-max / 9-max NLHE | `n_players` | std | positional ranges exist in Apex | bluff less multiway |
| Sit & go / elimination | `reset_stacks=false` | std | ICM caution, push/fold when short | blinds may increase: add blind schedule to engine if so |
| Limit hold'em | `bet_limit="limit"`, raise cap | std | sizing irrelevant; Apex EV still picks raise vs call | big river pot odds → call wider |
| Pot-limit | `bet_limit="potlimit"` | std | sizes capped at pot | |
| Short deck (6+) | `min_rank=4` | **ranking change** | regenerate tables | check flush vs full house & A-6-7-8-9 rules |
| 3-card hold'em (best 5 of 8) | `hole_cards=3` | std (handles 8 cards) | non-hold'em path; ranges are 3-card | equities closer |
| Omaha (PLO) | `hole_cards=4, omaha=true, potlimit` | 2+3 rule (exists) | nut awareness | MC is slower (60 combos per hand) |
| Hi-lo split | pot split logic | add low evaluator | EV with half pots | scoop bonus |
| Royal hold'em (T-A only) | `min_rank=8` | std ranking, small deck | regenerate tables | |
| Kuhn / Leduc | custom tiny engine | trivial | **solve exactly with CFR** (`solver/cfr.py`) | equilibrium is computable in seconds |
| Auction / bid for a card | new decision in engine + interface | std (3 hole cards for winner) | bid = EV(with) − EV(without) via MC | auction type decides shading |
| Card swap/discard | new decision | std | choose the discard maximizing equity vs range (MC per option) | time-box per option |
| Bounty on hand (e.g. win with 7-2) | payoff extra | std | add bounty to pot in EV for eligible hands | can justify wild bluffs |
| Blind increase schedule | engine change | std | push/fold earlier | |
| Hidden stack sizes / partial info | adapter | std | estimate | |

## Generic recipe for a brand-new decision type
1. Model it as: options → for each option estimate EV by Monte Carlo against modelled opponent ranges.
2. Cap think time per option (`TimeBudget`), pick max EV, legalize.
3. Give opponents a reasonable policy in the zoo so the harness runs, then iterate.
4. If the decision is a small, closed sub-game (e.g. sealed bid with known payoff table), solve it with CFR or best-response iteration offline and embed the table.
