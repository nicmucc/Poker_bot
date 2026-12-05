"""HandTracker must reproduce exactly what our engine shows a bot, from the event stream alone."""
import random

import pytest

from pokerbot.adapters.tracker import HandTracker
from pokerbot.bots.zoo import ZOO
from pokerbot.config import GameConfig
from pokerbot.engine import Engine
from pokerbot.interface import Bot

FIELDS = ["street", "board", "stacks", "bets", "contributed", "pot", "folded", "all_in", "to_call",
          "min_raise_to", "max_raise_to", "can_check", "can_call", "can_raise"]


class Recorder(Bot):
    def __init__(self, inner, log):
        super().__init__()
        self.inner, self.log = inner, log

    def act(self, obs):
        self.log.append(obs)
        return self.inner.act(obs)


@pytest.mark.parametrize("cfg", [GameConfig(), GameConfig(n_players=4), GameConfig(n_players=3, ante=1),
                                 GameConfig(n_players=3, bet_limit="potlimit"), GameConfig(bet_limit="limit")])
def test_tracker_matches_engine(cfg):
    r = random.Random(1)
    names = list(ZOO)
    eng = Engine(cfg, raise_errors=True)
    for h in range(80):
        log = []
        picks = r.sample(names, cfg.n_players)
        bots = [Recorder(ZOO[p](seed=h), log) for p in picks]
        stacks = [r.choice([cfg.starting_stack, r.randint(3, cfg.starting_stack)]) for _ in picks]
        button = h % cfg.n_players
        eng.play_hand(bots, picks, stacks, button, random.Random(h), h)
        for obs in log:
            t = HandTracker(cfg, picks)
            t.new_hand(h, button, stacks, obs.seat, obs.hole)
            for rec in obs.history:
                if rec.kind.startswith("post"):
                    continue
                if rec.street > t.street:
                    k = sum(cfg.board_cards[:rec.street + 1])
                    t.on_board(obs.board[:k])
                t.on_action(rec.seat, rec.kind, to=rec.to if rec.kind == "raise" else None)
            if obs.street > t.street:
                t.on_board(obs.board)
            mine = t.observation()
            for f in FIELDS:
                assert getattr(mine, f) == getattr(obs, f), (f, getattr(mine, f), getattr(obs, f), h)
            assert [(a.street, a.seat, a.kind, a.amount) for a in mine.history] == \
                   [(a.street, a.seat, a.kind, a.amount) for a in obs.history]


class RemoteProxy(Bot):
    """Plays through the EventAdapter as if our bot lived behind an official API."""

    def __init__(self, cfg, ids_holder):
        super().__init__()
        from pokerbot.adapters.base import EventAdapter
        from pokerbot.bots.apex import Apex
        self.ad = EventAdapter(lambda: Apex(seed=1, think=0.005), config=cfg)
        self.cfg = cfg
        self.ids_holder = ids_holder
        self.cur_hand = None
        self.sent = 0
        self.board_len = 0

    def act(self, obs):
        from pokerbot.cards import card_str
        from pokerbot.interface import Action
        if self.cur_hand != obs.hand_id:
            self.cur_hand, self.sent, self.board_len = obs.hand_id, 0, 0
            self.ad.handle({"type": "match_start", "player_ids": obs.player_ids, "my_seat": obs.seat})
            stacks = [obs.stacks[i] + obs.contributed[i] for i in range(obs.n_players)]
            self.ad.handle({"type": "new_hand", "hand_id": obs.hand_id, "button": obs.button, "stacks": stacks,
                            "my_seat": obs.seat, "hole": [card_str(c) for c in obs.hole]})
        recs = [a for a in obs.history if not a.kind.startswith("post")]
        for rec in recs[self.sent:]:
            if rec.street > 0:
                k = sum(self.cfg.board_cards[:rec.street + 1])
                if k > self.board_len:
                    self.ad.handle({"type": "board", "cards": [card_str(c) for c in obs.board[:k]]})
                    self.board_len = k
            ev = {"type": "action", "seat": rec.seat, "kind": rec.kind}
            if rec.kind == "raise":
                ev["to"] = rec.to
            self.ad.handle(ev)
        self.sent = len(recs)
        if len(obs.board) > self.board_len:
            self.ad.handle({"type": "board", "cards": [card_str(c) for c in obs.board]})
            self.board_len = len(obs.board)
        out = self.ad.handle({"type": "act", "legal": {"min_raise_to": obs.min_raise_to,
                                                          "max_raise_to": obs.max_raise_to}})
        return Action(out["action"], out["amount"])

    def hand_over(self, s):
        from pokerbot.cards import card_str
        self.ad.handle({"type": "end_hand", "shown": {str(k): [card_str(c) for c in v] for k, v in s.shown.items()},
                        "payoffs": s.payoffs, "board": [card_str(c) for c in s.board]})
        self.cur_hand = None


def test_event_adapter_end_to_end_is_legal():
    cfg = GameConfig(n_players=3)
    eng = Engine(cfg, raise_errors=True)
    r = random.Random(3)
    proxy = RemoteProxy(cfg, None)
    for h in range(60):
        others = r.sample(list(ZOO), 2)
        bots = [proxy] + [ZOO[o](seed=h) for o in others]
        eng.play_hand(bots, ["me"] + others, [cfg.starting_stack] * 3, h % 3, random.Random(h), h)
    assert proxy.ad.bot.models, "opponent models should be learning through the adapter"


def test_stdio_template_roundtrip():
    import json
    import subprocess
    import sys
    msgs = [
        {"type": "new_hand", "hand_id": 1, "button": 0, "stacks": [400, 400], "my_seat": 0, "hole": ["As", "Ah"]},
        {"type": "act", "legal": {"min_raise_to": 4, "max_raise_to": 400}},
    ]
    p = subprocess.run([sys.executable, "-m", "pokerbot.adapters.template_stdio"],
                       input="\n".join(json.dumps(m) for m in msgs) + "\n", capture_output=True, text=True,
                       timeout=60)
    out = [json.loads(l) for l in p.stdout.strip().splitlines()]
    assert len(out) == 1 and out[0]["action"] in ("raise", "call")
