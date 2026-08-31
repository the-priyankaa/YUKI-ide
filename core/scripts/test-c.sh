#!/usr/bin/env bash
# Builds and runs the native YUKI core unit tests.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$HERE/.."
CORE="$ROOT/src/yuki_core"
TESTS="$CORE/tests"
CC="${CC:-cc}"
CFLAGS="-Wall -Wextra -O2 -I$CORE"
fail=0

for t in test_piecetree test_core test_search test_undo; do
    echo "== C test: $t =="
    bin="/tmp/yuki_${t}"
    "$CC" $CFLAGS "$TESTS/$t.c" "$CORE/piecetree.c" "$CORE/mmap.c" "$CORE/undo.c" "$CORE/core.c" -o "$bin"
    if "$bin"; then
        :
    else
        echo "FAILED: $t"
        fail=1
    fi
done

exit $fail