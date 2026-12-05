#!/usr/bin/env python3
"""PostToolUse hook (Edit|Write): instant feedback after every edit to a .py file.

1. Syntax check (py_compile) of the edited file.
2. If the file is in pokerbot/: 40-hand crash smoke test (every bot vs Apex,
   raise_errors=True) so a broken bot is caught seconds after the edit, not
   during the tournament.
Exit 2 + stderr = Claude sees the error and fixes it. Exit 0 = silent.
"""
import json
import os
import py_compile
import subprocess
import sys


def find_root(path: str) -> str:
    d = os.path.dirname(os.path.abspath(path))
    while d != os.path.dirname(d):
        if os.path.exists(os.path.join(d, "pyproject.toml")) and os.path.isdir(os.path.join(d, "pokerbot")):
            return d
        d = os.path.dirname(d)
    return ""


SMOKE = r"""
import random, sys
from pokerbot.bots import BOTS
from pokerbot.config import GameConfig
from pokerbot.engine import Engine
for cfg in (GameConfig(), GameConfig(n_players=3)):
    eng = Engine(cfg, raise_errors=True)
    names = sorted(BOTS)
    for h in range(20):
        picks = ["apex"] + random.Random(h).sample([n for n in names if n != "apex"], cfg.n_players - 1)
        bots = [BOTS[n](seed=h) if n != "apex" else BOTS[n](seed=h, think=0.003) for n in picks]
        eng.play_hand(bots, [f"{n}#{i}" for i, n in enumerate(picks)], [cfg.starting_stack] * cfg.n_players,
                      h % cfg.n_players, random.Random(h), h)
"""


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    path = (data.get("tool_input") or {}).get("file_path") or ""
    if not path.endswith(".py") or not os.path.exists(path):
        return 0
    try:
        py_compile.compile(path, doraise=True)
    except py_compile.PyCompileError as e:
        print(f"Syntax error in {path}:\n{e.msg}", file=sys.stderr)
        return 2
    root = find_root(path)
    if not root or os.sep + "pokerbot" + os.sep not in os.path.abspath(path):
        return 0
    if os.sep + "champions" + os.sep in os.path.abspath(path):
        return 0
    try:
        r = subprocess.run([sys.executable, "-c", SMOKE], cwd=root, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        print("Smoke test exceeded 60s: a bot is too slow or stuck in a loop.", file=sys.stderr)
        return 2
    if r.returncode != 0:
        tail = "\n".join((r.stderr or r.stdout).strip().splitlines()[-25:])
        print(f"Bot smoke test FAILED after editing {os.path.relpath(path, root)} "
              f"(a bot raised or acted illegally):\n{tail}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
