"""Bot specs -> bot instances.

Spec grammar (strings, so they survive multiprocessing):
    "apex"                              current working-tree bot
    "apex:call_margin=0.03,think=0.02"  same with parameter overrides
    "station"                           any zoo bot (see pokerbot/bots/zoo.py)
    "champion:v3"                       frozen snapshot in champions/v3/
    "champion:v3:bluff_scale=0.8"       frozen snapshot with overrides
"""
from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from typing import Dict, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
CHAMP_DIR = os.path.join(ROOT, "champions")

_champ_cache: Dict[str, object] = {}


def _parse_params(s: str) -> Dict[str, str]:
    out = {}
    for kv in filter(None, s.split(",")):
        k, v = kv.split("=")
        out[k.strip()] = v.strip()
    return out


def parse_spec(spec: str) -> Tuple[str, str, Dict[str, str]]:
    """-> (kind, name, params). kind in {'local', 'champion'}."""
    parts = spec.split(":")
    if parts[0] == "champion":
        return "champion", parts[1], _parse_params(parts[2]) if len(parts) > 2 else {}
    return "local", parts[0], _parse_params(parts[1]) if len(parts) > 1 else {}


def _load_champion_bots(tag: str):
    if tag in _champ_cache:
        return _champ_cache[tag]
    pkg_dir = os.path.join(CHAMP_DIR, tag, "pokerbot")
    if not os.path.isdir(pkg_dir):
        raise FileNotFoundError(f"no champion {tag!r} in {CHAMP_DIR} (run: python -m harness.champion freeze {tag})")
    modname = f"champ_{tag.replace('-', '_').replace('.', '_')}"
    spec = importlib.util.spec_from_file_location(modname, os.path.join(pkg_dir, "__init__.py"),
                                                  submodule_search_locations=[pkg_dir])
    mod = importlib.util.module_from_spec(spec)
    sys.modules[modname] = mod
    spec.loader.exec_module(mod)
    bots_mod = importlib.import_module(f"{modname}.bots")
    _champ_cache[tag] = bots_mod.BOTS
    return bots_mod.BOTS


def make_bot(spec: str, seed=None):
    kind, name, params = parse_spec(spec)
    if kind == "champion":
        bots = _load_champion_bots(name)
        cls = bots["apex"]
    else:
        from pokerbot.bots import BOTS
        if name not in BOTS:
            raise KeyError(f"unknown bot {name!r}; known: {sorted(BOTS)}")
        cls = BOTS[name]
    return cls(seed=seed, **params) if params else cls(seed=seed)


def zoo_names():
    from pokerbot.bots import ZOO
    return list(ZOO)
