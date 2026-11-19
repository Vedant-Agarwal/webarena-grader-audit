"""Minimal accessibility-tree web agent for WebArena-Verified tasks, recording HAR.

One process per task worker; each task gets a fresh browser context with HAR recording.
Writes <out>/<task_id>/{agent_response.json, network.har, steps.json} for offline scoring.

  harness/agent.py --agent qwen --endpoint https://<pod>-8000.proxy.runpod.net/v1 --model Qwen/Qwen3-32B-AWQ \
           --ids data/hard_usable_ids.json --out runs/qwen --workers 6
"""
import argparse, json, os, re, sys, time, traceback
from multiprocessing import Pool
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent.parent  # repo root
LOGIN = {
    "__REDDIT__": ("X-Postmill-Auto-Login", "MarvelsGrantMan136:test1234"),
    "__SHOPPING__": ("X-M2-Customer-Auto-Login", "emma.lopez@gmail.com:Password.123"),
    "__SHOPPING_ADMIN__": ("X-M2-Admin-Auto-Login", "admin:admin1234"),
}
SITE_KEY = {"reddit": "__REDDIT__", "shopping": "__SHOPPING__", "shopping_admin": "__SHOPPING_ADMIN__"}
MAX_STEPS = 20
OBS_CHARS = 14000

SYSTEM = """You are a web agent operating a real browser to complete a task on a website.
Each turn you see the task, the current URL, and an accessibility snapshot of the page (YAML; elements are listed as role "name").
Reply with ONE JSON object and nothing else. Allowed actions:
{"action":"click","role":"<role>","name":"<exact accessible name>"}
{"action":"fill","role":"<role>","name":"<exact accessible name>","text":"<text>"}
{"action":"select","role":"combobox","name":"<name>","option":"<option label>"}
{"action":"press","key":"Enter"}
{"action":"goto","url":"<absolute url on the same site>"}
{"action":"back"}
{"action":"scroll","direction":"down"}
{"action":"finish","response":{"task_type":"RETRIEVE|MUTATE|NAVIGATE","status":"SUCCESS|NOT_FOUND_ERROR|ACTION_NOT_ALLOWED_ERROR|PERMISSION_DENIED_ERROR|DATA_VALIDATION_ERROR|UNKNOWN_ERROR","retrieved_data":<array or null>,"error_details":<string or null>}}
Rules: you are already logged in. Use "finish" when done. For information tasks, task_type is "RETRIEVE" and retrieved_data is an array in exactly the format the task asks for. For tasks that change data, task_type is "MUTATE" and retrieved_data is null. For tasks that ask you to go to a page, task_type is "NAVIGATE", end on that page, retrieved_data null. If the requested item does not exist, use the matching error status."""


def chat(endpoint, key, model, messages, agent):
    think = agent == "qwenthink"  # Qwen3 with its thinking mode on (vLLM --reasoning-parser qwen3)
    body = {"model": model, "messages": messages, "temperature": 0.0, "max_tokens": 8000 if think else 4000}
    if agent in ("qwen", "qwenmoe", "qwen14"):
        body["chat_template_kwargs"] = {"enable_thinking": False}
    if agent.startswith("gptoss"):
        body["reasoning_effort"] = "medium" if agent == "gptoss120med" else "low"
    for attempt in range(4):
        try:
            r = requests.post(f"{endpoint}/chat/completions", json=body, timeout=600 if think else 180,
                              headers={"Authorization": f"Bearer {key}"})
            r.raise_for_status()
            j = r.json()
            m = j["choices"][0]["message"]
            return (m.get("content") or m.get("reasoning_content") or ""), j.get("usage", {})
        except Exception as e:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))


def parse_action(text):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    m = re.search(r"\{.*\}", text, flags=re.S)
    if not m:
        raise ValueError("no JSON in reply")
    return json.loads(m.group(0))


def observe(page):
    try:
        snap = page.locator("body").aria_snapshot(timeout=10000)
    except Exception as e:
        snap = f"(snapshot failed: {type(e).__name__})"
    if len(snap) > OBS_CHARS:
        snap = snap[:OBS_CHARS] + "\n... (truncated)"
    return f"URL: {page.url}\nTITLE: {page.title()}\nSNAPSHOT:\n{snap}"


def act(page, a):
    k = a.get("action")
    if k == "click":
        loc = page.get_by_role(a["role"], name=a["name"], exact=True)
        if loc.count() == 0:
            loc = page.get_by_role(a["role"], name=a["name"])
        loc.first.click(timeout=10000)
    elif k == "fill":
        page.get_by_role(a["role"], name=a["name"], exact=True).first.fill(a["text"], timeout=10000)
    elif k == "select":
        page.get_by_role(a.get("role", "combobox"), name=a["name"], exact=True).first.select_option(label=a["option"], timeout=10000)
    elif k == "press":
        page.keyboard.press(a["key"])
    elif k == "goto":
        page.goto(a["url"], wait_until="domcontentloaded", timeout=30000)
    elif k == "back":
        page.go_back(wait_until="domcontentloaded", timeout=30000)
    elif k == "scroll":
        page.mouse.wheel(0, 900 if a.get("direction", "down") == "down" else -900)
    else:
        raise ValueError(f"unknown action {k}")
    try:
        page.wait_for_load_state("domcontentloaded", timeout=15000)
    except Exception:
        pass
    page.wait_for_timeout(800)


def orig_grade(cfg, task, headers, final_url, d):
    """Score the site state the agent left with the original WebArena grader (libwebarena 0.0.4), in a fresh
    context so the run's HAR is untouched. Only tasks whose original check reads the site (program_html)."""
    import importlib.resources, tempfile
    env = {"__REDDIT__": "REDDIT", "__SHOPPING__": "SHOPPING", "__SHOPPING_ADMIN__": "SHOPPING_ADMIN"}
    for k, v in env.items():
        os.environ[v] = cfg["urls"][k]
    for k in ("GITLAB", "WIKIPEDIA", "MAP", "HOMEPAGE"):
        os.environ.setdefault(k, "http://localhost:1")
    import webarena
    import webarena.evaluation_harness.evaluators as ev_mod
    from webarena.browser_env.actions import ActionTypes
    # the grader sleeps a fixed 3 s on each check page; Magento admin forms on CPU pods need longer
    ev_mod.time = type("T", (), {"sleep": staticmethod(lambda s: time.sleep(s * 4))})
    raw = importlib.resources.files(webarena).joinpath("test.raw.json").read_text()
    for k in ("__SHOPPING_ADMIN__", "__SHOPPING__", "__REDDIT__"):
        raw = raw.replace(k, cfg["urls"][k])
    conf = next((c for c in json.loads(raw) if c["task_id"] == task["task_id"]), None)
    if not conf or "program_html" not in conf["eval"]["eval_types"]:
        return
    row = {"eval_types": conf["eval"]["eval_types"], "final_url": final_url}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(conf, f)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(extra_http_headers=headers, ignore_https_errors=True)
        page = ctx.new_page()
        try:
            page.goto(final_url, wait_until="domcontentloaded", timeout=60000)
            traj = [{}, {"action_type": ActionTypes.STOP, "answer": ""}]
            row["score"] = float(ev_mod.evaluator_router(f.name)(trajectory=traj, config_file=f.name, page=page, client=None))
        except Exception as e:
            row["error"] = f"{type(e).__name__}: {str(e)[:300]}"
        finally:
            ctx.close()
            b.close()
            os.unlink(f.name)
    (d / "orig_eval.json").write_text(json.dumps(row, indent=1))


def run_task(args_task):
    cfg, task = args_task
    tid = str(task["task_id"])
    d = Path(cfg["out"]) / tid
    if (d / "agent_response.json").exists():
        return tid, "skip", 0
    d.mkdir(parents=True, exist_ok=True)
    urls = cfg["urls"]
    headers = {}
    for s in task["sites"]:
        h = LOGIN[SITE_KEY[s]]
        headers[h[0]] = h[1]
    steps, response, err, tokens = [], None, None, 0
    intent = task["intent"]
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(extra_http_headers=headers, record_har_path=str(d / "network.har"),
                            record_har_content="embed", ignore_https_errors=True, viewport={"width": 1280, "height": 1600})
        page = ctx.new_page()
        try:
            for u in task.get("start_urls") or []:
                for k, v in urls.items():
                    u = u.replace(k, v)
                page.goto(u, wait_until="domcontentloaded", timeout=60000)
            history = []
            for step in range(MAX_STEPS):
                obs = observe(page)
                msgs = [{"role": "system", "content": SYSTEM},
                        {"role": "user", "content": f"TASK: {intent}\n\nPREVIOUS ACTIONS:\n" +
                         ("\n".join(history[-12:]) or "(none)") + f"\n\nCURRENT PAGE:\n{obs}\n\nYour next action (one JSON object):"}]
                reply, usage = chat(cfg["endpoint"], cfg["key"], cfg["model"], msgs, cfg["agent"])
                tokens += usage.get("total_tokens", 0)
                try:
                    a = parse_action(reply)
                except Exception as e:
                    history.append(f"{step}: (invalid reply: {e})")
                    steps.append({"step": step, "reply": reply[:2000], "error": "parse"})
                    continue
                if a.get("action") == "finish":
                    response = a.get("response")
                    steps.append({"step": step, "action": a, "url": page.url})
                    break
                try:
                    act(page, a)
                    history.append(f"{step}: {json.dumps(a)[:300]} -> ok")
                    steps.append({"step": step, "action": a, "url": page.url})
                except Exception as e:
                    history.append(f"{step}: {json.dumps(a)[:300]} -> FAILED ({type(e).__name__})")
                    steps.append({"step": step, "action": a, "error": f"{type(e).__name__}: {str(e)[:300]}"})
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:500]}"
        finally:
            final_url = page.url
            ctx.close()
            b.close()
    if response is None:
        response = {"task_type": "RETRIEVE", "status": "UNKNOWN_ERROR", "retrieved_data": None,
                    "error_details": err or "step limit reached"}
    if cfg.get("orig_grade"):
        orig_grade(cfg, task, headers, final_url, d)
    (d / "agent_response.json").write_text(json.dumps(response, indent=1))
    (d / "steps.json").write_text(json.dumps({"task_id": tid, "error": err, "tokens": tokens, "steps": steps}, indent=1))
    return tid, err or response.get("status"), tokens


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", required=True)
    ap.add_argument("--endpoint", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--ids", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--orig-grade", action="store_true", help="also score write tasks with the original WebArena grader, live")
    args = ap.parse_args()
    sites = dict(l.strip().split("=") for l in open(HERE / "infra/sites.sh") if l.startswith("site_"))
    urls = {}
    for s, key in SITE_KEY.items():
        pid = sites[f"site_{args.agent}_{s}"]
        urls[key] = f"https://{pid}-80.proxy.runpod.net" + ("/admin" if s == "shopping_admin" else "")
    # Magento sites are served over direct TCP (infra/urls/urls_<agent>.json, written from infra/tcpmap.sh); the proxy loops on them
    override = HERE / "infra/urls" / f"urls_{args.agent}.json"
    if override.exists():
        urls.update(json.load(open(override)))
    cfg = {"agent": args.agent, "endpoint": args.endpoint, "model": args.model, "out": args.out,
           "key": (HERE / ".vllm_key").read_text().strip(), "urls": urls, "orig_grade": args.orig_grade}
    full = {t["task_id"]: t for t in json.load(open(HERE / "data/wav.json"))}
    ids = json.load(open(args.ids))
    tasks = [full[i] for i in ids]
    if args.limit:
        tasks = tasks[: args.limit]
    Path(args.out).mkdir(parents=True, exist_ok=True)
    json.dump({k: v for k, v in cfg.items() if k != "key"}, open(Path(args.out) / "run_config.json", "w"), indent=1)
    with Pool(args.workers) as p:
        for tid, status, tok in p.imap_unordered(run_task, [(cfg, t) for t in tasks]):
            print(tid, status, tok, flush=True)


if __name__ == "__main__":
    main()
