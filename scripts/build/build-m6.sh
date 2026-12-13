#!/usr/bin/env bash
exec bash "$(dirname -- "${BASH_SOURCE[0]}")/build-homebrew.sh" m6 cvstodia-m6 "$@"
