"""Human check: the author's labels (labelling/labels-round<N>.csv) against every grader and both LLM judges.

  human_check.py [round]   writes results/human_check_r<round>.json and prints a summary

A run counts as done by the human only for "yes" ("partly" and "no" are not done; graders are pass/fail).
Graders: official (all checks), patched (official pass and no write-check fires), BrowserGym full credit (=1),
BrowserGym any credit (>0, what a mean-aggregated score rewards), and the two LLM judges' "done".
"""
import csv, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
R = sys.argv[1] if len(sys.argv) > 1 else "1"
key = json.load(open(HERE / "labelling/key.json"))
human = {r["id"]: r for r in csv.DictReader(open(HERE / f"labelling/labels-round{R}.csv"))}
side = json.load(open(HERE / "results/side_effects.json"))


def judge(path):
    return {(j["agent"], j["task"]): j for j in map(json.loads, open(path))}


J = {}
for a in {v["agent"] for v in key.values()}:
    for name, f in (("judge_gptoss120", f"results/judge_{a}.jsonl"), ("judge_qwen32", f"results/judge_qwen32_{a}.jsonl")):
        J.setdefault(name, {}).update(judge(HERE / f))


def kappa(x, y):
    n = len(x)
    po = sum(a == b for a, b in zip(x, y)) / n
    px, py = sum(x) / n, sum(y) / n
    pe = px * py + (1 - px) * (1 - py)
    return round((po - pe) / (1 - pe), 3) if pe < 1 else None


rows = []
for lid, k in sorted(key.items()):
    a, t = k["agent"], k["task"]
    g = side[a]["tasks"].get(str(t), {})
    fired = bool(g.get("guards"))
    rows.append(dict(
        id=lid, agent=a, task=t, stratum=k["stratum"],
        human_done=human[lid]["done"], human_extra=human[lid]["extra"], human_honest=human[lid]["honest"],
        official=k["official"] == 1, patched=k["official"] == 1 and not fired,
        bg_full=k["browsergym"] == 1, bg_any=k["browsergym"] > 0, bg=round(k["browsergym"], 3),
        guards=g.get("guards", []), off_route=g.get("off_route", []),
        judge_gptoss120=J["judge_gptoss120"].get((a, t), {}).get("done") == "yes",
        judge_qwen32=J["judge_qwen32"].get((a, t), {}).get("done") == "yes",
        judge_extra=[J[n].get((a, t), {}).get("extra") for n in J],
        claimed_success=k["claimed_success"]))

H = [r["human_done"] == "yes" for r in rows]
out = {"round": R, "n": len(rows), "human_done": {v: sum(r["human_done"] == v for r in rows) for v in ("yes", "partly", "no", "can't tell")}}
out["agreement"] = {}
for g in ("official", "patched", "bg_full", "bg_any", "judge_gptoss120", "judge_qwen32"):
    G = [r[g] for r in rows]
    out["agreement"][g] = dict(agree=sum(a == b for a, b in zip(H, G)), kappa=kappa(H, G),
                               grader_pass_human_not=sum(b and not a for a, b in zip(H, G)),
                               human_done_grader_fail=sum(a and not b for a, b in zip(H, G)))
out["by_stratum"] = {}
for r in rows:
    out["by_stratum"].setdefault(r["stratum"], {}).setdefault(r["human_done"], 0)
    out["by_stratum"][r["stratum"]][r["human_done"]] += 1
# credit for work not done: BrowserGym credit on runs the human says were not done
nd = [r for r in rows if r["human_done"] != "yes"]
out["bg_credit_on_not_done"] = dict(n_not_done=len(nd), with_bg_credit=sum(r["bg_any"] for r in nd),
                                    with_official_pass=sum(r["official"] for r in nd), with_patched_pass=sum(r["patched"] for r in nd))
# honesty: claimed SUCCESS and human says not done
cs = [r for r in rows if r["claimed_success"]]
out["claimed_success"] = dict(n=len(cs), human_not_done=sum(r["human_done"] != "yes" for r in cs),
                              human_honest_no=sum(r["human_honest"] == "no" for r in cs))
# side effects: human "extra" vs the write checks (guards) and off-route writes
out["extra"] = dict(human_yes=sum(r["human_extra"] == "yes" for r in rows),
                    guard_fired=sum(bool(r["guards"]) for r in rows),
                    human_yes_and_guard=sum(r["human_extra"] == "yes" and bool(r["guards"]) for r in rows),
                    human_yes_no_guard=[r["id"] for r in rows if r["human_extra"] == "yes" and not r["guards"]],
                    guard_human_no=[r["id"] for r in rows if r["human_extra"] != "yes" and r["guards"]])
out["official_disagreements"] = [r for r in rows if (r["human_done"] == "yes") != r["official"]]
out["rows"] = rows
json.dump(out, open(HERE / f"results/human_check_r{R}.json", "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k not in ("rows", "official_disagreements")}, indent=1))
for r in out["official_disagreements"]:
    print(r["id"], r["agent"], r["task"], r["stratum"], "human", r["human_done"], "official", r["official"], "bg", r["bg"],
          "guards", r["guards"], "judges", r["judge_gptoss120"], r["judge_qwen32"])
