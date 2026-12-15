#!/usr/bin/env bash
# Remote gateway lifecycle client. No automatic checkout, sync or network change.
set -euo pipefail
usage() {
  cat <<'HELP'
Usage: gateway-client.sh app|base|ovs verify|up|down
       gateway-client.sh app logs
       gateway-client.sh base|ovs down --confirm-network-down
GATEWAY_HOST (default 192.168.10.1), GATEWAY_USER (default yhwach),
GATEWAY_REPO (default iiot-lab-gateway, relative to remote home),
GATEWAY_ASK_BECOME_PASS (0/1).
For base up/down explicitly select the Pi Wi-Fi management IP.
HELP
}
layer="${1:-}"; action="${2:-}"; confirm="${3:-}"
case "$layer:$action" in
  app:up|app:down|app:verify|app:logs|base:up|base:down|base:verify|ovs:up|ovs:down|ovs:verify) ;;
  *) usage >&2; exit 2 ;;
esac
[[ "$#" -le 3 ]] || { usage >&2; exit 2; }
if [[ "$layer" != app && "$action" == down ]]; then
  [[ "$confirm" == --confirm-network-down ]] || { echo '[FAIL] Network teardown requires --confirm-network-down' >&2; exit 2; }
else
  [[ -z "$confirm" ]] || { usage >&2; exit 2; }
fi
if [[ "$layer" == base && "$action" != verify && -z "${GATEWAY_HOST:-}" ]]; then
  echo '[FAIL] Set GATEWAY_HOST to the Pi Wi-Fi management address (not OT eth0).' >&2; exit 2
fi
host="${GATEWAY_HOST:-192.168.10.1}"
user="${GATEWAY_USER:-yhwach}"
repo="${GATEWAY_REPO:-iiot-lab-gateway}"
ask="${GATEWAY_ASK_BECOME_PASS:-0}"
[[ "$host" =~ ^[A-Za-z0-9][A-Za-z0-9.-]*$ && "$user" =~ ^[A-Za-z_][A-Za-z0-9_-]*$ && "$repo" =~ ^[A-Za-z0-9_./-]+$ && "$ask" =~ ^[01]$ ]] || { echo '[FAIL] Invalid SSH configuration' >&2; exit 2; }
opts=(-o ConnectTimeout=10 -o StrictHostKeyChecking=yes)
if [[ -t 0 && -t 1 ]]; then opts+=(-t); else opts+=(-T); fi
if [[ "$ask" == 1 && ! -t 0 ]]; then echo '[FAIL] Interactive sudo requires a terminal' >&2; exit 2; fi
echo "[INFO] Gateway $user@$host: $layer $action (Pi-local execution)" >&2
remote="cd -- '$repo' && GATEWAY_ASK_BECOME_PASS=$ask bash ./lab.sh $layer $action"
if [[ -n "$confirm" ]]; then remote+=" $confirm"; fi
exec ssh "${opts[@]}" "$user@$host" "$remote"
