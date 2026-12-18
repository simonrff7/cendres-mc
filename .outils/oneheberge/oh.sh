#!/bin/bash
# Appelle un outil de l'API OneHeberge (MCP en JSON-RPC). La clé vient de $ONEHEBERGE_API_KEY (jamais écrite ici).
# Usage : oh.sh <outil> '<arguments JSON sans "server">'      ex. oh.sh send_command '{"command":"list"}'
#         oh.sh write_file_from <chemin-serveur> <fichier-local>   (le contenu ne passe que par curl)
SRV=9ead2dd0
call() {
  curl -s -m 120 -X POST https://mcp.oneheberge.fr/mcp -H "Authorization: Bearer $ONEHEBERGE_API_KEY" \
    -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" --data-binary @- | python3 -c '
import json,sys
raw=sys.stdin.read()
for line in raw.splitlines():
    if line.startswith("data:"): raw=line[5:]
try:
    d=json.loads(raw)
except Exception:
    print(raw[:2000]); sys.exit(1)
if "error" in d: print("ERREUR", d["error"]); sys.exit(1)
for c in d.get("result",{}).get("content",[]):
    print(c.get("text",""))
if d.get("result",{}).get("isError"): sys.exit(1)'
}
if [ "$1" = "write_file_from" ]; then
  python3 - "$2" "$3" <<'P' | call
import json,sys
print(json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"write_file","arguments":{"server":"9ead2dd0","file":sys.argv[1],"content":open(sys.argv[2],encoding="utf-8").read()}}}))
P
else
  python3 - "$1" "${2:-{\}}" <<'P' | call
import json,sys
a=json.loads(sys.argv[2]); a["server"]="9ead2dd0"
print(json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":sys.argv[1],"arguments":a}}))
P
fi
