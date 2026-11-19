"""Tabulate mutant verdicts: tab_mutants.py VARIANT_ROOT BG_LOG_PREFIX  (e.g. runs/oracle-var2 logs/bg_var2_)"""
import ast, json, os, sys
root, pre = sys.argv[1], sys.argv[2]
out = {}
for v in sorted(os.listdir(root)):
    d = f"{root}/{v}"
    ids = sorted(x for x in os.listdir(d) if x.isdigit()) if os.path.isdir(d) else []
    if not ids or not os.path.exists(f"{pre}{v}.txt"):
        continue
    off = {i: json.load(open(f"{d}/{i}/eval_result.json"))["score"] for i in ids}
    bg = {str(r["task"]): r["browsergym"] for r in (ast.literal_eval(l) for l in open(f"{pre}{v}.txt") if l.startswith("{"))}
    out[v] = dict(n=len(ids), official_pass=sum(s == 1 for s in off.values()), bg_credit=sum(b > 0 for b in bg.values()),
                  bg_full=sum(b == 1 for b in bg.values()), bg_mean=round(sum(bg.values()) / max(1, len(bg)), 3),
                  official_pass_ids=[i for i, s in off.items() if s == 1] if sum(s == 1 for s in off.values()) < 10 else "many")
    print(v, out[v])
json.dump(out, open(f"{root}/summary.json", "w"), indent=1)
