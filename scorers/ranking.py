"""Does the grader change the leaderboard? Agent rankings under each grader on the same runs.

Kendall tau between the official ranking and each other grader's ranking; for every agent pair whose order differs,
the share of template-bootstrap resamples (5000) in which each grader puts the pair in that order.
  ranking.py AGENT...    writes results/ranking.json
"""
import itertools, json, random, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
GRADERS = ("official", "browsergym", "answer_only")


def tau(a, b):
    pairs = list(itertools.combinations(range(len(a)), 2))
    s = sum((1 if (a[i] - a[j]) * (b[i] - b[j]) > 0 else -1 if (a[i] - a[j]) * (b[i] - b[j]) < 0 else 0) for i, j in pairs)
    return round(s / len(pairs), 3)


def main():
    agents = sys.argv[1:]
    R = {a: {r["task"]: r for r in json.load(open(HERE / f"results/rows_{a}.json"))} for a in agents}
    tasks = sorted(set.intersection(*(set(v) for v in R.values())))
    tmpl = defaultdict(list)
    for t in tasks:
        tmpl[R[agents[0]][t]["template"]].append(t)
    keys = list(tmpl)
    score = lambda a, g, ts: sum(R[a][t][g] for t in ts) / len(ts)
    full = {g: {a: round(score(a, g, tasks), 4) for a in agents} for g in GRADERS}
    out = dict(n=len(tasks), scores=full,
               order={g: sorted(agents, key=lambda a: -full[g][a]) for g in GRADERS},
               kendall_tau_vs_official={g: tau([full["official"][a] for a in agents], [full[g][a] for a in agents]) for g in GRADERS})
    rnd = random.Random(0)
    boots = [[t for k in (rnd.choice(keys) for _ in keys) for t in tmpl[k]] for _ in range(5000)]
    flips = []
    for a, b in itertools.combinations(agents, 2):
        do, dg = full["official"][a] - full["official"][b], full["browsergym"][a] - full["browsergym"][b]
        if do * dg < 0 or (do == 0) != (dg == 0):
            p_off = sum(score(a, "official", ts) > score(b, "official", ts) for ts in boots) / len(boots)
            p_bg = sum(score(a, "browsergym", ts) > score(b, "browsergym", ts) for ts in boots) / len(boots)
            flips.append(dict(pair=f"{a} vs {b}", official=[full["official"][a], full["official"][b]],
                              browsergym=[full["browsergym"][a], full["browsergym"][b]],
                              p_a_ahead_official=round(p_off, 3), p_a_ahead_browsergym=round(p_bg, 3)))
    out["order_changes_official_vs_browsergym"] = flips
    json.dump(out, open(HERE / "results/ranking.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
