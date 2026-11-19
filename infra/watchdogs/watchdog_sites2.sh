#!/bin/bash
# Laptop brake for the 6 CPU site pods of 2026-11-04 ($0.42/h total): delete all after 5 h (~$2.1). Polls every 60 s.
. infra/sites.sh
PODS="$site_b_reddit $site_b_shopping $site_b_shopping_admin $site_o_reddit $site_o_shopping $site_o_shopping_admin h4iqh9ldil53cp t1ytk5padz1zbd si0auy9ct5fu9s"
START=1793758233; MAXSEC=18000
while true; do
  EL=$(($(date +%s)-START)); echo "$(date '+%T') elapsed=${EL}s est=\$$(python3 -c "print(round($EL/3600*0.42,2))")" >> watchdog_sites2.log
  if [ $EL -ge $MAXSEC ]; then for p in $PODS; do /opt/homebrew/bin/runpodctl pod delete $p >> watchdog_sites2.log 2>&1; done; echo BRAKE >> watchdog_sites2.log; exit 0; fi
  sleep 60
done
