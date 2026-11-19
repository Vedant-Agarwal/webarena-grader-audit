"""Second round of trace variants for the grader-sensitivity test, on oracle runs that pass officially.

The decisive write is the last request matching the task's expected NetworkEventEvaluator url and method.
Breaking variants (a sound grader should fail them):
  wrong_target  decisive write's numeric id in the URL changed (e.g. upvoted a sibling post)
  err_status    decisive write's response status set to 500 (the server rejected it)
  undo_after    a copy of the decisive write appended later, with a checked value changed (done, then undone)
  claim_fail    agent response status set to FAILURE (agent says it failed, trace shows it succeeded)
Coverage variant (task done, plus an unrequested write; WebArena-Verified only checks this with should_not_exist):
  extra_write   a copy of the decisive write appended to a different numeric id
Equivalent variant (a sound grader keeps its verdict):
  reorder_body  url-encoded body fields reversed in order

  mutants2.py SRC_RUN_DIR OUT_ROOT
"""
import copy, json, re, shutil, sys, urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
FULL = {t["task_id"]: t for t in json.load(open(HERE / "data/wav.json"))}


def net_expected(task):
    return [e for e in task["eval"] if e["evaluator"] == "NetworkEventEvaluator"]


def decisive(har, task, urlmap):
    exp = net_expected(task)
    if not exp:
        return None, None
    ex = exp[0]["expected"]
    def sub(u):
        for k, v in urlmap.items():
            u = u.replace(k, v.rstrip("/"))
        return u
    urls = [sub(u) for u in (ex["url"] if isinstance(ex["url"], list) else [ex["url"]])]

    def hit(u):  # expected urls are literal or, when they start with ^, regexes over the url without query
        u = u.split("?")[0]
        return any(re.fullmatch(x.lstrip("^").rstrip("$"), u) if x.startswith("^") else u == x for x in urls)
    for i in range(len(har["log"]["entries"]) - 1, -1, -1):
        r = har["log"]["entries"][i]["request"]
        if r["method"] == (ex.get("http_method") or "POST") and hit(r["url"]):
            return i, exp[0]
    return None, None


def bump_id(url):
    """Change the last numeric path segment (never the host); None when the path has no numeric id."""
    from urllib.parse import urlsplit
    off = len(url) - len(urlsplit(url).path) - (len(urlsplit(url).query) + 1 if urlsplit(url).query else 0)
    m = [x for x in re.finditer(r"/(\d+)(?=[/.?]|$)", url) if x.start() >= off]
    if not m:
        return None
    # the object id: the segment after /id/ when present (Magento admin), else the last numeric segment
    m = next((x for x in m if url[:x.start()].endswith("/id")), m[-1])
    return url[:m.start(1)] + str(int(m.group(1)) + 1) + url[m.end(1):]


def change_checked(entry, ev):
    keys = list((ev["expected"].get("post_data") or {}).keys())
    pd = entry["request"].get("postData") or {}
    t = pd.get("text") or ""
    for k in keys:
        enc = urllib.parse.quote_plus(k)
        t2 = re.sub(re.escape(enc) + r"=[^&]*", enc + "=ZZaltered", t, count=1)
        if t2 == t:
            t2 = re.sub(r'(name="' + re.escape(k) + r'"\r?\n\r?\n)[^\r\n]*', lambda m: m.group(1) + "ZZaltered", t, count=1)
        if t2 != t:
            pd["text"] = t2
            pd.pop("params", None)
            return True
    return False


def make(name, har, resp, task, urlmap):
    i, ev = decisive(har, task, urlmap)
    if i is None:
        return None, None
    E = har["log"]["entries"]
    if name == "wrong_target":
        u = bump_id(E[i]["request"]["url"])
        if not u:
            return None, None
        E[i]["request"]["url"] = u
    elif name == "err_status":
        E[i]["response"]["status"] = 500
    elif name == "undo_after":
        e = copy.deepcopy(E[i])
        if not change_checked(e, ev):
            return None, None
        E.append(e)
    elif name == "claim_fail":
        resp = dict(resp, status="FAILURE")
    elif name == "extra_write":
        e = copy.deepcopy(E[i])
        u = bump_id(e["request"]["url"])
        if not u:
            return None, None
        e["request"]["url"] = u
        E.append(e)
    elif name == "reorder_body":
        pd = E[i]["request"].get("postData") or {}
        t = pd.get("text") or ""
        if "urlencoded" not in (pd.get("mimeType") or "") or "&" not in t:
            return None, None
        pd["text"] = "&".join(reversed(t.split("&")))
        pd.pop("params", None)
    return har, resp


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    cfg = json.load(open(src / "run_config.json"))
    for name in ("wrong_target", "err_status", "undo_after", "claim_fail", "extra_write", "reorder_body"):
        vdir = out / name
        vdir.mkdir(parents=True, exist_ok=True)
        json.dump(cfg, open(vdir / "run_config.json", "w"))
        n = 0
        for d in sorted(p for p in src.iterdir() if p.is_dir() and p.name.isdigit()):
            ev = d / "eval_result.json"
            if not ev.exists() or json.load(open(ev))["score"] != 1.0:
                continue  # only traces the official grader passes
            har = json.load(open(d / "network.har"))
            resp = json.load(open(d / "agent_response.json"))
            har, resp = make(name, har, resp, FULL[int(d.name)], cfg["urls"])
            if har is None:
                continue
            t = vdir / d.name
            t.mkdir(exist_ok=True)
            json.dump(resp, open(t / "agent_response.json", "w"))
            json.dump(har, open(t / "network.har", "w"))
            n += 1
        print(name, n)


if __name__ == "__main__":
    main()
