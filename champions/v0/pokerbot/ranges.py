"""Hand ranges: parsing, top-X% ranges, weighted combos, sampling.

A ``Range`` is a weighted set of 2-card combos. Weights are in [0, 1] and are
interpreted as "probability the opponent holds this combo given their actions"
(up to normalisation). Opponent modelling (``pokerbot/opponent.py``) narrows
ranges by multiplying weights with action likelihoods.

Range strings (PokerStove-like):
    "AA, KK, AKs"     explicit classes
    "TT+"             TT, JJ, QQ, KK, AA
    "A5s+"            A5s..AKs (kicker climbs up to just below the top card)
    "A2s-A5s"         dash ranges
    "AKo:0.5"         weight suffix
    "random" / "100%" every combo
    "15%"             top 15% of combos by preflop strength
"""
from __future__ import annotations

import random
from bisect import bisect_right
from itertools import accumulate
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .cards import ALL_COMBOS, RANK_INDEX, RANKS, all_hand_classes, class_combos, hand_class

Combo = Tuple[int, int]

# Preflop ordering used for "top X%" ranges. Replaced at import by the
# precomputed equity-vs-random ordering if data/preflop_equity.json exists
# (see pokerbot/preflop.py); this fallback is a Chen-formula-like heuristic.


def _heuristic_score(label: str) -> float:
    r1, r2 = RANK_INDEX[label[0]], RANK_INDEX[label[1]]
    hi = r1 + 2
    score = {14: 10, 13: 8, 12: 7, 11: 6}.get(hi, hi / 2)
    if r1 == r2:
        return max(5, score * 2)
    if label[2] == "s":
        score += 2
    gap = r1 - r2 - 1
    score -= [0, 1, 2, 4, 5][min(gap, 4)]
    if gap <= 1 and r1 < 10:
        score += 1
    return score


_ORDER: List[str] = sorted(all_hand_classes(), key=_heuristic_score, reverse=True)


def set_preflop_order(order: Sequence[str]) -> None:
    """Install a strength ordering of the 169 classes (strongest first)."""
    global _ORDER
    assert len(order) == 169
    _ORDER = list(order)


def preflop_order() -> List[str]:
    return list(_ORDER)


def class_percentile() -> Dict[str, float]:
    """Map class -> fraction of combos ranked strictly better (0.0 = best hand)."""
    out, acc = {}, 0
    for lab in _ORDER:
        out[lab] = acc / 1326
        acc += len(class_combos(lab))
    return out


def _expand_token(tok: str) -> List[str]:
    tok = tok.strip()
    if not tok:
        return []
    if "-" in tok:
        a, b = [t.strip() for t in tok.split("-")]
        if len(a) == 2 and a[0] == a[1]:  # pairs: 22-55
            lo, hi = sorted([RANK_INDEX[a[0]], RANK_INDEX[b[0]]])
            return [RANKS[r] * 2 for r in range(lo, hi + 1)]
        # A2s-A5s : same top card, kicker range
        top = a[0]
        suf = a[2] if len(a) > 2 else ""
        lo, hi = sorted([RANK_INDEX[a[1]], RANK_INDEX[b[1]]])
        return [top + RANKS[r] + suf for r in range(lo, hi + 1)] if suf else \
            [top + RANKS[r] + s for r in range(lo, hi + 1) for s in "so"]
    if tok.endswith("+"):
        base = tok[:-1]
        if len(base) == 2 and base[0] == base[1]:
            return [RANKS[r] * 2 for r in range(RANK_INDEX[base[0]], 13)]
        top, kick = RANK_INDEX[base[0]], RANK_INDEX[base[1]]
        sufs = base[2] if len(base) > 2 else "so"
        return [RANKS[top] + RANKS[k] + s for k in range(kick, top) for s in sufs]
    if len(tok) == 2 and tok[0] != tok[1]:
        return [tok + "s", tok + "o"]
    return [tok]


class Range:
    """Weighted combo range over the 1326 two-card combos."""

    __slots__ = ("w",)

    def __init__(self, weights: Optional[Dict[Combo, float]] = None):
        self.w: Dict[Combo, float] = dict(weights) if weights else {}

    # ---------- constructors ----------
    @classmethod
    def full(cls) -> "Range":
        return cls({c: 1.0 for c in ALL_COMBOS})

    @classmethod
    def from_classes(cls, labels: Dict[str, float] | Iterable[str]) -> "Range":
        if not isinstance(labels, dict):
            labels = {lab: 1.0 for lab in labels}
        w = {}
        for lab, wt in labels.items():
            for a, b in class_combos(lab):
                w[(min(a, b), max(a, b))] = wt
        return cls(w)

    @classmethod
    def top_percent(cls, pct: float) -> "Range":
        """Top ``pct`` (0..1) of combos by preflop strength. Partial last class weighted."""
        target = max(0.0, min(1.0, pct)) * 1326
        w, acc = {}, 0.0
        for lab in _ORDER:
            combos = class_combos(lab)
            if acc >= target:
                break
            frac = min(1.0, (target - acc) / len(combos))
            for a, b in combos:
                w[(min(a, b), max(a, b))] = frac
            acc += len(combos)
        return cls(w)

    @classmethod
    def parse(cls, s: str) -> "Range":
        s = s.strip()
        if s.lower() in ("random", "any", "100%", "all"):
            return cls.full()
        if s.endswith("%") and "," not in s:
            return cls.top_percent(float(s[:-1]) / 100)
        labels: Dict[str, float] = {}
        for tok in s.split(","):
            wt = 1.0
            if ":" in tok:
                tok, wts = tok.split(":")
                wt = float(wts)
            for lab in _expand_token(tok):
                labels[lab] = wt
        return cls.from_classes(labels)

    # ---------- ops ----------
    def copy(self) -> "Range":
        return Range(self.w)

    def remove_dead(self, dead: Iterable[int]) -> "Range":
        d = set(dead)
        return Range({c: x for c, x in self.w.items() if c[0] not in d and c[1] not in d and x > 0})

    def total(self) -> float:
        return sum(self.w.values())

    def size_fraction(self) -> float:
        return self.total() / 1326

    def normalize(self) -> "Range":
        t = self.total()
        return Range({c: x / t for c, x in self.w.items()}) if t > 0 else Range()

    def mix(self, other: "Range", alpha: float) -> "Range":
        """(1-alpha)*self + alpha*other. Useful to keep a floor of 'anything'."""
        keys = set(self.w) | set(other.w)
        return Range({k: (1 - alpha) * self.w.get(k, 0.0) + alpha * other.w.get(k, 0.0) for k in keys})

    def class_weights(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        for (a, b), x in self.w.items():
            lab = hand_class(a, b)
            out[lab] = out.get(lab, 0.0) + x
        return out

    def sampler(self, dead: Iterable[int] = ()) -> "RangeSampler":
        return RangeSampler(self, dead)

    def __len__(self) -> int:
        return sum(1 for x in self.w.values() if x > 0)

    def __repr__(self) -> str:
        return f"Range({len(self)} combos, {self.size_fraction():.1%} of all)"


class RangeSampler:
    """Fast repeated sampling of combos from a range, excluding dead cards."""

    __slots__ = ("combos", "cum", "total")

    def __init__(self, rng_: Range, dead: Iterable[int] = ()):
        d = set(dead)
        items = [(c, x) for c, x in rng_.w.items() if x > 0 and c[0] not in d and c[1] not in d]
        if not items:  # degenerate: fall back to anything alive
            items = [(c, 1.0) for c in ALL_COMBOS if c[0] not in d and c[1] not in d]
        self.combos = [c for c, _ in items]
        self.cum = list(accumulate(x for _, x in items))
        self.total = self.cum[-1]

    def sample(self, r: random.Random, used: set | None = None, tries: int = 25) -> Optional[Combo]:
        combos, cum, total = self.combos, self.cum, self.total
        last = len(combos) - 1
        for _ in range(tries):
            i = bisect_right(cum, r.random() * total)
            c = combos[i if i <= last else last]
            if used is None or (c[0] not in used and c[1] not in used):
                return c
        return None
