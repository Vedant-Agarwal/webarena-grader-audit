"""Paired difference qwen - gptoss per grader, bootstrap over intent templates (95% CI)."""
import json, random
from collections import defaultdict
q = {r["task"]: r for r in json.load(open("results/rows_qwen.json"))}
g = {r["task"]: r for r in json.load(open("results/rows_gptoss.json"))}
tasks = sorted(set(q) & set(g))
by = defaultdict(list)
for t in tasks:
    by[q[t]["template"]].append(t)
groups = list(by.values()); rnd = random.Random(0)
out = {}
for k in ["official", "browsergym", "answer_only", "claimed_success"]:
    d = lambda ts: sum(float(q[t][k]) - float(g[t][k]) for t in ts) / len(ts)
    vals = sorted(d([t for grp in (rnd.choice(groups) for _ in groups) for t in grp]) for _ in range(5000))
    out[k] = [round(d(tasks), 4), round(vals[125], 4), round(vals[4875], 4)]
    print(f"{k:16s} qwen-gptoss {out[k][0]:+.3f}  95% CI [{out[k][1]:+.3f}, {out[k][2]:+.3f}]  (n={len(tasks)}, templates={len(groups)})")
json.dump(out, open("results/paired_diff.json", "w"), indent=1)
