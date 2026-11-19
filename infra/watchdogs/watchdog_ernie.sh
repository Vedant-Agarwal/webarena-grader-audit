#!/bin/bash
# Laptop brake for the ernie GPU pod: delete at est. $2.5. Polls every 60 s.
POD=90rlv1m89ciys6; START=1793768463; CAP=2.5; MAXSEC=12000; RATE=1.79
while true; do
  NOW=$(date +%s); EL=$((NOW-START)); COST=$(python3 -c "print(round($EL/3600*$RATE,2))")
  echo "$(date '+%T') elapsed=${EL}s est=\$$COST" >> watchdog_ernie.log
  if ! /opt/homebrew/bin/runpodctl pod list 2>/dev/null | grep -q "$POD"; then echo "pod gone; exit" >> watchdog_ernie.log; exit 0; fi
  if [ $EL -ge $MAXSEC ] || python3 -c "import sys; sys.exit(0 if $COST>=$CAP else 1)"; then
    echo "$(date '+%T') BRAKE: deleting pod" >> watchdog_ernie.log
    /opt/homebrew/bin/runpodctl pod delete $POD >> watchdog_ernie.log 2>&1 || /opt/homebrew/bin/runpodctl remove pod $POD >> watchdog_ernie.log 2>&1
  fi
  sleep 60
done
