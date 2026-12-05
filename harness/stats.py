"""Statistics for poker results. Poker is NOISY: never trust a result without its CI.

Rules of thumb (heads-up NLHE, 200bb deep, std ~ 8-12 bb/hand without duplicate):
  * 1,000 hands -> 95% CI about ±60 bb/100 (useless for small edges)
  * duplicate cuts variance by 2-5x; 2,000 duplicate hands -> roughly ±10-25 bb/100
  * to detect a 5 bb/100 edge you need tens of thousands of duplicate hands
So: use the zoo to catch BIG regressions fast, and spend long runs only on
changes that matter.
"""
from __future__ import annotations

import math
from typing import Dict, Sequence


def summarize(xs: Sequence[float], scale: float = 100.0) -> Dict[str, float]:
    """Mean and 95% CI of per-hand results (in bb), reported per ``scale`` hands (bb/100)."""
    n = len(xs)
    if n == 0:
        return dict(n=0, mean=0.0, se=0.0, lo=0.0, hi=0.0, z=0.0)
    m = sum(xs) / n
    var = sum((x - m) ** 2 for x in xs) / max(1, n - 1)
    se = math.sqrt(var / n)
    z = m / se if se > 0 else (math.inf if m > 0 else (-math.inf if m < 0 else 0.0))
    return dict(n=n, mean=m * scale, se=se * scale, lo=(m - 1.96 * se) * scale,
                hi=(m + 1.96 * se) * scale, z=z, std=math.sqrt(var))


def p_value_two_sided(z: float) -> float:
    if math.isinf(z):
        return 0.0
    return math.erfc(abs(z) / math.sqrt(2))


def fmt(s: Dict[str, float]) -> str:
    sig = "**" if s["lo"] > 0 else ("!!" if s["hi"] < 0 else "  ")
    return f"{s['mean']:+8.1f} ± {1.96 * s['se']:6.1f} bb/100 {sig}"


def hands_needed(edge_bb100: float, std_bb: float, z: float = 1.96) -> int:
    """Hands needed so the CI half-width equals the edge you want to detect."""
    edge = edge_bb100 / 100
    return int(math.ceil((z * std_bb / edge) ** 2)) if edge > 0 else 10 ** 9
