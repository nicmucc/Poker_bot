import random
import time

import pytest

from harness.match import run_match
from harness.registry import make_bot, parse_spec
from pokerbot.bots import BOTS
from pokerbot.bots.apex import Apex
from pokerbot.cards import parse_cards
from pokerbot.config import GameConfig
from pokerbot.engine import Engine
from pokerbot.interface import Action, Observation


@pytest.mark.parametrize("name", sorted(BOTS))
@pytest.mark.parametrize("cfg", [GameConfig(), GameConfig(n_players=6), GameConfig(n_players=2, hole_cards=3),
                                 GameConfig(n_players=3, bet_limit="limit"),
                                 GameConfig(n_players=2, starting_stack=20)])
def test_every_bot_always_legal(name, cfg):
    """raise_errors=True turns any exception / illegal action into a test failure."""
    eng = Engine(cfg, raise_errors=True)
    r = random.Random(5)
    others = [n for n in BOTS if n != name]
    for h in range(40):
        picks = [name] + r.sample(others, cfg.n_players - 1)
        bots = [BOTS[n](seed=h) for n in picks]
        ids = [f"{n}#{i}" for i, n in enumerate(picks)]
        eng.play_hand(bots, ids, [cfg.starting_stack] * cfg.n_players, h % cfg.n_players, random.Random(h), h)


def _obs(hole, board=(), to_call=0, pot=6, street=0, stacks=(400, 400), bets=(1, 2), seat=0,
         can_raise=True, min_to=4, max_to=400, history=(), all_in=(False, False)):
    cfg = GameConfig()
    return Observation(hand_id=1, seat=seat, n_players=2, button=0, street=street, hole=parse_cards(hole),
                       board=parse_cards(board) if board else [], stacks=list(stacks), bets=list(bets),
                       contributed=list(bets), pot=pot, folded=[False, False], all_in=list(all_in),
                       to_call=to_call, min_raise_to=min_to, max_raise_to=max_to, can_check=to_call == 0,
                       can_call=to_call > 0, can_raise=can_raise, history=list(history),
                       player_ids=["me", "villain"], config=cfg)


def test_apex_calls_allin_with_aces_folds_trash_vs_unknown():
    from pokerbot.interface import ActionRecord
    hist = [ActionRecord(0, 0, "post_sb", 1, 1, 0), ActionRecord(0, 1, "post_bb", 2, 2, 1),
            ActionRecord(0, 0, "raise", 399, 400, 3)]
    # we are the BB (seat 1) facing a 200bb shove
    kw = dict(to_call=398, pot=402, stacks=(0, 398), bets=(400, 2), seat=1, can_raise=False,
              history=hist, all_in=(True, False))
    a = Apex(seed=1)
    assert a.act(_obs("AsAh", **kw)).kind == "call"
    assert a.act(_obs("7s2d", **kw)).kind == "fold"


def test_apex_never_folds_when_check_is_free():
    a = Apex(seed=2)
    for hole in ("7s2d", "8c3h", "AsAh"):
        act = a.act(_obs(hole, board="Kd 9c 4h", street=1, to_call=0, pot=20, bets=(0, 0),
                         stacks=(390, 390), min_to=2, max_to=390))
        assert act.kind in ("check", "raise")


def test_apex_think_time_bounded():
    a = Apex(seed=3, think=0.03, hard_cap=0.1)
    t = time.perf_counter()
    for _ in range(10):
        a.act(_obs("AsKd", board="Qd Jc 2h", street=1, to_call=10, pot=30, bets=(0, 10),
                   stacks=(390, 380), min_to=20, max_to=390))
    assert (time.perf_counter() - t) / 10 < 0.15


def test_registry_specs():
    assert parse_spec("apex:call_margin=0.03") == ("local", "apex", {"call_margin": "0.03"})
    assert parse_spec("champion:v1") == ("champion", "v1", {})
    b = make_bot("apex:bluff_scale=0.5", seed=1)
    assert b.p["bluff_scale"] == 0.5


def test_duplicate_match_zero_sum():
    res = run_match(["tag", "lag"], GameConfig(), 60, seed=3, duplicate=True)
    assert abs(sum(res.per_hand["tag"]) + sum(res.per_hand["lag"])) < 1e-9


def test_elimination_mode_runs():
    cfg = GameConfig(n_players=4, reset_stacks=False, starting_stack=60)
    res = run_match(["allin", "station", "nit", "tag"], cfg, 300, seed=1, duplicate=False)
    assert sum(res.final_chips.values()) == 4 * 60
