"""Score WebArena-Verified agent logs through BrowserGym's WebArenaVerifiedEvaluator offline.

Only the browser layer is mocked: browsergym.webarena.instance (URLs/creds), the
original `webarena` ActionTypes import, and page.context.tracing.stop (we hand the
recorded HAR to NetworkTrace instead of a live Playwright trace). The scoring code
path (evaluate_task + BrowserGym's averaging) is the real one.

usage: python -I bg_rescore.py LOGS_DIR [--synthetic-partial OUT_JSON]
"""
import enum, json, sys, tempfile, types
from pathlib import Path

# ---- stubs for the browser layer ----
inst_mod = types.ModuleType("browsergym.webarena.instance")
class WebArenaInstance:  # mirrors config.demo.json (unreachable, never contacted)
    def __init__(self):
        import os
        self.urls = {"gitlab": "http://localhost:8012", "shopping": "http://localhost:7770",
                     "shopping_admin": "http://localhost:7780/admin", "reddit": "http://localhost:9999",
                     "wikipedia": "http://localhost:8888", "map": "http://localhost:3000"}
        # the site URLs the runs actually used (agent.py writes them to run_config.json)
        if os.environ.get("WA_RUN_CONFIG"):
            used = json.load(open(os.environ["WA_RUN_CONFIG"]))["urls"]
            key = {"__REDDIT__": "reddit", "__SHOPPING__": "shopping", "__SHOPPING_ADMIN__": "shopping_admin"}
            self.urls.update({key[k]: v for k, v in used.items()})
        self.credentials = {}
        self.home_url = "http://localhost:4399"
inst_mod.WebArenaInstance = WebArenaInstance
import browsergym  # namespace pkg from browsergym-webarena-verified
bw = types.ModuleType("browsergym.webarena"); bw.instance = inst_mod
sys.modules["browsergym.webarena"] = bw; sys.modules["browsergym.webarena.instance"] = inst_mod
pw = types.ModuleType("playwright"); pws = types.ModuleType("playwright.sync_api")
pws.Page = object; pws.CDPSession = object; pw.sync_api = pws
sys.modules.setdefault("playwright", pw); sys.modules.setdefault("playwright.sync_api", pws)
class ActionTypes(enum.IntEnum):
    STOP = 17
for name in ("webarena", "webarena.browser_env"):
    sys.modules[name] = types.ModuleType(name)
acts = types.ModuleType("webarena.browser_env.actions"); acts.ActionTypes = ActionTypes
sys.modules["webarena.browser_env.actions"] = acts

# load the real evaluators.py without the package __init__ (which downloads nltk data and registers gym tasks)
import importlib.util, site
_f = Path(site.getsitepackages()[0]) / "browsergym/webarena_verified/evaluators.py"
_spec = importlib.util.spec_from_file_location("bg_wav_evaluators", _f)
bge = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(bge)  # real code
from webarena_verified.types.tracing import NetworkTrace

CURRENT_HAR = {}
class _NT:
    @staticmethod
    def from_content(_path):
        return NetworkTrace.from_content(CURRENT_HAR["p"])
bge.NetworkTrace = _NT

class _Tracing:
    def stop(self, path=None): pass
class _Ctx:  tracing = _Tracing()
class _Page: context = _Ctx()

def main():
    logs = Path(sys.argv[1])
    import importlib.resources
    data = {t["task_id"]: t for t in json.loads(importlib.resources.files("webarena_verified")
                                                   .joinpath("assets/dataset/webarena-verified.json").read_text())}
    ev = bge.WebArenaVerifiedEvaluator(WebArenaInstance())
    rows = []
    def score(tid, answer_str, har):
        CURRENT_HAR["p"] = har
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(data[tid], f)
        bg = ev([{}, {"action_type": ActionTypes.STOP, "answer": answer_str}], f.name, page=_Page())
        # strict = WebArena-Verified's own task-level rule, same evaluate_task call
        from webarena_verified.types.eval import TaskEvalContext
        from webarena_verified.types import WebArenaVerifiedTask
        ctx = TaskEvalContext(task=WebArenaVerifiedTask.model_validate(data[tid]), agent_response_raw=answer_str,
                              network_trace=NetworkTrace.from_content(har), config=ev.evaluator.config)
        r = ev.evaluator.evaluate_task(context=ctx)
        return bg, r.score, [(e.evaluator_name[:5], e.score) for e in r.evaluators_results]

    # skip tasks still in progress (no final answer yet)
    for d in sorted(p for p in logs.iterdir() if p.is_dir() and p.name.isdigit() and (p / "agent_response.json").exists()):
        tid = int(d.name)
        ans = (d / "agent_response.json").read_text()
        bg, strict, per = score(tid, ans, d / "network.har")
        rows.append(dict(task=tid, kind="recorded", browsergym=bg, wav_strict=strict, per_evaluator=per))
        print(rows[-1])

    if len(sys.argv) > 3 and sys.argv[2] == "--synthetic-partial":
        # SYNTHETIC: correct final answer (copied from ground truth), recorded demo HAR that
        # contains none of the required events. Measures the rule gap, not any agent.
        har = next(p for p in logs.rglob("network.har"))
        syn = []
        for tid, t in data.items():
            if len(t["eval"]) < 2: continue
            exp = next(e for e in t["eval"] if e["evaluator"] == "AgentResponseEvaluator")["expected"]
            ans = json.dumps({"task_type": exp["task_type"].upper(), "status": exp.get("status", "SUCCESS"),
                              "retrieved_data": exp.get("retrieved_data"), "error_details": None})
            bg, strict, per = score(tid, ans, har)
            syn.append(dict(task=tid, n_eval=len(t["eval"]), browsergym=bg, wav_strict=strict, per_evaluator=per))
        Path(sys.argv[3]).write_text(json.dumps(syn))
        import collections
        print("synthetic tasks", len(syn), "mean BG", sum(s["browsergym"] for s in syn) / len(syn),
              "mean strict", sum(s["wav_strict"] for s in syn) / len(syn))
        print("answer evaluator passed on", sum(any(n=="Agent" and v==1.0 for n,v in s["per_evaluator"]) for s in syn))
        print(collections.Counter(round(s["browsergym"], 3) for s in syn).most_common())

if __name__ == "__main__":
    main()
