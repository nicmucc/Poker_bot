"""Champion vs challenger gate. The ONLY way a strategy change gets accepted.

  python -m harness.compare --challenger apex --champion champion:v1
  python -m harness.compare --challenger "apex:bluff_scale=0.8" --champion apex --hands 6000

Runs (1) a duplicate head-to-head and (2) both bots through the same zoo
gauntlet (same seeds => paired comparison). Verdict:

  ACCEPT        head-to-head significantly positive, OR zoo average improves by
                more than its noise while head-to-head is not significantly negative,
                AND no zoo opponent got significantly worse, AND zero errors/timeouts.
  REJECT        head-to-head significantly negative, any error/timeout, or a
                significant regression vs any zoo opponent.
  INCONCLUSIVE  otherwise -> run more hands, or keep the simpler version.

Exit code: 0 ACCEPT, 1 REJECT, 2 INCONCLUSIVE.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from .gauntlet import DEFAULT_CONFIG, gauntlet, load_config  # noqa: E402
from .registry import zoo_names  # noqa: E402
from .stats import fmt, summarize  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--challenger", required=True)
    ap.add_argument("--champion", required=True)
    ap.add_argument("--hands", type=int, default=3000, help="head-to-head hands")
    ap.add_argument("--zoo-hands", type=int, default=1000, help="hands per zoo opponent")
    ap.add_argument("--opponents", default="zoo")
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--procs", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--chunk", type=int, default=500)
    a = ap.parse_args(argv)
    t0 = time.time()

    cfg = load_config(a.config, 2)
    opps = zoo_names() if a.opponents == "zoo" else a.opponents.split(",")

    h2h = gauntlet(a.challenger, [a.champion], cfg, a.hands, min(a.chunk, a.hands), a.seed, a.procs)
    s_h2h = list(h2h["rows"].values())[0]
    g_ch = gauntlet(a.challenger, opps, cfg, a.zoo_hands, min(a.chunk, a.zoo_hands), a.seed + 1, a.procs)
    g_cp = gauntlet(a.champion, opps, cfg, a.zoo_hands, min(a.chunk, a.zoo_hands), a.seed + 1, a.procs)

    print(f"\n## Challenger `{a.challenger}` vs champion `{a.champion}`\n")
    print(f"head-to-head (challenger's result): {fmt(s_h2h)}  [{s_h2h['n']} hands]\n")
    print("| opponent | challenger | champion | paired diff (95% CI) |")
    print("|---|---|---|---|")
    regress = False
    per_hand_zoo = None
    for opp in opps:
        c, p = g_ch["rows"][opp], g_cp["rows"][opp]
        # Same seeds => same cards and same zoo-bot randomness: compare hand by hand (paired).
        rc, rp = g_ch["raw"][opp], g_cp["raw"][opp]
        dl = [x - y for x, y in zip(rc, rp)]
        ds = summarize(dl)
        d, se = ds["mean"], ds["se"]
        per_hand_zoo = dl if per_hand_zoo is None else [a + b for a, b in zip(per_hand_zoo, dl)]
        flag = ""
        if ds["hi"] < 0:
            regress, flag = True, " !! regression"
        elif ds["lo"] > 0:
            flag = " ** better"
        print(f"| {opp} | {c['mean']:+.1f} | {p['mean']:+.1f} | {d:+.1f} ± {1.96 * se:.1f}{flag} |")
    zs = summarize([x / len(opps) for x in per_hand_zoo])
    zd, zse = zs["mean"], zs["se"]
    errs = g_ch["meta"]["errors"] + g_ch["meta"]["timeouts"] + h2h["meta"]["errors"] + h2h["meta"]["timeouts"]
    print(f"\nzoo average diff: {zd:+.1f} ± {1.96 * zse:.1f} bb/100   challenger errors+timeouts: {errs}   "
          f"think avg/max: {g_ch['meta']['avg_think_ms']:.1f}/{g_ch['meta']['max_think_ms']:.0f} ms")

    if errs or s_h2h["hi"] < 0 or regress:
        verdict, code = "REJECT", 1
    elif s_h2h["lo"] > 0 or (zd - 1.96 * zse > 0 and s_h2h["mean"] > -s_h2h["se"]):
        verdict, code = "ACCEPT", 0
    else:
        verdict, code = "INCONCLUSIVE", 2
    print(f"\nVERDICT: {verdict}   ({time.time() - t0:.0f}s)")
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    with open(os.path.join(ROOT, "results", f"compare_{time.strftime('%m%d_%H%M%S')}.json"), "w") as f:
        json.dump(dict(challenger=a.challenger, champion=a.champion, verdict=verdict, h2h=s_h2h,
                       zoo_diff=zd, zoo_diff_se=zse, challenger_zoo=g_ch["rows"], champion_zoo=g_cp["rows"]),
                  f, indent=1)
    return code


if __name__ == "__main__":
    sys.exit(main())
