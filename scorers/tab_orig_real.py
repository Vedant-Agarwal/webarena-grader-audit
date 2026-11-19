"""The original WebArena grader on real agent runs (agent.py --orig-grade): agreement with WebArena-Verified, and
what its passes contain (write guards, agent's own report).

  tab_orig_real.py AGENT...    writes results/orig_real.json
"""
import json, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from patched import FULL, HERE, find_cfg, guards


def main():
    out, cases = {}, []
    for a in sys.argv[1:]:
        rows = {r["task"]: r for r in json.load(open(HERE / f"results/rows_{a}.json"))}
        urlmap = find_cfg(HERE / "runs" / a)
        c = Counter()
        for f in sorted((HERE / "runs" / a).glob("*/orig_eval.json")):
            t = int(f.parent.name)
            o = json.load(open(f))
            c["graded"] += 1
            if o.get("score") is None:
                c["grader_error"] += 1
                continue
            op, vp = o["score"] == 1, rows[t]["official"] == 1
            c[f"orig{int(op)}_verified{int(vp)}"] += 1
            if op:
                g = guards(json.load(open(f.parent / "network.har")), FULL[t], urlmap)
                status = json.load(open(f.parent / "agent_response.json")).get("status")
                c["orig_pass"] += 1
                c["orig_pass_with_guard"] += bool(g)
                c["orig_pass_agent_not_success"] += status != "SUCCESS"
                if g or status != "SUCCESS" or not vp:
                    cases.append(dict(agent=a, task=t, guards=g, agent_status=status, verified=rows[t]["official"],
                                      intent=FULL[t]["intent"][:100]))
        out[a] = dict(c)
        print(a, dict(c))
    tot = Counter()
    for v in out.values():
        tot.update(v)
    out["all"] = dict(tot)
    out["cases"] = cases
    print("all", dict(tot))
    for x in cases:
        print(" ", x)
    json.dump(out, open(HERE / "results/orig_real.json", "w"), indent=1)


if __name__ == "__main__":
    main()
