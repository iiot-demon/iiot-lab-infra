#!/usr/bin/env bash
# Debian rootful OT Docker is required for OVS namespace attachments.
set -Eeuo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
[[ $EUID -eq 0 ]] || { echo "Run with sudo, explicit IIOT_PKI_DIR and IIOT_DEVICES_REPO." >&2; exit 1; }
unset COMPOSE_PROJECT_NAME COMPOSE_PROFILES COMPOSE_FILE COMPOSE_ENV_FILES
export COMPOSE_DISABLE_ENV_FILE=1
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///var/run/docker.sock
export OT_OVS_BRIDGE=br-sim OT_OVS_TUNNEL=vxlan0 IIOT_S2_VLAN=1 OT_MTU=1446 OT_OVERLAY_MQTT_HOST=172.30.88.1 OT_MQTT_PORT=1883
compose=(docker compose --project-directory "$root/simulation" -f "$root/simulation/compose.yaml" -f "$root/simulation/compose.vxlan.yaml" -f "$root/simulation/compose.secure.yaml")
endpoints=(python3 "$root/ot/endpoints.py")
preflight() {
  : "${IIOT_PKI_DIR:?Set private infra bundle}" "${IIOT_DEVICES_REPO:?Set absolute devices checkout path}"
  [[ -f "$IIOT_DEVICES_REPO/simulation/modbus_tls.py" ]] || { echo "Devices checkout needs the PKI implementation." >&2; return 1; }
  python3 "$root/secure/check-pki.py" temperature-modbus level-modbus heater-modbus valve-modbus temperature-http level-http heater-http valve-http camera-http environment-http energy-http camera-mqtt environment-mqtt energy-mqtt process-controller plant-http management-http simulation-token
  systemctl is-active --quiet iiot-s2.service iiot-s2-links.service
  "${endpoints[@]}" preflight
  # Endpoint helper recognizes the existing project by name. Never recreate an
  # insecure container implicitly: require a deliberate down first.
  local id env
  for id in $(docker ps -aq --filter label=com.docker.compose.project=iiot-ot-simulation); do
    env="$(docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$id")"
    grep -qx 'IIOT_TLS_REQUIRED=1' <<<"$env" || { echo "Insecure OT containers exist; use their down playbook first." >&2; return 1; }
  done
  "${compose[@]}" config --quiet
}
case "${1:-}" in
  preflight) preflight ;;
  up)
    preflight
    docker build -t iiot-ot-pki:local "$IIOT_DEVICES_REPO/simulation"
    "${compose[@]}" up -d --no-build
    "${endpoints[@]}" attach
    "${endpoints[@]}" verify
    ;;
  verify) preflight; "${endpoints[@]}" verify; "${compose[@]}" ps ;;
  down)
    : "${IIOT_PKI_DIR:?Set bundle path}"
    # Refuse to stop a different profile.
    for id in $(docker ps -aq --filter label=com.docker.compose.project=iiot-ot-simulation); do
      docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$id" | grep -qx 'IIOT_TLS_REQUIRED=1' || { echo "Insecure containers present; refusing." >&2; exit 1; }
    done
    "${compose[@]}" down
    "${endpoints[@]}" detach
    ;;
  *) echo "Usage: sudo env IIOT_PKI_DIR=/absolute/path IIOT_DEVICES_REPO=/absolute/path bash secure/lifecycle.sh preflight|up|verify|down"; exit 2 ;;
esac
