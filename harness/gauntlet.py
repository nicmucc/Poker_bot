"""Gauntlet: evaluate one bot (hero) against the opponent zoo, in parallel, with CIs.

Examples
  python -m harness.gauntlet --hero apex                          # HU vs whole zoo
  python -m harness.gauntlet --hero apex --opponents station,allin --hands 4000
  python -m harness.gauntlet --hero "apex:bluff_scale=0.7" --quick
  python -m harness.gauntlet --hero apex --players 6 --tables 12  # 6-max tables, random zoo seats
  python -m harness.gauntlet --hero apex --config configs/event.json

Reads the game rules from --config (default configs/event.json). Writes a JSON
record to results/ and prints a markdown table. Exit code 1 if the hero had any
errors or timeouts (so scripts and hooks can gate on it).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import fields
from typing import Dict, List

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pokerbot.config import GameConfig  # noqa: E402

from .match import run_match  # noqa: E402
from .registry import zoo_names  # noqa: E402
from .stats import fmt, summarize  # noqa: E402

DEFAULT_CONFIG = os.path.join(ROOT, "configs", "event.json")


def load_config(path: str | None, players: int | None = None) -> GameConfig:
    kw = {}
    if path and os.path.exists(path):
        with open(path) as f:
            raw = json.load(f)
        names = {f.name for f in fields(GameConfig)}
        kw = {k: (tuple(v) if k == "board_cards" else v) for k, v in raw.items() if k in names}
    cfg = GameConfig(**kw)
    if players:
        cfg.n_players = players
    return cfg


def _job(args):
    specs, cfg_dict, hands, seed, dup, timeout, clock = args
    cfg_dict = dict(cfg_dict)
    cfg_dict["board_cards"] = tuple(cfg_dict["board_cards"])
    cfg = GameConfig(**cfg_dict)
    res = run_match(specs, cfg, hands, seed=seed, duplicate=dup, action_timeout=timeout, clock=clock)
    return specs, res


def gauntlet(hero: str, opponents: List[str], cfg: GameConfig, hands: int, chunk: int, seed: int,
             procs: int, duplicate: bool = True, tables: int = 0, timeout=None, clock=None) -> Dict:
    jobs = []
    if cfg.n_players == 2:
        for opp in opponents:
            k = max(1, -(-hands // chunk))  # ceil
            for c in range(k):
                n_c = min(chunk, hands - c * chunk)
                jobs.append(([hero, opp], cfg.to_dict(), n_c, seed * 1000 + c, duplicate, timeout, clock))
    else:
        r = random.Random(seed)
        for t in range(max(1, tables)):
            others = [r.choice(opponents) for _ in range(cfg.n_players - 1)]
            jobs.append(([hero] + others, cfg.to_dict(), chunk, seed * 1000 + t, duplicate, timeout, clock))

    hero_hands: Dict[str, List[float]] = {}
    meta = {"errors": 0, "timeouts": 0, "avg_think_ms": [], "max_think_ms": 0.0}
    with ProcessPoolExecutor(max_workers=procs) as ex:
        for specs, res in ex.map(_job, jobs):
            hl = res.labels[0]
            key = specs[1] if cfg.n_players == 2 else f"{cfg.n_players}p table (random zoo seats)"
            hero_hands.setdefault(key, []).extend(res.per_hand[hl])
            meta["errors"] += res.errors.get(hl, 0)
            meta["timeouts"] += res.timeouts.get(hl, 0)
            meta["avg_think_ms"].append(res.avg_think_ms.get(hl, 0.0))
            meta["max_think_ms"] = max(meta["max_think_ms"], res.max_think_ms.get(hl, 0.0))
    rows = {k: summarize(v) for k, v in hero_hands.items()}
    allx = [x for v in hero_hands.values() for x in v]
    # "zoo average" weights every opponent equally
    zoo_avg = sum(r["mean"] for r in rows.values()) / max(1, len(rows))
    meta["avg_think_ms"] = sum(meta["avg_think_ms"]) / max(1, len(meta["avg_think_ms"]))
    return dict(hero=hero, rows=rows, overall=summarize(allx), zoo_avg=zoo_avg, meta=meta,
                config=cfg.to_dict(), hands=hands, duplicate=duplicate, seed=seed,
                raw=hero_hands)  # per-hand results (bb), aligned by seed -> enables paired comparisons


def print_report(rep: Dict) -> None:
    print(f"\n### Gauntlet: `{rep['hero']}`  ({rep['config']['n_players']}p, "
          f"{rep['config']['starting_stack'] / rep['config']['big_blind']:.0f}bb, "
          f"{'duplicate' if rep['duplicate'] else 'plain'}, seed {rep['seed']})\n")
    print("| opponent | hero result (95% CI) | hands |")
    print("|---|---|---|")
    for k, s in sorted(rep["rows"].items(), key=lambda kv: kv[1]["mean"]):
        print(f"| {k} | {fmt(s)} | {s['n']} |")
    m = rep["meta"]
    print(f"\nzoo average: {rep['zoo_avg']:+.1f} bb/100   overall: {fmt(rep['overall'])}")
    print(f"errors: {m['errors']}  timeouts: {m['timeouts']}  avg think: {m['avg_think_ms']:.1f} ms  "
          f"max think: {m['max_think_ms']:.0f} ms")
    print("(** = significantly winning, !! = significantly losing)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hero", default="apex")
    ap.add_argument("--opponents", default="zoo", help="'zoo' or comma-separated specs")
    ap.add_argument("--hands", type=int, default=2000, help="hands per opponent (HU)")
    ap.add_argument("--chunk", type=int, default=500, help="hands per independent match (parallel unit)")
    ap.add_argument("--players", type=int, default=None, help="override n_players (>2 = table mode)")
    ap.add_argument("--tables", type=int, default=8, help="table mode: number of table matches")
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--procs", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--no-duplicate", action="store_true")
    ap.add_argument("--timeout", type=float, default=None, help="per-action timeout (s)")
    ap.add_argument("--clock", type=float, default=None, help="time bank per bot per match (s)")
    ap.add_argument("--quick", action="store_true", help="smoke run: 300 hands per opponent")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)

    cfg = load_config(a.config, a.players)
    opps = zoo_names() if a.opponents == "zoo" else [s.strip() for s in a.opponents.split(",")]
    hands = 300 if a.quick else a.hands
    chunk = min(a.chunk, hands)
    t0 = time.time()
    rep = gauntlet(a.hero, opps, cfg, hands, chunk, a.seed, a.procs, not a.no_duplicate,
                   a.tables, a.timeout, a.clock)
    rep["seconds"] = round(time.time() - t0, 1)
    print_report(rep)
    print(f"({rep['seconds']}s)")
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    out = a.out or os.path.join(ROOT, "results", f"gauntlet_{time.strftime('%m%d_%H%M%S')}_"
                                f"{a.hero.replace(':', '_').replace(',', '_').replace('=', '-')[:60]}.json")
    with open(out, "w") as f:
        json.dump({k: v for k, v in rep.items() if k != "raw"}, f, indent=1)
    return 1 if (rep["meta"]["errors"] or rep["meta"]["timeouts"]) else 0


if __name__ == "__main__":
    sys.exit(main())
