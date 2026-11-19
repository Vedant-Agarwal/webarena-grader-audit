"""How often do real agents make extra, repeated or overwritten writes, on any write task (passed or not)?

Uses the patched grader's guards (scorers/patched.py) on every MUTATE run, plus writes to a route no expected
event uses at all (e.g. creating a forum when asked to post).
  side_effects.py qwen gptoss gptoss120    writes results/side_effects.json
"""
import json, re, sys, urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from patched import FULL, HERE, WRITE, find_cfg, guards, route, sub

NO_SUBMIT = {528, 529, 530, 689, 690, 691, 692, 693}


def main():
    out = {}
    for agent in sys.argv[1:]:
        d = HERE / "runs" / agent
        urlmap = find_cfg(d)
        hosts = {urllib.parse.urlsplit(u).netloc for u in urlmap.values()}
        rows = {r["task"]: r for r in json.load(open(HERE / f"results/rows_{agent}.json"))}
        c = dict(mutate=0, with_writes=0, overwrite=0, stray=0, repeat=0, any_guard=0, off_route=0, any=0, tasks={})
        for t, r in rows.items():
            if r["task_type"] != "MUTATE" or t in NO_SUBMIT:
                continue
            har = json.load(open(d / str(t) / "network.har"))
            ws = [e for e in har["log"]["entries"] if e["request"]["method"] in WRITE
                  and urllib.parse.urlsplit(e["request"]["url"]).netloc in hosts and e["response"]["status"] < 400]
            c["mutate"] += 1
            if not ws:
                continue
            c["with_writes"] += 1
            g = guards(har, FULL[t], urlmap)
            # routes of the expected events (literal urls; regex urls only by their literal prefix)
            exp = [e["expected"] for e in FULL[t]["eval"] if e["evaluator"] == "NetworkEventEvaluator"]
            eroutes = set()
            for ex in exp:
                for u in (ex["url"] if isinstance(ex["url"], list) else [ex["url"]]):
                    u = sub(u, urlmap)
                    eroutes.add(route(u) if not u.startswith("^") else route(re.split(r"[\\.\[(*+?]", u.lstrip("^"))[0]))
            ignore = ("/search", "globalSearch", "/mui/", "/ajax", "isAjax", "/cookie", "/customer/section/load")
            off = [e for e in ws if not any(route(e["request"]["url"]).startswith(er.rstrip("/").rsplit("/N", 1)[0]) for er in eroutes)
                   and not any(k in e["request"]["url"] for k in ignore)]
            for k in g:
                c[k] += 1
            c["any_guard"] += bool(g)
            c["off_route"] += bool(off)
            c["any"] += bool(g or off)
            if g or off:
                c["tasks"][t] = dict(guards=g, off_route=[urllib.parse.urlsplit(e["request"]["url"]).path[:60] for e in off][:3],
                                     official=r["official"])
        out[agent] = c
        print(agent, {k: v for k, v in c.items() if k != "tasks"})
    json.dump(out, open(HERE / "results/side_effects.json", "w"), indent=1)


if __name__ == "__main__":
    main()
