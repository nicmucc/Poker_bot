"""HandTracker: rebuild a full Observation + ActionRecord history from incremental events.

Official engines often send only partial state ("villain raised to 40", "flop: Ah 7c 2d",
"your turn, legal: [...]"). Opponent modelling needs the full history, so the adapter
feeds every event into a HandTracker and asks it for an Observation when we must act.

Verified against pokerbot.engine in tests/test_adapters.py (identical observations).

Usage in an adapter:
    t = HandTracker(config, player_ids)
    t.new_hand(hand_id, button, stacks, my_seat, my_hole)    # posts antes/blinds per config
    t.on_action(seat, "raise", to=12)                         # or "call"/"check"/"fold"
    t.on_board(board_cards)                                   # whenever new board cards appear
    obs = t.observation(legal=dict(min_raise_to=..., max_raise_to=...))  # official legal values win
    ...
    summary = t.end_hand(shown={seat: cards}, payoffs=[...], final_board=[...])
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from ..config import GameConfig
from ..interface import ActionRecord, HandSummary, Observation


class HandTracker:
    def __init__(self, config: GameConfig, player_ids: Sequence[str]):
        self.cfg = config
        self.ids = list(player_ids)
        self.n = len(self.ids)

    # ------------------------------------------------------------ hand flow
    def new_hand(self, hand_id: int, button: int, stacks: Sequence[int], my_seat: int,
                 my_hole: Sequence[int], post_blinds: bool = True,
                 posts: Optional[Sequence[tuple]] = None) -> None:
        """posts: optional explicit [(seat, kind, amount)] with kind in post_sb/post_bb/post_ante."""
        n, cfg = self.n, self.cfg
        self.hand_id, self.button, self.seat = hand_id, button, my_seat
        self.hole = list(my_hole)
        self.start = list(stacks)
        self.stacks = list(stacks)
        self.bets = [0] * n
        self.contrib = [0] * n
        self.folded = [False] * n
        self.all_in = [s == 0 for s in stacks]
        self.board: List[int] = []
        self.street = 0
        self.history: List[ActionRecord] = []
        self.current_bet = 0
        self.last_raise = cfg.big_blind
        self.raises = 0
        if posts is not None:
            for seat, kind, amt in posts:
                self._post(seat, amt, kind, is_bet=(kind != "post_ante"))
        elif post_blinds:
            if cfg.ante:
                for i in range(n):
                    self._post(i, cfg.ante, "post_ante", is_bet=False)
            sb, bb = (button, (button + 1) % n) if n == 2 else ((button + 1) % n, (button + 2) % n)
            self._post(sb, cfg.small_blind, "post_sb")
            self._post(bb, cfg.big_blind, "post_bb")
        self.current_bet = max(self.bets)
        if cfg.bet_limit == "limit":
            self.raises = 1

    def _post(self, i: int, amt: int, kind: str, is_bet: bool = True) -> None:
        amt = min(amt, self.stacks[i])
        pot_before = sum(self.contrib)
        self.stacks[i] -= amt
        self.contrib[i] += amt
        if is_bet:
            self.bets[i] += amt
        if self.stacks[i] == 0:
            self.all_in[i] = True
        self.history.append(ActionRecord(0, i, kind, amt, self.bets[i], pot_before))

    def on_board(self, board: Sequence[int]) -> None:
        """Call with the FULL board so far whenever it grows; advances streets accordingly."""
        board = list(board)
        while len(board) > len(self.board):
            self.street += 1
            k = self.cfg.board_cards[self.street] if self.street < self.cfg.n_streets else len(board) - len(self.board)
            self.board = board[:len(self.board) + k]
            self.bets = [0] * self.n
            self.current_bet = 0
            self.last_raise = self.cfg.big_blind
            self.raises = 0

    def on_action(self, seat: int, kind: str, to: Optional[int] = None, add: Optional[int] = None) -> None:
        """Record an action. For raises give ``to`` (street total) or ``add`` (chips put in now)."""
        pot_before = sum(self.contrib)
        if kind == "fold":
            self.folded[seat] = True
            self.history.append(ActionRecord(self.street, seat, "fold", 0, self.bets[seat], pot_before))
            return
        if kind == "check":
            self.history.append(ActionRecord(self.street, seat, "check", 0, self.bets[seat], pot_before))
            return
        if kind == "call":
            amt = min(self.current_bet - self.bets[seat], self.stacks[seat])
        elif kind == "raise":
            if to is None:
                if add is None:
                    raise ValueError("raise needs to= or add=")
                to = self.bets[seat] + add
            amt = to - self.bets[seat]
            inc = to - self.current_bet
            if inc >= self.last_raise:
                self.last_raise = inc
            self.current_bet = to
            self.raises += 1
        else:
            raise ValueError(f"unknown action kind {kind!r}")
        amt = max(0, min(amt, self.stacks[seat]))
        self.stacks[seat] -= amt
        self.bets[seat] += amt
        self.contrib[seat] += amt
        if self.stacks[seat] == 0:
            self.all_in[seat] = True
        self.history.append(ActionRecord(self.street, seat, kind, amt, self.bets[seat], pot_before))

    # ------------------------------------------------------------ outputs
    def observation(self, legal: Optional[dict] = None, time_left: Optional[float] = None,
                    hands_left: Optional[int] = None) -> Observation:
        """Observation for our seat. ``legal`` may override: to_call, min_raise_to, max_raise_to,
        can_check, can_call, can_raise (always prefer the official engine's values when it sends them)."""
        i, cfg = self.seat, self.cfg
        to_call = max(0, self.current_bet - self.bets[i])
        stack = self.stacks[i]
        cap = cfg.max_raises_per_street if cfg.max_raises_per_street is not None else (4 if cfg.bet_limit == "limit" else None)
        others = any(not self.folded[j] and not self.all_in[j] for j in range(self.n) if j != i)
        can_raise = stack > to_call and others and (cap is None or self.raises < cap)
        max_to = self.bets[i] + stack
        if cfg.bet_limit == "limit":
            unit = cfg.big_blind if self.street < max(2, cfg.n_streets // 2) else 2 * cfg.big_blind
            min_to = min(self.current_bet + unit, max_to)
            max_to = min_to
        else:
            min_to = self.current_bet + max(self.last_raise, cfg.big_blind)
            if cfg.bet_limit == "potlimit":
                max_to = min(max_to, self.current_bet + sum(self.contrib) + to_call)
            min_to = min(min_to, max_to)
        d = dict(to_call=to_call, min_raise_to=min_to, max_raise_to=max_to, can_check=to_call == 0,
                 can_call=to_call > 0 and stack > 0, can_raise=can_raise)
        if legal:
            d.update({k: v for k, v in legal.items() if v is not None})
        return Observation(
            hand_id=self.hand_id, seat=i, n_players=self.n, button=self.button, street=self.street,
            hole=list(self.hole), board=list(self.board), stacks=list(self.stacks), bets=list(self.bets),
            contributed=list(self.contrib), pot=sum(self.contrib), folded=list(self.folded),
            all_in=list(self.all_in), to_call=d["to_call"], min_raise_to=d["min_raise_to"],
            max_raise_to=d["max_raise_to"], can_check=d["can_check"], can_call=d["can_call"],
            can_raise=d["can_raise"], history=list(self.history), player_ids=list(self.ids), config=cfg,
            time_left=time_left, hands_left=hands_left)

    def end_hand(self, shown: Optional[Dict[int, List[int]]] = None, payoffs: Optional[List[int]] = None,
                 final_board: Optional[Sequence[int]] = None) -> HandSummary:
        board = list(final_board) if final_board is not None else list(self.board)
        pay = list(payoffs) if payoffs is not None else [0] * self.n
        return HandSummary(hand_id=self.hand_id, player_ids=list(self.ids), button=self.button, board=board,
                           shown=dict(shown or {}), history=list(self.history), payoffs=pay,
                           stacks_end=[self.start[k] + pay[k] for k in range(self.n)], config=self.cfg,
                           my_seat=self.seat, my_hole=list(self.hole), stacks_start=list(self.start))
