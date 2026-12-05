"""Precompute lookup tables into data/ (run once; ~2-4 min on a laptop).

Outputs
  data/preflop_equity.json   equity of each of the 169 classes vs 1..8 random opponents,
                             plus a strength ordering (used for top-X% ranges)
  data/hu_equity_matrix.json 169x169 heads-up all-in preflop equity (class vs class)
                             plus compatible-combo counts (card removal)

Then run ``python -m pokerbot.solver.pushfold`` to solve push/fold Nash charts.

Usage:  python scripts/build_tables.py [--quick]
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pokerbot.cards import all_hand_classes, class_combos  # noqa: E402
from pokerbot.equity import equity  # noqa: E402
from pokerbot.evaluator import RK, SK, evaluate_keys  # noqa: E402

CLASSES = all_hand_classes()


def _vs_random_job(args):
    label, n_opp, iters, seed = args
    r = random.Random(seed)
    combos = class_combos(label)
    # average over specific combos to remove suit bias
    per = max(1, iters // len(combos))
    tot = 0.0
    for c in combos:
        tot += equity(list(c), [], n_opp=n_opp, iters=per, rng=r)
    return label, n_opp, tot / len(combos)


def _matrix_row_job(args):
    i, iters, seed = args
    r = random.Random(seed)
    a_lab = CLASSES[i]
    a_combos = class_combos(a_lab)
    row_eq, row_n = [], []
    for j, b_lab in enumerate(CLASSES):
        b_combos = class_combos(b_lab)
        pairs = [(a, b) for a in a_combos for b in b_combos if not (set(a) & set(b))]
        row_n.append(len(pairs))
        if not pairs:
            row_eq.append(0.5)
            continue
        tot = 0.0
        for _ in range(iters):
            (a1, a2), (b1, b2) = pairs[int(r.random() * len(pairs))]
            dead = {a1, a2, b1, b2}
            board = r.sample([c for c in range(52) if c not in dead], 5)
            brk = sum(RK[c] for c in board)
            bsk = sum(SK[c] for c in board)
            hv = evaluate_keys(brk + RK[a1] + RK[a2], bsk + SK[a1] + SK[a2], [a1, a2] + board)
            ov = evaluate_keys(brk + RK[b1] + RK[b2], bsk + SK[b1] + SK[b2], [b1, b2] + board)
            tot += 1.0 if hv > ov else (0.5 if hv == ov else 0.0)
        row_eq.append(tot / iters)
    return i, row_eq, row_n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="fewer samples (for CI / smoke tests)")
    ap.add_argument("--procs", type=int, default=os.cpu_count() or 2)
    args = ap.parse_args()
    q = args.quick
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)

    t0 = time.time()
    jobs = []
    for k, lab in enumerate(CLASSES):
        for n in range(1, 9):
            iters = (2000 if q else 24000) if n == 1 else (600 if q else (6000 if n <= 5 else 3000))
            jobs.append((lab, n, iters, 1000 * k + n))
    with Pool(args.procs) as pool:
        res = pool.map(_vs_random_job, jobs, chunksize=8)
    vs = {str(n): {} for n in range(1, 9)}
    for lab, n, e in res:
        vs[str(n)][lab] = round(e, 5)
    # Strength order: blend HU and 3-way equity (rewards playability multiway a bit)
    order = sorted(CLASSES, key=lambda l: 0.7 * vs["1"][l] + 0.3 * vs["2"][l] * 1.5, reverse=True)
    with open(os.path.join(ROOT, "data", "preflop_equity.json"), "w") as f:
        json.dump({"classes": CLASSES, "vs_random": vs, "order": order}, f)
    print(f"preflop_equity.json done in {time.time() - t0:.0f}s")

    t0 = time.time()
    iters = 200 if q else 1500
    with Pool(args.procs) as pool:
        rows = pool.map(_matrix_row_job, [(i, iters, 7 + i) for i in range(169)], chunksize=4)
    rows.sort()
    eq = [r[1] for r in rows]
    nn = [r[2] for r in rows]
    # enforce antisymmetry eq[i][j] + eq[j][i] = 1 by averaging the two estimates
    for i in range(169):
        for j in range(i, 169):
            if i == j:
                eq[i][j] = 0.5
            else:
                m = 0.5 * (eq[i][j] + 1 - eq[j][i])
                eq[i][j], eq[j][i] = round(m, 4), round(1 - m, 4)
    with open(os.path.join(ROOT, "data", "hu_equity_matrix.json"), "w") as f:
        json.dump({"classes": CLASSES, "equity": eq, "combo_pairs": nn, "iters": iters}, f)
    print(f"hu_equity_matrix.json done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
