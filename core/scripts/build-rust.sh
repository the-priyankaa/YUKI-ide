#!/usr/bin/env bash
# Build YUKI Rust acceleration cdylib (no external crates).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$HERE/.."
CRATE="$ROOT/src/yuki_rust"
OUT="$ROOT/src/yuki_core"
CARGO="${CARGO:-cargo}"
if ! command -v "$CARGO" >/dev/null 2>&1; then
  echo "cargo not found; skipping Rust build (Python fallback remains active)" >&2
  exit 0
fi
"$CARGO" build --release --manifest-path "$CRATE/Cargo.toml"
mkdir -p "$OUT"
uname_s="$(uname -s)"
case "$uname_s" in
  Darwin) lib=libyuki_rust.dylib ;;
  MINGW*|MSYS*|CYGWIN*|Windows_NT) lib=yuki_rust.dll ;;
  *) lib=libyuki_rust.so ;;
esac
src="$CRATE/target/release/$lib"
if [ ! -f "$src" ]; then
  echo "built artifact not found: $src" >&2
  exit 1
fi
cp "$src" "$OUT/$lib"
echo "built $OUT/$lib"
