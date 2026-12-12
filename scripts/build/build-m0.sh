#!/usr/bin/env bash
set -euo pipefail

if (( $# > 1 )); then
    printf 'Uso: bash %s [directorio-de-salida]\n' "$0" >&2
    exit 2
fi

repo_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
output_dir=${1:-"$repo_dir/../artifacts/engine"}

export DEVKITPRO=${DEVKITPRO:-/opt/devkitpro}
export DEVKITARM=${DEVKITARM:-"$DEVKITPRO/devkitARM"}
export PATH="$DEVKITPRO/tools/bin:$PATH"

"$DEVKITARM/bin/arm-none-eabi-gcc" --version
mkdir -p -- "$output_dir"
make --no-print-directory -C "$output_dir" -f "$repo_dir/platform/3ds/smoke/Makefile"
sha256sum -- "$output_dir/cvstodia-m0.3dsx"
