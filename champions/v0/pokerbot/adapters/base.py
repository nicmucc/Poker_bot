"""EventAdapter: a normalized event protocol between any official API and our bots.

Every concrete adapter (Python class callback, stdin/stdout JSON, HTTP, sockets) only has
to translate the official messages into these normalized events:

  {"type": "match_start", "player_ids": [...], "my_seat": 0, "config": {...optional GameConfig fields}}
  {"type": "new_hand", "hand_id": 7, "button": 1, "stacks": [400, 400], "my_seat": 0, "hole": ["As", "Kd"]}
  {"type": "action", "seat": 1, "kind": "raise", "to": 12}         # kind: fold|check|call|raise ("add": n also ok)
  {"type": "board", "cards": ["Ah", "7c", "2d"]}                    # FULL board so far
  {"type": "act", "legal": {"min_raise_to": 24, "max_raise_to": 400}, "time_left": 12.5}   # returns action
  {"type": "end_hand", "shown": {"1": ["Qs", "Qh"]}, "payoffs": [-12, 12], "board": [...]}

``handle(event)`` returns {"action": kind, "amount": raise_to} for "act", else None.
It never raises: on any internal error it returns check/fold.
"""
from __future__ import annotations

import sys
import traceback
from dataclasses import fields
from typing import Callable, Dict, Optional

from ..cards import parse_card
from ..config import GameConfig
from ..interface import Action, Bot, MatchInfo
from ..safety import legalize
from .tracker import HandTracker


def _cards(xs):
    return [x if isinstance(x, int) else parse_card(x) for x in (xs or [])]


class EventAdapter:
    def __init__(self, bot_factory: Callable[[], Bot], config: Optional[GameConfig] = None,
                 player_ids=None, my_seat: int = 0, verbose: bool = False):
        self.bot = bot_factory()
        self.cfg = config or GameConfig()
        self.ids = list(player_ids) if player_ids else [f"p{i}" for i in range(self.cfg.n_players)]
        self.my_seat = my_seat
        self.tracker = HandTracker(self.cfg, self.ids)
        self.verbose = verbose
        self.in_hand = False

    def _log(self, *a):
        if self.verbose:
            print("[adapter]", *a, file=sys.stderr)

    def handle(self, ev: Dict) -> Optional[Dict]:
        try:
            return self._handle(ev)
        except Exception:
            traceback.print_exc(file=sys.stderr)
            if ev.get("type") == "act":
                legal = ev.get("legal") or {}
                can_check = legal.get("can_check", legal.get("to_call", 1) == 0)
                return {"action": "check" if can_check else "fold", "amount": 0}
            return None

    def _handle(self, ev: Dict) -> Optional[Dict]:
        t = ev["type"]
        if t == "match_start":
            if ev.get("config"):
                names = {f.name for f in fields(GameConfig)}
                kw = {k: (tuple(v) if k == "board_cards" else v) for k, v in ev["config"].items() if k in names}
                self.cfg = GameConfig(**{**self.cfg.to_dict(), **kw})
            if ev.get("player_ids"):
                self.ids = list(ev["player_ids"])
                self.cfg.n_players = len(self.ids)
            self.my_seat = ev.get("my_seat", self.my_seat)
            self.tracker = HandTracker(self.cfg, self.ids)
            self.bot.new_match(MatchInfo(player_ids=self.ids, seat=self.my_seat, config=self.cfg))
            return None
        if t == "new_hand":
            seat = ev.get("my_seat", self.my_seat)
            self.my_seat = seat
            self.tracker.new_hand(ev.get("hand_id", 0), ev["button"], ev["stacks"], seat, _cards(ev["hole"]),
                                  posts=ev.get("posts"))
            self.in_hand = True
            return None
        if t == "action":
            self.tracker.on_action(int(ev["seat"]), ev["kind"], to=ev.get("to"), add=ev.get("add"))
            return None
        if t == "board":
            self.tracker.on_board(_cards(ev["cards"]))
            return None
        if t == "act":
            obs = self.tracker.observation(legal=ev.get("legal"), time_left=ev.get("time_left"),
                                           hands_left=ev.get("hands_left"))
            a = legalize(self.bot.act(obs), obs)
            self._log(f"h{obs.hand_id} st{obs.street} -> {a}")
            return {"action": a.kind, "amount": a.amount if a.kind == "raise" else 0}
        if t == "end_hand":
            shown = {int(k): _cards(v) for k, v in (ev.get("shown") or {}).items()}
            s = self.tracker.end_hand(shown=shown, payoffs=ev.get("payoffs"),
                                      final_board=_cards(ev["board"]) if ev.get("board") else None)
            self.bot.hand_over(s)
            self.in_hand = False
            return None
        self._log("unknown event", ev)
        return None
