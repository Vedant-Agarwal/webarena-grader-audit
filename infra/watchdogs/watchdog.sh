#!/bin/bash
# Laptop brake: delete pod when est. cost >= $5 or 3 h after rent. Polls every 60 s.
POD=nc8cfcm3pquunu; START=1793693638; CAP=5.0; MAXSEC=10800; RATE=0.07
while true; do
  NOW=$(date +%s); EL=$((NOW-START)); COST=$(python3 -c "print(round($EL/3600*$RATE,2))")
  echo "$(date '+%T') elapsed=${EL}s est=\$$COST" >> watchdog.log
  if ! /opt/homebrew/bin/runpodctl pod list 2>/dev/null | grep -q "$POD"; then echo "pod gone; exit" >> watchdog.log; exit 0; fi
  if [ $EL -ge $MAXSEC ] || python3 -c "import sys; sys.exit(0 if $COST>=$CAP else 1)"; then
    echo "$(date '+%T') BRAKE: deleting pod" >> watchdog.log
    /opt/homebrew/bin/runpodctl pod delete $POD >> watchdog.log 2>&1 || /opt/homebrew/bin/runpodctl remove pod $POD >> watchdog.log 2>&1
  fi
  sleep 60
done
