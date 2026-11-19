#!/bin/bash
# Laptop brake for the mistral24 GPU pod: delete at est. $2.8. Polls every 60 s.
POD=9z7w8u6vg25pme; START=1793768463; CAP=2.8; MAXSEC=12000; RATE=1.79
while true; do
  NOW=$(date +%s); EL=$((NOW-START)); COST=$(python3 -c "print(round($EL/3600*$RATE,2))")
  echo "$(date '+%T') elapsed=${EL}s est=\$$COST" >> watchdog_mistral24.log
  if ! /opt/homebrew/bin/runpodctl pod list 2>/dev/null | grep -q "$POD"; then echo "pod gone; exit" >> watchdog_mistral24.log; exit 0; fi
  if [ $EL -ge $MAXSEC ] || python3 -c "import sys; sys.exit(0 if $COST>=$CAP else 1)"; then
    echo "$(date '+%T') BRAKE: deleting pod" >> watchdog_mistral24.log
    /opt/homebrew/bin/runpodctl pod delete $POD >> watchdog_mistral24.log 2>&1 || /opt/homebrew/bin/runpodctl remove pod $POD >> watchdog_mistral24.log 2>&1
  fi
  sleep 60
done
