#!/usr/bin/env bash
exec bash "$(dirname -- "${BASH_SOURCE[0]}")/build-homebrew.sh" m2 cvstodia-m2 "$@"
