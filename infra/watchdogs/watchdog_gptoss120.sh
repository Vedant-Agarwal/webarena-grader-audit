#!/bin/bash
# Laptop brake for gpt-oss-120b GPU pod: delete at est. $5.0 or 15000 s. Polls every 60 s.
POD=0q2i38onmf168v; START=1793758172; CAP=5.0; MAXSEC=15000; RATE=1.19
while true; do
  NOW=$(date +%s); EL=$((NOW-START)); COST=$(python3 -c "print(round($EL/3600*$RATE,2))")
  echo "$(date '+%T') elapsed=${EL}s est=\$$COST" >> watchdog_gptoss120.log
  if ! /opt/homebrew/bin/runpodctl pod list 2>/dev/null | grep -q "$POD"; then echo "pod gone; exit" >> watchdog_gptoss120.log; exit 0; fi
  if [ $EL -ge $MAXSEC ] || python3 -c "import sys; sys.exit(0 if $COST>=$CAP else 1)"; then
    echo "$(date '+%T') BRAKE: deleting pod" >> watchdog_gptoss120.log
    /opt/homebrew/bin/runpodctl pod delete $POD >> watchdog_gptoss120.log 2>&1 || /opt/homebrew/bin/runpodctl remove pod $POD >> watchdog_gptoss120.log 2>&1
  fi
  sleep 60
done
