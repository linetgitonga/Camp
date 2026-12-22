#!/usr/bin/env bash
# Smoke test: healthz, login, contacts list through the running stack.
set -euo pipefail
BASE="${BASE:-http://localhost:80}"
echo "== /healthz =="
curl -fsS "$BASE/healthz" | head -c 300; echo
echo "== login =="
TOKEN=$(curl -fsS -X POST "$BASE/api/auth/login/" \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@demo.test","password":"demo1234"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['access'])")
echo "login ok"
echo "== contacts =="
curl -fsS "$BASE/api/contacts/" -H "Authorization: Bearer $TOKEN" | head -c 300; echo
echo "SMOKE OK"
