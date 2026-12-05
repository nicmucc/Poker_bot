"""Equity estimation: Monte Carlo vs random hands or weighted ranges, exact on the river.

``equity(hole, board, ...)`` returns hero's expected pot *share* in [0, 1]
(wins count 1, k-way ties count 1/k). All functions accept a time limit so the
bot can never blow its clock: Monte Carlo stops at ``iters`` or ``time_limit``,
whichever comes first, and returns the estimate so far.

Standard error of an MC estimate with n samples is about sqrt(p(1-p)/n):
  n=500 -> ±2.2%, n=2000 -> ±1.1%, n=10000 -> ±0.5%.
"""
from __future__ import annotations

import random
import time
from typing import List, Optional, Sequence

from .evaluator import NOFLUSH, RK, SK, evaluate, evaluate_keys, evaluate_omaha
from .ranges import Range, RangeSampler

_DEFAULT_RNG = random.Random()


def equity(
    hole: Sequence[int],
    board: Sequence[int] = (),
    opp_ranges: Optional[Sequence[Optional[Range]]] = None,
    n_opp: int = 1,
    iters: int = 2000,
    time_limit: Optional[float] = None,
    rng: Optional[random.Random] = None,
    board_size: int = 5,
    opp_hole_n: Optional[int] = None,
    omaha: bool = False,
) -> float:
    """Hero equity vs ``n_opp`` opponents (or one per entry of ``opp_ranges``; None = random).

    Fast path: 2-card hands, <= 7 cards evaluated, random or range opponents.
    General path: any hole count (``opp_hole_n``), Omaha evaluation, bigger boards.
    """
    r = rng or _DEFAULT_RNG
    hole = list(hole)
    board = list(board)
    if opp_ranges is not None:
        n_opp = len(opp_ranges)
    if n_opp <= 0:
        return 1.0
    ohn = opp_hole_n if opp_hole_n is not None else len(hole)
    need = board_size - len(board)
    known = set(hole) | set(board)
    deck = [c for c in range(52) if c not in known]

    # Exact river evaluation vs a single range is cheap and noise-free.
    if need == 0 and n_opp == 1 and opp_ranges is not None and opp_ranges[0] is not None \
            and ohn == 2 and not omaha and len(hole) + len(board) <= 7:
        return equity_exact_river(hole, board, opp_ranges[0])

    general = omaha or ohn != 2 or len(hole) + board_size > 7
    samplers: List[Optional[RangeSampler]] = []
    if opp_ranges is not None and ohn == 2:
        samplers = [rg.sampler(known) if rg is not None else None for rg in opp_ranges]
    else:
        samplers = [None] * n_opp
    n_random = sum(1 for s in samplers if s is None)
    any_range = n_random < n_opp

    deadline = (time.perf_counter() + time_limit) if time_limit else None
    total = 0.0
    done = 0

    # Pre-accumulate hero + known board keys for the fast path.
    brk = sum(RK[c] for c in board)
    bsk = sum(SK[c] for c in board)
    hrk = brk + sum(RK[c] for c in hole)
    hsk = bsk + sum(SK[c] for c in hole)
    sample = r.sample

    for it in range(iters):
        if deadline is not None and (it & 63) == 0 and it and time.perf_counter() > deadline:
            break
        # --- deal opponents + runout ---
        opp_hands: List[Sequence[int]] = []
        if any_range:
            used = set()
            ok = True
            for s in samplers:
                if s is not None:
                    c = s.sample(r, used)
                    if c is None:
                        ok = False
                        break
                    used.add(c[0]); used.add(c[1])
                    opp_hands.append(c)
            if not ok:
                continue
            pool = [c for c in deck if c not in used] if used else deck
        else:
            pool = deck
        drawn = sample(pool, need + ohn * n_random)
        runout = drawn[:need]
        pos = need
        for _ in range(n_random):
            opp_hands.append(drawn[pos:pos + ohn])
            pos += ohn

        # --- evaluate ---
        if general:
            full_board = board + runout
            if omaha:
                hv = evaluate_omaha(hole, full_board)
                ovs = [evaluate_omaha(list(h), full_board) for h in opp_hands]
            else:
                hv = evaluate(hole + full_board)
                ovs = [evaluate(list(h) + full_board) for h in opp_hands]
        else:
            rrk = 0
            rsk = 0
            for c in runout:
                rrk += RK[c]
                rsk += SK[c]
            full_board = board + runout
            hv = evaluate_keys(hrk + rrk, hsk + rsk, hole + full_board)
            ovs = []
            b_rk, b_sk = brk + rrk, bsk + rsk
            for h in opp_hands:
                a, b = h[0], h[1]
                ovs.append(evaluate_keys(b_rk + RK[a] + RK[b], b_sk + SK[a] + SK[b], [a, b] + full_board))
        best_opp = max(ovs)
        if hv > best_opp:
            total += 1.0
        elif hv == best_opp:
            total += 1.0 / (1 + sum(1 for v in ovs if v == hv))
        done += 1
    return total / done if done else 0.5


def equity_exact_river(hole: Sequence[int], board: Sequence[int], opp_range: Range) -> float:
    """Exact equity on a complete board vs a weighted range (one opponent)."""
    dead = set(hole) | set(board)
    hv = evaluate(list(hole) + list(board))
    brk = sum(RK[c] for c in board)
    bsk = sum(SK[c] for c in board)
    b = list(board)
    win = tot = 0.0
    for (a, c), w in opp_range.w.items():
        if w <= 0 or a in dead or c in dead:
            continue
        ov = evaluate_keys(brk + RK[a] + RK[c], bsk + SK[a] + SK[c], [a, c] + b)
        tot += w
        if hv > ov:
            win += w
        elif hv == ov:
            win += 0.5 * w
    return win / tot if tot > 0 else 0.5


def hand_strength_vs_range(hole: Sequence[int], board: Sequence[int], opp_range: Range) -> float:
    """Current-board strength (no future cards): P(hero currently ahead) vs a range."""
    if len(board) < 3:
        raise ValueError("needs a flop")
    dead = set(hole) | set(board)
    hv = evaluate(list(hole) + list(board))
    b = list(board)
    win = tot = 0.0
    for (a, c), w in opp_range.w.items():
        if w <= 0 or a in dead or c in dead:
            continue
        ov = evaluate([a, c] + b)
        tot += w
        win += w if hv > ov else (0.5 * w if hv == ov else 0.0)
    return win / tot if tot > 0 else 0.5


def combo_strengths(board: Sequence[int], opp_range: Range, dead: Sequence[int] = ()) -> dict:
    """Map combo -> made-hand value on the current board (>= 3 cards). Used for range narrowing."""
    d = set(board) | set(dead)
    b = list(board)
    return {cmb: evaluate([cmb[0], cmb[1]] + b) for cmb, w in opp_range.w.items()
            if w > 0 and cmb[0] not in d and cmb[1] not in d}
