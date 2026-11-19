#!/bin/bash
# Laptop brake for the 15 CPU site pods of round 4 (~\$1.05/h total): delete all after 3.5 h (~\$3.7). Polls every 60 s.
. infra/sites.sh
PODS="$(for a in qwen14 llama70 mistral24 ernie gptoss120med; do for s in reddit shopping shopping_admin; do v=site_${a}_${s}; echo -n "${!v} "; done; done)"
START=1793765865; MAXSEC=12600
while true; do
  EL=$(($(date +%s)-START)); echo "$(date '+%T') elapsed=${EL}s" >> watchdog_sites4.log
  if [ $EL -ge $MAXSEC ]; then for p in $PODS; do /opt/homebrew/bin/runpodctl pod delete $p >> watchdog_sites4.log 2>&1; done; echo BRAKE >> watchdog_sites4.log; exit 0; fi
  sleep 60
done
