#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 || -z $1 ]]; then
  printf '%s\n' 'Usage: scripts/build-docs.sh OUTDIR' >&2
  exit 2
fi
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
exec python3 -B "$repo/tools/site/build_site.py" --site-dir "$1"
