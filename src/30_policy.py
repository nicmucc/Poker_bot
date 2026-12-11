from math import isfinite as _policy_isfinite

def call_ev(pot: int, to_call: int, equity: float) -> float:
    return equity * (pot + to_call) - to_call

def policy_needs_equity(state: State, profile: OpponentProfile) -> bool:
    # Enable at new decision types only if the policy can use the estimate.
    return "check" not in state["legal"] and "call" in state["legal"]

def choose_action(state: State, *, equity: float | None, profile: OpponentProfile) -> Action:
    if "check" in state["legal"]:
        return {"action": "check"}
    if ("call" in state["legal"] and equity is not None and _policy_isfinite(equity)
            and 0.0 <= equity <= 1.0
            and call_ev(state["pot"], state["to_call"], equity) > 0.0):
        return {"action": "call"}
    return legal_fallback(state)
