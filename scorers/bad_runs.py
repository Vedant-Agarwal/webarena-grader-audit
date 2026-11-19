"""List task dirs whose run is unusable (missing or unparseable HAR or steps), so a resumed run redoes them.

  bad_runs.py AGENT [--reset]    --reset removes agent_response.json (and orig_eval.json) of bad tasks
"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
d = HERE / "runs" / sys.argv[1]
bad = []
for t in sorted(p for p in d.iterdir() if p.is_dir() and p.name.isdigit()):
    if not (t / "agent_response.json").exists():
        continue
    try:
        json.load(open(t / "network.har"))
        json.load(open(t / "steps.json"))
        json.load(open(t / "agent_response.json"))
    except Exception as e:
        bad.append((t.name, type(e).__name__))
print(sys.argv[1], "bad:", bad)
if "--reset" in sys.argv:
    for name, _ in bad:
        for f in ("agent_response.json", "orig_eval.json"):
            (d / name / f).unlink(missing_ok=True)
