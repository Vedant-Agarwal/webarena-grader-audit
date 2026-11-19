#!/bin/bash
# Laptop brake for the gpt-oss-120b judge pod: delete at est. $1.5. Polls every 60 s.
POD=3sc1a3hbz3bbrl; START=1793774447; CAP=1.5; MAXSEC=5400; RATE=1.79
while true; do
  NOW=$(date +%s); EL=$((NOW-START)); COST=$(python3 -c "print(round($EL/3600*$RATE,2))")
  echo "$(date '+%T') elapsed=${EL}s est=\$$COST" >> watchdog_judge120.log
  if ! /opt/homebrew/bin/runpodctl pod list 2>/dev/null | grep -q "$POD"; then echo "pod gone; exit" >> watchdog_judge120.log; exit 0; fi
  if [ $EL -ge $MAXSEC ] || python3 -c "import sys; sys.exit(0 if $COST>=$CAP else 1)"; then
    echo "$(date '+%T') BRAKE: deleting pod" >> watchdog_judge120.log
    /opt/homebrew/bin/runpodctl pod delete $POD >> watchdog_judge120.log 2>&1 || /opt/homebrew/bin/runpodctl remove pod $POD >> watchdog_judge120.log 2>&1
  fi
  sleep 60
done
