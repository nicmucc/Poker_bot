"""Freeze / list champion snapshots.

A champion is a full copy of pokerbot/ (+ data/) under champions/<tag>/, so it
keeps playing exactly as it did when frozen, no matter what changes later.
Use it as the opponent every challenger must beat (see harness/compare.py).

  python -m harness.champion freeze v1 --note "baseline apex"
  python -m harness.champion list
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAMP_DIR = os.path.join(ROOT, "champions")


def freeze(tag: str, note: str = "", force: bool = False) -> str:
    dst = os.path.join(CHAMP_DIR, tag)
    if os.path.exists(dst):
        if not force:
            raise SystemExit(f"champion {tag} exists (use --force to overwrite)")
        shutil.rmtree(dst)
    os.makedirs(dst)
    shutil.copytree(os.path.join(ROOT, "pokerbot"), os.path.join(dst, "pokerbot"),
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    if os.path.isdir(os.path.join(ROOT, "data")):
        shutil.copytree(os.path.join(ROOT, "data"), os.path.join(dst, "data"))
    try:
        rev = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                             text=True, timeout=5).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "pokerbot"], cwd=ROOT,
                                    capture_output=True, text=True, timeout=5).stdout.strip())
    except Exception:
        rev, dirty = "", False
    meta = dict(tag=tag, note=note, time=time.strftime("%Y-%m-%d %H:%M:%S"), git=rev, dirty=dirty)
    with open(os.path.join(dst, "meta.json"), "w") as f:
        json.dump(meta, f, indent=1)
    return dst


def list_champions():
    if not os.path.isdir(CHAMP_DIR):
        return []
    out = []
    for tag in sorted(os.listdir(CHAMP_DIR)):
        m = os.path.join(CHAMP_DIR, tag, "meta.json")
        if os.path.exists(m):
            with open(m) as f:
                out.append(json.load(f))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("tag")
    f.add_argument("--note", default="")
    f.add_argument("--force", action="store_true")
    sub.add_parser("list")
    a = ap.parse_args(argv)
    if a.cmd == "freeze":
        print("frozen ->", freeze(a.tag, a.note, a.force))
    else:
        for m in list_champions():
            print(f"{m['tag']:<10} {m['time']}  git={m.get('git', '')}{'*' if m.get('dirty') else ''}  {m['note']}")


if __name__ == "__main__":
    sys.exit(main())
