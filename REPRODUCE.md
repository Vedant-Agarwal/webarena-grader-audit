# Reproducing the results

Two levels: **offline** (rescoring the recorded runs; no GPU, no sites, a laptop is enough) and **live**
(re-recording runs against self-hosted WebArena-Verified sites on RunPod). Every number in `RESULTS.md` comes from
files in `results/`; the commands below regenerate them from the raw runs.

## 1. Environments (Python 3.12)

```bash
# --no-deps: requirements.txt is a full pinned list, and the two graders pin different Playwright versions
uv venv .venv --python 3.12 && uv pip install --no-deps --python .venv/bin/python -r requirements.txt
.venv/bin/python -m playwright install chromium
# BrowserGym's own path pins Playwright 1.44; kept separate
uv venv .venv-native --python 3.12 && uv pip install --python .venv-native/bin/python -r requirements-native.txt
.venv-native/bin/python -m playwright install chromium
```

Key versions: webarena-verified 1.2.3, browsergym-webarena-verified 0.14.3, libwebarena 0.0.4 (the original
WebArena evaluator), Playwright 1.64 (recording) and 1.44 (BrowserGym native).

## 2. Raw runs

**Not yet attached:** the archives will be added to this repository as release assets; see the note in `README.md`.

Per-task logs (`agent_response.json`, `network.har` with full bodies, `steps.json`) are in the GitHub releases
`runs-20261103` and `runs-20261104` (checksums in `archive/SHA256SUMS*`). Extract into `runs/`:

```bash
for f in archive/runs-*.tar.gz; do tar -xzf "$f" -C runs; done
```

| Dir | What |
|---|---|
| `qwen`, `gptoss`, `gptoss120` | agent runs, 158 Hard tasks (Qwen3-32B-AWQ, gpt-oss-20b, gpt-oss-120b) |
| `*-rerun` | 21 Reddit tasks rerun on fresh sites (run-to-run noise) |
| `oracle-reddit`, `oracle-shopping`, `oracle-admin` | LexBench fixed-action replays (correct runs) |
| `native` | tasks run through BrowserGym's own environment, with its trace zips |
| `*-hostfix` | the 4 tasks that ran on an earlier Reddit pod, host rewritten |
| `orig-grader` (in git) | live test of the original WebArena grader (rows only) |

## 3. Offline: every table

```bash
# Agents: official grader, BrowserGym adapter, summary + CIs (results/summary.json, rows_*.json)
./score_all.sh qwen gptoss gptoss120
./score_all.sh qwen-rerun gptoss-rerun gptoss120-rerun          # results/rerun_noise.json

# Trace variants and mutants on the correct runs (Addenda 1-2)
for s in reddit shopping admin; do
  .venv/bin/python -I scorers/variants.py runs/oracle-$s runs/oracle-$s-var      # oracle-reddit -> oracle-var in RESULTS
  .venv/bin/python -I scorers/mutants2.py runs/oracle-$s runs/oracle-$s-var2
  for v in runs/oracle-$s-var/*/ runs/oracle-$s-var2/*/; do ./score_dir.sh $v $(basename $(dirname $v))_$(basename $v); done
  .venv/bin/python -I scorers/tab_mutants.py runs/oracle-$s-var2 logs/bg_oracle-$s-var2_
done

# Patched grader (Addendum 3; results/patched_*.json)
.venv/bin/python -I scorers/patched.py runs/gptoss120 logs/bg_gptoss120.txt     # likewise for each run / variant dir

# BrowserGym native-path estimate (Addendum 4): bodies emptied as Playwright's trace reader sees them
for a in qwen gptoss gptoss120; do
  .venv/bin/python -I scorers/strip_bodies.py runs/$a runs/nobodies/$a && ./score_dir.sh runs/nobodies/$a nobodies_$a
done

# Eight agents (Addendum 8): leaderboard, traits, original grader on real runs
A="qwen gptoss gptoss120 qwenmoe qwenthink mistral24 llama70 ernie"
.venv/bin/python -I scorers/analyze.py $A && python3 -I scorers/ranking.py $A && python3 -I scorers/arch_effects.py $A
.venv/bin/python -I scorers/tab_orig_real.py qwenmoe qwenthink mistral24 llama70 ernie
.venv/bin/python -I scorers/failure_modes.py $A && .venv/bin/python -I scorers/side_effects.py $A && .venv/bin/python -I scorers/agent_similarity.py $A

# Original WebArena grader, live test (Addendum 5)
python3 -I scorers/tab_orig.py runs/orig-grader                               # results/orig_grader_summary.json

# Human-check sheet (labelling/label.html, key.json)
.venv/bin/python -I scorers/label_sheet.py
```

`results/native_summary.json` and `results/patched_summary.json` total the rows these commands print.

## 4. Live: re-recording runs (RunPod, about $5)

Sites: one CPU pod per site (`am1n3e/webarena-verified-{reddit,shopping,shopping_admin}:latest`, $0.07/h each).
Reddit is reached through the RunPod HTTP proxy; the Magento sites through direct TCP and a local forwarder
(`infra/fwd.py`, `infra/tcpmap.sh`) at `127.0.0.1:<port>`, with `WA_ENV_CTRL_EXTERNAL_SITE_URL` set to that address.
Pod ids go in `infra/sites.sh` as `site_<agent>_<site>=<id>` and Magento addresses in `infra/urls/urls_<agent>.json`;
`infra/watchdogs/*.sh` (run from the repo root) delete pods at a cost cap; `infra/launch_round4.sh` starts agents as their pods come up.

```bash
# model server: vllm/vllm-openai, e.g. --model openai/gpt-oss-120b --max-model-len 32768 (one 80 GB GPU)
.venv/bin/python -I harness/agent.py --agent gptoss120 --endpoint https://<pod>-8000.proxy.runpod.net/v1 \
    --model openai/gpt-oss-120b --ids data/hard_usable_ids.json --out runs/gptoss120 --workers 6 [--orig-grade]
.venv/bin/python -I harness/replay.py --base https://<reddit-pod>-80.proxy.runpod.net --site-port 9999 --out runs/oracle-reddit
.venv-native/bin/python -I harness/native.py --base https://<reddit-pod>-80.proxy.runpod.net --out runs/native [--control]
.venv-native/bin/python -I harness/orig_grader.py --site reddit --base https://<reddit-pod>-80.proxy.runpod.net --out runs/orig-grader
.venv/bin/python -I scorers/llm_judge.py https://<pod>-8000.proxy.runpod.net/v1 openai/gpt-oss-120b qwen gptoss gptoss120
```

The API key for the model server is read from `.vllm_key` (not in git). Site logins are the public benchmark
accounts. Each live step writes into its own run dir; rerunning on a site that already holds earlier changes can
alter "before" checks, so use fresh site pods per run.
