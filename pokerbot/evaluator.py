"""Fast pure-Python poker hand evaluator (no dependencies).

``evaluate(cards)`` returns an int; HIGHER IS BETTER. Works for 5..9 cards
(best 5-card hand). Typical cost for 7 cards: ~1 µs (two table lookups).

How it works
------------
* Every card contributes ``5**rank`` to a *rank key*. Since a rank appears at
  most 4 times, the key is the base-5 encoding of the rank-count vector, so it
  uniquely identifies the rank multiset. Non-flush hands are a single dict
  lookup ``NOFLUSH[rank_key]`` (table built once at import, ~0.3 s).
* Every card contributes ``1 << (4*suit)`` to a *suit key*. Adding 3 to every
  nibble sets bit 3 of a nibble iff that suit has >= 5 cards, so
  ``(suit_key + 0x3333) & 0x8888`` detects a flush with one add + one and.
* Flush hands index ``FLUSH[rank_mask_of_flush_suit]`` (8192-entry list).

Value layout: ``category << 20 | k1 << 16 | k2 << 12 | k3 << 8 | k4 << 4 | k5``
where k1..k5 are tie-break ranks (0..12) in significance order.
"""
from __future__ import annotations

from itertools import combinations
from typing import Dict, List, Sequence

HIGH_CARD, PAIR, TWO_PAIR, TRIPS, STRAIGHT, FLUSH_CAT, FULL_HOUSE, QUADS, STRAIGHT_FLUSH = range(9)
CATEGORY_NAMES = [
    "High Card", "Pair", "Two Pair", "Three of a Kind", "Straight",
    "Flush", "Full House", "Four of a Kind", "Straight Flush",
]

RK: List[int] = [5 ** (c >> 2) for c in range(52)]          # rank-key contribution
SK: List[int] = [1 << (4 * (c & 3)) for c in range(52)]     # suit-key contribution
RBIT: List[int] = [1 << (c >> 2) for c in range(52)]        # rank bit


def _pack(cat: int, ks: Sequence[int]) -> int:
    v = cat
    for i in range(5):
        v = (v << 4) | (ks[i] if i < len(ks) else 0)
    return v


def _straight_high(mask: int) -> int:
    """Highest straight top-rank in a 13-bit rank mask, or -1. Wheel = rank 3 ('5')."""
    for hi in range(12, 3, -1):
        m = 0b11111 << (hi - 4)
        if mask & m == m:
            return hi
    if mask & 0b1000000001111 == 0b1000000001111:  # A-2-3-4-5
        return 3
    return -1


STRAIGHT_HIGH: List[int] = [_straight_high(m) for m in range(8192)]


def _top_bits(mask: int, n: int) -> List[int]:
    out = []
    r = 12
    while r >= 0 and len(out) < n:
        if mask >> r & 1:
            out.append(r)
        r -= 1
    return out


def _flush_value(mask: int) -> int:
    sh = STRAIGHT_HIGH[mask]
    if sh >= 0:
        return _pack(STRAIGHT_FLUSH, [sh])
    return _pack(FLUSH_CAT, _top_bits(mask, 5))


FLUSH: List[int] = [(_flush_value(m) if bin(m).count("1") >= 5 else 0) for m in range(8192)]


def value_from_counts(counts: Sequence[int]) -> int:
    """Best non-flush value from a 13-length rank-count vector (any total >= 5)."""
    quads = [r for r in range(12, -1, -1) if counts[r] >= 4]
    trips = [r for r in range(12, -1, -1) if counts[r] == 3]
    pairs = [r for r in range(12, -1, -1) if counts[r] == 2]
    mask = 0
    for r in range(13):
        if counts[r]:
            mask |= 1 << r
    if quads:
        q = quads[0]
        kick = [r for r in range(12, -1, -1) if counts[r] and r != q][:1]
        return _pack(QUADS, [q] + kick)
    if trips and (len(trips) >= 2 or pairs):
        t = trips[0]
        p_candidates = trips[1:] + pairs
        p = max(p_candidates)
        return _pack(FULL_HOUSE, [t, p])
    sh = STRAIGHT_HIGH[mask]
    if sh >= 0:
        return _pack(STRAIGHT, [sh])
    if trips:
        t = trips[0]
        kick = [r for r in range(12, -1, -1) if counts[r] and r != t][:2]
        return _pack(TRIPS, [t] + kick)
    if len(pairs) >= 2:
        p1, p2 = pairs[0], pairs[1]
        kick = [r for r in range(12, -1, -1) if counts[r] and r not in (p1, p2)][:1]
        return _pack(TWO_PAIR, [p1, p2] + kick)
    if pairs:
        p = pairs[0]
        kick = [r for r in range(12, -1, -1) if counts[r] and r != p][:3]
        return _pack(PAIR, [p] + kick)
    return _pack(HIGH_CARD, _top_bits(mask, 5))


def _build_noflush(sizes=(5, 6, 7)) -> Dict[int, int]:
    table: Dict[int, int] = {}
    counts = [0] * 13
    pow5 = [5 ** r for r in range(13)]

    def rec(r: int, left: int, key: int) -> None:
        if r == 13:
            if left == 0:
                table[key] = value_from_counts(counts)
            return
        for c in range(min(4, left) + 1):
            counts[r] = c
            rec(r + 1, left - c, key + c * pow5[r])
        counts[r] = 0

    for n in sizes:
        rec(0, n, 0)
    return table


NOFLUSH: Dict[int, int] = _build_noflush()


def _counts_from_key(key: int) -> List[int]:
    out = []
    for _ in range(13):
        out.append(key % 5)
        key //= 5
    return out


def evaluate(cards: Sequence[int]) -> int:
    """Best 5-card hand value among ``cards`` (5..9 ints). Higher is better."""
    rk = 0
    sk = 0
    for c in cards:
        rk += RK[c]
        sk += SK[c]
    if (sk + 0x3333) & 0x8888:
        # find the flush suit (exactly one possible for <= 9 cards)
        for s in range(4):
            if (sk >> (4 * s)) & 0xF >= 5:
                break
        m = 0
        for c in cards:
            if c & 3 == s:
                m |= RBIT[c]
        fv = FLUSH[m]
        if len(cards) <= 7:
            return fv  # quads/full house + flush impossible with <= 7 cards
        nv = NOFLUSH.get(rk)
        if nv is None:
            nv = NOFLUSH.setdefault(rk, value_from_counts(_counts_from_key(rk)))
        return fv if fv > nv else nv
    v = NOFLUSH.get(rk)
    if v is None:  # 8/9-card hands: compute + memoize
        v = NOFLUSH.setdefault(rk, value_from_counts(_counts_from_key(rk)))
    return v


def evaluate_keys(rk: int, sk: int, cards: Sequence[int]) -> int:
    """Hot-loop variant when the caller already accumulated rk/sk for ``cards`` (<=7 cards)."""
    if (sk + 0x3333) & 0x8888:
        for s in range(4):
            if (sk >> (4 * s)) & 0xF >= 5:
                break
        m = 0
        for c in cards:
            if c & 3 == s:
                m |= RBIT[c]
        return FLUSH[m]
    return NOFLUSH[rk]


def evaluate_omaha(hole: Sequence[int], board: Sequence[int]) -> int:
    """Omaha rule: exactly 2 hole cards + exactly 3 board cards."""
    best = -1
    for h in combinations(hole, 2):
        for b in combinations(board, 3):
            v = evaluate(h + b)
            if v > best:
                best = v
    return best


def evaluate_bruteforce(cards: Sequence[int]) -> int:
    """Reference implementation (slow): best over all 5-card subsets. Used by tests."""
    best = -1
    for five in combinations(cards, 5):
        counts = [0] * 13
        suits = [0] * 4
        mask = 0
        for c in five:
            counts[c >> 2] += 1
            suits[c & 3] += 1
            mask |= 1 << (c >> 2)
        if max(suits) == 5:
            v = FLUSH[mask]
        else:
            v = value_from_counts(counts)
        best = max(best, v)
    return best


def category(value: int) -> int:
    return value >> 20


def category_name(value: int) -> str:
    return CATEGORY_NAMES[value >> 20]
