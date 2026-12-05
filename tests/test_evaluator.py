import random
from itertools import combinations

import pytest

from pokerbot.cards import parse_cards
from pokerbot.evaluator import (CATEGORY_NAMES, category, evaluate, evaluate_bruteforce,
                                evaluate_omaha)


def ev(s):
    return evaluate(parse_cards(s))


def test_category_names():
    assert CATEGORY_NAMES[category(ev("AsKsQsJsTs"))] == "Straight Flush"
    assert CATEGORY_NAMES[category(ev("AsAhAdAc2s"))] == "Four of a Kind"
    assert CATEGORY_NAMES[category(ev("AsAhAd2c2s"))] == "Full House"
    assert CATEGORY_NAMES[category(ev("As9s7s5s2s"))] == "Flush"
    assert CATEGORY_NAMES[category(ev("5s4h3d2cAs"))] == "Straight"
    assert CATEGORY_NAMES[category(ev("7s7h7d2c3s"))] == "Three of a Kind"
    assert CATEGORY_NAMES[category(ev("7s7h3d3c2s"))] == "Two Pair"
    assert CATEGORY_NAMES[category(ev("7s7h4d3c2s"))] == "Pair"
    assert CATEGORY_NAMES[category(ev("Ks9h7d3c2s"))] == "High Card"


def test_orderings():
    assert ev("5s4h3d2cAs") < ev("6s5h4d3c2s")          # wheel is the lowest straight
    assert ev("AsKhQdJcTs") > ev("KsQhJdTc9s")
    assert ev("As9s7s5s2s") > ev("AsKhQdJcTs")          # flush > straight
    assert ev("2s2h2d3c3s") > ev("As9s7s5s2s")          # boat > flush
    assert ev("AsAh9d8c2s") > ev("AsAh9d7c6s")          # kicker
    assert ev("AsAhKdKc2s") > ev("AsAhQdQcKs")          # two pair order
    assert ev("KsKh2d2c3s3h4d") == ev("KsKh3d3c4s2h2d")  # best two pair of three, 7 cards
    assert ev("AsKsQsJs9s8s7s") == ev("AsKsQsJs9sTd2c")  # same best-5 flush


def test_seven_vs_bruteforce():
    r = random.Random(7)
    for _ in range(5000):
        n = r.choice([5, 6, 7])
        cs = r.sample(range(52), n)
        assert evaluate(cs) == evaluate_bruteforce(cs)


def test_eight_nine_cards_vs_bruteforce():
    r = random.Random(8)
    for _ in range(1500):
        cs = r.sample(range(52), r.choice([8, 9]))
        assert evaluate(cs) == evaluate_bruteforce(cs)


def test_omaha_must_use_two():
    # board has a flush; hero holds one spade only -> no flush in Omaha
    hole = parse_cards("As Kd Qd Jc")
    board = parse_cards("2s 5s 8s 9s Th")
    assert CATEGORY_NAMES[category(evaluate_omaha(hole, board))] != "Flush"
    assert CATEGORY_NAMES[category(evaluate(hole + board))] == "Flush"


@pytest.mark.slow
def test_five_card_category_counts():
    expected = [1302540, 1098240, 123552, 54912, 10200, 5108, 3744, 624, 40]
    counts = [0] * 9
    for five in combinations(range(52), 5):
        counts[category(evaluate(five))] += 1
    assert counts == expected
