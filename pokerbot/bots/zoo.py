"""Opponent zoo: archetypes of the bots you will meet at a student hackathon.

Your bot must beat ALL of these by a wide margin before it is allowed near the
real tournament. The weakest-looking ones (AllIn, Station, Random) are where
naive "GTO-ish" bots bleed: the champion must punish them maximally.

Add new archetypes whenever you observe a new behaviour in scrimmage logs.
"""
from __future__ import annotations

from ..interface import Action, Bot, Observation
from .common import (bet_or, check_fold, hole_strength, open_size_to, passive,
                     raw_equity, size_to)


class RandomBot(Bot):
    """Uniform over legal action kinds; random raise sizes. Surprisingly common."""
    name = "random"

    def act(self, obs: Observation) -> Action:
        kinds = obs.legal_kinds()
        k = self.rng.choice(kinds)
        if k == "raise":
            lo, hi = obs.min_raise_to, obs.max_raise_to
            # log-uniform-ish: mostly small, sometimes huge
            x = lo + (hi - lo) * (self.rng.random() ** 3)
            return Action.raise_to(int(x))
        return Action(k)


class CallingStation(Bot):
    """Never folds, never raises. Beat it with thin value bets; never bluff it."""
    name = "station"

    def act(self, obs: Observation) -> Action:
        return passive(obs)


class AllInBot(Bot):
    """Shoves every hand. Beat it by calling with ~top 40-50% (HU) and folding the rest."""
    name = "allin"

    def act(self, obs: Observation) -> Action:
        if obs.can_raise:
            return Action.raise_to(obs.max_raise_to)
        return passive(obs)


class Maniac(Bot):
    """Raises pot almost always, rarely folds. Beat it by trapping and calling down lighter."""
    name = "maniac"

    def act(self, obs: Observation) -> Action:
        if obs.can_raise and self.rng.random() < 0.85:
            return Action.raise_to(size_to(obs, 1.0))
        if obs.to_call > 0 and self.rng.random() < 0.1 and hole_strength(obs) < 0.3:
            return Action.fold()
        return passive(obs)


class Nit(Bot):
    """Top ~12% preflop, bets only very strong hands. Beat it by stealing and folding to its bets."""
    name = "nit"

    def act(self, obs: Observation) -> Action:
        if obs.street == 0:
            s = hole_strength(obs)
            if s >= 0.95:
                return bet_or(obs, open_size_to(obs, 3))
            if s >= 0.88:
                return passive(obs) if obs.to_call <= 6 * obs.big_blind else check_fold(obs)
            return check_fold(obs)
        eq = raw_equity(obs, 200, self.rng)
        if eq > 0.8:
            return bet_or(obs, size_to(obs, 0.75))
        if eq > 0.6 or (obs.to_call == 0):
            return passive(obs) if eq > 0.6 else Action.check()
        return check_fold(obs)


class PotOddsBot(Bot):
    """The classic hackathon bot: equity vs RANDOM hands vs pot odds. Over-calls big bets."""
    name = "potodds"

    def act(self, obs: Observation) -> Action:
        eq = raw_equity(obs, 250, self.rng)
        if eq > 0.72 and obs.can_raise:
            return Action.raise_to(size_to(obs, 0.75))
        if obs.to_call == 0:
            if eq > 0.6 and obs.can_raise:
                return Action.raise_to(size_to(obs, 0.5))
            return Action.check()
        return Action.call() if eq >= obs.pot_odds() else Action.fold()


class TAG(Bot):
    """Tight-aggressive equity bot: what a competent team builds in 4 hours."""
    name = "tag"

    def act(self, obs: Observation) -> Action:
        bb = obs.big_blind
        if obs.street == 0:
            s = hole_strength(obs)
            facing = obs.to_call > bb  # facing a raise
            if not facing:
                if s >= 0.70:
                    return bet_or(obs, open_size_to(obs, 2.5))
                if obs.can_check:
                    return Action.check()
                return Action.call() if s >= 0.55 else Action.fold()
            if s >= 0.93:
                return bet_or(obs, open_size_to(obs, 3))
            if s >= 0.80 and obs.to_call <= 0.15 * obs.my_stack + bb:
                return Action.call()
            return check_fold(obs)
        eq = raw_equity(obs, 250, self.rng)
        if obs.to_call == 0:
            if eq > 0.62:
                return bet_or(obs, size_to(obs, 0.66))
            if self.rng.random() < 0.25 and obs.street == 1:
                return bet_or(obs, size_to(obs, 0.5))  # c-bet-ish bluff
            return Action.check()
        po = obs.pot_odds()
        if eq > 0.8:
            return bet_or(obs, size_to(obs, 0.8))
        return Action.call() if eq > po + 0.08 else Action.fold()


class LAG(Bot):
    """Loose-aggressive: wide opens, lots of c-bets and barrels. Beat it by calling down and check-raising."""
    name = "lag"

    def act(self, obs: Observation) -> Action:
        bb = obs.big_blind
        if obs.street == 0:
            s = hole_strength(obs)
            if obs.to_call <= bb and s >= 0.45:
                return bet_or(obs, open_size_to(obs, 3))
            if s >= 0.85:
                return bet_or(obs, open_size_to(obs, 3))
            if s >= 0.55:
                return passive(obs)
            return check_fold(obs)
        eq = raw_equity(obs, 200, self.rng)
        if obs.to_call == 0:
            if eq > 0.55 or self.rng.random() < 0.55:
                return bet_or(obs, size_to(obs, 0.75))
            return Action.check()
        if eq > 0.75 or (eq > 0.45 and self.rng.random() < 0.3):
            return bet_or(obs, size_to(obs, 1.0))
        return Action.call() if eq > obs.pot_odds() else Action.fold()


class Trapper(Bot):
    """Slow-plays monsters (check-call, then check-raise/jam on the river). Tests your bet-fold discipline."""
    name = "trapper"

    def act(self, obs: Observation) -> Action:
        if obs.street == 0:
            s = hole_strength(obs)
            if s >= 0.6:
                return passive(obs)
            return check_fold(obs)
        eq = raw_equity(obs, 250, self.rng)
        last = obs.street == obs.config.n_streets - 1
        if eq > 0.8:
            if last and obs.can_raise:
                return Action.raise_to(obs.max_raise_to if obs.to_call > 0 else size_to(obs, 1.0))
            return passive(obs)
        if obs.to_call == 0:
            return Action.check()
        return Action.call() if eq > obs.pot_odds() + 0.05 else Action.fold()


ZOO = {cls.name: cls for cls in (RandomBot, CallingStation, AllInBot, Maniac, Nit, PotOddsBot, TAG, LAG, Trapper)}
