#!/bin/bash
# Laptop brake for the llama70 GPU pod: delete at est. $3.0. Polls every 60 s.
POD=0vef7ll9dx7oep; START=1793768463; CAP=3.0; MAXSEC=12000; RATE=1.39
while true; do
  NOW=$(date +%s); EL=$((NOW-START)); COST=$(python3 -c "print(round($EL/3600*$RATE,2))")
  echo "$(date '+%T') elapsed=${EL}s est=\$$COST" >> watchdog_llama70.log
  if ! /opt/homebrew/bin/runpodctl pod list 2>/dev/null | grep -q "$POD"; then echo "pod gone; exit" >> watchdog_llama70.log; exit 0; fi
  if [ $EL -ge $MAXSEC ] || python3 -c "import sys; sys.exit(0 if $COST>=$CAP else 1)"; then
    echo "$(date '+%T') BRAKE: deleting pod" >> watchdog_llama70.log
    /opt/homebrew/bin/runpodctl pod delete $POD >> watchdog_llama70.log 2>&1 || /opt/homebrew/bin/runpodctl remove pod $POD >> watchdog_llama70.log 2>&1
  fi
  sleep 60
done
