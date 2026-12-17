#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
endpoint preflight
compose config --quiet
compose up -d
endpoint attach
endpoint verify
