# MCC: shared agent contract (PokerMeister)

Use this for Claude/Codex in the team repository. Work only on your assigned
files and tests. Do not edit or submit anything in the live Workspace. The
human owning integration controls merges, the official Test and Submit.
Do not rewrite the public signatures without agreement in the team chat.

## Official rules confirmed from Workspace > Rules > Info and starter v0

- **Game**: bot vs bot, heads-up Texas Hold'em. Warm-up has 100 chips per player
  every hand, blinds 1/2. Do not hard-code stacks, blinds, or later variant rules.
- **Submission**: one Python **3.12** source file (max **1 MB**); top-level
  `class Bot`, constructed as `Bot()`, called as `act(self, state: dict) -> dict`.
  UI: Workspace > Submissions > Submit draft. Do not upload the repo/ZIP.
- **Runtime**: standard library, `numpy`, `phevaluator`, official `mcc` only.
  No network, other files, or other processes. Print goes to the bot log.
  One shared CPU core, 512 MB memory, 5 s for imports and Bot() outside bank.
- **Timing**: 100 ms per decision hard cap, plus **15 ms/deal + 500 ms per
  match half** (800 ms for 20 deals). Every response is charged; late responses
  charge 100 ms. When the bank runs out, the bot checks or folds for the rest
  of the half. Budget average time across several decisions per deal; never
  target 100 ms. No background computation on opponent time. Each match half
  starts a new process and Bot(); only that instance's memory persists.
- **Faults**: missing/late/wrong action falls back to check if legal, else fold.
  Startup failure or crash stops the bot for that half. See Dashboard and Hands.
- **Test**: the non-scoring tool plays 100 deals twice (200 hands) against a
  selected house bot or accepted team version. One running test per person.
  **Submit** validates 50 deals vs a house bot; crash, failed startup, time
  bank exhaustion or >2% faulty decisions reject it. Accepted versions go
  live next lap; the starter alone does not participate. Cooldown 180 s
  (20 s in warm-up); rollback to accepted version does not reset cooldown.
  Three consecutive lap-match crashes/failed starts trigger auto-rollback.
  Pauses stop Test, Submit and clocks. If validation finishes after the round
  ends, it will not go live for that round. Submit early.
- **Scoring**: each lap pairs your bot with every other team and 4 house bots,
  20 deals/opponent, each played in both seats with swapped cards. Preview =
  last 5 laps. Round settlement uses fresh deals, 50 deals/pass, up to 3 passes;
  the version live at round end is scored. Opponent result in bb/100, capped
  at ±150, then averaged across opponents. Rounds last 60 min and weigh
  20% / 30% / 50%. Top four play a final. Event ties: compare later rounds
  first, then fewer faults, then draw.
- **Round rules**: one extra rule per round. Round 1 is **BAZAAR**; rounds
  2 and 3 unlock at their starts. Added state fields may disappear. Read
  optional fields with state.get(...). A baseline that ignores them is legal.
- **Fair play**: code stays within your team; do not use another team's code.
  Read only legal bot inputs and official own-team tests. No probing,
  bypassing, hidden information, or attacks on the platform or other teams.

## Round 1: Bazaar (official Workspace > Rules > Round 1)

- Heads-up no-limit Texas Hold'em. Each deal starts 100 chips each, blinds
  1/2. One hole card each plus three face-up market cards. After blinds
  and before betting, both players pick an index simultaneously.
- Different picks: each gets the market card they selected; you know
  exactly one opponent card, market[opp_pick]. The third is dead.
  Same pick: neither gets a market card; both draw from the deck privately;
  all three market cards are dead. Both indices are public once picked.
- Bot.pick(self, state) returns an actual int 0/1/2, not bool. It sees
  exactly hand, hole (length 1), board (empty), market (length 3), button,
  variant. **No legal, history, stacks, clock_ms, or opponent pick here.**
  Missing method defaults to 0 without a fault; invalid, late or raising
  implementation defaults to 0 with a fault. Pick shares the time bank.
- Bot.act sees hole (length 2), market, my_pick, opp_pick, clash as well
  as all normal act fields. Bot.on_hand_end(result) adds my_pick, opp_pick,
  clash, and opp_hole only if showdown. Any persistent profile is per half.
- Based only on permitted visible data, use the known card when there is
  no clash. Plain mcc.equity(..., dead=...) can exclude unavailable cards,
  but does not force the known opponent card. The provided Bazaar sampler
  does both; it approximates the other hidden card(s) as uniform. Choosing
  a market card can reveal additional information about a private card:
  uniform is a baseline, not a calibrated opponent range.

## Official Python fields (after the pick)

Core state: hand (deal number from 0 inside the half), street, hole, board,
pot (including both street bets), to_call (additional chips to match),
my_stack, opp_stack, my_street_bet, opp_street_bet, legal, min_raise,
max_raise, history, clock_ms (remaining in half), button, variant.
History rows are [street, who, action, amount]; who is "me" or "opp".
min_raise and max_raise exist only if raise is legal. Use them directly,
including short all-ins. A first bet is also a raise; fold is not legal
when check is legal. Check/call never coexist. Recognize callback names:
Bot.on_match_start(info), Bot.on_hand_start(hand), Bot.on_hand_end(result).
Callbacks are optional. They are not hooks for external data.

Return {"action":"fold"}, {"action":"check"}, {"action":"call"}, or
{"action":"raise","amount":int}. The amount is the new street **total**,
not the increment. For raise-to T: hero adds T - my_street_bet; matching
opponent adds min(T - opp_street_bet, opp_stack), if relevant. Uncalled
excess is not contested; avoid sizing above opponent coverage in the
first EV approximation and handle official short-all-in constraints.
Use legal_action on every return. Safe no-bet default is check.

Important scoring detail: the official scorer averages possible remaining
boards for a called all-in before the river, even though the bot receives
the realised result. Compare official duplicate-match bb/100, not raw win
counts. No individual hands carry stack from one to another.

## Three independent owners + Henning

1. **Pick owner**: src/05_pick.py + tests/test_pick.py.
   pick_market(state: State, profile: OpponentProfile) -> int.
   V1: choose max mcc.preflop_strength([own_card, market[i]]) across i=0..2.
   Equal scores tie by index for reproducibility. V2, only after testing:
   compare scores including P(clash | candidate). Estimate P(opponent picks
   i) from deduplicated past hand observations; test position bias before
   using it. A same-pick clash means a fresh private card, not a lost hand.
   To improve selection evaluate effective equity vs the other possible
   chosen cards and same-pick random redraw, not highest card by rank.
2. **Equity owner**: src/10_equity.py + tests/test_equity.py.
   estimate_equity(state: State, *, sims: int = 16) -> float.
   Fix market[opp_pick] as opponent's card if no clash. Remove **all** market
   cards (including known card, which has already been assigned) from the
   remaining deck. Remove our hole cards and known board as well; draw
   unassigned opponent and future board cards jointly without replacement.
   In a clash no opponent card is fixed. Use 1 win, 0.5 split, 0 loss.
   A cheap conditioned MC exists in this kit; verify timing in official Test
   before raising sims. Round 2/3 fall back to ordinary mcc if no market.
3. **Policy & profile owner**: src/20_profile.py and src/30_policy.py +
   tests/test_policy.py. Keep policy_needs_equity(state, profile) -> bool,
   choose_action(state, *, equity: float | None, profile) -> Action, and
   OpponentProfile.observe(state) -> None. Estimate call EV; add bounded
   value raises only if they beat alternatives under a documented model.
   Do not use unconditional equity as equity conditional on a raise call.
   Use history to count legal observed opponent actions exactly once
   (hand + history offset). Public pick outcomes can be counted once per
   hand on first act, or in on_hand_end, never both. Shrink small samples;
   dont conflate showdown-only cards with a random sample of all hands.
   For optional work, expose any profile statistics via its class, not a
   new global cache, and agree interface changes before Pick depends on it.
4. **Henning / integration and tests**: src/00_contract.py, src/40_entry.py,
   build.py and ROUND_RULES.md. Each person owns independent source files;
   Henning coordinates interface changes and one live submission. Preserve
   Bot.pick and Bot.act from the scaffold, and validate both outputs.

Branches own their fragments; no imports from other repo fragments,
no from __future__ imports, and prefix private helpers to avoid collisions.
Bot.pick calls pick_market, Bot.act calls the policy and equity, only
integration defines class Bot. No live edits or submissions by coding agents.

## Maths and merge checklist

- Fold = 0 extra chips. Call showdown proxy = `e * (pot + to_call) - to_call`.
  Break-even equity = `to_call / (pot + to_call)`; this is not exact if
  more betting follows. At pot 40 / call 10: 20% breaks even, 25% gives +2.5.
- Heads-up raise proxy, only with confirmed inputs and no further betting:
  P(fold) × pot + (1−P(fold)) × [equity_if_called × (pot+hero_add+opp_add) − hero_add].
  Separate opponent fold estimate, conditional equity, and the two added
  amounts. Check actual round scoring and do not assume this is full-game EV.
- Merge branch changes to source fragments, then run:
  `python3 build.py` and `python3 -m unittest discover -s tests -v`.
  Paste the generated `dist/bot.py` into the MCC editor (only a human
  coordinator; do not overwrite anyone's separate draft). Run official Test
  vs multiple house bots. Verify no faults/timeouts, not just high EV.
- Keep last known-good valid version. For aggressive changes compare bb/100,
  per-opponent results, crashes, and time-bank use. Do not submit untested
  changes near a cutoff. The older generic team ZIP isn't this contract.
