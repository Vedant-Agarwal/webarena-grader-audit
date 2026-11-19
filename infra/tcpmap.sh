#!/bin/bash
# print ip:port of the public TCP mapping for container port 80 of a pod (RunPod GraphQL)
K=$(grep -i "apikey" ~/.runpod/config.toml | head -1 | sed -E "s/^[^=]*= *//; s/[\"']//g; s/ *\$//")
curl -s -m 20 -H "Content-Type: application/json" -H "Authorization: Bearer $K" https://api.runpod.io/graphql \
 -d "{\"query\":\"query { pod(input:{podId:\\\"$1\\\"}) { runtime { ports { ip isIpPublic privatePort publicPort type } } } }\"}" |
python3 -I -c "import sys,json
r=(json.load(sys.stdin)['data']['pod'] or {}).get('runtime') or {}
p=[x for x in r.get('ports') or [] if x['privatePort']==80 and x['type']=='tcp' and x['isIpPublic']]
print(f\"{p[0]['ip']}:{p[0]['publicPort']}\" if p else '')"
