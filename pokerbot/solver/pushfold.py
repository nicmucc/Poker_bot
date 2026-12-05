"""Heads-up push/fold Nash equilibrium solver (SB/button shoves or folds; BB calls or folds).

Uses data/hu_equity_matrix.json (169x169 all-in equities + compatible combo
counts, so card removal is exact at the class level). Solved with fictitious
play, which converges to Nash in two-player zero-sum games.

Why it matters: below ~15bb effective, push/fold Nash is close to optimal and
*unexploitable*; above ~20bb it gets too tight/loose to use alone. Short
stacks are common in elimination formats and after big pots.

Run:  python -m pokerbot.solver.pushfold        (writes data/pushfold_hu.json)
"""
from __future__ import annotations

import json
import os
import sys
from typing import Dict, List, Tuple

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data")


def load_matrix():
    with open(os.path.join(DATA_DIR, "hu_equity_matrix.json")) as f:
        m = json.load(f)
    return m["classes"], m["equity"], m["combo_pairs"]


def solve(stack_bb: float, classes, eq, npairs, iters: int = 400, sb: float = 0.5, bb: float = 1.0,
          ante: float = 0.0) -> Tuple[List[float], List[float], float]:
    """Return (push_freq[169], call_freq[169], sb_ev_bb).

    stack_bb = effective stack in big blinds INCLUDING the posted blinds.
    Payoffs are SB's change in chips (in bb) from the start of the hand.
    """
    n = len(classes)
    S = stack_bb
    dead = 2 * ante
    fold_sb = -(sb + ante)            # SB folds: loses blind + ante
    steal = bb + ante                 # BB folds to shove: SB wins BB's blind + ante
    # P(opp class | my class) from compatible combo counts
    row_tot = [sum(npairs[i]) for i in range(n)]
    push = [1.0] * n
    call = [0.5] * n
    push_avg = [0.0] * n
    call_avg = [0.0] * n
    for t in range(1, iters + 1):
        # SB best response to call_avg (or call for t==1)
        cstrat = call_avg if t > 1 else call
        br_push = []
        for i in range(n):
            ev = 0.0
            for j in range(n):
                w = npairs[i][j]
                if not w:
                    continue
                c = cstrat[j]
                ev += w * ((1 - c) * steal + c * (eq[i][j] * (2 * S + dead) - S))
            ev /= row_tot[i]
            br_push.append(1.0 if ev > fold_sb else 0.0)
        for i in range(n):
            push_avg[i] += (br_push[i] - push_avg[i]) / t
        # BB best response to push_avg
        br_call = []
        for j in range(n):
            num = 0.0
            wsum = 0.0
            for i in range(n):
                w = npairs[i][j] * push_avg[i]
                if not w:
                    continue
                wsum += w
                num += w * ((1 - eq[i][j]) * (2 * S + dead) - S)
            ev_call = num / wsum if wsum > 0 else -S
            br_call.append(1.0 if ev_call > -(bb + ante) else 0.0)
        for j in range(n):
            call_avg[j] += (br_call[j] - call_avg[j]) / t
    # SB EV under the averaged profile
    tot_w = sum(row_tot)
    ev_sb = 0.0
    for i in range(n):
        ev_push = 0.0
        for j in range(n):
            w = npairs[i][j]
            if w:
                c = call_avg[j]
                ev_push += w * ((1 - c) * steal + c * (eq[i][j] * (2 * S + dead) - S))
        ev_push /= row_tot[i]
        p = push_avg[i]
        ev_sb += row_tot[i] / tot_w * (p * ev_push + (1 - p) * fold_sb)
    return push_avg, call_avg, ev_sb


def main(stacks=None, iters: int = 400) -> Dict[str, dict]:
    classes, eq, npairs = load_matrix()
    stacks = stacks or list(range(1, 31))
    out: Dict[str, dict] = {}
    for S in stacks:
        p, c, ev = solve(S, classes, eq, npairs, iters=iters)
        out[str(S)] = {
            "push": {classes[i]: round(p[i], 3) for i in range(169) if p[i] > 0.01},
            "call": {classes[i]: round(c[i], 3) for i in range(169) if c[i] > 0.01},
            "sb_ev_bb": round(ev, 4),
        }
        tot = 1326
        from pokerbot.cards import class_combos
        pp = sum(len(class_combos(k)) * v for k, v in out[str(S)]["push"].items()) / tot
        cc = sum(len(class_combos(k)) * v for k, v in out[str(S)]["call"].items()) / tot
        print(f"{S:>3}bb  push {pp:6.1%}  call {cc:6.1%}  SB EV {ev:+.3f}bb", flush=True)
    with open(os.path.join(DATA_DIR, "pushfold_hu.json"), "w") as f:
        json.dump(out, f)
    return out


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(DATA_DIR))
    main()
