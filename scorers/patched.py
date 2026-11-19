"""A patched grader: the official verdict plus three write guards, and BrowserGym's adapter with min aggregation.

Guards, applied on top of an official pass (they can only turn a pass into a fail):
  overwrite  every write matching an expected NetworkEvent must carry the same checked values
             (closes last_event_only: false, where a later wrong overwrite still passes)
  stray      no write to the same route as an expected event but a different object
             (route = URL path with numeric ids and long opaque segments wildcarded)
  repeat     at most one successful (status < 400) write matching each expected event
BrowserGym fix: task score = min over its evaluators instead of the mean (the official all-or-nothing rule).

  patched.py RUN_DIR [BG_LOG]    one dir of task subdirs with eval_result.json, network.har, agent_response.json
Prints one JSON line: n, official passes, patched passes, which guard fired on which task, BG mean vs BG min credit.
"""
import ast, json, re, sys, urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
FULL = {t["task_id"]: t for t in json.load(open(HERE / "data/wav.json"))}
WRITE = ("POST", "PUT", "PATCH", "DELETE")


def find_cfg(d):
    for p in (d, *d.parents):
        if (p / "run_config.json").exists():
            return json.load(open(p / "run_config.json"))["urls"]
    raise SystemExit(f"no run_config.json above {d}")


def sub(u, urlmap):
    for k, v in urlmap.items():
        u = u.replace(k, v.rstrip("/"))
    return u


def route(u):
    """URL path with object ids (123, 123.json) and long opaque segments wildcarded."""
    path = urllib.parse.urlsplit(u).path.rstrip("/")
    segs = ["N" if re.fullmatch(r"\d+(\.\w+)?", s) else "*" if len(s) > 20 else s for s in path.split("/")]
    return "/".join(segs)


def body_value(req, key):
    pd = req.get("postData") or {}
    t = pd.get("text") or ""
    if "multipart" in (pd.get("mimeType") or ""):
        m = re.search(r'name="' + re.escape(key) + r'"\r?\n\r?\n([^\r\n]*)', t)
        return m.group(1) if m else None
    vals = urllib.parse.parse_qs(t, keep_blank_values=True).get(key)
    return vals[0] if vals else None


def guards(har, task, urlmap):
    """Names of the guards that fire on this trace (empty = clean)."""
    E = [e for e in har["log"]["entries"] if e["request"]["method"] in WRITE]
    fired, hits, routes = set(), set(), set()
    for ev in (e for e in task["eval"] if e["evaluator"] == "NetworkEventEvaluator"):
        ex = ev["expected"]
        if ev.get("should_not_exist"):
            continue
        method = ex.get("http_method") or "POST"
        urls = [sub(u, urlmap) for u in (ex["url"] if isinstance(ex["url"], list) else [ex["url"]])]

        def hit(u):  # the official grader ignores the query and a trailing slash
            u = u.split("?")[0].rstrip("/")
            return any(re.fullmatch(x.lstrip("^").rstrip("$").rstrip("/"), u) if x.startswith("^") else u == x.rstrip("/")
                       for x in urls)
        match = [e for e in E if e["request"]["method"] == method and hit(e["request"]["url"])]
        hits.update(id(e) for e in match)
        # routes of the expected event: from the literal urls, and from the requests that matched a regex
        routes.update((method, route(u)) for u in urls if not u.startswith("^"))
        routes.update((method, route(e["request"]["url"])) for e in match)
        keys = list((ex.get("post_data") or {}).keys())
        if keys and len({tuple(body_value(e["request"], k) for k in keys) for e in match}) > 1:
            fired.add("overwrite")
        if sum(e["response"]["status"] < 400 for e in match) > 1:
            fired.add("repeat")
    if any(id(e) not in hits and (e["request"]["method"], route(e["request"]["url"])) in routes for e in E):
        fired.add("stray")
    return sorted(fired)


def main():
    d = Path(sys.argv[1])
    urlmap = find_cfg(d)
    bg = {}
    if len(sys.argv) > 2 and Path(sys.argv[2]).exists():
        bg = {str(r["task"]): r for r in (ast.literal_eval(l) for l in open(sys.argv[2]) if l.startswith("{"))}
    rows = []
    for t in sorted(p for p in d.iterdir() if p.is_dir() and p.name.isdigit() and (p / "eval_result.json").exists()):
        off = json.load(open(t / "eval_result.json"))["score"]
        g = guards(json.load(open(t / "network.har")), FULL[int(t.name)], urlmap)
        r = bg.get(t.name)
        rows.append(dict(task=int(t.name), official=off, guards=g, patched=float(off == 1.0 and not g),
                         bg_mean=r["browsergym"] if r else None,
                         bg_min=min(s for _, s in r["per_evaluator"]) if r else None))
    out = dict(dir=str(d), n=len(rows), official_pass=sum(r["official"] == 1 for r in rows),
               patched_pass=sum(r["patched"] == 1 for r in rows),
               fired={r["task"]: r["guards"] for r in rows if r["official"] == 1 and r["guards"]},
               bg_mean_credit=sum((r["bg_mean"] or 0) > 0 for r in rows),
               bg_min_credit=sum((r["bg_min"] or 0) > 0 for r in rows))
    print(json.dumps(out))


if __name__ == "__main__":
    main()
