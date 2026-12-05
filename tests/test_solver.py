from pokerbot.solver.cfr import CFRPlus, KuhnPoker


def test_kuhn_cfr_plus_converges_to_game_value():
    s = CFRPlus(KuhnPoker())
    s.train(2000)
    v = s.expected_value(player=0)
    assert abs(v - (-1 / 18)) < 3e-3
    avg = s.average_strategy()
    # player 1 holding the King facing a bet always calls
    assert avg[(2, "b")][1] > 0.99
    # player 0 never bets the middle card (Queen) at equilibrium... first action
    assert avg[(1, "")][1] < 0.05
