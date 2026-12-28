#!/bin/bash
# Two-minute demo: break nine correct runs in known ways and see which grader notices.
# No GPU, no benchmark sites. Needs uv and about 300 MB of disk.  ./demo.sh
set -e; cd "$(dirname "$0")"
if [ ! -x .venv/bin/webarena-verified ]; then
  uv venv -q .venv --python 3.12
  # --no-deps: the two graders pin different Playwright versions; the offline path needs neither browser
  uv pip install -q --no-deps --python .venv/bin/python -r requirements.txt
fi
rm -rf runs/demo-src runs/demo-var runs/demo-var2
cp -R runs/demo runs/demo-src                     # work on a copy; the tracked runs stay untouched
.venv/bin/python -I scorers/variants.py runs/demo-src runs/demo-var > /dev/null
./score_dir.sh runs/demo-var/orig demo_orig        # official verdicts for the untouched runs
for t in runs/demo-var/orig/*/; do cp "$t/eval_result.json" "runs/demo-src/$(basename "$t")/"; done
.venv/bin/python -I scorers/mutants2.py runs/demo-src runs/demo-var2 > /dev/null
for v in runs/demo-var/*/ runs/demo-var2/*/; do
  ls "$v" | grep -qE '^[0-9]+$' && ./score_dir.sh "$v" "demo_$(basename "$v")"
done
.venv/bin/python -I scorers/demo_table.py
