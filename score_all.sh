#!/bin/bash
# Score every agent run dir with the official scorer and BrowserGym's evaluator, then summarise.
cd "$(dirname "$0")"
for a in "$@"; do
  .venv/bin/python -I scorers/mk_config.py runs/$a/run_config.json runs/$a/wav_config.json
  .venv/bin/webarena-verified eval-tasks --config runs/$a/wav_config.json --output-dir runs/$a > logs/eval_$a.txt 2>&1
  WA_RUN_CONFIG=runs/$a/run_config.json .venv/bin/python -I scorers/bg_rescore.py runs/$a 2>/dev/null > logs/bg_$a.txt
done
.venv/bin/python -I scorers/analyze.py "$@"
