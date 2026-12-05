"""TEMPLATE: bot that talks JSON lines over stdin/stdout.

Copy to ``official.py`` and edit ``translate_in`` / ``translate_out`` to the official
message format (see docs/RULES.md, adapter spec). Everything else stays.

Run:  python -m pokerbot.adapters.template_stdio
Rules of thumb for stdio judges:
  * flush after every write (done below); never print debug to stdout (use stderr)
  * read line by line; tolerate unknown message types
"""
from __future__ import annotations

import json
import sys
from typing import Dict, List, Optional

from ..bots.apex import Apex
from ..config import GameConfig
from .base import EventAdapter


def translate_in(msg: Dict) -> List[Dict]:
    """Official message -> list of normalized events (see base.py). EDIT ME.

    The identity mapping below assumes the official side already speaks our normalized protocol.
    """
    return [msg]


def translate_out(action: Dict) -> Dict:
    """Our {"action": kind, "amount": raise_to} -> official reply. EDIT ME (raise TO vs BY!)."""
    return action


def main(config: Optional[GameConfig] = None) -> None:
    adapter = EventAdapter(lambda: Apex(), config=config or GameConfig())
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            print(f"[bot] bad json: {line[:200]}", file=sys.stderr)
            continue
        for ev in translate_in(msg):
            out = adapter.handle(ev)
            if out is not None:
                sys.stdout.write(json.dumps(translate_out(out)) + "\n")
                sys.stdout.flush()


if __name__ == "__main__":
    main()
