#!/bin/bash
# Laptop brake for the qwen14 GPU pod: delete at est. \$3.2 or 9000 s. Polls every 60 s.
POD=g6bxsf7atd8jn7; START=1793765865; CAP=3.2; MAXSEC=9000; RATE=0.59
while true; do
  NOW=$(date +%s); EL=$((NOW-START)); COST=$(python3 -c "print(round($EL/3600*$RATE,2))")
  echo "$(date '+%T') elapsed=${EL}s est=\$$COST" >> watchdog_qwen14.log
  if ! /opt/homebrew/bin/runpodctl pod list 2>/dev/null | grep -q "$POD"; then echo "pod gone; exit" >> watchdog_qwen14.log; exit 0; fi
  if [ $EL -ge $MAXSEC ] || python3 -c "import sys; sys.exit(0 if $COST>=$CAP else 1)"; then
    echo "$(date '+%T') BRAKE: deleting pod" >> watchdog_qwen14.log
    /opt/homebrew/bin/runpodctl pod delete $POD >> watchdog_qwen14.log 2>&1 || /opt/homebrew/bin/runpodctl remove pod $POD >> watchdog_qwen14.log 2>&1
  fi
  sleep 60
done
