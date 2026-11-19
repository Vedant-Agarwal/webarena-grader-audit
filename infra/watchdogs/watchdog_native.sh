#!/bin/bash
# Laptop brake for the native-check Reddit pod (~$0.07/h): delete after 90 min.
cd "$(dirname "$0")"; P=jb4fij83kvk277; START=$(date +%s)
while true; do
  [ $(($(date +%s)-START)) -ge 5400 ] && { /opt/homebrew/bin/runpodctl pod delete $P >> watchdog_native.log 2>&1; echo BRAKE >> watchdog_native.log; exit 0; }
  sleep 60
done
