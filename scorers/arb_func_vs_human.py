import json, csv, sys, collections
from pathlib import Path
base = Path(sys.argv[1]); orig = {t['task_id']: t for t in json.load(open(sys.argv[2]))}
ann = collections.defaultdict(list)
for r in csv.DictReader(open(base / 'data/annotations.csv')):
    if r['benchmark'] == 'webarena':
        ann[(r['model_name'], int(r['task_id'].split('.')[-1]))].append(r['trajectory_success'].strip() == 'Successful')
def kind(t):
    e = t['eval']['eval_types']
    if 'program_html' in e: return 'needs_live_state'
    if 'string_match' in e and 'fuzzy_match' in t['eval']['reference_answers']: return 'needs_llm(fuzzy)'
    return 'offline_deterministic'
rows = []
for f in (base / 'func').glob('*/*.json'):
    j = json.load(open(f)); tid = int(f.stem); a = f.parent.name
    h = ann.get((a, tid))
    rows.append(dict(agent=a, tid=tid, func=float(j['trajectory_info']['summary_info']['cum_reward']) > 0, human=(h[0] if h else None), kind=kind(orig[tid])))
print('trajectories', len(rows), 'with human label', sum(r['human'] is not None for r in rows))
print('by kind', collections.Counter(r['kind'] for r in rows))
print(f"{'agent':45s} n  rule%  human%  rule-but-not-human  human-but-not-rule")
for a in sorted({r['agent'] for r in rows}):
    rs = [r for r in rows if r['agent'] == a and r['human'] is not None]
    fp = sum(r['func'] and not r['human'] for r in rs); fn = sum(r['human'] and not r['func'] for r in rs)
    print(f"{a:45s} {len(rs)} {100*sum(r['func'] for r in rs)/len(rs):5.1f} {100*sum(r['human'] for r in rs)/len(rs):6.1f} {fp:5d} {fn:5d}")
for k in sorted({r['kind'] for r in rows}):
    rs = [r for r in rows if r['kind'] == k and r['human'] is not None]
    print(k, len(rs), 'agree', sum(r['func'] == r['human'] for r in rs))
