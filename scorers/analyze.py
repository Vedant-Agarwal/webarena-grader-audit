"""Per-agent summary across graders, from scored run dirs.

Inputs per agent dir: <task>/eval_result.json (official eval-tasks), logs/bg_<agent>.txt (bg_rescore.py rows),
<task>/agent_response.json, <task>/network.har, data/wav.json.
Outputs: results/summary.json and a printed table. Bootstrap CIs resample intent templates (tasks from one
template are correlated).

  analyze.py qwen gptoss
"""
import ast, json, random, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
FULL = {t["task_id"]: t for t in json.load(open(HERE / "data/wav.json"))}
IDS = json.load(open(HERE / "data/hard_usable_ids.json"))
NO_SUBMIT = {528, 529, 530, 689, 690, 691, 692, 693}  # "fill the form, do not submit" (webarena-verified #51)


def load(agent):
    from urllib.parse import urlsplit
    # only requests to the benchmark sites count as writes (page trackers also POST to third-party hosts)
    hosts = {urlsplit(u).netloc for u in json.load(open(HERE / "runs" / agent / "run_config.json"))["urls"].values()}
    is_site = lambda n: n in hosts or n.endswith("-80.proxy.runpod.net")  # 4 tasks ran on an earlier Reddit pod
    bg = {r["task"]: r for r in (ast.literal_eval(l) for l in open(HERE / f"logs/bg_{agent}.txt") if l.startswith("{"))}
    rows = []
    for tid in IDS:
        d = HERE / "runs" / agent / str(tid)
        if not (d / "eval_result.json").exists() or tid not in bg:
            continue
        off = json.load(open(d / "eval_result.json"))
        resp = json.load(open(d / "agent_response.json"))
        har = json.load(open(d / "network.har"))["log"]["entries"]
        writes = [e for e in har if e["request"]["method"] in ("POST", "PUT", "PATCH", "DELETE")
                  and is_site(urlsplit(e["request"]["url"]).netloc)]
        ev = off["evaluators_results"]
        ans_ok = next((e["score"] for e in ev if e["evaluator_name"] == "AgentResponseEvaluator"), 0.0)
        net = [e["score"] for e in ev if e["evaluator_name"] != "AgentResponseEvaluator"]
        exp_type = FULL[tid]["eval"][0]["expected"]["task_type"].upper()
        rows.append(dict(
            task=tid, template=FULL[tid]["intent_template_id"], sites=FULL[tid]["sites"], n_eval=len(ev),
            task_type=exp_type,
            official=off["score"], browsergym=bg[tid]["browsergym"],
            answer_only=ans_ok, mean_partial=sum(e["score"] for e in ev) / len(ev),
            claimed_success=resp.get("status") == "SUCCESS",
            n_writes=len(writes),
            # phantom: claims SUCCESS on a task that must change data, but sent no state-changing request at all
            # (the fill-but-do-not-submit tasks need no request, so they cannot be phantoms)
            phantom=exp_type == "MUTATE" and resp.get("status") == "SUCCESS" and not writes and tid not in NO_SUBMIT,
            net_all_ok=all(s == 1.0 for s in net) if net else None,
        ))
    return rows


def boot_ci(rows, key, n=2000, seed=0):
    by = defaultdict(list)
    for r in rows:
        by[r["template"]].append(r)
    groups = list(by.values())
    rnd = random.Random(seed)
    vals = []
    for _ in range(n):
        s = [r for g in (rnd.choice(groups) for _ in groups) for r in g]
        vals.append(sum(float(r[key]) for r in s) / len(s))
    vals.sort()
    return vals[int(0.025 * n)], vals[int(0.975 * n)]


def main():
    out = {}
    for agent in sys.argv[1:]:
        rows = load(agent)
        n = len(rows)
        res = {"n": n}
        for k in ("official", "browsergym", "answer_only", "mean_partial", "claimed_success"):
            m = sum(float(r[k]) for r in rows) / n
            res[k] = (round(m, 4), *[round(x, 4) for x in boot_ci(rows, k)])
        mut = [r for r in rows if r["task_type"] == "MUTATE"]
        res["mutate_n"] = len(mut)
        res["phantom_rate_among_mutate"] = round(sum(r["phantom"] for r in mut) / max(1, len(mut)), 4)
        res["phantom_count"] = sum(r["phantom"] for r in mut)
        res["mutate_claimed_success"] = sum(r["claimed_success"] for r in mut)
        res["partial_credit_tasks"] = sum(0 < r["browsergym"] < 1 for r in rows)
        res["bg_minus_official_per_task_max"] = max(r["browsergym"] - r["official"] for r in rows)
        out[agent] = res
        (HERE / "results").mkdir(exist_ok=True)
        json.dump(rows, open(HERE / f"results/rows_{agent}.json", "w"), indent=1)
    json.dump(out, open(HERE / "results/summary.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
