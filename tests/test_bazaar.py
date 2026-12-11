from test_baseline import Baseline as _Baseline
from random import Random

class Bazaar(_Baseline):
    def test_pick(self):
        self.helper.preflop_strength = lambda h: {"5c":.2,"7d":.6,"4c":.4}[h[1]]
        self.assertEqual(self.bot.pick(dict(hand=1,hole=["As"],board=[],market=["5c","7d","4c"],button=True,variant="bazaar")),1)

    def test_no_clash_pinned_and_other_market_dead(self):
        c=self.code["_eq_card"]
        st=self.state | dict(hole=["As","5c"],market=["5c","7d","4c"],opp_pick=1,clash=False,board=[])
        h,b,fixed,rem=self.code["_eq_bazaar_inputs"](st)
        self.assertEqual(fixed,(c("7d"),))
        self.assertFalse(set(map(c, st["market"])) & set(rem))
        rng=Random(31)
        for _ in range(30):
            o,full=self.code["_eq_bazaar_world"](b,fixed,rem,rng)
            self.assertIn(c("7d"),o)
            self.assertNotIn(c("4c"),o+full)
            self.assertEqual(len(set(h+o+full)),9)

    def test_clash_all_three_market_cards_dead(self):
        c=self.code["_eq_card"]
        st=self.state | dict(hole=["As","Kd"],market=["5c","7d","4c"],opp_pick=1,clash=True,board=["2s","9d","8h"])
        _,b,fixed,rem=self.code["_eq_bazaar_inputs"](st)
        self.assertEqual(fixed,())
        rng=Random(17)
        for _ in range(30):
            o,full=self.code["_eq_bazaar_world"](b,fixed,rem,rng)
            self.assertFalse(set(map(c,st["market"])) & set(o+full))

    def test_public_royal_flush_is_tie(self):
        st=self.state | dict(hole=["2c","5c"],market=["5c","7d","4c"],opp_pick=1,
            clash=False,board=["As","Ks","Qs","Js","Ts"])
        self.assertEqual(self.code["estimate_equity"](st),0.5)

del _Baseline
