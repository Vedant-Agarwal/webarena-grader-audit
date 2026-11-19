"""Make trace variants of oracle runs for the grader-consistency test.

Equivalent variants (the same browser session; a sound grader should keep its verdict):
  host      proxy https host -> http://localhost:9999 (config rewritten to match)
  hdrcase   all request/response header names lower-cased
  reload    the final page load is repeated once at the end (user refreshes the result page)
  extra_get an unrelated GET of the site home page is appended after the task
  nobody    request bodies dropped (what a recorder that omits bodies produces)
Breaking variants (the task was not done; a sound grader should fail it):
  drop_write  every POST/PUT/PATCH/DELETE removed
  alter_write the first form value of the last write request changed

  variants.py SRC_RUN_DIR OUT_ROOT
Writes OUT_ROOT/<variant>/<task>/{agent_response.json, network.har} and OUT_ROOT/<variant>/run_config.json.
"""
import copy, json, re, shutil, sys
from pathlib import Path

WRITE = ("POST", "PUT", "PATCH", "DELETE")


def entries(har):
    return har["log"]["entries"]


def v_host(har, base):
    from urllib.parse import urlsplit
    origin = "{0.scheme}://{0.netloc}".format(urlsplit(base))
    s = json.dumps(har).replace(origin, "http://localhost:9999")
    return json.loads(s)


def v_hdrcase(har):
    for e in entries(har):
        for part in ("request", "response"):
            for h in e[part].get("headers", []):
                h["name"] = h["name"].lower()
    return har


def last_doc(har):
    docs = [e for e in entries(har) if e["request"]["method"] == "GET" and e.get("_resourceType", "document") == "document"]
    return docs[-1] if docs else None


def v_reload(har):
    d = last_doc(har)
    if d:
        entries(har).append(copy.deepcopy(d))
    return har


def v_extra_get(har, base):
    d = last_doc(har) or entries(har)[-1]
    e = copy.deepcopy(d)
    e["request"]["url"] = base.rstrip("/") + "/"
    e["request"].pop("postData", None)
    e["request"]["method"] = "GET"
    e["response"]["status"] = 200
    entries(har).append(e)
    return har


def v_nobody(har):
    for e in entries(har):
        e["request"].pop("postData", None)
    return har


def v_drop_write(har):
    har["log"]["entries"] = [e for e in entries(har) if e["request"]["method"] not in WRITE]
    return har


def v_alter_write(har):
    w = [e for e in entries(har) if e["request"]["method"] in WRITE and e["request"].get("postData", {}).get("text")]
    if not w:
        return None
    pd = w[-1]["request"]["postData"]
    t = pd["text"]
    if "multipart" in (pd.get("mimeType") or ""):
        t2 = re.sub(r'(name="[^"]+"\r?\n\r?\n)([^\r\n]+)', lambda m: m.group(1) + "ZZaltered", t, count=1)
    else:
        t2 = re.sub(r"=([^&]+)", "=ZZaltered", t, count=1)
    if t2 == t:
        return None
    pd["text"] = t2
    pd.pop("params", None)
    return har


def v_alter_checked(har, task):
    """Change the value of a form field that the task's network check compares (url-encoded or multipart)."""
    import urllib.parse
    keys = [k for e in task["eval"] if e["evaluator"] == "NetworkEventEvaluator"
            for k in ((e.get("expected") or {}).get("post_data") or {})]
    if not keys:
        return None
    for e in reversed(entries(har)):
        pd = e["request"].get("postData") or {}
        t = pd.get("text") or ""
        for k in keys:
            enc = urllib.parse.quote_plus(k)
            t2 = re.sub(re.escape(enc) + r"=[^&]*", enc + "=ZZaltered", t, count=1)
            if t2 == t:
                t2 = re.sub(r'(name="' + re.escape(k) + r'"\r?\n\r?\n)[^\r\n]*', lambda m: m.group(1) + "ZZaltered", t, count=1)
            if t2 != t:
                pd["text"] = t2
                pd.pop("params", None)
                return har
    return None


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    cfg = json.load(open(src / "run_config.json"))
    site_key = next(iter(cfg["urls"]))  # one site per oracle run dir
    base = cfg["urls"][site_key]
    makers = {
        "orig": lambda h: h,
        "host": lambda h: v_host(h, base), "hdrcase": v_hdrcase, "reload": v_reload,
        "extra_get": lambda h: v_extra_get(h, base), "nobody": v_nobody,
        "drop_write": v_drop_write, "alter_write": v_alter_write, "alter_checked": None,
    }
    full = {t["task_id"]: t for t in json.load(open(Path(__file__).resolve().parent.parent / "data/wav.json"))}
    for name, fn in makers.items():
        vdir = out / name
        vdir.mkdir(parents=True, exist_ok=True)
        c = copy.deepcopy(cfg)
        if name == "host":
            c["urls"][site_key] = "http://localhost:9999" + ("/admin" if base.rstrip("/").endswith("/admin") else "")
        json.dump(c, open(vdir / "run_config.json", "w"))
        n = 0
        for d in sorted(p for p in src.iterdir() if p.is_dir() and p.name.isdigit()):
            if not (d / "network.har").exists():
                continue
            raw = json.load(open(d / "network.har"))
            har = v_alter_checked(raw, full[int(d.name)]) if name == "alter_checked" else fn(raw)
            if har is None:
                continue
            t = vdir / d.name
            t.mkdir(exist_ok=True)
            shutil.copy(d / "agent_response.json", t / "agent_response.json")
            json.dump(har, open(t / "network.har", "w"))
            n += 1
        print(name, n)


if __name__ == "__main__":
    main()
