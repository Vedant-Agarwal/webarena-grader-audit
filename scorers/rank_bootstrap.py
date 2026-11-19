"""Bootstrap over intent templates for the rank claims: Kendall tau-a (ties = 0) between official and BrowserGym
agent scores, swapped pairs, and each agent's rank under each grader. Writes results/rank_bootstrap.json."""
import json, random, itertools, collections
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
AG = ["gptoss120", "qwenthink", "llama70", "qwen", "gptoss", "mistral24", "qwenmoe", "ernie"]
rows = {a: json.load(open(HERE / f"results/rows_{a}.json")) for a in AG}
by_t = collections.defaultdict(list)
for i, r in enumerate(rows[AG[0]]): by_t[r["template"]].append(i)
T = sorted(by_t)
sgn = lambda x: (x > 0) - (x < 0)
def stats(idx):
    o = {a: sum(rows[a][i]["official"] for i in idx) / len(idx) for a in AG}
    b = {a: sum(rows[a][i]["browsergym"] for i in idx) / len(idx) for a in AG}
    pairs = list(itertools.combinations(AG, 2))
    s = [sgn(o[x] - o[y]) * sgn(b[x] - b[y]) for x, y in pairs]
    rank = lambda sc: {a: 1 + sum(sc[c] > sc[a] for c in AG) for a in AG}  # ties share the better rank
    return sum(s) / len(pairs), sum(v < 0 for v in s), rank(o), rank(b)
full = stats(range(158))
random.seed(0); B = 10000; taus, swaps, ro, rb = [], [], collections.defaultdict(list), collections.defaultdict(list)
for _ in range(B):
    idx = [i for t in random.choices(T, k=len(T)) for i in by_t[t]]
    t, s, o, b = stats(idx); taus.append(t); swaps.append(s)
    for a in AG: ro[a].append(o[a]); rb[a].append(b[a])
q = lambda v, p: sorted(v)[int(p * (len(v) - 1))]
out = dict(B=B, templates=len(T), tau=full[0], tau_ci=[q(taus, .025), q(taus, .975)], swaps=full[1],
           swaps_ci=[q(swaps, .025), q(swaps, .975)], p_tau_below_1=sum(t < 1 for t in taus) / B,
           p_any_swap=sum(s > 0 for s in swaps) / B,
           rank_official=full[2], rank_bg=full[3],
           rank_ci={a: dict(official=[q(ro[a], .025), q(ro[a], .975)], bg=[q(rb[a], .025), q(rb[a], .975)]) for a in AG},
           llama_drop=sum(rb["llama70"][k] > ro["llama70"][k] for k in range(B)) / B,
           llama_3_to_5=sum(ro["llama70"][k] == 3 and rb["llama70"][k] == 5 for k in range(B)) / B,
           llama_drop2=sum(rb["llama70"][k] - ro["llama70"][k] >= 2 for k in range(B)) / B)
json.dump(out, open(HERE / "results/rank_bootstrap.json", "w"), indent=1)
print(json.dumps(out, indent=1))
