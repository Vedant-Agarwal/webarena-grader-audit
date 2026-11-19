"""Score oracle runs through BrowserGym's own environment (its login, its Playwright trace, its evaluator call).

Checks that the offline HAR-based rescoring (scorers/bg_rescore.py) gives the same scores as the native path.
Conditions, each on its own task (the site is not reset between tasks):
  correct    LexBench fixed actions, answer SUCCESS          offline: 1.0
  not_done   no actions, answer SUCCESS                       offline: drop_write partial credit
  claim_fail fixed actions, answer FAILURE                    offline: claim_fail partial credit
Login: header auto-login via PW_EXTRA_HEADERS (supported by BrowserGym's task setup); nothing on the scoring path is patched.
Run with .venv-native (browsergym-core, -webarena, -webarena-verified 0.14.3).
  harness/native.py --base https://<pod>-80.proxy.runpod.net --out runs/native
"""
import argparse, json, os, shutil, sys, traceback
from pathlib import Path

PLAN = {"correct": [404, 625, 731], "not_done": [405, 630, 716], "claim_fail": [595, 717]}
CONTROL = {"correct": [27, 30]}  # body-free checks (answer + navigation): should score 1.0 natively


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--control", action="store_true", help="run the body-free positive controls instead")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    for k in ("SHOPPING", "SHOPPING_ADMIN", "GITLAB", "WIKIPEDIA", "MAP"):
        os.environ[f"WA_{k}"] = f"http://localhost:{1 + len(k)}"  # unused sites, never contacted
    os.environ["WA_REDDIT"] = base
    os.environ["WA_HOMEPAGE"] = "http://localhost:4399"

    # log in the way BrowserGym supports for self-hosted WebArena-Verified sites: an extra header file
    # (public benchmark account); its form login is then skipped because the page is already logged in
    hdr = Path(args.out) / "pw_headers.json"
    hdr.parent.mkdir(parents=True, exist_ok=True)
    hdr.write_text(json.dumps({"X-Postmill-Auto-Login": "MarvelsGrantMan136:test1234"}))
    os.environ["PW_EXTRA_HEADERS"] = str(hdr)

    import gymnasium as gym
    import browsergym.webarena_verified  # registers the tasks
    from browsergym.webarena import instance as wa_instance
    form_login = wa_instance.WebArenaInstance.ui_login

    def ui_login(self, site, page):
        page.goto(self.urls[site])
        if page.get_by_role("link", name="Log in").count() == 0:
            return  # already logged in by the header
        return form_login(self, site, page)
    wa_instance.WebArenaInstance.ui_login = ui_login
    from replay import do_actions, tasks_for

    fixed = {t["task_id"]: t for t in tasks_for("9999", "data/full-812-v1.jsonl")}
    gym_ids = {int(e.split(".")[-2]): e for e in gym.envs.registry if e.startswith("browsergym/webarena_verified.")}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for cond, ids in (CONTROL if args.control else PLAN).items():
        for tid in ids:
            d = out / str(tid)
            d.mkdir(exist_ok=True)
            row = dict(task=tid, condition=cond)
            env = gym.make(gym_ids[tid], headless=True)
            try:
                env.reset()
                task = env.unwrapped.task
                page = env.unwrapped.page
                # keep the native trace zip and the per-evaluator results (the scoring code itself is unchanged)
                tracing = page.context.tracing
                stop = tracing.stop
                tracing.stop = lambda path=None, **kw: (stop(path=path, **kw), shutil.copy(path, d / "trace.zip"))
                ev = task.evaluator.evaluator
                orig_eval = ev.evaluate_task

                def keep(context):
                    r = orig_eval(context=context)
                    row["official"] = r.score
                    row["per_evaluator"] = [(e.evaluator_name, e.score) for e in r.evaluators_results]
                    return r
                ev.evaluate_task = keep
                saved = {}
                if cond != "not_done":
                    saved, log, err = do_actions(page, fixed[tid]["fixed_actions"], "9999", base)
                    row["replay_error"] = err
                ttype = fixed[tid]["eval"][0]["expected"]["task_type"].upper()
                answer = {"task_type": ttype, "status": "FAILURE" if cond == "claim_fail" else "SUCCESS",
                          "retrieved_data": saved.get("answer") if ttype == "RETRIEVE" else None, "error_details": None}
                _, reward, term, trunc, info = env.step(f"send_msg_to_user({json.dumps(json.dumps(answer))})")
                row.update(browsergym_native=reward, terminated=term, info_error=(info or {}).get("task_info", {}).get("error"))
            except Exception as e:
                row["error"] = f"{type(e).__name__}: {e}"[:400]
                traceback.print_exc()
            finally:
                env.close()
            rows.append(row)
            print(json.dumps(row), flush=True)
    json.dump(rows, open(out / ("native_control.json" if args.control else "native_results.json"), "w"), indent=1)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
