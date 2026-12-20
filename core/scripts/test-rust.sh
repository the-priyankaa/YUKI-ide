#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$HERE/.."
CRATE="$ROOT/src/yuki_rust"
CARGO="${CARGO:-cargo}"
if ! command -v "$CARGO" >/dev/null 2>&1; then
  echo "cargo not found; skipping Rust tests" >&2
  exit 0
fi
"$CARGO" test --manifest-path "$CRATE/Cargo.toml"
