import mcc

def pick_market(state: State, profile: OpponentProfile) -> int:
    mine, *extra = state["hole"]
    market = state["market"]
    if extra or len(market) != 3:
        return 0
    return max(range(3), key=lambda i: mcc.preflop_strength([mine, market[i]]))
