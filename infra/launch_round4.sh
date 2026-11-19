#!/bin/bash
# Start each round-4 agent as soon as its model server and its three sites answer (up to 60 min each).
cd "$(dirname "$0")/.."; . infra/sites.sh; K=$(cat .vllm_key)  # run from anywhere; works in the repo root
model(){ case $1 in  # macOS bash 3: no associative arrays
  qwen14) echo Qwen/Qwen3-14B-AWQ;; llama70) echo casperhansen/llama-3.3-70b-instruct-awq;;
  mistral24) echo mistralai/Mistral-Small-3.2-24B-Instruct-2506;; ernie) echo baidu/ERNIE-4.5-21B-A3B-PT;;
  gptoss120med) echo openai/gpt-oss-120b;; qwenmoe) echo Qwen/Qwen3-30B-A3B-GPTQ-Int4;; qwenthink) echo Qwen/Qwen3-32B-AWQ;; esac; }
start(){ a=$1; pod=$(python3 -I -c "import json;print(json.load(open('pod_$a.json'))['id'])"); r=site_${a}_reddit; s=site_${a}_shopping; m=$(python3 -I -c "import json;print(json.load(open('infra/urls/urls_$a.json'))['__SHOPPING__'])")
  for i in $(seq 1 180); do
    l=$(curl -s -o /dev/null -m 10 -w '%{http_code}' -H "Authorization: Bearer $K" https://$pod-8000.proxy.runpod.net/v1/models)
    x=$(curl -s -o /dev/null -m 15 -w '%{http_code}' https://${!r}-80.proxy.runpod.net/)
    y=$(curl -s -o /dev/null -m 20 -w '%{http_code}' $m/); z=$(curl -s -o /dev/null -m 20 -w '%{http_code}' ${m%770}780/admin)
    if [ "$l$x$y$z" = "200200200200" ]; then echo "$(date +%T) $a ready, starting"
      .venv/bin/python -I harness/agent.py --agent $a --endpoint https://$pod-8000.proxy.runpod.net/v1 --model $(model $a) --ids data/hard_usable_ids.json --out runs/$a --workers 6 --orig-grade > logs/$a.log 2>&1
      echo "$(date +%T) $a finished"; return; fi
    if runpodctl pod logs $pod 2>/dev/null | grep -q "Engine core initialization failed"; then echo "$(date +%T) $a MODEL SERVER FAILED"; return; fi
    sleep 20; done; echo "$a TIMEOUT llm=$l sites=$x$y$z"; }
for a in ${AGENTS:-qwen14 llama70 mistral24 ernie gptoss120med}; do start $a & done; wait
