import mcc
from random import Random as _EqRandom

_eq_rng = _EqRandom()

def _eq_card(s):
    return 4 * "23456789TJQKA".index(s[0]) + "cdhs".index(s[1])

def _eq_straight_high(rs) -> int:
    s = set(rs)
    if 14 in s:
        s.add(1)  # A-2-3-4-5
    for h in range(14, 4, -1):
        if all(h - k in s for k in range(5)):
            return h
    return 0

def _eq_rank(hand) -> tuple:
    """Best 5-card hand from 5–7 unique cards; higher tuple wins."""
    counts = [0] * 15
    suits = [[] for _ in range(4)]
    for c in hand:
        r = c // 4 + 2
        counts[r] += 1
        suits[c % 4].append(r)
    rs = [r for r in range(14, 1, -1) if counts[r]]
    flush = next((sorted(s, reverse=True) for s in suits if len(s) >= 5), None)
    if flush:
        sf = _eq_straight_high(flush)
        if sf:
            return (8, sf)
    quads = [r for r in rs if counts[r] == 4]
    trips = [r for r in rs if counts[r] >= 3]
    pairs = [r for r in rs if counts[r] >= 2]
    if quads:
        q = quads[0]
        return (7, q, next(r for r in rs if r != q))
    if trips:
        t = trips[0]
        p = next((r for r in pairs if r != t), 0)
        if p:
            return (6, t, p)
    if flush:
        return (5, *flush[:5])
    sh = _eq_straight_high(rs)
    if sh:
        return (4, sh)
    if trips:
        t = trips[0]
        return (3, t, *[r for r in rs if r != t][:2])
    if len(pairs) >= 2:
        a, b = pairs[:2]
        return (2, a, b, next(r for r in rs if r not in (a, b)))
    if pairs:
        p = pairs[0]
        return (1, p, *[r for r in rs if r != p][:3])
    return (0, *rs[:5])


def _eq_bazaar_inputs(state: State):
    market = tuple(map(_eq_card, state["market"]))
    h = tuple(map(_eq_card, state["hole"]))
    b = tuple(map(_eq_card, state["board"]))
    if (len(h) != 2 or len(b) not in (0,3,4,5) or len(market) != 3
            or len(set(h + b)) != len(h + b) or len(set(market)) != 3
            or set(market) & set(b)):
        raise ValueError("Inconsistent Bazaar cards")
    blocked = set(h + b + market)
    if state["clash"]:
        if set(h) & set(market):
            raise ValueError("No market card in our hand after clash")
        fixed = ()
    else:
        i = state["opp_pick"]
        if type(i) is not int or not 0 <= i <= 2:
            raise ValueError("Invalid opponent pick")
        fixed = (market[i],)
        if fixed[0] in h + b:
            raise ValueError("Known opponent card cannot be in our hand or board")
    return h, b, fixed, tuple(c for c in range(52) if c not in blocked)

def _eq_bazaar_world(board, fixed, remaining, rng):
    need_opp = 2 - len(fixed)
    cards = tuple(rng.sample(remaining, need_opp + 5 - len(board)))
    return fixed + cards[:need_opp], board + cards[need_opp:]

def estimate_equity(state: State, *, sims: int = 16) -> float:
    if state.get("market") and "clash" in state:
        h, b, fixed, remaining = _eq_bazaar_inputs(state)
        clock = state.get("clock_ms", 800)
        n = max(1, min(sims, 4 if clock < 100 else 16))
        total = 0.0
        for _ in range(n):
            other, full = _eq_bazaar_world(b, fixed, remaining, _eq_rng)
            a, z = _eq_rank(h + full), _eq_rank(other + full)
            total += 1.0 if a > z else 0.5 if a == z else 0.0
        return total / n
    if not state["board"]:
        return float(mcc.preflop_strength(state["hole"]))
    return float(mcc.equity(state["hole"], state["board"], sims=sims))
