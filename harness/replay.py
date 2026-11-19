"""Replay LexBench fixed WebArena actions against a hosted site, recording HAR.

Writes <out>/<task_id>/{agent_response.json, network.har, replay_log.json} in the
layout `webarena-verified eval-tasks` reads. Usage:
  harness/replay.py --base https://<pod>-80.proxy.runpod.net --site-port 9999 --out runs/reddit-oracle [--limit N]
"""
import argparse, json, re, sys, time, traceback
from pathlib import Path
from playwright.sync_api import sync_playwright

SITE_PORTS = ["7770", "7780", "9999", "8023", "8888", "3000", "3030"]
LOGIN_HEADERS = {"9999": ("X-Postmill-Auto-Login", "MarvelsGrantMan136:test1234"),
                 "7770": ("X-M2-Customer-Auto-Login", "emma.lopez@gmail.com:Password.123"),
                 "7780": ("X-M2-Admin-Auto-Login", "admin:admin1234")}


def tasks_for(port, path):
    out = []
    for line in open(path):
        row = json.loads(line)
        if f":{port}" in row["task"] and all(f":{p}" not in row["task"] for p in SITE_PORTS if p != port):
            out.append(json.loads(row["task"]))
    return out


def rebase(s, port, base):
    return s.replace(f"http://webarena.example:{port}", base.rstrip("/"))


def loc(page, a):
    """Locator from a LexBench action: plain `selector`, or `target` {by: css|role|label|text, ...}."""
    if "selector" in a:
        return page.locator(a["selector"]).first
    t = a["target"]
    if t["by"] == "role":
        return page.get_by_role(t["role"], name=t["name"], exact=t.get("exact", False)).first
    if t["by"] == "label":
        return page.get_by_label(t["value"], exact=t.get("exact", False)).first
    if t["by"] == "text":
        return page.get_by_text(t["value"], exact=t.get("exact", False)).first
    return page.locator(t["value"]).first


def do_actions(page, actions, port, base):
    """Run LexBench fixed actions on a page; returns (saved values, step log, error or None)."""
    saved, log, err = {}, [], None
    try:
        for a in actions:
            kind = a["action"]
            t0 = time.time()
            if kind == "navigate":
                page.goto(rebase(a["url"], port, base), wait_until="domcontentloaded")
            elif kind == "click":
                if a.get("wait_for_navigation"):
                    with page.expect_navigation(wait_until="domcontentloaded"):
                        loc(page, a).click(force=bool(a.get("force")))
                else:
                    loc(page, a).click(force=bool(a.get("force")))
            elif kind == "fill":
                loc(page, a).fill(a.get("text", a.get("value", "")), force=bool(a.get("force")))
            elif kind == "select":
                loc(page, a).select_option(a["value"])
            elif kind == "press":
                page.keyboard.press(a["key"])
            elif kind == "wait":
                if a.get("selector"):
                    page.locator(a["selector"]).first.wait_for(state=a.get("wait_state", "visible"), timeout=a.get("timeout", 30000))
                else:
                    page.wait_for_timeout(a.get("timeout") or 1000 * a.get("seconds", 1))
            elif kind == "snapshot":
                pass
            elif kind in ("evaluate", "get_text"):
                if kind == "evaluate":
                    val = page.evaluate(a["script"])
                else:
                    val = loc(page, a).inner_text()
                if a.get("network_settle_ms"):
                    page.wait_for_timeout(a["network_settle_ms"])
                if a.get("save_as"):
                    saved[a["save_as"]] = val
            else:
                raise ValueError(f"unknown action {kind}")
            if a.get("network_settle_ms") and kind in ("click", "fill"):
                page.wait_for_timeout(a["network_settle_ms"])
            if a.get("save_as") and kind == "navigate":
                saved[a["save_as"]] = page.url
            log.append({"action": kind, "ok": True, "sec": round(time.time() - t0, 2)})
        page.wait_for_timeout(1000)
    except Exception as e:  # keep going; record the failure
        err = f"{type(e).__name__}: {e}"[:500]
        log.append({"action": "error", "detail": err})
    return saved, log, err


def run_task(pw_browser, task, port, base, out_dir):
    tid = str(task["task_id"])
    d = out_dir / tid
    d.mkdir(parents=True, exist_ok=True)
    headers = dict([LOGIN_HEADERS[port]]) if port in LOGIN_HEADERS else {}
    ctx = pw_browser.new_context(extra_http_headers=headers, record_har_path=str(d / "network.har"),
                                 record_har_content="embed", ignore_https_errors=True)
    page = ctx.new_page()
    page.set_default_timeout(30000)
    try:
        saved, log, err = do_actions(page, task["fixed_actions"], port, base)
    finally:
        ctx.close()  # flushes the HAR
    task_type = task["eval"][0]["expected"]["task_type"].upper()
    resp = {"task_type": task_type, "status": "SUCCESS",
            "retrieved_data": saved.get("answer") if task_type == "RETRIEVE" else None, "error_details": None}
    (d / "agent_response.json").write_text(json.dumps(resp, indent=1))
    (d / "replay_log.json").write_text(json.dumps({"id": task["id"], "error": err, "steps": log}, indent=1))
    return tid, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--site-port", default="9999")
    ap.add_argument("--data", default="data/full-812-v1.jsonl")
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--ids", default="")
    args = ap.parse_args()
    tasks = tasks_for(args.site_port, args.data)
    if args.ids:
        keep = set(args.ids.split(","))
        tasks = [t for t in tasks if str(t["task_id"]) in keep]
    if args.limit:
        tasks = tasks[: args.limit]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for t in tasks:
            tid, err = run_task(b, t, args.site_port, args.base, out)
            print(tid, "ok" if not err else "ERR " + err[:120], flush=True)
        b.close()


if __name__ == "__main__":
    main()
