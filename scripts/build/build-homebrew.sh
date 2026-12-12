#!/usr/bin/env bash
set -euo pipefail

app_dir=$1
target=$2
shift 2

if (( $# > 1 )); then
    printf 'Uso: bash scripts/build/build-%s.sh [directorio-de-salida]\n' "${target#cvstodia-}" >&2
    exit 2
fi

repo_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
output_dir=${1:-"$repo_dir/../artifacts/engine"}

export DEVKITPRO=${DEVKITPRO:-/opt/devkitpro}
export DEVKITARM=${DEVKITARM:-"$DEVKITPRO/devkitARM"}
export PATH="$DEVKITPRO/tools/bin:$PATH"

"$DEVKITARM/bin/arm-none-eabi-gcc" --version
mkdir -p -- "$output_dir"
make --no-print-directory -C "$output_dir" -f "$repo_dir/platform/3ds/$app_dir/Makefile"
sha256sum -- "$output_dir/$target.3dsx"
