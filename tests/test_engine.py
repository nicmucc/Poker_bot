import random

import pytest

from pokerbot.bots.zoo import ZOO
from pokerbot.cards import parse_cards
from pokerbot.config import GameConfig
from pokerbot.engine import Engine
from pokerbot.interface import Action, Bot


class FixedDeck:
    """Fake RNG whose shuffle puts the given cards on top (dealing order: seat0, seat1, ..., board)."""

    def __init__(self, top):
        self.top = parse_cards(top)

    def shuffle(self, deck):
        rest = [c for c in deck if c not in self.top]
        deck[:] = self.top + rest


class Script(Bot):
    def __init__(self, actions, seed=None):
        super().__init__(seed)
        self.actions = list(actions)
        self.seen = []

    def act(self, obs):
        self.seen.append(obs)
        a = self.actions.pop(0) if self.actions else "checkcall"
        if a == "checkcall":
            return Action.check() if obs.can_check else Action.call()
        if a == "allin":
            return Action.raise_to(obs.max_raise_to)
        if isinstance(a, int):
            return Action.raise_to(a)
        return Action(a)


def test_side_pots_three_way():
    cfg = GameConfig(n_players=3)
    eng = Engine(cfg, raise_errors=True)
    # button=0 -> sb=1, bb=2, UTG (first) = seat 0
    bots = [Script(["allin"]), Script(["allin"]), Script(["call"])]
    deck = FixedDeck("As Ah Ks Kh 7c 2d 3c 8d 9h Js 4s")
    s = eng.play_hand(bots, ["a", "b", "c"], [100, 300, 500], 0, deck)
    assert s.payoffs == [200, 100, -300]
    assert sum(s.payoffs) == 0


def test_fold_wins_blinds_and_uncalled_bet_returned():
    cfg = GameConfig()
    eng = Engine(cfg, raise_errors=True)
    s = eng.play_hand([Script([10]), Script(["fold"])], ["a", "b"], [400, 400], 0, random.Random(1))
    assert s.payoffs == [2, -2]


def test_min_raise_rule():
    cfg = GameConfig()
    eng = Engine(cfg, raise_errors=True)
    bb_bot = Script(["fold"])
    eng.play_hand([Script([6]), bb_bot], ["a", "b"], [400, 400], 0, random.Random(1))
    obs = bb_bot.seen[0]
    assert obs.to_call == 4 and obs.min_raise_to == 10 and obs.max_raise_to == 400


def test_big_blind_gets_option_after_limp():
    cfg = GameConfig()
    eng = Engine(cfg, raise_errors=True)
    bb_bot = Script(["check", "check", "check", "check"])
    eng.play_hand([Script(["call", "check", "check", "check"]), bb_bot], ["a", "b"], [400, 400], 0,
                  random.Random(2))
    assert bb_bot.seen[0].street == 0 and bb_bot.seen[0].can_check and bb_bot.seen[0].can_raise


def test_limit_raise_cap():
    cfg = GameConfig(bet_limit="limit")
    eng = Engine(cfg, raise_errors=True)
    a, b = Script([4, 8] + ["checkcall"] * 10), Script([6, "call"] + ["checkcall"] * 10)
    eng.play_hand([a, b], ["a", "b"], [400, 400], 0, random.Random(3))
    # preflop: BB(1) + raise to 4 (2) + raise to 6 (3) + raise to 8 (4) -> cap reached
    capped = [o for o in b.seen if o.street == 0 and o.to_call > 0 and o.bets[0] == 8]
    assert capped and not capped[0].can_raise


def test_split_pot_on_board_royal():
    cfg = GameConfig()
    eng = Engine(cfg, raise_errors=True)
    deck = FixedDeck("2c 3d 4c 5d As Ks Qs Js Ts")
    s = eng.play_hand([Script(["call"]), Script(["check"])], ["a", "b"], [400, 400], 0, deck)
    assert s.payoffs == [0, 0]


class Exploding(Bot):
    def act(self, obs):
        raise RuntimeError("boom")


class Illegal(Bot):
    def act(self, obs):
        return Action.raise_to(1)


def test_bad_bots_are_contained():
    eng = Engine(GameConfig())
    for h in range(20):
        eng.play_hand([Exploding(), Illegal()], ["x", "y"], [400, 400], h % 2, random.Random(4))
    assert eng.errors["x"] >= 10 and eng.errors["y"] >= 10


@pytest.mark.parametrize("cfg", [
    GameConfig(), GameConfig(n_players=6), GameConfig(n_players=3, bet_limit="potlimit", ante=1),
    GameConfig(n_players=4, bet_limit="limit"), GameConfig(n_players=2, hole_cards=3),
    GameConfig(n_players=3, hole_cards=4, omaha=True, bet_limit="potlimit"),
])
def test_fuzz_chip_conservation(cfg):
    eng = Engine(cfg, raise_errors=True)
    names = list(ZOO)
    r = random.Random(0)
    hands = 60 if cfg.omaha else 250
    for h in range(hands):
        picks = r.sample(names, cfg.n_players)
        bots = [ZOO[n](seed=h) for n in picks]
        stacks = [r.choice([cfg.starting_stack, r.randint(1, cfg.starting_stack * 2)]) for _ in picks]
        s = eng.play_hand(bots, picks, stacks, h % cfg.n_players, random.Random(h), h)
        assert sum(s.payoffs) == 0
        assert all(x >= 0 for x in s.stacks_end)
        assert len(s.board) <= cfg.board_size
