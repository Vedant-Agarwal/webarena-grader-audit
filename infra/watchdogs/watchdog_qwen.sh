#!/bin/bash
# Laptop brake for qwen: delete pod at est. $7.0 or 14900 s. Polls every 60 s.
POD=mx107c40vpjy71; START=1793694097; CAP=7.0; MAXSEC=14900; RATE=1.69
while true; do
  NOW=$(date +%s); EL=$((NOW-START)); COST=$(python3 -c "print(round($EL/3600*$RATE,2))")
  echo "$(date '+%T') elapsed=${EL}s est=\$$COST" >> watchdog_qwen.log
  if ! /opt/homebrew/bin/runpodctl pod list 2>/dev/null | grep -q "$POD"; then echo "pod gone; exit" >> watchdog_qwen.log; exit 0; fi
  if [ $EL -ge $MAXSEC ] || python3 -c "import sys; sys.exit(0 if $COST>=$CAP else 1)"; then
    echo "$(date '+%T') BRAKE: deleting pod" >> watchdog_qwen.log
    /opt/homebrew/bin/runpodctl pod delete $POD >> watchdog_qwen.log 2>&1 || /opt/homebrew/bin/runpodctl remove pod $POD >> watchdog_qwen.log 2>&1
  fi
  sleep 60
done
