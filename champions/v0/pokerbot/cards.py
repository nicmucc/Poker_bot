"""Card representation.

A card is an int in [0, 52): ``rank * 4 + suit``.
  rank: 0='2', 1='3', ..., 8='T', 9='J', 10='Q', 11='K', 12='A'
  suit: 0='c', 1='d', 2='h', 3='s'

Ints are used everywhere internally because they are fast to hash, compare and
use as table indices. Convert at the boundaries (adapters) with ``parse_card`` /
``card_str``.
"""
from __future__ import annotations

from typing import Iterable, List, Sequence

RANKS = "23456789TJQKA"
SUITS = "cdhs"
RANK_INDEX = {r: i for i, r in enumerate(RANKS)}
SUIT_INDEX = {s: i for i, s in enumerate(SUITS)}
# Common alternative spellings seen in competition engines.
_RANK_ALIASES = {"10": "T", "t": "T", "j": "J", "q": "Q", "k": "K", "a": "A"}
_SUIT_ALIASES = {
    "C": "c", "D": "d", "H": "h", "S": "s",
    "♣": "c", "♦": "d", "♥": "h", "♠": "s",
}

FULL_DECK: List[int] = list(range(52))


def make_card(rank: int, suit: int) -> int:
    return rank * 4 + suit


def rank_of(card: int) -> int:
    return card >> 2


def suit_of(card: int) -> int:
    return card & 3


def parse_card(s: str) -> int:
    """Parse 'As', 'Td', '10h', 'a♠' ... into an int card."""
    s = s.strip()
    if len(s) < 2:
        raise ValueError(f"bad card string: {s!r}")
    r, u = s[:-1], s[-1]
    r = _RANK_ALIASES.get(r, r).upper() if len(r) == 1 else _RANK_ALIASES.get(r, r)
    u = _SUIT_ALIASES.get(u, u)
    if r not in RANK_INDEX or u not in SUIT_INDEX:
        raise ValueError(f"bad card string: {s!r}")
    return RANK_INDEX[r] * 4 + SUIT_INDEX[u]


def parse_cards(s: str | Iterable[str]) -> List[int]:
    """Parse 'AsKd', 'As Kd', ['As','Kd'] -> [ints]."""
    if isinstance(s, str):
        s = s.replace(",", " ").strip()
        if " " in s:
            return [parse_card(x) for x in s.split()]
        if len(s) % 2:
            raise ValueError(f"ambiguous card string: {s!r}")
        return [parse_card(s[i:i + 2]) for i in range(0, len(s), 2)]
    return [parse_card(x) for x in s]


def card_str(card: int) -> str:
    return RANKS[card >> 2] + SUITS[card & 3]


def cards_str(cards: Sequence[int]) -> str:
    return " ".join(card_str(c) for c in cards)


def hand_class(c1: int, c2: int) -> str:
    """Canonical 169-class label for a 2-card hand: 'AA', 'AKs', 'T9o'."""
    r1, r2 = c1 >> 2, c2 >> 2
    if r1 < r2:
        r1, r2 = r2, r1
    if r1 == r2:
        return RANKS[r1] * 2
    return RANKS[r1] + RANKS[r2] + ("s" if (c1 & 3) == (c2 & 3) else "o")


def all_hand_classes() -> List[str]:
    """All 169 classes, ordered pairs high->low then suited/offsuit by ranks."""
    out = []
    for hi in range(12, -1, -1):
        for lo in range(hi, -1, -1):
            if hi == lo:
                out.append(RANKS[hi] * 2)
            else:
                out.append(RANKS[hi] + RANKS[lo] + "s")
                out.append(RANKS[hi] + RANKS[lo] + "o")
    return out


def class_combos(label: str) -> List[tuple]:
    """All specific 2-card combos (c1, c2) for a class label like 'AKs'."""
    r1, r2 = RANK_INDEX[label[0]], RANK_INDEX[label[1]]
    out = []
    if r1 == r2:
        for s1 in range(4):
            for s2 in range(s1 + 1, 4):
                out.append((r1 * 4 + s1, r2 * 4 + s2))
    elif label[2] == "s":
        for s in range(4):
            out.append((r1 * 4 + s, r2 * 4 + s))
    else:
        for s1 in range(4):
            for s2 in range(4):
                if s1 != s2:
                    out.append((r1 * 4 + s1, r2 * 4 + s2))
    return out


ALL_COMBOS: List[tuple] = [(a, b) for a in range(52) for b in range(a + 1, 52)]  # 1326
