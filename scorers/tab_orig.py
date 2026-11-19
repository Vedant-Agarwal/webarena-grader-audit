"""Tabulate orig_grader.py rows: does the original WebArena grader accept extra, repeated or overwritten writes?

Only tasks where the original grader fails before any action and accepts the correct run are used (the check is
then able to tell done from not done). A mutated write counts only when the site accepted it (status < 400).
  tab_orig.py runs/orig-grader    writes results/orig_grader_summary.json
"""
import json, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent


def main():
    root = Path(sys.argv[1])
    out, per = {}, defaultdict(list)
    for site in ("reddit", "shopping", "shopping_admin"):
        rows = [json.loads(l) for l in open(root / site / "rows.jsonl")]
        ok = [r for r in rows if r.get("before") == 0.0 and r.get("correct") == 1.0]
        s = dict(tasks=len(rows), skipped=sum("skip" in r for r in rows), errors=sum(bool(r.get("error")) for r in rows),
                 before_already_1=sum(r.get("before") == 1.0 for r in rows),
                 correct_fails_original=sum(r.get("before") == 0.0 and r.get("correct") == 0.0 for r in rows),
                 usable=len(ok))
        for k in ("extra", "repeat", "overwrite"):
            sent = [r for r in ok if k in r and isinstance(r.get(f"{k}_status"), int) and r[f"{k}_status"] < 400]
            s[k] = dict(n=len(sent), still_pass=sum(r[k] == 1.0 for r in sent),
                        tasks_pass=[r["task"] for r in sent if r[k] == 1.0])
            per[k] += sent
        out[site] = s
    out["all"] = {k: dict(n=len(v), still_pass=sum(r[k] == 1.0 for r in v)) for k, v in per.items()}
    out["all"]["usable"] = sum(out[s]["usable"] for s in ("reddit", "shopping", "shopping_admin"))
    json.dump(out, open(HERE / "results/orig_grader_summary.json", "w"), indent=1)
    for s, v in out.items():
        print(s, {k: (x if not isinstance(x, dict) else f"{x['still_pass']}/{x['n']}") for k, x in v.items() if k != "tasks_pass"})


if __name__ == "__main__":
    main()
