"""TEMPLATE: the official runner imports a Python class and calls a method per decision.

This is the most common student-competition shape (e.g. MIT-Pokerbots-style skeletons:
``get_action(game_state, round_state, active)``, ``handle_new_round``, ``handle_round_over``).
Copy to ``official.py``; fill in the four ``# MAP:`` spots from the official skeleton.
Keep the try/except: the official runner must never see an exception from us.
"""
from __future__ import annotations

import sys
import traceback

from ..bots.apex import Apex
from ..config import GameConfig
from .base import EventAdapter

CONFIG = GameConfig()          # MAP: build from docs/RULES.md / configs/event.json


class OfficialBot:  # MAP: rename / subclass the official base class
    def __init__(self):
        self.adapter = EventAdapter(lambda: Apex(), config=CONFIG, player_ids=["me", "opp"])
        self._seen_actions = 0

    # --- called by the official runner at the start of each hand ---
    def handle_new_round(self, game_state, round_state, active):
        try:
            # MAP: extract button, stacks, our seat, our hole cards (as "As" strings or our ints)
            self.adapter.handle({"type": "new_hand", "hand_id": 0, "button": 0, "stacks": [400, 400],
                                 "my_seat": active, "hole": []})
            self._seen_actions = 0
        except Exception:
            traceback.print_exc(file=sys.stderr)

    # --- called when it's our turn; must return an official action object ---
    def get_action(self, game_state, round_state, active):
        try:
            # MAP: feed any NEW opponent actions / board cards since last call:
            #   self.adapter.handle({"type": "action", "seat": s, "kind": "raise", "to": X})
            #   self.adapter.handle({"type": "board", "cards": [...]})
            out = self.adapter.handle({"type": "act", "legal": {
                # MAP: official min/max raise and to_call, if provided (they override our tracker)
            }})
            return self._to_official(out)
        except Exception:
            traceback.print_exc(file=sys.stderr)
            return self._to_official({"action": "check", "amount": 0})

    def handle_round_over(self, game_state, terminal_state, active):
        try:
            # MAP: shown cards {seat: [cards]}, payoffs per seat, final board
            self.adapter.handle({"type": "end_hand", "shown": {}, "payoffs": None})
        except Exception:
            traceback.print_exc(file=sys.stderr)

    @staticmethod
    def _to_official(out):
        # MAP: convert {"action": "raise", "amount": X (raise TO)} to the official action class.
        # Watch out: some APIs want raise BY (X - my_street_bet), some want the total.
        return out
