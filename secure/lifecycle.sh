#!/usr/bin/env bash
# The Debian Docker user owns apps; Ansible escalates only host network tasks.
set -Eeuo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
case "${1:-}" in
  preflight|up|verify|down)
    args=(-i localhost, -c local "$root/hardening/playbooks/containers-$1.yaml")
    if [[ $EUID -ne 0 && -t 0 ]]; then args+=(-K); fi
    exec ansible-playbook "${args[@]}"
    ;;
  *) echo "Use IIOT_PKI_DIR and IIOT_DEVICES_REPO with secure/lifecycle.sh preflight|up|verify|down" >&2; exit 2 ;;
esac
