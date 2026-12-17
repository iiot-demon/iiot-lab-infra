#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
endpoint preflight
compose config --quiet
# Pin the tokenless device source until its GHCR image is published.
if ! docker image inspect iiot-ot-local:42c6f6b >/dev/null 2>&1; then
  docker build -t iiot-ot-local:42c6f6b "https://github.com/iiot-demon/iiot-lab-devices.git#42c6f6b71bb4698d3e0681e4da61cb564906bb30:simulation"
fi
compose up -d
endpoint attach
endpoint verify
