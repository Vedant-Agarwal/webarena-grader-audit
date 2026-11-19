"""Model traits vs grader leniency across agents: overclaiming (phantom rate) against BrowserGym's inflation.

Inflation = BrowserGym score / official score on the same runs. Spearman correlation with the phantom rate
(claimed SUCCESS on a write task with no write sent, fill-but-do-not-submit tasks excluded), one-sided exact
permutation p over all orderings of the agents.
  arch_effects.py AGENT...    writes results/arch_effects.json
"""
import itertools, json, math, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scorers"))
from agent_similarity import ARCH  # noqa: E402

NO_SUBMIT = {528, 529, 530, 689, 690, 691, 692, 693}


def ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(x, y):
    rx, ry = ranks(x), ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    return num / math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))


def main():
    agents = sys.argv[1:]
    prof = {}
    for a in agents:
        R = json.load(open(HERE / f"results/rows_{a}.json"))
        m = [r for r in R if r["task_type"] == "MUTATE"]
        mc = sum(r["claimed_success"] for r in m)
        ph = sum(r["claimed_success"] and r["n_writes"] == 0 and r["task"] not in NO_SUBMIT for r in m)
        off = sum(r["official"] for r in R) / len(R)
        bg = sum(r["browsergym"] for r in R) / len(R)
        prof[a] = dict(ARCH[a], official=round(off, 4), browsergym=round(bg, 4), inflation=round(bg / off, 3) if off else None,
                       gain=round(bg - off, 4), claims=round(sum(r["claimed_success"] for r in R) / len(R), 3),
                       phantom_rate=round(ph / mc, 3) if mc else 0.0, phantom=f"{ph}/{mc}")
    out = dict(profiles=prof)
    x = [prof[a]["phantom_rate"] for a in agents]
    for k in ("inflation", "gain"):
        y = [prof[a][k] for a in agents]
        r = spearman(x, y)
        perms = list(itertools.permutations(y))
        p = sum(spearman(x, list(q)) >= r - 1e-12 for q in perms) / len(perms)
        out[f"phantom_vs_{k}"] = dict(spearman=round(r, 3), p_one_sided_exact=round(p, 4), n=len(agents))
    json.dump(out, open(HERE / "results/arch_effects.json", "w"), indent=1)
    for a in agents:
        print(a, prof[a])
    print({k: v for k, v in out.items() if k != "profiles"})


if __name__ == "__main__":
    main()
