import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CHECK = r"""
import sys, json
sys.path = [p for p in sys.path if 'monte-carlo-cup' not in p or p.endswith('dist_test')]
import importlib.util
spec = importlib.util.spec_from_file_location('bot_single', sys.argv[1])
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
ad = m.make_adapter(think=0.005)
ad.handle({"type": "new_hand", "hand_id": 1, "button": 0, "stacks": [400, 400], "my_seat": 0, "hole": ["As", "Ah"]})
out = ad.handle({"type": "act", "legal": {"min_raise_to": 4, "max_raise_to": 400}})
import pokerbot.preflop as pf
print(json.dumps({"out": out, "tables": pf.has_tables(), "file": pf.__file__}))
"""


def _run(tmp_path, env_extra):
    out = tmp_path / "bot_single.py"
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "bundle_single_file.py"), "--out", str(out)],
                   check=True, capture_output=True)
    env = dict(os.environ, **env_extra)
    env.pop("PYTHONPATH", None)
    p = subprocess.run([sys.executable, "-I", "-c", CHECK, str(out)], capture_output=True, text=True, cwd=str(tmp_path),
                       env=env, timeout=120)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout.strip().splitlines()[-1])


def test_bundle_extract_mode(tmp_path):
    r = _run(tmp_path, {})
    assert r["out"]["action"] in ("raise", "call") and r["tables"]
    assert "monte-carlo-cup" not in r["file"] or "pokerbot_" in r["file"]


def test_bundle_inmemory_mode(tmp_path):
    r = _run(tmp_path, {"POKERBOT_BUNDLE_INMEMORY": "1"})
    assert r["out"]["action"] in ("raise", "call") and r["tables"]
    assert r["file"].startswith("bundle:")
