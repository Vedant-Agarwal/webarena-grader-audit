import json, sys, collections
d = json.load(open(sys.argv[1]))
print("tasks", len(d))
combo = collections.Counter(); nev = collections.Counter(); ttype = collections.Counter()
for t in d:
    evs = t.get("eval", t.get("evaluators", []))
    names = tuple(sorted(collections.Counter(e["evaluator"] for e in evs).items()))
    combo[names] += 1; nev[len(evs)] += 1
    for e in evs:
        if e["evaluator"] == "AgentResponseEvaluator":
            ttype[(e.get("expected") or {}).get("task_type")] += 1
print("keys", list(d[0].keys()))
for k, v in combo.most_common(): print(v, k)
print("n evaluators", sorted(nev.items()))
print("2+ evaluators", sum(v for k, v in nev.items() if k >= 2))
print("task_type", ttype)
