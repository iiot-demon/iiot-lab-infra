#!/usr/bin/env bash
# Orchestrates Debian OT simulation and explicitly requested Pi-local lifecycle actions.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INVENTORY="${ANSIBLE_INVENTORY:-$ROOT/ansible/inventory.ini}"

usage() {
  cat <<'HELP'
Usage:
  ./lab.sh validate
  ./lab.sh preflight
  ./lab.sh deploy insecure
  ./lab.sh verify insecure
  ./lab.sh down
  ./lab.sh networking up|verify|down insecure
  ./lab.sh networking down insecure --confirm-network-down
  ./lab.sh gateway app|base|ovs verify|up|down
  ./lab.sh gateway base down --confirm-network-down

Set ANSIBLE_INVENTORY to override the local inventory path.
Copy ansible/inventory.example.ini to ansible/inventory.ini and edit it first.
Networking up installs OVS and lab firewall utilities; no VM/NIC provisioning.
HELP
}

run_playbook() {
  command -v ansible-playbook >/dev/null || { echo 'Install Ansible on the controller first.' >&2; exit 1; }
  [[ -f "$INVENTORY" ]] || { echo "Missing inventory: $INVENTORY" >&2; exit 1; }
  ansible-playbook -i "$INVENTORY" "$ROOT/ansible/playbooks/$1.yml" "${@:2}"
}

scenario_guard() {
  case "${1:-}" in
    insecure) ;;
    secure)
      echo 'Scenario 2 is not deployable: secure Pi/DMZ/VLAN enforcement has not yet been implemented. See scenarios/secure.yml.' >&2
      exit 2 ;;
    *) usage >&2; exit 2 ;;
  esac
}

cmd="${1:-}"
case "$cmd" in
  networking)
    shift
    action="${1:-}"; shift || { usage >&2; exit 2; }
    scenario_guard "${1:-}"; shift
    case "$action" in
      up|verify) run_playbook "networking-$action" "$@" ;;
      down)
        [[ "${1:-}" == --confirm-network-down ]] || { echo '[FAIL] Network teardown requires --confirm-network-down' >&2; exit 2; }
        shift
        run_playbook networking-down -e iiot_confirm_network_down=true "$@" ;;
      *) usage >&2; exit 2 ;;
    esac ;;
  gateway) shift; exec bash "$ROOT/scripts/gateway-client.sh" "$@" ;;
  validate)
    bash -n "$ROOT/lab.sh"
    bash -n "$ROOT/scripts/gateway-client.sh"
    python3 -m unittest discover -s "$ROOT/tests" -p 'test_*.py' -v
    if command -v docker >/dev/null && docker compose version >/dev/null 2>&1; then
      docker compose --env-file "$ROOT/simulation/.env.example" -f "$ROOT/simulation/compose.yaml" -f "$ROOT/simulation/compose.insecure.yaml" config --quiet
    else
      echo 'Docker Compose not found locally; remote Compose syntax must be verified by Ansible deploy.'
    fi ;;
  preflight) shift; run_playbook preflight "$@" ;;
  deploy) shift; scenario_guard "${1:-}"; shift; run_playbook deploy "$@" ;;
  verify) shift; scenario_guard "${1:-}"; shift; run_playbook verify "$@" ;;
  down) shift; run_playbook down "$@" ;;
  -h|--help|help|'') usage ;;
  *) usage >&2; exit 2 ;;
esac
