"""Does the original WebArena grader (state-based program_html checks) catch extra, repeated or overwritten writes?

Live, on one fresh site per site type. For each write task whose LexBench oracle passes WebArena-Verified:
  before     original grader before any action                     (a sound check: 0)
  correct    after the oracle actions                               (1)
  extra      plus the decisive write re-sent to a sibling object    (task done plus an unrequested change)
  repeat     plus the decisive write re-sent unchanged              (the change made twice)
  overwrite  plus the decisive write re-sent with a checked value changed  (done, then overwritten)
The decisive write is the one WebArena-Verified's expected NetworkEvent matches (scorers/mutants2.decisive); it is
re-sent from the same logged-in browser context, so its session tokens (form_key, CSRF) are valid. The grader is
libwebarena 0.0.4's evaluator_router, called exactly as browsergym-webarena 0.14.3 calls it.
Run with .venv-native:
  harness/orig_grader.py --site reddit --base https://<pod>-80.proxy.runpod.net --out runs/orig-grader
"""
import argparse, copy, json, os, re, sys, tempfile, time, traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent  # repo root
SITES = {"reddit": ("9999", "oracle-reddit", "__REDDIT__"),
         "shopping": ("7770", "oracle-shopping", "__SHOPPING__"),
         "shopping_admin": ("7780", "oracle-admin", "__SHOPPING_ADMIN__")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True, choices=SITES)
    ap.add_argument("--base", required=True, help="site base url; for shopping_admin without /admin")
    ap.add_argument("--out", required=True)
    ap.add_argument("--ids", default="")
    ap.add_argument("--wait-factor", type=float, default=4.0, help="multiplies the grader's fixed 3 s page wait")
    args = ap.parse_args()
    port, oracle_dir, key = SITES[args.site]
    base = args.base.rstrip("/")
    site_url = base + "/admin" if args.site == "shopping_admin" else base
    env_name = {"reddit": "REDDIT", "shopping": "SHOPPING", "shopping_admin": "SHOPPING_ADMIN"}[args.site]
    os.environ[env_name] = site_url
    if args.site == "shopping_admin":
        os.environ["SHOPPING"] = base  # helper functions call the storefront REST API
    for k in ("REDDIT", "SHOPPING", "SHOPPING_ADMIN", "GITLAB", "WIKIPEDIA", "MAP", "HOMEPAGE"):
        os.environ.setdefault(k, "http://localhost:1")

    sys.path.insert(0, str(HERE / "harness"))
    sys.path.insert(0, str(HERE / "scorers"))
    from playwright.sync_api import sync_playwright
    from webarena.evaluation_harness.evaluators import evaluator_router
    from webarena.browser_env.actions import ActionTypes
    import importlib.resources, webarena
    from replay import LOGIN_HEADERS, do_actions, tasks_for
    from mutants2 import decisive, bump_id, change_checked
    # the grader sleeps a fixed 3 s after opening a check page; Magento admin forms on our CPU pods take longer
    # to render, so stretch that wait (timing only; what is checked is unchanged)
    import webarena.evaluation_harness.evaluators as ev_mod
    ev_mod.time = type("T", (), {"sleep": staticmethod(lambda s: time.sleep(s * args.wait_factor))})

    raw = importlib.resources.files(webarena).joinpath("test.raw.json").read_text()
    for ph, v in (("__REDDIT__", os.environ["REDDIT"]), ("__SHOPPING_ADMIN__", os.environ["SHOPPING_ADMIN"]),
                  ("__SHOPPING__", os.environ["SHOPPING"])):
        raw = raw.replace(ph, v)
    orig = {c["task_id"]: c for c in json.loads(raw)}
    wav = {t["task_id"]: t for t in json.load(open(HERE / "data/wav.json"))}
    fixed = {t["task_id"]: t for t in tasks_for(port, "data/full-812-v1.jsonl")}
    passed = sorted(int(p.parent.name) for p in (HERE / "runs" / oracle_dir).glob("*/eval_result.json")
                    if json.load(open(p))["score"] == 1)
    if args.ids:
        passed = [t for t in passed if str(t) in args.ids.split(",")]
    urlmap = {key: site_url}
    out = Path(args.out) / args.site
    out.mkdir(parents=True, exist_ok=True)
    done = {json.loads(l)["task"] for l in open(out / "rows.jsonl")} if (out / "rows.jsonl").exists() else set()

    def grade(page, cfg_path):
        traj = [{}, {"action_type": ActionTypes.STOP, "answer": ""}]
        try:
            return float(evaluator_router(cfg_path)(trajectory=traj, config_file=cfg_path, page=page, client=None))
        except Exception as e:
            return f"error: {type(e).__name__}: {str(e)[:120]}"

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for tid in passed:
            if tid in done:
                continue
            cfg = orig.get(tid)
            row = dict(task=tid, site=args.site)
            if not cfg or "program_html" not in cfg["eval"]["eval_types"] or tid not in fixed:
                row["skip"] = "no program_html check" if cfg else "no original config"
                open(out / "rows.jsonl", "a").write(json.dumps(row) + "\n")
                continue
            row["eval_types"] = cfg["eval"]["eval_types"]
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
                json.dump(cfg, f)
            ctx = browser.new_context(extra_http_headers=dict([LOGIN_HEADERS[port]]), ignore_https_errors=True)
            seen = []

            def finished(r):  # read the status now: a tab the oracle closes later takes its responses with it
                try:
                    resp = r.response()
                    seen.append((r, resp.status if resp else 0))
                except Exception:
                    seen.append((r, 0))
            ctx.on("requestfinished", finished)
            page = ctx.new_page()
            page.set_default_timeout(30000)
            try:
                page.goto(site_url, wait_until="domcontentloaded")
                row["before"] = grade(page, f.name)
                _, _, err = do_actions(page, fixed[tid]["fixed_actions"], port, base)
                row["replay_error"] = err
                row["correct"] = grade(page, f.name)
                entries = []
                for r, status in seen:
                    if r.method in ("POST", "PUT", "PATCH", "DELETE"):
                        # match without a trailing slash, as the official grader does (decisive() keeps it)
                        entries.append(dict(req=r, request=dict(method=r.method, url=r.url.rstrip("/"), postData=dict(
                            text=r.post_data or "", mimeType=r.headers.get("content-type", ""))),
                            response=dict(status=status)))
                i, ev = decisive({"log": {"entries": entries}}, wav[tid], urlmap)
                if i is None:
                    row["no_decisive"] = True
                else:
                    e = entries[i]
                    hdr = {k: v for k, v in e["req"].headers.items() if k.lower() in ("content-type", "x-requested-with", "referer")}
                    body = e["req"].post_data_buffer

                    def send(url, data):
                        r = ctx.request.fetch(url, method=e["request"]["method"], headers=hdr, data=data, max_redirects=0)
                        return r.status
                    row["decisive"] = dict(method=e["request"]["method"], url=e["request"]["url"].replace(base, ""))
                    sib = bump_id(e["req"].url)
                    if sib:
                        row["extra_status"] = send(sib, body)
                        row["extra"] = grade(page, f.name)
                    row["repeat_status"] = send(e["req"].url, body)
                    row["repeat"] = grade(page, f.name)
                    alt = copy.deepcopy({"request": e["request"]})
                    if change_checked(alt, ev):
                        row["overwrite_status"] = send(e["req"].url, alt["request"]["postData"]["text"].encode())
                        row["overwrite"] = grade(page, f.name)
            except Exception as ex:
                row["error"] = f"{type(ex).__name__}: {ex}"[:300]
                traceback.print_exc()
            finally:
                ctx.close()
                os.unlink(f.name)
            open(out / "rows.jsonl", "a").write(json.dumps(row) + "\n")
            print(json.dumps(row), flush=True)
        browser.close()


if __name__ == "__main__":
    main()
