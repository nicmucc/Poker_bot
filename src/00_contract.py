State = dict
Action = dict

def legal_action(state: State, move: Action) -> bool:
    if not isinstance(move, dict):
        return False
    kind = move.get("action")
    if kind not in state["legal"]:
        return False
    if kind in ("fold", "check", "call"):
        return set(move) == {"action"}
    if kind != "raise" or set(move) != {"action", "amount"}:
        return False
    lo, hi = state.get("min_raise"), state.get("max_raise")
    a = move["amount"]
    return type(a) is int and type(lo) is int and type(hi) is int and lo <= a <= hi

def legal_fallback(state: State) -> Action:
    for kind in ("check", "fold", "call"):
        candidate = {"action": kind}
        if legal_action(state, candidate):
            return candidate
    candidate = {"action": "raise", "amount": state.get("min_raise")}
    if legal_action(state, candidate):
        return candidate
    raise ValueError("The official state provided no supported legal action")
