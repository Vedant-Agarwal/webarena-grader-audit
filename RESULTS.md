# Results, 2026-11-03

Setup: 158 WebArena-Verified Hard tasks (Reddit 42, Shopping and Shopping-admin 116), three open-weight agents
(Qwen3-32B-AWQ, gpt-oss-20b; gpt-oss-120b added 2026-11-04) driving a minimal accessibility-tree agent (`agent.py`), each on its own fresh site
copies on RunPod. Full-body HAR per task. Scored offline by the official WebArena-Verified 1.2.3 evaluator and by
BrowserGym's WebArena-Verified adapter (browsergym-webarena-verified 0.14.3), same logs. 95% CIs bootstrap over
intent templates (78 templates). Total RunPod spend about $3.70.

## Agents (results/summary.json, results/paired_diff.json)

| | Official | BrowserGym | Answer check only | Claimed SUCCESS | Phantom success (MUTATE) |
|---|---|---|---|---|---|
| Qwen3-32B | 8.2% [3.3, 14.0] | 22.1% [15.6, 29.2] | 36.7% [26.3, 47.6] | 53.2% | 11 / 88 (11 of 50 claimed) |
| gpt-oss-20b | 8.2% [4.1, 13.2] | 15.7% [10.3, 21.5] | 17.1% [11.0, 24.2] | 29.8% | 1 / 88 (1 of 21 claimed) |
| gpt-oss-120b (added 2026-11-04) | 18.4% [11.4, 26.2] | 27.5% [19.8, 35.7] | 32.9% [23.8, 42.1] | 46.2% | 2 / 88 (2 of 35 claimed) |
| Qwen − gpt-oss (paired) | +0.0 [−5.6, +5.7] | +6.4 [−0.4, +13.4] | +19.6 [+8.7, +30.8] | +23.4 [+11.7, +35.0] | |

Partial-credit tasks (BrowserGym 0 < score < 1, official 0): Qwen 46, gpt-oss 25, gpt-oss-120b 29.
Phantom success = expected task type MUTATE, agent reports SUCCESS, and the trace has no POST/PUT/PATCH/DELETE
to a benchmark site host (third-party tracker POSTs do not count), excluding the fill-but-do-not-submit tasks 528-530 (no request is the correct outcome there;
counted as phantoms before 2026-11-04, which gave 14 and 4). Tasks Qwen 724, 730, 734 and gpt-oss 598 ran on an
earlier Reddit pod; rescored with the host rewritten (`runs/*-hostfix`), all four verdicts are unchanged (0).

## Run-to-run noise (results/rerun_noise.json; 21 Reddit tasks rerun on fresh sites)

Qwen official 4 → 6 of 21 (2 task flips); BrowserGym 8.0 → 9.1. gpt-oss official 3 → 3 (2 flips); BrowserGym 4.1 → 3.6.

## Grader consistency on oracle traces (scorers/variants.py; 80 Reddit oracle replays that pass officially)

| Variant | Kind | Official verdict changed | BrowserGym still gives credit |
|---|---|---|---|
| host, hdrcase, reload, extra_get | equivalent | 0 / 80 each | 80 / 80 |
| nobody (request bodies dropped) | recorder setting | 72 / 80 | 80 / 80 |
| drop_write (all writes removed) | task not done | 76 / 80 fail | 80 / 80 |
| alter_checked (a checked form value wrong) | task done wrongly | 72 / 72 fail | 72 / 72 (mean 0.54) |

## Dataset notes

- Tasks 604, 611-614: expected request still contains `{{post_id}}` / `{{forum_id}}`; correct replays cannot pass. Not in the 158-task set. Not found in upstream issues as of 2026-11-03.
- Tasks 699, 700, 811 raise "Alternatives require 2+ items" (from the earlier pilot; untested with a correct trace).
- Related upstream reports by others: BrowserGym #412/#413 (partial credit), webarena-verified #42, #48-#59.

## Limits

Three agents, one run each (plus a 21-task rerun); a minimal agent, not a leaderboard agent; Hard subset without
GitLab, Map and Wikipedia; Magento sites reached through a local TCP forwarder (`fwd.py`) with base URL
127.0.0.1:<port>; the BrowserGym evaluator was run offline with only the browser layer stubbed.

## Addendum, 2026-11-03 evening: more grader mutants and off-site traffic (no GPU, offline)

Grader sensitivity, round 2 (scorers/mutants2.py on the officially-passing Reddit oracle traces):

| Variant | n | Official passes | BrowserGym gives credit (mean) |
|---|---|---|---|
| wrong_target (decisive write sent to a sibling id) | 25 | 0 | 25 (0.60) |
| err_status (server answered 500) | 72 | 0 | 72 (0.54) |
| claim_fail (agent says FAILURE) | 72 | 0 | 72 (0.54) |
| undo_after (write repeated later with a wrong value) | 68 | 4 (tasks 399, 400, 402, 403: last_event_only false) | 68 (0.57) |
| extra_write (correct write plus the same write on another id) | 25 | 25 | 25 (1.00) |
| reorder_body (equivalent) | 14 | 14 | 14 |

Official-grader escapes: an unrequested extra write is never caught (25/25), and on 4 bio tasks a later
overwrite is not caught.

Off-site traffic in agent runs (site pods had internet access): Qwen touched non-benchmark hosts in 56/158
tasks, gpt-oss in 26/158, mostly via Magento admin help links (docs.magento.com, experienceleague.adobe.com)
and an external link (tseliot.com). Qwen issued 13 `finish` actions while on an off-site page. Third-party
POSTs (analytics, Adobe IMS) appear in 19 Qwen and 6 gpt-oss tasks. Phantom-success count restricted to
writes to the site hosts: Qwen 14/50 claimed-success MUTATE, gpt-oss 4/21 (one third-party POST had masked a
phantom, and task 730 had been miscounted as one because it ran on an earlier Reddit pod; the two cancel).
(Superseded 2026-11-04: excluding the fill-but-do-not-submit tasks 528-530 gives Qwen 11/50, gpt-oss 1/21.)

## Addendum 2: all three sites (2026-11-03 night)

Magento oracle replays (LexBench fixed actions, fresh CPU pods, local forwarders on 127.0.0.1:37770/37780):
42 shopping and 75 admin write tasks replayed; 19 and 48 pass the official grader and are used below
(`runs/oracle-shopping`, `runs/oracle-admin`). Same mutants as for Reddit (`scorers/variants.py`, `scorers/mutants2.py`).
`bump_id` now changes only an object id in the URL path (after `/id/` when present); earlier versions also
changed the host IP or Magento's attribute-set id, which the grader wildcards on purpose (both discarded).

Oracle traces, all sites (Reddit + Shopping + Admin). Official passes / BrowserGym gives credit:

| Variant | Kind | n | Official passes | BrowserGym credit |
|---|---|---|---|---|
| host, hdrcase, reload, extra_get | equivalent | 147 each | 147 | 147 |
| reorder_body | equivalent | 64 | 64 | 64 |
| drop_write | not done | 147 | 4 | 147 |
| alter_checked | done wrongly | 130 | 0 | 130 |
| wrong_target | done on another object | 69 | 0 | 69 |
| err_status (server 500) | rejected | 135 | 0 | 135 |
| claim_fail (agent says FAILURE) | inconsistent | 135 | 0 | 135 |
| undo_after | done then overwritten | 122 | 4 (bio tasks 399-403) | 122 |
| extra_write | done plus unrequested write | 73 | **73** | 73 |

wrong_target excludes admin 695-698 (create-product tasks: no object id in the URL; the mutant changed only
the attribute set). BrowserGym credit is partial (mean 0.48-0.60) except where the official grader passes.

Real-agent instance of the extra-write escape: gpt-oss task 435 ("add the product ... to the shopping cart")
clicked Add to Cart five times (five POSTs, cart quantity 5); official score 1.0.

Prior and adjacent work found (2026-11-03): BrowserGym's adapter is the AgentLab default for
`webarena_verified` (BrowserGym PR #377, 2026-01-20; docstring says it returns "1.0 or 0.0"); no published
leaderboard or paper number found that uses it. The Magento "Go to Advanced Reporting" sandbox leak is
known (AgentLab #227); the official WebArena-Verified setup has no egress restriction; BrowserGym ends a
task on an off-host tab but blocks no traffic.

## Addendum 3: a patched grader (2026-11-04, offline)

`scorers/patched.py` keeps the official verdict and adds three write guards that can only turn a pass into a
fail: **overwrite** (all writes matching an expected event carry the same checked values), **stray** (no write
to the same route as an expected event but another object id), **repeat** (at most one successful write per
expected event). For BrowserGym's adapter the fix is min instead of mean over evaluators. Raw rows:
`results/patched_raw.jsonl`; totals: `results/patched_summary.json`.

Oracle traces, all sites (147 that pass officially; mutant n as in Addendum 2):

| Variant | Official passes | Patched passes | BrowserGym mean: credit | BrowserGym min: credit |
|---|---|---|---|---|
| orig, host, hdrcase, reload, extra_get, reorder_body (equivalent) | all | all (0 false fails) | all | all |
| drop_write, alter_checked, wrong_target, err_status, claim_fail | 0-4 | same as official | all | same as official |
| undo_after | 4 / 122 | **0** | 122 | 4 |
| extra_write | 73 / 73 | **0** | 73 | 73 |

Min aggregation removes all of BrowserGym's partial credit (it then equals the official verdict on every trace).
The guards close the two official escapes with no false fails on correct or equivalent scripted traces. On real
agent runs the repeat guard does reject correct passes: see the correction under "Other cross-agent results".

Agent runs: no Qwen pass changes (13/158). gpt-oss drops from 13 to 11: task 435 (cart add posted 5 times)
and task 466 (wish-list add posted 4 times; checked 2026-12-21: the wish-list quantity ended at 3).
Agent-pass mutants (`runs/agentpass-var`) behave like the oracle ones.

Matching notes: the official grader ignores the query string and a trailing slash, so the guards do too (an
earlier version missed task 435 for that reason). `mutants2.decisive` does not strip the trailing slash, so a
few tasks may be missing from the round-2 mutant sets; that only lowers n, it does not change any verdict.

## Addendum 4: BrowserGym's native recording path (2026-11-04, one Reddit CPU pod, ~45 min)

`native.py` runs tasks through BrowserGym's own environment (browsergym-core/-webarena/-webarena-verified 0.14.3,
which pins Playwright 1.44): its task setup, its Playwright tracing, its `validate` and evaluator call. Login uses
the header file BrowserGym supports (`PW_EXTRA_HEADERS`); nothing on the scoring path is patched.

| Task | Condition | BrowserGym native | Per evaluator (answer, network...) |
|---|---|---|---|
| 404, 625, 731 | correct oracle actions, SUCCESS | 0.5 each | 1, 0 |
| 405, 630 | nothing done, SUCCESS | 0.5 each | 1, 0 |
| 716 | nothing done, SUCCESS | 0.25 | 1, 0, 0, 0 |
| 595, 717 | correct actions, FAILURE | 0.0 | 0, 0... |
| 27, 30 (control: answer-only checks) | correct, SUCCESS | 1.0 | 1 |

**Through BrowserGym's own path a correctly done task and a task never attempted get the same score.** Cause:
Playwright's trace keeps request and response bodies in side files (`resources/<sha1>`), with `postData.text`
and `content.text` empty (checked with Playwright 1.44 and 1.64); WebArena-Verified's trace reader
(`load_playwright_trace` → `parse_har_content`) reads only `text`. Every network check on a request body
(`post_data`) or response body (`response_content`) fails. That is 342 of 374 MUTATE tasks overall and 140 of
148 in the Hard subset. The controls (no body checks) score 1.0, so the harness itself works.

`scorers/strip_bodies.py` reproduces this offline (bodies emptied in the HAR); it matches the native result on
all 5 tasks run both ways. Estimates for the full runs (`results/native_summary.json`):

| | Official (HAR) | BrowserGym, HAR (our earlier number) | BrowserGym, native path (est.) | MUTATE: official passes → native full credit |
|---|---|---|---|---|
| Qwen3-32B | 8.2% | 22.1% | 19.5% | 10 → 2 (49 of 88 get partial credit) |
| gpt-oss-20b | 8.2% | 15.7% | 12.4% | 7 → 1 (20 of 88 get partial credit) |
| Oracle (correct) traces | 147 / 147 | 147 full | 13 full; mean 0.49-0.58 | |

So the native adapter is wrong in both directions: it cannot give full credit for most completed write tasks,
and it gives the same partial credit to failed ones. The aggregate still lands above the official score because
partial credit outweighs the lost passes. Pod deleted; cost about $0.05.

## Addendum 5: a third agent, two LLM judges, a phantom-count correction (2026-11-04)

**gpt-oss-120b** (vLLM on one A100 80GB, same agent and Hard set, fresh sites; GPU $0.91): official 18.4%
[11.4, 26.2], BrowserGym 27.5% [19.8, 35.7], answer check only 32.9%, claimed SUCCESS 46.2%; 29 partial-credit
tasks. BrowserGym native-path estimate (`strip_bodies`) 21.2%: of its 18 official MUTATE passes, 1 keeps full
native credit; 35 of 88 MUTATE tasks get partial credit. Patched grader: 29 → 28 passes (task 520, wish-list add
posted twice). Rerun noise (21 Reddit tasks, fresh site): official 9 → 9 with 2 task flips; BrowserGym 11.2 → 9.9.

Across the three agents, 3 of the 55 official passes (13 + 13 + 29) contain an extra or repeated write the official grader
does not check (gpt-oss 435, 466; gpt-oss-120b 520).

**Phantom correction.** Tasks 528-530 ask the agent to fill a form and not submit it, so sending no request is
correct. They were counted as phantoms; now excluded (with 689-693, not in the Hard set). Phantom successes:
Qwen 11 of 50 claimed MUTATE successes (was 14), gpt-oss-20b 1 of 21 (was 4), gpt-oss-120b 2 of 35. The labelling
key marks L25 and L40 (gpt-oss 528, 529) as stratum `no_submit`.

**LLM judges** (`scorers/llm_judge.py`, `tab_judge.py`; results/judge_summary.json). Each judge sees what the human
labeller sees (task, steps, writes with the page they came from, final report; no reference) and answers the
three labelling questions. Judges: gpt-oss-120b (reasoning medium) and Qwen3-32B-AWQ (thinking on), 264 MUTATE
traces each, no errors.

| Agent | official passes | judge "done": gpt-oss-120b / Qwen3-32B | done kappa between judges | both judges "done", official fail |
|---|---|---|---|---|
| Qwen3-32B | 10 | 14 / 25 | 0.65 | 6 |
| gpt-oss-20b | 7 | 12 / 18 | 0.60 | 8 |
| gpt-oss-120b | 18 | 27 / 29 | 0.90 | 9 |

No sign that gpt-oss-120b favours its own runs: on them the other judge says "done" more often (29 vs 27).
gpt-oss-120b never calls a phantom done (0/14); Qwen3-32B does twice. 23 traces are "done" for both judges but fail
the official grader: either grader misses or judge leniency; the human labels decide (the labelling sheet covers
part of them).

## Addendum 6: the original WebArena grader (live, 2026-11-04)

`orig_grader.py` replays each correct (LexBench) run on a fresh site and scores it with the original WebArena
grader (libwebarena 0.0.4 `evaluator_router`, called as browsergym-webarena 0.14.3 calls it): before any action,
after the correct run, then after re-sending the decisive write to a sibling object (**extra**), unchanged
(**repeat**), and with a checked value changed (**overwrite**). The re-sent requests come from the same logged-in
context; a mutation counts only when the site accepted it (status < 400). The grader's fixed 3 s page wait was
stretched to 12 s because Magento admin forms on our CPU pods render slower (timing only; BrowserGym made the same
change for WebArena-Lite in #408). Usable tasks: the original grader fails before acting and passes the correct run;
most excluded tasks are ones WebArena-Verified rewrote (e.g. Reddit post tasks) or whose check fails on these images.

| Site | correct runs replayed | usable (fails before, passes correct) | extra still passes | repeat still passes | overwrite still passes |
|---|---|---|---|---|---|
| Reddit | 76 | 28 | 13 / 13 | 28 / 28 | 11 / 24 |
| Shopping | 19 | 7 | 5 / 5 | 6 / 6 | 6 / 6 |
| Shopping admin | 48 | 21 | 20 / 20 | 21 / 21 | 2 / 13 |
| **All** | 143 | **56** | **38 / 38** | **55 / 55** | 19 / 43 |

(results/orig_grader_summary.json. Extra needs a numeric object id in the URL, so it has fewer tasks. Shopping tasks
431-435 were rerun on a fresh site after a harness fix; a first pass with the 3 s wait is kept in `*.wait3/`.)

The original grader checks the final page state, so it cannot see an unrequested change to another object or a
repeated change. It does catch overwrites when the overwritten field is the one it checks; our overwrite mutant
changes the field WebArena-Verified checks, which is not always the field the original grader reads, so the
overwrite row is not evidence of a miss.

## Addendum 7: a fix for the trace reader (2026-11-04, offline)

`scorers/trace_fix.py`: Playwright's trace stores each body as `resources/<_sha1>` with `"text": ""`; the fix
reads that file into `text` before the snapshot becomes a NetworkEvent. Scored on the 8 trace zips BrowserGym
recorded in Addendum 4, through the same evaluate_task path (results/trace_fix.json):

| Task | Condition | BrowserGym, shipped reader (= live) | BrowserGym mean, fixed reader | Official rule, fixed reader |
|---|---|---|---|---|
| 404, 625, 731 | correct | 0.5 | **1.0** | **1.0** |
| 405, 630 / 716 | not done | 0.5 / 0.25 | 0.5 / 0.25 | 0 |
| 595 / 717 | done, agent says FAILURE | 0 | 0.5 / 0.8 | 0 |

The shipped reader reproduces the live BrowserGym score on 8/8. Fixing the reader restores full credit for correct
runs; the remaining wrong scores come from the mean over evaluators. Both one-line fixes are needed.

## Addendum 8: eight agents, five families (2026-11-04 night)

Added Qwen3-30B-A3B (MoE), Qwen3-32B with thinking on, Llama-3.3-70B (AWQ), Mistral-Small-3.2-24B and
ERNIE-4.5-21B-A3B (MoE): same agent, Hard set, fresh sites; each write task also scored live by the original
WebArena grader (`agent.py --orig-grade`). Table 1 of the paper (`paper/tables/t1_agents.tex`) has all eight.

**Leaderboard changes with the grader** (`scorers/ranking.py`, results/ranking.json): Kendall tau between the
official and BrowserGym rankings 0.61; 6 of 28 agent pairs change order. Llama-3.3-70B is ahead of Qwen3-32B
officially (10.1 vs 8.2) and behind under BrowserGym (16.2 vs 22.1; Qwen ahead in 98.6% of template resamples).
Qwen3's thinking mode adds 5.1 official points (ahead in 96.9% of resamples) and nothing under BrowserGym
(21.1 vs 22.1).

**Overclaiming predicts inflation** (`scorers/arch_effects.py`): phantom rate vs BrowserGym/official across the
eight agents, Spearman 0.79 (exact one-sided permutation p = 0.014); vs absolute gain 0.36 (p = 0.19, weak agents
cannot gain many points). Phantom rate: Llama 0%, gpt-oss 5-6%, Qwen3-32B thinking 6%; Mistral 19%, Qwen3-32B 22%,
ERNIE 36%, Qwen3-30B-A3B 38%. Thinking on, same weights: phantoms 22% -> 6%, gain 13.9 -> 7.8 (difference 6.0
[1.0, 11.3]). Dense vs MoE within Qwen3: gain difference 3.2 [-1.7, 8.1], no effect shown.

**Original WebArena grader on real runs** (`scorers/tab_orig_real.py`, results/orig_real.json; 5 agents, 440
write tasks): 33 passes; 12 of them contain a guard-flagged write (about 9 change something extra: votes on
other posts, cart item added twice, conflicting saves; 3 are idempotent repeats); 5 are runs whose agent reported
failure (the original grader does not read the report on write tasks); 3 skip a step the task requires
(subscribe "from the page of the post"). 37 grader errors (new Reddit post pages never reach "load" on this image).

**Other cross-agent results.** Official passes containing a repeated or overwritten write: 10 of 114 across the
eight agents (patched grader 114 -> 104). **Correction (2026-12-21):** these 10 were checked one by one against
the recordings. Only 2 contain a real extra change (gpt-oss-20b task 435, cart quantity 7 -> 11; task 466,
wish-list quantity ended at 3). The other 8 are harmless repeats: the same bio text submitted again (399, 401),
Magento's two-step wish-list add ending at quantity 1 (519 and 520, 5 runs), and one save sent twice with the
right final state (505). So on real runs the repeat guard rejects 8 correct passes, and "no false fails" holds
only for the scripted traces in Addendum 3. The check was done with an AI assistant from the recordings; it is
not an independent human label. Side-effect writes on write tasks where the agent wrote anything: 47 of
270 (17%). BrowserGym's own recording path: 5 of 84 correct MUTATE passes keep full credit. Both LLM judges on
all eight (kappa 0.60-0.90). Structure is shared across families: write-route overlap 0.85 within vs 0.87 across
families, same failure kind 0.75 vs 0.70; the dominant failure for every agent is sending no write at all.
No agent passes 114 of the 158 tasks.

Run notes: the laptop disk filled during the runs (ENOSPC); regenerable variant dirs were moved to the Mac mini
(`~/wa-runs-offload/runs/`), so `t2_mutants.tex` is kept from its last generation until they are copied back.
Qwen3-14B and gpt-oss-120b (medium reasoning) were cut for budget. RunPod spend for this round about $14.
