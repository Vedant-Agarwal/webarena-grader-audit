#!/bin/bash
# Laptop brake for the 6 CPU site pods (~$0.49/h total): delete all after 8 h (~$3.4). Polls every 60 s.
. infra/sites.sh
PODS="$site_gptoss_reddit $site_gptoss_shopping $site_gptoss_shopping_admin $site_qwen_reddit $site_qwen_shopping $site_qwen_shopping_admin $site_oracle_reddit"
START=1793694148; MAXSEC=28800
while true; do
  EL=$(($(date +%s)-START)); echo "$(date '+%T') elapsed=${EL}s est=\$$(python3 -c "print(round($EL/3600*0.49,2))")" >> watchdog_sites.log
  if [ $EL -ge $MAXSEC ]; then for p in $PODS; do /opt/homebrew/bin/runpodctl pod delete $p >> watchdog_sites.log 2>&1; done; echo BRAKE >> watchdog_sites.log; exit 0; fi
  sleep 60
done
