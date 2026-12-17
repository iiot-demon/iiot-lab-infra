#!/usr/bin/env bash
# Source this file from a trusted checkout.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${OT_ENV_FILE:-$ROOT/simulation/.env}"
compose() {
  docker compose --env-file "$ENV_FILE" -f "$ROOT/simulation/compose.yaml" \
    -f "$ROOT/simulation/compose.insecure.yaml" -f "$ROOT/simulation/compose.vxlan.yaml" "$@"
}
endpoint() {
  sudo env "OT_OVS_BRIDGE=${OT_OVS_BRIDGE:-br-sim}" \
    "OT_OVS_TUNNEL=${OT_OVS_TUNNEL:-vxlan0}" "OT_MTU=${OT_MTU:-1450}" \
    python3 "$ROOT/ot/endpoints.py" "$@"
}
