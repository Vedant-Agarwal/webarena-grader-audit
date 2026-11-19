#!/bin/bash
# Laptop brake for gptoss: delete pod at est. $7.0 or 21100 s. Polls every 60 s.
POD=zvqyxgagccawv6; START=1793694097; CAP=7.0; MAXSEC=21100; RATE=1.19
while true; do
  NOW=$(date +%s); EL=$((NOW-START)); COST=$(python3 -c "print(round($EL/3600*$RATE,2))")
  echo "$(date '+%T') elapsed=${EL}s est=\$$COST" >> watchdog_gptoss.log
  if ! /opt/homebrew/bin/runpodctl pod list 2>/dev/null | grep -q "$POD"; then echo "pod gone; exit" >> watchdog_gptoss.log; exit 0; fi
  if [ $EL -ge $MAXSEC ] || python3 -c "import sys; sys.exit(0 if $COST>=$CAP else 1)"; then
    echo "$(date '+%T') BRAKE: deleting pod" >> watchdog_gptoss.log
    /opt/homebrew/bin/runpodctl pod delete $POD >> watchdog_gptoss.log 2>&1 || /opt/homebrew/bin/runpodctl remove pod $POD >> watchdog_gptoss.log 2>&1
  fi
  sleep 60
done
