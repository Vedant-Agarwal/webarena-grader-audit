#!/bin/bash
# Score one run dir (task subdirs + run_config.json) with the official grader and BrowserGym's adapter.
#   score_dir.sh runs/oracle-var2/extra_write LOGNAME    -> runs/.../<task>/eval_result.json, logs/bg_LOGNAME.txt
cd "$(dirname "$0")"; d=$1; n=$2; mkdir -p logs
.venv/bin/python -I scorers/mk_config.py $d/run_config.json $d/wav_config.json
.venv/bin/webarena-verified eval-tasks --config $d/wav_config.json --output-dir $d > logs/eval_$n.txt 2>&1
WA_RUN_CONFIG=$d/run_config.json .venv/bin/python -I scorers/bg_rescore.py $d 2>/dev/null > logs/bg_$n.txt
