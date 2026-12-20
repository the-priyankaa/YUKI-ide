#!/usr/bin/env bash
# Benchmark Python vs Rust paths (where available). Stdlib-only.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$HERE/.."
cd "$ROOT"
echo "== Quick Open (Python fallback / current path) =="
PYTHONPATH=src python3 scripts/bench_quick_open.py
echo
echo "== Rust core smoke =="
PYTHONPATH=src python3 - <<'PY'
from stdedit.rustcore import get_rust_core
rc = get_rust_core()
if rc is None:
    print('rust_core=unavailable (fallback active)')
else:
    print('rust_core=', rc.path)
    print('abi=', rc.abi_version)
    print('smoke_add=', rc.smoke_add(2, 40))
PY
