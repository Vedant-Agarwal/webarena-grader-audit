#!/bin/bash
# After an agent's Reddit batch exits, run its Magento batch (same out dir; finished tasks are skipped).
cd "$(dirname "$0")/.."; a=$1; E=$2; M=$3
while pgrep -f "agent.py --agent $a .*hard_reddit" >/dev/null; do sleep 30; done
echo "$(date '+%T') reddit batch done for $a; starting magento" >> logs/chain_$a.log
.venv/bin/python -I harness/agent.py --agent $a --endpoint $E --model $M --ids data/hard_magento.json --out runs/$a --workers 5 >> logs/$a.magento.log 2>&1
echo "$(date '+%T') magento batch exited for $a" >> logs/chain_$a.log
