"""Per-agent rates of the behaviours behind grader disagreements, from the recorded runs (no scoring involved).

  claimed_success   final report status SUCCESS
  phantom           MUTATE, claims SUCCESS, no write to a site host (fill-but-do-not-submit tasks excluded)
  dup_write         the same successful write (method, url, body) sent 2+ times
  off_site          the agent was on a non-benchmark host at some step
  finish_off_site   the finish action was taken on a non-benchmark host
  out_of_steps      no finish action within the step budget (MAX_STEPS in agent.py)
  bad_reply_steps   steps where the model reply could not be parsed into an action
  errored_steps     steps whose action raised an error (e.g. element not found)
  zero_step_finish  finished at step 0, without looking at anything but the start page

  failure_modes.py qwen gptoss gptoss120    writes results/failure_modes.json
"""
import json, sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent.parent
FULL = {t["task_id"]: t for t in json.load(open(HERE / "data/wav.json"))}
IDS = json.load(open(HERE / "data/hard_usable_ids.json"))
NO_SUBMIT = {528, 529, 530, 689, 690, 691, 692, 693}
WRITE = ("POST", "PUT", "PATCH", "DELETE")


def main():
    out = {}
    for agent in sys.argv[1:]:
        hosts = {urlsplit(u).netloc for u in json.load(open(HERE / "runs" / agent / "run_config.json"))["urls"].values()}
        site = lambda u: urlsplit(u).netloc in hosts or urlsplit(u).netloc.endswith("-80.proxy.runpod.net") or not u.startswith("http")
        c, steps_used = Counter(), []
        for tid in IDS:
            d = HERE / "runs" / agent / str(tid)
            if not (d / "steps.json").exists():
                continue
            st = json.load(open(d / "steps.json"))["steps"]
            resp = json.load(open(d / "agent_response.json"))
            har = json.load(open(d / "network.har"))["log"]["entries"]
            ttype = FULL[tid]["eval"][0]["expected"]["task_type"].upper()
            writes = [e for e in har if e["request"]["method"] in WRITE and site(e["request"]["url"])]
            ok = Counter((e["request"]["method"], e["request"]["url"].split("?")[0].rstrip("/"),
                          (e["request"].get("postData") or {}).get("text", "")) for e in writes if e["response"]["status"] < 400)
            fin = [x for x in st if (x.get("action") or {}).get("action") == "finish"]
            c["tasks"] += 1
            c["mutate"] += ttype == "MUTATE"
            c["claimed_success"] += resp.get("status") == "SUCCESS"
            c["mutate_claimed"] += ttype == "MUTATE" and resp.get("status") == "SUCCESS"
            c["phantom"] += ttype == "MUTATE" and resp.get("status") == "SUCCESS" and not writes and tid not in NO_SUBMIT
            c["dup_write"] += any(n > 1 for n in ok.values())
            c["off_site"] += any(not site(x.get("url", "")) for x in st)
            c["finish_off_site"] += bool(fin) and not site(fin[-1].get("url", ""))
            c["out_of_steps"] += not fin
            c["zero_step_finish"] += bool(fin) and fin[0]["step"] == 0
            c["bad_reply_steps"] += sum(not x.get("action") for x in st)
            c["errored_steps"] += sum(bool(x.get("error")) for x in st)
            c["steps"] += len(st)
        out[agent] = dict(c)
        print(agent, dict(c))
    json.dump(out, open(HERE / "results/failure_modes.json", "w"), indent=1)


if __name__ == "__main__":
    main()
