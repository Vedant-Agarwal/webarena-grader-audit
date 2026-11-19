"""Make a copy of a run dir whose HARs look like BrowserGym's Playwright trace to the WebArena-Verified reader:
request postData text and response content text empty (Playwright keeps both in side files the reader never opens).

  strip_bodies.py SRC_RUN_DIR OUT_DIR
"""
import json, shutil, sys
from pathlib import Path

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
shutil.copy(src / "run_config.json", out / "run_config.json")
n = 0
for d in sorted(p for p in src.iterdir() if p.is_dir() and p.name.isdigit() and (p / "network.har").exists()):
    har = json.load(open(d / "network.har"))
    for e in har["log"]["entries"]:
        if e["request"].get("postData"):
            e["request"]["postData"]["text"] = ""
            e["request"]["postData"].pop("params", None)
        if e["response"].get("content"):
            e["response"]["content"]["text"] = ""
    t = out / d.name
    t.mkdir(exist_ok=True)
    shutil.copy(d / "agent_response.json", t / "agent_response.json")
    json.dump(har, open(t / "network.har", "w"))
    n += 1
print(n)
