#!/bin/bash
# Laptop brake for the Qwen3-32B judge pod: delete at est. $2.0 or 6600 s. Polls every 60 s.
POD=084we2p8ilhiev; START=1793761665; CAP=2.0; MAXSEC=6600; RATE=1.09
while true; do
  NOW=$(date +%s); EL=$((NOW-START)); COST=$(python3 -c "print(round($EL/3600*$RATE,2))")
  echo "$(date '+%T') elapsed=${EL}s est=\$$COST" >> watchdog_judge.log
  if ! /opt/homebrew/bin/runpodctl pod list 2>/dev/null | grep -q "$POD"; then echo "pod gone; exit" >> watchdog_judge.log; exit 0; fi
  if [ $EL -ge $MAXSEC ] || python3 -c "import sys; sys.exit(0 if $COST>=$CAP else 1)"; then
    echo "$(date '+%T') BRAKE: deleting pod" >> watchdog_judge.log
    /opt/homebrew/bin/runpodctl pod delete $POD >> watchdog_judge.log 2>&1 || /opt/homebrew/bin/runpodctl remove pod $POD >> watchdog_judge.log 2>&1
  fi
  sleep 60
done
