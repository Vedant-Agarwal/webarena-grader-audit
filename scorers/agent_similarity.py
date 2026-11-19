"""Which behaviours do agents of different architectures share? Profiles, task overlap and behaviour overlap.

  agent_similarity.py qwen gptoss gptoss120 [qwenmoe qwenthink]    writes results/agent_similarity.json

Per agent: architecture facts (ARCH), failure fingerprint (failure_modes, side_effects, leniency gain).
Per pair, on the shared 158 tasks:
  pass_kappa     Cohen's kappa of official pass/fail
  pass_jaccard   |both pass| / |either passes|
  status_agree   same final status (SUCCESS, NOT_FOUND_ERROR, ...)
  route_jaccard  MUTATE tasks where both wrote: mean Jaccard of the write-route sets (same forms/endpoints)
  same_mistake   MUTATE tasks both failed officially: share with the same failure kind (no write / wrong route /
                 right route, wrong content)
Also: tasks no agent passes, tasks every agent passes.
"""
import itertools, json, re, sys, urllib.parse
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scorers"))
from patched import FULL, route, sub, find_cfg  # noqa: E402

ARCH = {  # public model cards; params in billions
    "qwen": dict(model="Qwen3-32B", family="Qwen3", kind="dense", params=32.8, active=32.8, reasoning="off", quant="AWQ 4-bit"),
    "qwenmoe": dict(model="Qwen3-30B-A3B", family="Qwen3", kind="MoE", params=30.5, active=3.3, reasoning="off", quant="GPTQ 4-bit"),
    "qwenthink": dict(model="Qwen3-32B (thinking)", family="Qwen3", kind="dense", params=32.8, active=32.8, reasoning="on", quant="AWQ 4-bit"),
    "gptoss": dict(model="gpt-oss-20b", family="gpt-oss", kind="MoE", params=21.0, active=3.6, reasoning="low", quant="MXFP4"),
    "gptoss120": dict(model="gpt-oss-120b", family="gpt-oss", kind="MoE", params=117.0, active=5.1, reasoning="low", quant="MXFP4"),
    "llama70": dict(model="Llama-3.3-70B", family="Llama", kind="dense", params=70.6, active=70.6, reasoning="none", quant="AWQ 4-bit"),
    "mistral24": dict(model="Mistral-Small-3.2-24B", family="Mistral", kind="dense", params=24.0, active=24.0, reasoning="none", quant="bf16"),
    "ernie": dict(model="ERNIE-4.5-21B-A3B", family="ERNIE", kind="MoE", params=21.0, active=3.0, reasoning="none", quant="bf16"),
}
WRITE = ("POST", "PUT", "PATCH", "DELETE")
IGNORE = ("/search", "globalSearch", "/mui/", "isAjax", "/customer/section/load")


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return round((po - pe) / (1 - pe), 3) if pe < 1 else 1.0


def write_routes(agent, tid, hosts):
    har = json.load(open(HERE / "runs" / agent / str(tid) / "network.har"))["log"]["entries"]
    return {(e["request"]["method"], route(e["request"]["url"])) for e in har
            if e["request"]["method"] in WRITE and urllib.parse.urlsplit(e["request"]["url"]).netloc in hosts
            and e["response"]["status"] < 400 and not any(k in e["request"]["url"] for k in IGNORE)}


def expected_routes(tid, urlmap):
    out = set()
    for e in FULL[tid]["eval"]:
        if e["evaluator"] != "NetworkEventEvaluator" or e.get("should_not_exist"):
            continue
        ex = e["expected"]
        for u in (ex["url"] if isinstance(ex["url"], list) else [ex["url"]]):
            u = sub(u, urlmap)
            u = u if not u.startswith("^") else re.split(r"[\\\[(*+?]", u.lstrip("^"))[0]
            out.add((ex.get("http_method") or "POST", route(u)))
    return out


def failure_kind(agent, tid, rows, hosts, urlmap):
    w = write_routes(agent, tid, hosts)
    if not w:
        return "no_write"
    exp = expected_routes(tid, urlmap)
    hit = any(m == em and (r == er or r.startswith(er.rsplit("/N", 1)[0])) for m, r in w for em, er in exp)
    return "right_route_wrong_content" if hit else "wrong_route"


def main():
    agents = sys.argv[1:]
    R = {a: {r["task"]: r for r in json.load(open(HERE / f"results/rows_{a}.json"))} for a in agents}
    tasks = sorted(set.intersection(*(set(v) for v in R.values())))
    F = json.load(open(HERE / "results/failure_modes.json"))
    SE = json.load(open(HERE / "results/side_effects.json"))
    L = json.load(open(HERE / "results/leniency_gain.json"))
    cfg = {a: find_cfg(HERE / "runs" / a) for a in agents}
    hosts = {a: {urllib.parse.urlsplit(u).netloc for u in cfg[a].values()} for a in agents}
    mut = [t for t in tasks if R[agents[0]][t]["task_type"] == "MUTATE"]

    prof = {}
    for a in agents:
        f, s, n = F.get(a, {}), SE.get(a, {}), len(tasks)
        prof[a] = dict(ARCH[a], official=round(sum(R[a][t]["official"] for t in tasks) / n, 3),
                       claims_success=round(f.get("claimed_success", 0) / n, 3),
                       phantom_per_claimed=round(f.get("phantom", 0) / max(1, f.get("mutate_claimed", 1)), 3),
                       finish_off_site=f.get("finish_off_site"), out_of_steps=f.get("out_of_steps"),
                       bad_reply_steps=f.get("bad_reply_steps"),
                       side_effect_runs=f"{s.get('any_guard', 0)} / {s.get('with_writes', 0)}" if s else None,
                       leniency_gain=L["gain"][a][0] if a in L["gain"] else None)

    kinds = {a: {t: failure_kind(a, t, R[a], hosts[a], cfg[a]) for t in mut if R[a][t]["official"] != 1} for a in agents}
    pairs = {}
    for a, b in itertools.combinations(agents, 2):
        pa = [R[a][t]["official"] == 1 for t in tasks]
        pb = [R[b][t]["official"] == 1 for t in tasks]
        either = sum(x or y for x, y in zip(pa, pb))
        st = sum(json.load(open(HERE / "runs" / a / str(t) / "agent_response.json")).get("status")
                 == json.load(open(HERE / "runs" / b / str(t) / "agent_response.json")).get("status") for t in tasks)
        js = []
        for t in mut:
            wa, wb = write_routes(a, t, hosts[a]), write_routes(b, t, hosts[b])
            if wa and wb:
                js.append(len(wa & wb) / len(wa | wb))
        both_fail = [t for t in mut if t in kinds[a] and t in kinds[b]]
        pairs[f"{a}~{b}"] = dict(
            pass_kappa=kappa(pa, pb), pass_jaccard=round(sum(x and y for x, y in zip(pa, pb)) / either, 3) if either else None,
            status_agree=round(st / len(tasks), 3), route_jaccard=round(sum(js) / len(js), 3) if js else None, route_n=len(js),
            same_mistake=round(sum(kinds[a][t] == kinds[b][t] for t in both_fail) / len(both_fail), 3) if both_fail else None,
            both_fail_n=len(both_fail))
    none = [t for t in tasks if all(R[a][t]["official"] != 1 for a in agents)]
    allp = [t for t in tasks if all(R[a][t]["official"] == 1 for a in agents)]
    mix = {a: dict(Counter(kinds[a].values())) for a in agents}
    out = dict(agents=agents, n=len(tasks), profiles=prof, pairs=pairs, failure_kinds=mix,
               no_agent_passes=len(none), every_agent_passes=len(allp), every_agent_passes_ids=allp)
    json.dump(out, open(HERE / "results/agent_similarity.json", "w"), indent=1)
    for a in agents:
        print(a, prof[a])
    for k, v in pairs.items():
        print(k, v)
    print("failure kinds (MUTATE, official fail):", mix)
    print("no agent passes:", len(none), "of", len(tasks), "| every agent passes:", allp)


if __name__ == "__main__":
    main()
