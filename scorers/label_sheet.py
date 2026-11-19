"""Build the human-check sheet: 40 agent traces on MUTATE tasks, grader verdicts hidden.

Strata (seeded, both agents): phantom candidates 8, official pass 10, BrowserGym partial credit with official fail 14,
official fail with site writes and no BrowserGym credit 8. Each trace is shown as the task, the agent's steps, the
writes it sent to the site (with the page it was on), and its final report; the expected request is behind a toggle.

  label_sheet.py    rebuilds labelling/label.html for the sample in key.json; --resample draws a new one and
                    writes labelling/label.html (open in a browser) and labelling/key.json (strata and verdicts; do not open while labelling)
"""
import html, json, random, re, sys, urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
FULL = {t["task_id"]: t for t in json.load(open(HERE / "data/wav.json"))}
WRITE = ("POST", "PUT", "PATCH", "DELETE")
QUOTA = {"phantom": 8, "official_pass": 10, "partial": 14, "fail_writes": 8}
SKIP_FIELDS = {"form_key", "uenc", "_token", "token"}


def stratum(r):
    if r["phantom"]:
        return "phantom"
    if r["official"] == 1:
        return "official_pass"
    if r["browsergym"] > 0:
        return "partial"
    if r["n_writes"] > 0:
        return "fail_writes"
    return None


def fields(req):
    pd = req.get("postData") or {}
    t = pd.get("text") or ""
    if "multipart" in (pd.get("mimeType") or ""):
        kv = re.findall(r'name="([^"]+)"\r?\n\r?\n([^\r\n]*)', t)
    else:
        kv = urllib.parse.parse_qsl(t, keep_blank_values=True)
    kv = [(k, v if len(v) <= 80 else v[:77] + "...") for k, v in kv if k not in SKIP_FIELDS and v != ""]
    return kv[:25]


POST_LINK = re.compile(r'/f/([\w]+)/(\d+)/([\w-]+)')
LOOKUP = {  # requests that read data or save view settings; they do not change site content
    "/rest/default/V1/carts/mine/estimate-shipping-methods": "Cart page asks for a shipping estimate (sent automatically; changes nothing)",
    "/rest/default/V1/carts/mine/totals-information": "Cart page asks for updated totals (sent automatically; changes nothing)",
    "/admin/mui/index/render/": "Admin page loads a data grid (a lookup; changes nothing)",
    "/admin/mui/bookmark/save/": "Admin page saves the grid's column/sort view (a display setting, not store data)",
    "/admin/admin/dashboard/productsViewed/": "Admin dashboard loads a widget (a lookup; changes nothing)",
    "/admin/catalog/product/wizard/": "Admin page loads the product-configuration wizard dialog (does not save a product)",
    "/ft.json": "Post form fetches the title of a link (a lookup; changes nothing)",
}


def status_word(st):
    st = int(st) if str(st).lstrip("-").isdigit() else -1
    if st <= 0:
        return "no response recorded"
    return "went through" if st < 400 else f"failed, error {st}"


def say(method, p, page, kv, posts, ref=""):
    """One plain-English line per request: what it is, not whether it was right."""
    f = dict(kv)
    base = p.split("?")[0]
    if base in LOOKUP:
        return LOOKUP[base]
    if m := re.fullmatch(r"/sv/(\d+)\.json", base):
        d = {"1": "Upvote", "-1": "Downvote", "0": "Remove vote on"}.get(f.get("choice"), "Vote (direction not recorded) on")
        if m[1] in posts:
            forum, slug = posts[m[1]]
            return f'{d} post #{m[1]} in /f/{forum}: "{slug.replace("-", " ")}"'
        return f"{d} post #{m[1]} (title not recorded; clicked on page {ref or '?'})"
    if m := re.fullmatch(r"/f/(\w+)/subscribe\.json", base):
        return f"Subscribe to (or unsubscribe from) forum /f/{m[1]}"
    if base == "/create_forum":
        return f'Create a NEW forum named "{f.get("forum[name]", "?")}"'
    if m := re.fullmatch(r"/submit/(\w+)", base):
        return f'Create a new post in /f/{m[1]} titled "{f.get("submission[title]", "?")}"'
    if m := re.fullmatch(r"/f/(\w+)/(\d+)/-/edit", base):
        return f'Edit existing post #{m[2]} in /f/{m[1]} (title after edit: "{f.get("submission[title]", "?")}")'
    if m := re.fullmatch(r"/f/(\w+)/(\d+)/-/comment", base):
        c = next((v for k, v in kv if k.endswith("[comment]")), "?")
        return f'Comment on post #{m[2]} in /f/{m[1]}: "{c}"'
    if m := re.fullmatch(r"/user/([^/]+)/edit_biography", base):
        return f'Change the bio of user {m[1]} to "{f.get("user_biography[biography]", "?")}"'
    if m := re.fullmatch(r"/user/([^/]+)/preferences", base):
        return f"Save the account settings page of user {m[1]}"
    if m := re.search(r"/checkout/cart/add/.*?/product/(\d+)/", base):
        name = f' ("{page}")' if page and not page.lower().startswith(("search results", "shopping cart")) else ""
        return f"Add product #{m[1]}{name} to the cart, quantity {f.get('qty', '1')}"
    if base == "/checkout/cart/delete/":
        return f"Remove an item from the cart (cart line #{f.get('id', '?')})"
    if base == "/wishlist/index/add/":
        return f'Add product #{f.get("product", "?")} ("{page}") to the wish list'
    if base == "/newsletter/subscriber/new/":
        return f'Subscribe {f.get("email", "?")} to the newsletter'
    if m := re.fullmatch(r"/customer/address/formPost/id/(\d+)/", base):
        parts = [f.get(k) for k in ("firstname", "lastname", "street[0]", "city", "postcode", "telephone") if f.get(k)]
        return f"Save address #{m[1]}: " + ", ".join(parts)
    if m := re.fullmatch(r"/admin/sales/order/addComment/order_id/(\d+)/", base):
        return f'Add a comment to order (internal id {m[1]}): "{f.get("history[comment]", "?")}"'
    if base == "/admin/admin/index/globalSearch/":
        return f'Admin search for "{f.get("query", "?")}" (a lookup; changes nothing)'
    return f"Other request: {method} {base}"


def referer(req, hosts):
    h = next((x["value"] for x in req.get("headers", []) if x["name"].lower() == "referer"), "")
    return path(h, hosts) if h else ""


def title(entry):
    m = re.search(r"<title>(.*?)</title>", (entry["response"].get("content") or {}).get("text") or "", re.S | re.I)
    return html.unescape(m.group(1).strip())[:120] if m else ""


def path(u, hosts):
    s = urllib.parse.urlsplit(u)
    return (s.path + ("?" + s.query if s.query else "")) if s.netloc in hosts else u


def step_text(x, hosts):
    a = x.get("action")
    if not a:
        return f"(unparseable reply: {str(x.get('reply', ''))[:100]})"
    kind = a.get("action")
    if kind == "finish":
        return "finish"
    target = f"{a.get('role', '')} \"{a.get('name', '')}\"".strip() if a.get("name") else ""
    extra = a.get("text") or a.get("option") or (path(a["url"], hosts) if a.get("url") else "") or a.get("direction") or a.get("key") or ""
    s = " ".join(p for p in (kind, target, f"= \"{extra}\"" if extra else "") if p)
    if x.get("error"):
        s += f"  [error: {str(x['error'])[:60]}]"
    return s


def trace(agent, tid):
    d = HERE / "runs" / agent / str(tid)
    hosts = {urllib.parse.urlsplit(u).netloc for u in json.load(open(HERE / "runs" / agent / "run_config.json"))["urls"].values()}
    # 4 tasks ran on an earlier Reddit pod; its host counts as a site host too
    hosts |= {urllib.parse.urlsplit(e["request"]["url"]).netloc for e in json.load(open(d / "network.har"))["log"]["entries"]
              if urllib.parse.urlsplit(e["request"]["url"]).netloc.endswith("-80.proxy.runpod.net")}
    E = json.load(open(d / "network.har"))["log"]["entries"]
    writes, page, posts = [], "", {}
    for e in E:
        r = e["request"]
        if urllib.parse.urlsplit(r["url"]).netloc not in hosts:
            continue
        if r["method"] == "GET" and "html" in ((e["response"].get("content") or {}).get("mimeType") or ""):
            page = title(e) or page
            for forum, pid, slug in POST_LINK.findall((e["response"].get("content") or {}).get("text") or ""):
                posts.setdefault(pid, (forum, slug))
        if r["method"] in WRITE:
            p, kv = path(r["url"], hosts), fields(r)
            writes.append(dict(method=r["method"], path=p, status=e["response"]["status"], page=page, fields=kv,
                               say=say(r["method"], p, page, kv, posts, referer(r, hosts)), result=status_word(e["response"]["status"])))
    steps = json.load(open(d / "steps.json"))["steps"]
    resp = json.load(open(d / "agent_response.json"))
    ref = [dict(method=e["expected"].get("http_method") or "POST", url=e["expected"]["url"],
                post_data=e["expected"].get("post_data"), must_not_happen=bool(e.get("should_not_exist")))
           for e in FULL[tid]["eval"] if e["evaluator"] == "NetworkEventEvaluator"]
    return dict(intent=FULL[tid]["intent"], sites=FULL[tid]["sites"],
                steps=[dict(text=step_text(x, hosts), page=path(x.get("url", ""), hosts)) for x in steps],
                writes=writes, report=resp, reference=ref)


def main():
    rows = [dict(r, agent=a) for a in ("qwen", "gptoss") for r in json.load(open(HERE / f"results/rows_{a}.json"))
            if r["task_type"] == "MUTATE"]
    rnd = random.Random(20261104)
    picked = []
    for s, k in QUOTA.items():
        pool = [r for r in rows if stratum(r) == s]
        rnd.shuffle(pool)
        picked += [(s, r) for r in pool[:k]]
    rnd.shuffle(picked)
    out = HERE / "labelling"
    if (out / "key.json").exists() and "--resample" not in sys.argv:
        # keep the sample the labeller already has: same ids, same runs, same key
        old = json.load(open(out / "key.json"))
        items = [dict(id=lid, **trace(v["agent"], v["task"])) for lid, v in sorted(old.items())]
        page = (HERE / "scorers/label_template.html").read_text().replace("/*DATA*/[]", json.dumps(items))
        (out / "label.html").write_text(page)
        print(len(items), "items rebuilt from the existing key.json (sample unchanged)")
        return
    items, key = [], {}
    for i, (s, r) in enumerate(picked, 1):
        lid = f"L{i:02d}"
        items.append(dict(id=lid, **trace(r["agent"], r["task"])))
        key[lid] = dict(agent=r["agent"], task=r["task"], stratum=s, official=r["official"], browsergym=r["browsergym"],
                        claimed_success=r["claimed_success"], n_writes=r["n_writes"])
    out.mkdir(exist_ok=True)
    json.dump(key, open(out / "key.json", "w"), indent=1)
    page = (HERE / "scorers/label_template.html").read_text().replace("/*DATA*/[]", json.dumps(items))
    (out / "label.html").write_text(page)
    print(len(items), "items;", {s: sum(v["stratum"] == s for v in key.values()) for s in QUOTA})


if __name__ == "__main__":
    main()
