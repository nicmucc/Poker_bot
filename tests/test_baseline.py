from unittest import TestCase, mock
from types import SimpleNamespace
from pathlib import Path
import runpy
import sys

class Baseline(TestCase):
    def setUp(self):
        helper = SimpleNamespace(preflop_strength=lambda h: .7,
                                 equity=mock.Mock(return_value=.25))
        self.helper = helper
        with mock.patch.dict(sys.modules, {"mcc": helper}):
            self.code = runpy.run_path(str(Path(__file__).resolve().parents[1] / "dist" / "bot.py"))
        self.bot = self.code["Bot"]()
        self.state = dict(hole=["As", "Kd"], board=["2s", "7d", "8h"], pot=40,
                          to_call=10, opp_street_bet=10, legal=["fold","call","raise"],
                          min_raise=20, max_raise=100)

    def test_call_ev(self):
        self.assertAlmostEqual(self.code["call_ev"](40, 10, .25), 2.5)
        self.assertAlmostEqual(self.code["call_ev"](40, 10, .20), 0)

    def test_calls_above_price(self):
        self.assertEqual(self.bot.act(self.state), {"action":"call"})
        self.helper.equity.assert_called_once_with(self.state["hole"], self.state["board"], sims=16)

    def test_folds_below_price(self):
        self.helper.equity.return_value = .19
        self.assertEqual(self.bot.act(self.state), {"action":"fold"})

    def test_free_check_without_mc(self):
        st = self.state | {"legal":["check","raise"], "to_call":0}
        self.assertEqual(self.bot.act(st), {"action":"check"})
        self.helper.equity.assert_not_called()

    def test_raise_uses_inclusive_integer_bounds(self):
        legal = self.code["legal_action"]
        for a in (20, 100):
            self.assertTrue(legal(self.state, {"action":"raise", "amount":a}))
        for a in (19, 101, 20.0, True):
            self.assertFalse(legal(self.state, {"action":"raise", "amount":a}))
        self.assertFalse(legal(self.state, {"action":"call", "amount":10}))

    def test_preflop_does_not_sample(self):
        self.assertEqual(self.bot.act(self.state | {"board":[]}), {"action":"call"})
        self.helper.equity.assert_not_called()
