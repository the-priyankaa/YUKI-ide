#!/usr/bin/env bash
#
# install.sh — install YUKI (standalone binary when available; source fallback).
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/the-priyankaa/YUKI-ide/main/install.sh | bash
#
set -euo pipefail

REPO_URL="https://github.com/the-priyankaa/YUKI-ide.git"
REPO_DIR="YUKI-ide"
REPO_SLUG="the-priyankaa/YUKI-ide"
BIN_NAME="yuki"
INSTALL_DIR="${YUKI_INSTALL_DIR:-$HOME/.local/bin}"

info()  { printf '\033[1;34m[info]\033[0m %s\n' "$1"; }
warn()  { printf '\033[1;33m[warn]\033[0m %s\n' "$1"; }
error() { printf '\033[1;31m[error]\033[0m %s\n' "$1" >&2; }

detect_platform() {
  os="$(uname -s)"
  arch="$(uname -m)"
  case "$os" in
    Linux*) os="linux" ;;
    Darwin*) os="macos" ;;
    CYGWIN*|MINGW*|MSYS*)
      error "Native Windows shell not supported. Use WSL or PowerShell installer."
      exit 1 ;;
    *) error "Unsupported OS: $os"; exit 1 ;;
  esac
  case "$arch" in
    x86_64|amd64) arch="x86_64" ;;
    arm64|aarch64) arch="arm64" ;;
    *) error "Unsupported architecture: $arch"; exit 1 ;;
  esac
  printf '%s %s\n' "$os" "$arch"
}

sha256_check() {
  file="$1" expected="$2"
  if command -v sha256sum >/dev/null 2>&1; then
    echo "$expected  $file" | sha256sum -c - >/dev/null
  elif command -v shasum >/dev/null 2>&1; then
    echo "$expected  $file" | shasum -a 256 -c - >/dev/null
  else
    warn "No sha256 tool found; skipping checksum verification."
  fi
}

install_binary_release() {
  # Best-effort: use latest release asset named yuki-<os>-<arch>[.tar.gz]
  if ! command -v curl >/dev/null 2>&1 && ! command -v wget >/dev/null 2>&1; then
    return 1
  fi
  read -r os arch <<EOF
$(detect_platform)
EOF
  api="https://api.github.com/repos/${REPO_SLUG}/releases/latest"
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' RETURN
  if command -v curl >/dev/null 2>&1; then
    fetch() { curl -fsSL "$1" -o "$2"; }
    fetch_text() { curl -fsSL "$1"; }
  else
    fetch() { wget -qO "$2" "$1"; }
    fetch_text() { wget -qO- "$1"; }
  fi
  json=""
  json="$(fetch_text "$api" 2>/dev/null || true)"
  [ -n "$json" ] || return 1
  asset="$(printf '%s' "$json" | grep -oE "https://[^\"]*${BIN_NAME}-${os}-${arch}([^\"]*)" | head -n1 || true)"
  sums="$(printf '%s' "$json" | grep -oE 'https://[^\"]*SHA256SUMS([^\"]*)?' | head -n1 || true)"
  [ -n "$asset" ] || return 1
  info "Found release asset: $asset"
  mkdir -p "$INSTALL_DIR"
  file="$tmp/$(basename "$asset")"
  fetch "$asset" "$file" || return 1
  if [ -n "$sums" ]; then
    fetch "$sums" "$tmp/SHA256SUMS" || true
    if [ -f "$tmp/SHA256SUMS" ]; then
      expected="$(grep " $(basename "$asset")$" "$tmp/SHA256SUMS" | awk '{print $1}' | head -n1 || true)"
      if [ -n "$expected" ]; then
        info "Verifying SHA256..."
        sha256_check "$file" "$expected"
      fi
    fi
  fi
  case "$file" in
    *.tar.gz|*.tgz)
      tar -xzf "$file" -C "$tmp"
      bin="$(find "$tmp" -type f \( -name "$BIN_NAME" -o -name "${BIN_NAME}-${os}-${arch}" \) | head -n1)"
      ;;
    *.zip)
      command -v unzip >/dev/null 2>&1 || return 1
      unzip -q "$file" -d "$tmp"
      bin="$(find "$tmp" -type f \( -name "$BIN_NAME" -o -name "${BIN_NAME}-${os}-${arch}" \) | head -n1)"
      ;;
    *)
      bin="$file"
      ;;
  esac
  [ -n "${bin:-}" ] && [ -f "$bin" ] || return 1
  chmod +x "$bin"
  mv "$bin" "$INSTALL_DIR/$BIN_NAME"
  info "Installed $INSTALL_DIR/$BIN_NAME"
  return 0
}

install_from_source() {
  if ! command -v git >/dev/null 2>&1; then
    error "git is not installed. Please install git and re-run."
    exit 1
  fi
  if ! command -v make >/dev/null 2>&1; then
    error "make is not installed. Please install make and re-run."
    exit 1
  fi
  if [ -d "$REPO_DIR" ]; then
    info "Directory '$REPO_DIR' already exists, skipping clone."
  else
    info "Cloning $REPO_URL ..."
    git clone "$REPO_URL" "$REPO_DIR"
  fi
  info "Running source install (make install) ..."
  (cd "$REPO_DIR/core" && make install)
}

main() {
  detect_platform >/dev/null
  info "Installing YUKI..."
  if install_binary_release; then
    :
  else
    warn "No compatible release binary found; falling back to source install."
    install_from_source
  fi
  info "Done. Ensure install dir is on PATH:"
  echo "  export PATH=\"$INSTALL_DIR:\$PATH\""
  echo "Launch: yuki"
}

main "$@"
