import random
import time

from pokerbot import preflop
from pokerbot.cards import parse_cards
from pokerbot.equity import equity, equity_exact_river
from pokerbot.ranges import Range


def test_range_parsing_counts():
    assert len(Range.parse("AA")) == 6
    assert len(Range.parse("AKs")) == 4
    assert len(Range.parse("AKo")) == 12
    assert len(Range.parse("AK")) == 16
    assert len(Range.parse("TT+")) == 30
    assert len(Range.parse("A2s-A5s")) == 16
    assert len(Range.parse("K9s+")) == 16          # K9s KTs KJs KQs
    assert len(Range.parse("random")) == 1326
    assert abs(Range.parse("10%").size_fraction() - 0.10) < 1e-9
    assert Range.parse("AKo:0.5").total() == 6.0


def test_known_preflop_equities():
    r = random.Random(1)
    assert abs(equity(parse_cards("AsAh"), [], n_opp=1, iters=40000, rng=r) - 0.852) < 0.01
    assert abs(equity(parse_cards("7s2d"), [], n_opp=1, iters=40000, rng=r) - 0.346) < 0.01
    # AKs vs QQ+ (card removal: 6 QQ, 3 KK, 3 AA) ~ 0.345
    assert abs(equity(parse_cards("AsKs"), [], opp_ranges=[Range.parse("QQ+")], iters=40000, rng=r) - 0.345) < 0.015


def test_river_exact_matches_mc():
    hole, board = parse_cards("AsKs"), parse_cards("Qs Js 2d 3c 4h")
    rg = Range.parse("random")
    ex = equity_exact_river(hole, board, rg)
    mc = equity(hole, board, n_opp=1, iters=40000, rng=random.Random(3))
    assert abs(ex - mc) < 0.01


def test_time_limit_respected():
    t = time.perf_counter()
    equity(parse_cards("AsKs"), [], n_opp=5, iters=10 ** 7, time_limit=0.05, rng=random.Random(0))
    assert time.perf_counter() - t < 0.2


def test_preflop_tables_loaded():
    assert preflop.has_tables(), "run: python scripts/build_tables.py"
    aa = parse_cards("AsAh")
    assert preflop.strength(*aa) > 0.99
    assert preflop.percentile(*parse_cards("7s2d")) > 0.95
    assert abs(preflop.equity_vs_random(*aa, n_opp=1) - 0.852) < 0.01


def test_pushfold_chart_sane():
    if preflop.pushfold(*parse_cards("AsAh"), 10, "push") is None:
        return  # chart not built
    for s in (3, 8, 12, 20):
        assert preflop.pushfold(*parse_cards("AsAh"), s, "push") == 1.0
        assert preflop.pushfold(*parse_cards("AsAh"), s, "call") == 1.0
    assert preflop.pushfold(*parse_cards("7s2d"), 15, "push") == 0.0
