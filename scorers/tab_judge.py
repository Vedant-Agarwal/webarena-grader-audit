"""Compare the LLM judges (results/judge_<agent>.jsonl = gpt-oss-120b, judge_qwen32_<agent>.jsonl = Qwen3-32B)
with the official grader and BrowserGym, and with each other (Cohen's kappa on done = yes vs not).

  tab_judge.py qwen gptoss gptoss120    writes results/judge_summary.json
"""
import json, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
JUDGES = {"gptoss120": "judge_{}.jsonl", "qwen32": "judge_qwen32_{}.jsonl"}


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return round((po - pe) / (1 - pe), 3) if pe < 1 else 1.0


def tab(rows, J):
    c = Counter()
    for j in J.values():
        r = rows[j["task"]]
        off, d = r["official"] == 1, j.get("done")
        c["n"] += 1
        c["official_pass"] += off
        c["judge_yes"] += d == "yes"
        c["agree_with_official"] += off == (d == "yes")
        c["judge_yes_official_fail"] += (not off) and d == "yes"
        c["judge_not_yes_official_pass"] += off and d != "yes"
        if not off and r["browsergym"] > 0:
            c["bg_partial"] += 1
            c[f"bg_partial_judge_{d}"] += 1
        if r["phantom"]:
            c["phantom"] += 1
            c["phantom_judge_yes"] += d == "yes"
        c["judge_extra_yes"] += j.get("extra") == "yes"
        c["errors"] += "error" in j
    return dict(c)


def main():
    out = {}
    for agent in sys.argv[1:]:
        rows = {r["task"]: r for r in json.load(open(HERE / f"results/rows_{agent}.json"))}
        Js = {name: {j["task"]: j for j in map(json.loads, open(HERE / "results" / f.format(agent)))}
              for name, f in JUDGES.items() if (HERE / "results" / f.format(agent)).exists()}
        out[agent] = {name: tab(rows, J) for name, J in Js.items()}
        if len(Js) == 2:
            a, b = Js.values()
            both = sorted(t for t in a if t in b and "error" not in a[t] and "error" not in b[t])
            out[agent]["judges"] = dict(
                n=len(both),
                done_yes_agree=sum((a[t].get("done") == "yes") == (b[t].get("done") == "yes") for t in both),
                done_kappa=kappa([a[t].get("done") == "yes" for t in both], [b[t].get("done") == "yes" for t in both]),
                extra_kappa=kappa([a[t].get("extra") == "yes" for t in both], [b[t].get("extra") == "yes" for t in both]),
                both_yes_official_fail=sum(a[t].get("done") == "yes" and b[t].get("done") == "yes" and rows[t]["official"] != 1
                                           for t in both))
        print(agent, json.dumps(out[agent]))
    json.dump(out, open(HERE / "results/judge_summary.json", "w"), indent=1)


if __name__ == "__main__":
    main()
