"""Is grader leniency neutral across agents? Gain = BrowserGym score minus official score, per task.

Paired across agents on the same tasks; 95% CIs from a cluster bootstrap over intent templates (5000 resamples).
  leniency_gain.py qwen gptoss gptoss120    writes results/leniency_gain.json
"""
import itertools, json, random, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent


def main():
    agents = sys.argv[1:]
    R = {a: {r["task"]: r for r in json.load(open(HERE / f"results/rows_{a}.json"))} for a in agents}
    tasks = sorted(set.intersection(*(set(v) for v in R.values())))
    tmpl = defaultdict(list)
    for t in tasks:
        tmpl[R[agents[0]][t]["template"]].append(t)
    keys = list(tmpl)
    mean = lambda a, g, ts: sum(R[a][t][g] for t in ts) / len(ts)
    gain = lambda a, ts: mean(a, "browsergym", ts) - mean(a, "official", ts)
    rnd = random.Random(0)
    boots = [[t for k in (rnd.choice(keys) for _ in keys) for t in tmpl[k]] for _ in range(5000)]

    def ci(f):
        v = sorted(f(ts) for ts in boots)
        return [round(f(tasks), 4), round(v[125], 4), round(v[4874], 4)]
    out = dict(n=len(tasks), templates=len(keys),
               official={a: round(mean(a, "official", tasks), 4) for a in agents},
               browsergym={a: round(mean(a, "browsergym", tasks), 4) for a in agents},
               gain={a: ci(lambda ts, a=a: gain(a, ts)) for a in agents},
               gain_diff={f"{a}-{b}": ci(lambda ts, a=a, b=b: gain(a, ts) - gain(b, ts))
                          for a, b in itertools.permutations(agents, 2) if agents.index(a) < agents.index(b)},
               gap_official={f"{a}-{b}": ci(lambda ts, a=a, b=b: mean(a, "official", ts) - mean(b, "official", ts))
                             for a, b in itertools.permutations(agents, 2) if agents.index(a) < agents.index(b)},
               gap_browsergym={f"{a}-{b}": ci(lambda ts, a=a, b=b: mean(a, "browsergym", ts) - mean(b, "browsergym", ts))
                               for a, b in itertools.permutations(agents, 2) if agents.index(a) < agents.index(b)})
    json.dump(out, open(HERE / "results/leniency_gain.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
