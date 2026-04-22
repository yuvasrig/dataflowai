#!/usr/bin/env bash
set -euo pipefail

API_URL="${API_URL:-http://localhost:8000}"

echo "Health"
curl -sS "${API_URL}/health"
echo

echo "Trigger workflow"
TRIGGER_RESPONSE="$(curl -sS -X POST "${API_URL}/workflows/trigger" \
  -H 'Content-Type: application/json' \
  -d '{"table_name":"loan_applications","from_snapshot":"v2","to_snapshot":"v3"}')"
echo "${TRIGGER_RESPONSE}"
WORKFLOW_ID="$(python -c 'import json,sys; print(json.load(sys.stdin)["workflow_id"])' <<< "${TRIGGER_RESPONSE}")"

echo "Poll workflow"
for _ in $(seq 1 30); do
  STATUS_RESPONSE="$(curl -sS "${API_URL}/workflows/${WORKFLOW_ID}")"
  echo "${STATUS_RESPONSE}"
  STATUS="$(python -c 'import json,sys; print(json.load(sys.stdin)["final_status"])' <<< "${STATUS_RESPONSE}")"
  if [[ "${STATUS}" == "proposed" || "${STATUS}" == "escalated" || "${STATUS}" == "failed" || "${STATUS}" == "skipped" ]]; then
    break
  fi
  sleep 2
done

echo "Audit trail"
curl -sS "${API_URL}/workflows/${WORKFLOW_ID}/audit"
echo

echo "Proposal"
curl -sS "${API_URL}/workflows/${WORKFLOW_ID}/proposal"
echo

