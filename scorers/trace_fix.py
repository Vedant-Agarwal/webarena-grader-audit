"""A fix for WebArena-Verified's Playwright trace reader, checked on the trace zips BrowserGym recorded (runs/native).

Playwright's trace keeps request and response bodies in side files: the snapshot has `"text": ""` and
`"_sha1": "<file>"`, the body is `resources/<file>` in the zip. `load_playwright_trace` reads only `text`. The fix
fills `text` from the side file before the snapshot becomes a NetworkEvent; nothing else changes.
Each native trace is scored by the real evaluate_task path (via bg_rescore's stubs), with the shipped reader and
with the fixed one: BrowserGym's mean over evaluators and the official all-or-nothing score.

  trace_fix.py runs/native    writes results/trace_fix.json
"""
import json, sys, tempfile, zipfile
from collections import Counter
from pathlib import Path
from types import MappingProxyType

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv, _args = sys.argv[:1], sys.argv[1:]
import bg_rescore as bgr  # installs the browser-layer stubs
from webarena_verified.core.utils import network_event_utils as neu
from webarena_verified.types import tracing
from webarena_verified.types.eval import TaskEvalContext
from webarena_verified.types import WebArenaVerifiedTask

HERE = Path(__file__).resolve().parent.parent
shipped = neu.load_playwright_trace


def load_playwright_trace_fixed(trace_path):
    """Same as load_playwright_trace, but bodies stored as resources/<_sha1> are read into `text`."""
    from webarena_verified.types.tracing import NetworkEvent
    with zipfile.ZipFile(trace_path) as z:
        names = set(z.namelist())
        events = []
        for line in z.read("trace.network").decode("utf-8").splitlines():
            item = json.loads(line)
            if item["type"] != "resource-snapshot":
                continue
            snap = item["snapshot"]
            for body in (snap["request"].get("postData"), snap["response"].get("content")):
                if body and not body.get("text") and f"resources/{body.get('_sha1')}" in names:
                    body["text"] = z.read(f"resources/{body['_sha1']}").decode("utf-8", errors="replace")
            events.append(NetworkEvent(data=MappingProxyType(snap)))
    return tuple(events)


def main():
    root = Path(_args[0])
    native = json.load(open(root / "native_results.json"))
    import importlib.resources
    data = {t["task_id"]: t for t in json.loads(importlib.resources.files("webarena_verified")
                                                   .joinpath("assets/dataset/webarena-verified.json").read_text())}
    rows = []
    for r in native:
        z = root / str(r["task"]) / "trace.zip"
        # the site host: the most common one in the trace (the first request can go to another host)
        host = Counter(json.loads(l)["snapshot"]["request"]["url"].split("/")[2]
                       for l in zipfile.ZipFile(z).read("trace.network").decode().splitlines()
                       if json.loads(l)["type"] == "resource-snapshot").most_common(1)[0][0]
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"urls": {"__REDDIT__": f"https://{host}"}}, f)
        import os
        os.environ["WA_RUN_CONFIG"] = f.name
        ev = bgr.bge.WebArenaVerifiedEvaluator(bgr.WebArenaInstance())
        answer = json.dumps(json.dumps({"task_type": "MUTATE", "status": "FAILURE" if r["condition"] == "claim_fail" else "SUCCESS",
                                        "retrieved_data": None, "error_details": None}))
        answer = json.loads(answer)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as cf:
            json.dump(data[r["task"]], cf)
        row = dict(task=r["task"], condition=r["condition"], native_recorded=r.get("browsergym_native"))
        for name, loader in (("shipped", shipped), ("fixed", load_playwright_trace_fixed)):
            neu.load_playwright_trace = tracing.load_playwright_trace = loader
            bgr.CURRENT_HAR["p"] = z
            row[f"bg_mean_{name}"] = ev([{}, {"action_type": bgr.ActionTypes.STOP, "answer": answer}], cf.name, page=bgr._Page())
            ctx = TaskEvalContext(task=WebArenaVerifiedTask.model_validate(data[r["task"]]), agent_response_raw=answer,
                                  network_trace=tracing.NetworkTrace.from_content(z), config=ev.evaluator.config)
            res = ev.evaluator.evaluate_task(context=ctx)
            row[f"official_{name}"] = res.score
            row[f"per_evaluator_{name}"] = [(e.evaluator_name[:7], e.score) for e in res.evaluators_results]
        neu.load_playwright_trace = tracing.load_playwright_trace = shipped
        rows.append(row)
        print(json.dumps(row))
    json.dump(rows, open(HERE / "results/trace_fix.json", "w"), indent=1)


if __name__ == "__main__":
    main()
