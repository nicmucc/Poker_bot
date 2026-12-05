"""Opponent modelling: Bayesian frequency stats + action-conditioned range narrowing.

Every stat is a Beta posterior with a prior tuned to a *typical hackathon bot*
(loose, passive-ish). Posterior means shrink small samples toward the prior, so
the bot adapts fast against extreme bots (AllIn, Station) without overreacting
to noise against normal ones. Prior strength = how many observations the prior
is "worth" (default 8-12).

``replay(history, ...)`` walks an action history and attaches context to every
action (facing a bet? bet size? all-in?). It is used both after the hand
(learning) and during the hand (range narrowing).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Iterator, List, Optional, Sequence, Tuple

from .config import GameConfig
from .equity import hand_strength_vs_range
from .evaluator import evaluate
from .interface import ActionRecord, HandSummary
from .ranges import Range


class Stat:
    """Beta(a, b) posterior over a frequency."""
    __slots__ = ("a", "b", "a0", "b0")

    def __init__(self, prior_mean: float, strength: float = 10.0):
        self.a0 = self.a = prior_mean * strength
        self.b0 = self.b = (1 - prior_mean) * strength

    def add(self, success: bool, w: float = 1.0) -> None:
        if success:
            self.a += w
        else:
            self.b += w

    @property
    def mean(self) -> float:
        return self.a / (self.a + self.b)

    @property
    def n(self) -> float:
        return self.a + self.b - self.a0 - self.b0

    def __repr__(self) -> str:
        return f"{self.mean:.2f}(n={self.n:.0f})"


@dataclass
class Ctx:
    street: int
    facing: bool          # there was a bet to call when this action was taken
    to_call: int
    pot_before: int
    bet_frac: float       # size of the bet being faced, as fraction of pot before it
    raises_before: int    # voluntary raises earlier on this street
    allin: bool           # this action put the player all-in
    is_raise: bool
    first_action: bool    # player's first voluntary action this street


def cum_board(config: GameConfig, street: int) -> int:
    return sum(config.board_cards[: street + 1])


def replay(history: Sequence[ActionRecord], config: GameConfig,
           stacks_start: Sequence[int]) -> Iterator[Tuple[ActionRecord, Ctx]]:
    n = len(stacks_start)
    contrib = [0] * n
    street = -1
    cur = 0
    sbet = [0] * n
    raises = 0
    last_frac = 0.0
    acted: set = set()
    for rec in history:
        if rec.street != street:
            street = rec.street
            sbet = [0] * n
            cur = 0
            raises = 0
            last_frac = 0.0
            acted = set()
        if rec.kind.startswith("post"):
            contrib[rec.seat] += rec.amount
            if rec.kind != "post_ante":
                sbet[rec.seat] += rec.amount
                cur = max(cur, sbet[rec.seat])
            continue
        to_call = max(0, cur - sbet[rec.seat])
        facing = to_call > 0   # preflop: "facing a RAISE" is raises_before >= 1
        contrib[rec.seat] += rec.amount
        sbet[rec.seat] += rec.amount
        is_raise = rec.kind == "raise"
        allin = contrib[rec.seat] >= stacks_start[rec.seat] and rec.amount > 0
        ctx = Ctx(street, facing, to_call, rec.pot_before, last_frac, raises, allin, is_raise,
                  rec.seat not in acted)
        if is_raise:
            inc = sbet[rec.seat] - cur
            base = max(1, rec.pot_before + to_call)
            last_frac = inc / base
            cur = sbet[rec.seat]
            raises += 1
        acted.add(rec.seat)
        yield rec, ctx


def size_bucket(frac: float) -> int:
    return 0 if frac < 0.45 else (1 if frac < 0.9 else 2)


class OpponentModel:
    def __init__(self, pid: str):
        self.pid = pid
        self.hands = 0
        # preflop
        self.vpip = Stat(0.45, 10)
        self.pfr = Stat(0.25, 10)
        self.threebet = Stat(0.12, 10)
        self.fold_vs_raise_pre = Stat(0.40, 10)
        self.shove_pre = Stat(0.06, 12)
        # postflop
        self.bet_when_checked = Stat(0.40, 10)
        self.fold_vs_bet = Stat(0.40, 10)
        self.raise_vs_bet = Stat(0.12, 10)
        self.fold_vs_bet_size = [Stat(0.35, 8), Stat(0.42, 8), Stat(0.50, 8)]
        self.shove_post = Stat(0.05, 12)
        # showdown-derived
        self.bluff_shown = Stat(0.30, 6)      # aggressive postflop actions shown down weak
        self.weak_call_shown = Stat(0.35, 6)  # postflop calls shown down weak

    # ---------------------------------------------------------------- derived
    def fold_prob(self, bet_frac: float, preflop: bool = False) -> float:
        if preflop:
            return self.fold_vs_raise_pre.mean
        b = size_bucket(bet_frac)
        # blend size-specific and overall estimates
        s = self.fold_vs_bet_size[b]
        w = min(1.0, s.n / 15)
        base = (1 - w) * self.fold_vs_bet.mean + w * s.mean
        # bigger bets fold a bit more when we have little size-specific data
        adj = (1 - w) * 0.10 * (bet_frac - 0.66)
        return max(0.01, min(0.97, base + adj))

    def archetype(self) -> str:
        if self.hands < 8:
            return "unknown"
        if self.shove_pre.mean > 0.45:
            return "allin"
        if self.fold_vs_bet.mean < 0.18 and self.raise_vs_bet.mean < 0.12 and self.vpip.mean > 0.55:
            return "station"
        if self.pfr.mean > 0.5 or (self.bet_when_checked.mean > 0.7 and self.raise_vs_bet.mean > 0.3):
            return "maniac"
        if self.vpip.mean < 0.22:
            return "nit"
        if self.fold_vs_bet.mean > 0.6:
            return "folder"
        return "reg"

    def summary(self) -> str:
        return (f"{self.pid}[{self.archetype()} h={self.hands}] vpip={self.vpip} pfr={self.pfr} "
                f"3b={self.threebet} shove={self.shove_pre} fvb={self.fold_vs_bet} rvb={self.raise_vs_bet} "
                f"bwc={self.bet_when_checked} bluff={self.bluff_shown}")

    # ---------------------------------------------------------------- learning
    def observe(self, summary: HandSummary, seat: int) -> None:
        cfg = summary.config
        self.hands += 1
        stacks_start = summary.stacks_start or [cfg.starting_stack] * len(summary.player_ids)
        vp = pf = False
        had_pre_decision = False
        threebet_opp_done = False
        for rec, ctx in replay(summary.history, cfg, stacks_start):
            if rec.seat != seat:
                continue
            if ctx.street == 0:
                had_pre_decision = True
                if rec.kind in ("call", "raise"):
                    vp = True
                if rec.kind == "raise":
                    pf = True
                self.shove_pre.add(ctx.allin and rec.kind == "raise")
                if ctx.raises_before >= 1 and not threebet_opp_done:
                    threebet_opp_done = True
                    self.threebet.add(rec.kind == "raise")
                    self.fold_vs_raise_pre.add(rec.kind == "fold")
            else:
                if ctx.facing:
                    self.fold_vs_bet.add(rec.kind == "fold")
                    self.raise_vs_bet.add(rec.kind == "raise")
                    self.fold_vs_bet_size[size_bucket(ctx.bet_frac)].add(rec.kind == "fold")
                else:
                    self.bet_when_checked.add(rec.kind == "raise")
                self.shove_post.add(ctx.allin and rec.kind == "raise")
        if had_pre_decision:
            self.vpip.add(vp)
            self.pfr.add(pf)
        # showdown learning
        hole = summary.shown.get(seat)
        if hole and len(hole) == 2 and not cfg.omaha:
            for rec, ctx in replay(summary.history, cfg, stacks_start):
                if rec.seat != seat or ctx.street == 0 or rec.kind not in ("raise", "call"):
                    continue
                k = cum_board(cfg, ctx.street)
                board = summary.board[:k]
                if len(board) < 3:
                    continue
                hs = hand_strength_vs_range(hole, board, Range.full())
                if rec.kind == "raise":
                    self.bluff_shown.add(hs < 0.55)
                else:
                    self.weak_call_shown.add(hs < 0.5)


# ------------------------------------------------------------------ narrowing
def _sigmoid(x: float) -> float:
    if x < -30:
        return 0.0
    if x > 30:
        return 1.0
    return 1.0 / (1.0 + math.exp(-x))


def strength_percentiles(rng: Range, board: Sequence[int], dead: Sequence[int]) -> Dict[tuple, float]:
    """Weighted percentile (0 worst .. 1 best) of each combo's made hand on ``board`` within ``rng``."""
    d = set(board) | set(dead)
    b = list(board)
    vals = [(evaluate([c[0], c[1]] + b), c, w) for c, w in rng.w.items()
            if w > 0 and c[0] not in d and c[1] not in d]
    if not vals:
        return {}
    vals.sort()
    tot = sum(w for _, _, w in vals)
    out = {}
    acc = 0.0
    i = 0
    while i < len(vals):  # ties share the same midpoint percentile
        j = i
        grp = 0.0
        while j < len(vals) and vals[j][0] == vals[i][0]:
            grp += vals[j][2]
            j += 1
        mid = (acc + grp / 2) / tot
        for k in range(i, j):
            out[vals[k][1]] = mid
        acc += grp
        i = j
    return out


def narrow(rng: Range, board: Sequence[int], dead: Sequence[int], keep_top: float,
           floor: float = 0.12, temp: float = 0.08, trap: float = 0.0) -> Range:
    """Re-weight ``rng`` toward its strongest ``keep_top`` fraction on ``board``.

    floor: weight multiplier for hands far below the cut (bluffs / draws / mistakes)
    trap:  if > 0, the TOP of the range is down-weighted (used for passive actions).
    """
    if len(board) < 3:
        return rng
    pct = strength_percentiles(rng, board, dead)
    cut = 1.0 - max(0.02, min(0.98, keep_top))
    out = {}
    for c, x in pct.items():
        m = floor + (1 - floor) * _sigmoid((x - cut) / temp)
        if trap > 0:
            m *= 1.0 - trap * _sigmoid((x - 0.9) / 0.04)
        out[c] = rng.w[c] * m
    return Range(out)


def cap_top(rng: Range, board: Sequence[int], dead: Sequence[int], strength: float = 0.6) -> Range:
    """Passive action (check/call): strongest hands are less likely (would have raised)."""
    if len(board) < 3:
        return rng
    pct = strength_percentiles(rng, board, dead)
    return Range({c: rng.w[c] * (1.0 - strength * _sigmoid((x - 0.88) / 0.04)) for c, x in pct.items()})
