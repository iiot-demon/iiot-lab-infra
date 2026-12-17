#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
[[ $# -eq 1 ]] || { echo "Usage: $0 SERVICE" >&2; exit 2; }
endpoint verify "$1"
