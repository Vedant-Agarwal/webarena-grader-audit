"""Paper tables, computed from the scored runs and results/*.json (no hand-typed numbers).

  make_tables.py    writes paper/tables/{t1_agents,t2_mutants,t3_native}.tex and paper/tables/preview.md

T1  same runs, several graders, per agent (columns = agents)
T2  grader verdicts on correct runs and their variants; only tasks whose correct run passes officially;
    breaking variants on MUTATE tasks only; the original WebArena grader column is the live test (own task set)
T3  BrowserGym's own recording path and the two fixes, on the traces BrowserGym recorded
"""
import ast, json, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scorers"))
from patched import FULL, find_cfg, guards  # noqa: E402

OUT = HERE / "paper/tables"
AGENTS = [("gptoss120", "gpt-oss-120b"), ("qwenthink", "Qwen3-32B (thinking)"), ("llama70", "Llama-3.3-70B"),
          ("qwen", "Qwen3-32B"), ("gptoss", "gpt-oss-20b"), ("mistral24", "Mistral-Small-3.2-24B"),
          ("qwenmoe", "Qwen3-30B-A3B"), ("ernie", "ERNIE-4.5-21B-A3B")]
SITES = [("oracle-reddit", "oracle-var", "var", "oracle-var2", "var2"),
         ("oracle-shopping", "oracle-shopping-var", "oracle-shopping-var", "oracle-shopping-var2", "oracle-shopping-var2"),
         ("oracle-admin", "oracle-admin-var", "oracle-admin-var", "oracle-admin-var2", "oracle-admin-var2")]
J = lambda p: json.load(open(HERE / p))
pct = lambda x: f"{100 * x:.1f}"


def bg_log(name):
    p = HERE / "logs" / f"bg_{name}.txt"
    return {r["task"]: r for r in (ast.literal_eval(l) for l in open(p) if l.startswith("{"))} if p.exists() else {}


def mutate(t):
    return FULL[t]["eval"][0]["expected"]["task_type"].upper() == "MUTATE"


def t1():
    S, L, A = J("results/summary.json"), J("results/leniency_gain.json"), J("results/arch_effects.json")["profiles"]
    rank = lambda g: {a: i + 1 for i, a in enumerate(sorted((a for a, _ in AGENTS), key=lambda a: -S[a][g][0]))}
    r_off, r_bg = rank("official"), rank("browsergym")
    fired, out = {}, []
    for a, name in AGENTS:
        rows = {r["task"]: r for r in J(f"results/rows_{a}.json")}
        n = len(rows)
        nb = bg_log(f"nobodies_{a}")
        urlmap = find_cfg(HERE / "runs" / a)
        passes = [t for t, r in rows.items() if r["official"] == 1]
        fired[a] = [t for t in passes if guards(J(f"runs/{a}/{t}/network.har"), FULL[t], urlmap)]
        out.append(dict(name=name, kind=f"{A[a]['kind']}, {A[a]['family']}",
                        official=pct(S[a]["official"][0]), off_ci=f"[{pct(S[a]['official'][1])}, {pct(S[a]['official'][2])}]",
                        bg=pct(S[a]["browsergym"][0]), gain=pct(L["gain"][a][0]),
                        native=pct(sum(nb[t]["browsergym"] for t in rows if t in nb) / n),
                        patched=pct((len(passes) - len(fired[a])) / n),
                        rank=f"{r_off[a]} $\\to$ {r_bg[a]}", rank_md=f"{r_off[a]} -> {r_bg[a]}",
                        phantom=f"{A[a]['phantom']}"))
    cols = ["Agent", "Type", "Official", "BrowserGym", "Gain", "BG own trace", "+ guards", "Rank off.$\\to$BG", "Phantom/claimed"]
    tex = ["\\begin{table*}[t]", "\\caption{The same runs under several graders (\\% of 158 Hard tasks; official with 95\\% CI from a "
           "bootstrap over intent templates). BG own trace: BrowserGym's own recording path, estimated by emptying bodies as its trace "
           "reader sees them (matches native runs on 5/5 tasks). Rank: position among the eight agents under each grader. Phantom: "
           "claims SUCCESS on a write task with no write sent.}", "\\label{tab:agents}", "\\footnotesize",
           "\\begin{tabular}{@{}llrrrrrcr@{}}", "\\toprule", " & ".join(cols) + " \\\\", "\\midrule"]
    md = ["| " + " | ".join(c.replace("$\\to$", "->") for c in cols) + " |", "|" + "---|" * len(cols)]
    for r in out:
        tex.append(f"{r['name']} & {r['kind']} & {r['official']} {{\\scriptsize{r['off_ci']}}} & {r['bg']} & +{r['gain']} & "
                   f"{r['native']} & {r['patched']} & {r['rank']} & {r['phantom']} \\\\")
        md.append(f"| {r['name']} | {r['kind']} | {r['official']} {r['off_ci']} | {r['bg']} | +{r['gain']} | {r['native']} | "
                  f"{r['patched']} | {r['rank_md']} | {r['phantom']} |")
    rk = J("results/ranking.json")
    ch = rk['order_changes_official_vs_browsergym']
    ties = sum(c['official'][0] == c['official'][1] for c in ch)
    tex += ["\\midrule", f"\\multicolumn{{9}}{{@{{}}l}}{{Kendall $\\tau$ between official and BrowserGym rankings: "
            f"{rk['kendall_tau_vs_official']['browsergym']:.2f}; {len(ch) - ties} of 28 agent pairs swap order; {ties} official tie breaks.}} \\\\",
            "\\bottomrule", "\\end{tabular}", "\\end{table*}"]
    md.append(f"\nKendall tau official vs BrowserGym: {rk['kendall_tau_vs_official']['browsergym']:.2f}; "
              f"{len(ch) - ties} of 28 pairs swap order; {ties} official tie breaks.")
    return tex, md, fired


def t2():
    base = {}
    for b, *_ in SITES:
        for p in (HERE / "runs" / b).glob("*/eval_result.json"):
            if json.load(open(p))["score"] == 1:
                base[(b, int(p.parent.name))] = True
    rows = [("equivalent", "re-recorded: host, header case, reload, extra GET", ["host", "hdrcase", "reload", "extra_get"], 1),
            ("equivalent", "body fields reordered", ["reorder_body"], 2),
            ("not done", "writes removed", ["drop_write"], 1),
            ("done wrongly", "a checked value changed", ["alter_checked"], 1),
            ("wrong object", "write sent to a sibling id", ["wrong_target"], 2),
            ("rejected", "server returns 500", ["err_status"], 2),
            ("inconsistent", "agent reports FAILURE", ["claim_fail"], 2),
            ("overwritten", "later write with a wrong value", ["undo_after"], 2),
            ("extra change", "plus the same write on another id", ["extra_write"], 2)]
    orig = J("results/orig_grader_summary.json")["all"]
    live = {"extra_write": orig["extra"], "undo_after": orig["overwrite"]}
    out = []
    for kind, desc, variants, rnd in rows:
        n = off = bgc = bgsum = pat = 0
        for b, v1, l1, v2, l2 in SITES:
            for v in variants:
                d = HERE / "runs" / (v1 if rnd == 1 else v2) / v
                if not d.exists():
                    continue
                bg = bg_log(f"{l1 if rnd == 1 else l2}_{v}")
                urlmap = find_cfg(d)
                for p in sorted(d.glob("*/eval_result.json")):
                    t = int(p.parent.name)
                    if (b, t) not in base or (kind != "equivalent" and not mutate(t)):
                        continue
                    if v == "wrong_target" and t in (695, 696, 697, 698):  # create tasks: no object id in the URL
                        continue
                    s = json.load(open(p))["score"]
                    g = bg.get(t, {}).get("browsergym", 0.0)
                    n += 1
                    off += s == 1
                    bgc += g > 0
                    bgsum += g
                    pat += s == 1 and not guards(json.load(open(p.parent / "network.har")), FULL[t], urlmap)
        lv = live.get(variants[0])
        out.append(dict(kind=kind, desc=desc, n=n, off=off, bg=bgc, bg_mean=bgsum / n if n else 0, patched=pat,
                        live=(f"{lv['still_pass']} / {lv['n']}" + ("$^\\dagger$" if variants[0] == "undo_after" else "")) if lv else "--"))
    out.append(dict(kind="repeated", desc="write sent twice", n=None, live=f"{orig['repeat']['still_pass']} / {orig['repeat']['n']}"))
    tex = ["\\begin{table*}[t]", "\\caption{Verdicts on correct runs and their variants. A sound grader passes the equivalent "
           "rows and fails the others. Counts are passes (official, guards, original) or traces given any credit (BrowserGym, "
           "with its mean). Original WebArena: live replays on fresh sites, its own task set (56 tasks); its overwrite count$^\\dagger$ "
           "changes the field WA-Verified checks, which the original grader often does not read, so it is not evidence of a miss.}",
           "\\label{tab:mutants}", "\\footnotesize", "\\begin{tabular}{@{}llrrrrr@{}}", "\\toprule",
           "Kind & Variant & $n$ & WA-Verified & BrowserGym (mean) & + guards & Original WA \\\\", "\\midrule"]
    md = ["| Kind | Variant | n | WA-Verified passes | BrowserGym credit (mean) | + guards (ours) | Original WebArena (live) |",
          "|---|---|---|---|---|---|---|"]
    for r in out:
        if r["n"] is None:
            cells = [r["kind"], r["desc"], "--", "--", "--", "--", r["live"]]
        else:
            cells = [r["kind"], r["desc"], str(r["n"]), str(r["off"]), f"{r['bg']} ({r['bg_mean']:.2f})", str(r["patched"]), r["live"]]
        tex.append(" & ".join(cells) + " \\\\")
        md.append("| " + " | ".join(cells) + " |")
        if r["kind"] == "equivalent" and r["desc"].startswith("body"):
            tex.append("\\midrule")
    tex += ["\\bottomrule", "\\end{tabular}", "\\end{table*}"]
    return tex, md


def t3():
    tf = J("results/trace_fix.json")
    groups = defaultdict(list)
    for r in tf:
        groups[r["condition"]].append(r)
    names = {"correct": "done correctly", "not_done": "never done", "claim_fail": "done, reports FAILURE"}
    fmt = lambda xs: " / ".join(sorted({f"{x:g}" for x in xs}, key=float, reverse=True))
    tex = ["\\begin{table}[t]", "\\caption{BrowserGym's own recording path (Playwright trace), Reddit tasks. Shipped: as "
           "BrowserGym scores it today. Reader fix: bodies read from the trace's side files. Min: all-or-nothing.}",
           "\\label{tab:native}", "\\footnotesize", "\\begin{tabular}{@{}lrrrr@{}}", "\\toprule",
           "Run & $n$ & Shipped & Fix & Fix + min \\\\", "\\midrule"]
    md = ["| Run | n | Shipped | Reader fix | Reader fix + min |", "|---|---|---|---|---|"]
    for c in ("correct", "not_done", "claim_fail"):
        g = groups[c]
        cells = [names[c], str(len(g)), fmt(r["bg_mean_shipped"] for r in g), fmt(r["bg_mean_fixed"] for r in g),
                 fmt(r["official_fixed"] for r in g)]
        tex.append(" & ".join(cells) + " \\\\")
        md.append("| " + " | ".join(cells) + " |")
    tex += ["\\bottomrule", "\\end{tabular}", "\\end{table}"]
    return tex, md


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (t1tex, t1md, fired), (t3tex, t3md) = t1(), t3()
    if (HERE / "runs/oracle-var/host/run_config.json").exists():
        t2tex, t2md = t2()
        (OUT / "t2_mutants.tex").write_text("\n".join(t2tex) + "\n")
    else:  # variant dirs regenerated elsewhere (see REPRODUCE.md); keep the last generated table
        t2md = [l for l in (OUT / "preview.md").read_text().split("## Table 2")[1].split("## Table 3")[0].splitlines() if l.startswith("|")]
    for name, tex in (("t1_agents", t1tex), ("t3_native", t3tex)):
        (OUT / f"{name}.tex").write_text("\n".join(tex) + "\n")
    prev = ["# Paper tables (generated by scorers/make_tables.py; do not edit by hand)", "",
            "## Table 1: same runs, several graders", "", *t1md, "",
            f"Guards fired on official passes: {fired}", "",
            "## Table 2: correct runs and their variants", "", *t2md, "",
            "## Table 3: BrowserGym's own recording path and the fixes", "", *t3md, ""]
    (OUT / "preview.md").write_text("\n".join(prev))
    print("\n".join(prev))


if __name__ == "__main__":
    main()
