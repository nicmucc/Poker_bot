"""Generic CFR+ for small two-player zero-sum extensive-form games.

Use it for: toy variants, abstracted subgames (e.g. river spots with bucketed
hands), auction/bidding sub-decisions, or validating intuition. Full NLHE is far
too big for this in a 5-hour event: abstract first (bucket hands by equity,
restrict bet sizes to 2-3 options).

Implement the ``Game`` protocol and call ``CFRPlus(game).train(iters)``.
Validated on Kuhn poker (game value for player 0 = -1/18), see tests/test_solver.py.
"""
from __future__ import annotations

from typing import Dict, Hashable, List, Protocol, Sequence, Tuple


class Game(Protocol):
    def initial_state(self): ...
    def is_terminal(self, s) -> bool: ...
    def utility(self, s, player: int) -> float: ...
    def is_chance(self, s) -> bool: ...
    def chance_outcomes(self, s) -> Sequence[Tuple[object, float]]: ...
    def current_player(self, s) -> int: ...
    def infoset_key(self, s, player: int) -> Hashable: ...
    def legal_actions(self, s) -> Sequence[object]: ...
    def next_state(self, s, a): ...


class CFRPlus:
    def __init__(self, game: Game):
        self.g = game
        self.regret: Dict[Hashable, List[float]] = {}
        self.strat_sum: Dict[Hashable, List[float]] = {}
        self.t = 0

    def _strategy(self, key, n: int) -> List[float]:
        r = self.regret.get(key)
        if r is None:
            r = self.regret[key] = [0.0] * n
            self.strat_sum[key] = [0.0] * n
        pos = [x if x > 0 else 0.0 for x in r]
        s = sum(pos)
        return [x / s for x in pos] if s > 0 else [1.0 / n] * n

    def _cfr(self, s, player: int, reach_p: float, reach_o: float) -> float:
        g = self.g
        if g.is_terminal(s):
            return g.utility(s, player)
        if g.is_chance(s):
            return sum(p * self._cfr(g.next_state(s, o), player, reach_p, reach_o * p)
                       for o, p in g.chance_outcomes(s))
        cur = g.current_player(s)
        acts = g.legal_actions(s)
        key = g.infoset_key(s, cur)
        strat = self._strategy(key, len(acts))
        if cur == player:
            vals = [self._cfr(g.next_state(s, a), player, reach_p * strat[i], reach_o)
                    for i, a in enumerate(acts)]
            node = sum(strat[i] * vals[i] for i in range(len(acts)))
            r = self.regret[key]
            for i in range(len(acts)):
                r[i] = max(0.0, r[i] + reach_o * (vals[i] - node))   # CFR+: floor at 0
            ss = self.strat_sum[key]
            w = self.t  # linear averaging
            for i in range(len(acts)):
                ss[i] += w * reach_p * strat[i]
            return node
        return sum(strat[i] * self._cfr(g.next_state(s, a), player, reach_p, reach_o * strat[i])
                   for i, a in enumerate(acts))

    def train(self, iters: int) -> None:
        root = self.g.initial_state()
        for _ in range(iters):
            self.t += 1
            for p in (0, 1):  # alternating updates
                self._cfr(root, p, 1.0, 1.0)

    def average_strategy(self) -> Dict[Hashable, List[float]]:
        out = {}
        for k, ss in self.strat_sum.items():
            s = sum(ss)
            out[k] = [x / s for x in ss] if s > 0 else [1.0 / len(ss)] * len(ss)
        return out

    def expected_value(self, strategy=None, player: int = 0) -> float:
        strategy = strategy or self.average_strategy()
        g = self.g

        def ev(s) -> float:
            if g.is_terminal(s):
                return g.utility(s, player)
            if g.is_chance(s):
                return sum(p * ev(g.next_state(s, o)) for o, p in g.chance_outcomes(s))
            acts = g.legal_actions(s)
            st = strategy.get(g.infoset_key(s, g.current_player(s)), [1.0 / len(acts)] * len(acts))
            return sum(st[i] * ev(g.next_state(s, a)) for i, a in enumerate(acts))

        return ev(g.initial_state())


class KuhnPoker:
    """3-card Kuhn poker. State = (cards tuple or None, history string)."""

    CARDS = (0, 1, 2)

    def initial_state(self):
        return (None, "")

    def is_chance(self, s):
        return s[0] is None

    def chance_outcomes(self, s):
        deals = [(a, b) for a in self.CARDS for b in self.CARDS if a != b]
        return [(d, 1 / len(deals)) for d in deals]

    def next_state(self, s, a):
        if s[0] is None:
            return (a, "")
        return (s[0], s[1] + a)

    def is_terminal(self, s):
        h = s[1]
        return h in ("pp", "bb", "bp", "pbb", "pbp")

    def current_player(self, s):
        return len(s[1]) % 2

    def legal_actions(self, s):
        return ["p", "b"]

    def infoset_key(self, s, player):
        return (s[0][player], s[1])

    def utility(self, s, player):
        cards, h = s
        winner_by_cards = 0 if cards[0] > cards[1] else 1
        if h == "bp":
            u0 = 1
        elif h == "pbp":
            u0 = -1
        elif h == "pp":
            u0 = 1 if winner_by_cards == 0 else -1
        else:  # bb or pbb: showdown for 2
            u0 = 2 if winner_by_cards == 0 else -2
        return u0 if player == 0 else -u0
