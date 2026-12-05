# Adapters: official API ⇄ our bots

Our bots speak `pokerbot.interface` (Observation in, Action out, **raise = raise TO**). The official engine speaks
something else. Adapters translate. Everything strategic stays untouched.

```
official messages ──translate_in──▶ normalized events ──EventAdapter──▶ HandTracker ──▶ Observation ──▶ Apex
official reply   ◀──translate_out── {"action","amount"} ◀── safety.legalize ◀──────────────── Action ◀─┘
```

- `tracker.py` — **HandTracker** rebuilds full state + action history from incremental events
  (verified to match our engine exactly: `tests/test_adapters.py`). Opponent modelling needs this history.
- `base.py` — **EventAdapter** handles the normalized event protocol (documented at the top of the file); never raises.
- Templates — copy the one matching the official shape to `official.py`:
  - `template_class.py` — runner imports a class and calls `get_action(...)` (MIT-pokerbots-style skeletons)
  - `template_stdio.py` — JSON lines over stdin/stdout
  - `template_http.py` — HTTP server (stdlib)
  - other (sockets, websockets): reuse `EventAdapter`, write only the transport.

## Event-day checklist (adapter-engineer)
1. Card format (`"As"`, `"10h"`, `"AS"`, ints with a different order?) → `pokerbot.cards.parse_card` handles common
   spellings; for ints, write an explicit mapping and test it.
2. Seats & button: who is SB/BB heads-up (button = SB in standard rules), seat numbering, our seat id.
3. Bets: per-street bet vs total contributed vs "pip"; `to_call`; **raise TO vs raise BY**; min-raise rule.
4. Legal actions: always pass the official min/max/can_* into the `act` event's `legal` (official values override ours).
5. Opponent identity: a stable id per opponent across hands *and* matches if possible (opponent models key on it).
6. Showdown info: which cards are revealed and when → `end_hand.shown` (feeds bluff detection).
7. Time: per-action limit, time bank → pass `time_left`/`hands_left`; Apex's `TimeBudget` adapts.
8. Process model: one process per match? persistent across matches? (memory of opponents may or may not survive).
9. Write `tests/test_adapter.py` with real official messages; run the official runner for a few hundred hands.
