#!/bin/bash
# Wait until all sites and both model servers answer; print each as it comes up (up to 30 min).
cd "$(dirname "$0")/.."; K=$(cat .vllm_key)
targets="$(grep '^site_' infra/sites.sh | sed 's/=/ /')
llm_qwen mx107c40vpjy71
llm_gptoss zvqyxgagccawv6"
ready=" "
for i in $(seq 1 90); do
  pending=0
  while read n id; do
    case "$ready" in *" $n "*) continue;; esac
    if [[ $n == llm_* ]]; then c=$(curl -s -o /dev/null -m 10 -w '%{http_code}' -H "Authorization: Bearer $K" https://$id-8000.proxy.runpod.net/v1/models)
    else c=$(curl -s -o /dev/null -m 15 -w '%{http_code}' https://$id-80.proxy.runpod.net/); fi
    if [ "$c" = 200 ] || [ "$c" = 302 ]; then ready="$ready$n "; echo "READY $n $c"; else pending=$((pending+1)); fi
  done <<< "$targets"
  [ $pending = 0 ] && { echo ALL_READY; exit 0; }
  sleep 20
done
echo "TIMEOUT; ready:$ready"
