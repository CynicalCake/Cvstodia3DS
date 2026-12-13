#!/usr/bin/env bash
exec bash "$(dirname -- "${BASH_SOURCE[0]}")/build-homebrew.sh" m7 cvstodia-m7 "$@"
