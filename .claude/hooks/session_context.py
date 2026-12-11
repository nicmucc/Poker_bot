#!/usr/bin/env python3
"""SessionStart hook: re-inject live project state on startup, /clear, resume and compaction.

Prints docs/STATUS.md, the champion list and the newest gauntlet summary so
every fresh context knows the phase, the current champion and what's running.
"""
import glob
import json
import os
import sys

root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()


def main() -> int:
    try:  # Windows consoles default to cp1252; hooks must never crash on a unicode character
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    out = ["# Project state (auto-injected by .claude/hooks/session_context.py)",
           "Team of 4: rules in docs/TEAM.md. If you do not know which seat (P1-P4) your human is, ask once."]
    status = os.path.join(root, "docs", "STATUS.md")
    if os.path.exists(status):
        with open(status, encoding="utf-8") as f:
            out.append(f.read().strip()[:3500])
    champs = sorted(glob.glob(os.path.join(root, "champions", "*", "meta.json")))
    if champs:
        out.append("\n## Frozen champions")
        for m in champs[-6:]:
            try:
                with open(m) as f:
                    d = json.load(f)
                out.append(f"- {d['tag']} ({d['time']}): {d.get('note', '')}")
            except Exception:
                pass
    res = sorted(glob.glob(os.path.join(root, "results", "gauntlet_*.json")), key=os.path.getmtime)
    if res:
        try:
            with open(res[-1]) as f:
                d = json.load(f)
            worst = sorted(d["rows"].items(), key=lambda kv: kv[1]["mean"])[:3]
            out.append(f"\n## Latest gauntlet: {d['hero']} zoo avg {d['zoo_avg']:+.0f} bb/100; weakest: " +
                       ", ".join(f"{k} {v['mean']:+.0f}±{1.96 * v['se']:.0f}" for k, v in worst) +
                       f"; errors {d['meta']['errors']} timeouts {d['meta']['timeouts']}")
        except Exception:
            pass
    ev = os.path.join(root, "configs", "event.json")
    if os.path.exists(ev):
        try:
            with open(ev) as f:
                notes = json.load(f).get("variant_notes", "")
            if "PLACEHOLDER" in notes:
                out.append("\n⚠ configs/event.json is still the PLACEHOLDER (HU NLHE). Official rules not ingested yet.")
        except Exception:
            pass
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
