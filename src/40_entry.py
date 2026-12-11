class Bot:
    def __init__(self):
        self.profile = OpponentProfile()

    def pick(self, state: State) -> int:
        try:
            i = pick_market(state, self.profile)
            return i if type(i) is int and 0 <= i <= 2 else 0
        except (TypeError, ValueError, KeyError, ArithmeticError):
            return 0

    def act(self, state: State) -> Action:
        fallback = legal_fallback(state)
        try:
            self.profile.observe(state)
            estimate = (estimate_equity(state)
                        if policy_needs_equity(state, self.profile) else None)
            move = choose_action(state, equity=estimate, profile=self.profile)
            return move if legal_action(state, move) else fallback
        except (TypeError, ValueError, KeyError, ArithmeticError):
            return fallback
