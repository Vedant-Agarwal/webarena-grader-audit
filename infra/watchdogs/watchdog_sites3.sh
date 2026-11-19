#!/bin/bash
# Laptop brake for the 6 CPU site pods of round 3 ($0.42/h total): delete all after 4 h (~$1.7). Polls every 60 s.
. infra/sites.sh
PODS="$site_qwenmoe_reddit $site_qwenmoe_shopping $site_qwenmoe_shopping_admin $site_qwenthink_reddit $site_qwenthink_shopping $site_qwenthink_shopping_admin"
START=1793764212; MAXSEC=14400
while true; do
  EL=$(($(date +%s)-START)); echo "$(date '+%T') elapsed=${EL}s" >> watchdog_sites3.log
  if [ $EL -ge $MAXSEC ]; then for p in $PODS; do /opt/homebrew/bin/runpodctl pod delete $p >> watchdog_sites3.log 2>&1; done; echo BRAKE >> watchdog_sites3.log; exit 0; fi
  sleep 60
done
