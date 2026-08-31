#!/usr/bin/env bash
# Builds the native YUKI core (libyuki.so) from the C sources in
# src/yuki_core. Output is placed in src/yuki_core/ (gitignored).
# Uses the system 'cc' (GCC/Clang). No third-party dependencies.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CORE="$HERE/../src/yuki_core"
CC="${CC:-cc}"
CFLAGS="-shared -fPIC -O2 -Wall -Wextra -I$CORE"

mkdir -p "$CORE"
"$CC" $CFLAGS \
    "$CORE/piecetree.c" \
    "$CORE/mmap.c" \
    "$CORE/undo.c" \
    "$CORE/core.c" \
    -o "$CORE/libyuki.so"

echo "built $CORE/libyuki.so"