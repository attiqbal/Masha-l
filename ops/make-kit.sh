#!/usr/bin/env bash
# Make an install kit for offline hubs, on a computer that is online. Run from the repo root:
#
#   ops/make-kit.sh OUT_DIR [--platform macos-arm64|linux-x86_64|linux-arm64] [--python 3.12]
#                   [--key district.pub]
#
# The kit holds VERSION, wheels/ (mashal and every package it needs, for the hub's platform and
# the hub's Python, 3.12 unless --python says otherwise), PYTHON and keys/. Copy OUT_DIR and ops/ to a USB stick, then on the hub:
#   sudo ops/install.sh --kit /Volumes/<stick>/kit
set -euo pipefail
out="${1:?usage: ops/make-kit.sh OUT_DIR [--platform P] [--key FILE]}"; shift
platform=macos-arm64
pyver=3.12
key=""
while [ $# -gt 0 ]; do
  case "$1" in
    --platform) platform="$2"; shift 2 ;;
    --key) key="$2"; shift 2 ;;
    --python) pyver="$2"; shift 2 ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
done
case "$platform" in
  macos-arm64)  tags=(--platform macosx_11_0_arm64 --platform macosx_12_0_arm64 --platform macosx_14_0_arm64 --platform macosx_10_12_universal2) ;;
  linux-x86_64) tags=(--platform manylinux_2_17_x86_64 --platform manylinux2014_x86_64) ;;
  linux-arm64)  tags=(--platform manylinux_2_17_aarch64 --platform manylinux2014_aarch64) ;;
  *) echo "unknown platform $platform" >&2; exit 2 ;;
esac
mkdir -p "$out/wheels" "$out/keys"
uv build --wheel --out-dir "$out/wheels"
uv export --no-dev --no-emit-project --no-hashes --format requirements-txt > "$out/requirements.txt"
uv run --with pip python -m pip download --quiet -r "$out/requirements.txt" -d "$out/wheels" \
  --only-binary=:all: --python-version "$pyver" "${tags[@]}"
python3 -c 'import mashal; print(mashal.__version__)' > "$out/VERSION" 2>/dev/null \
  || uv run python -c 'import mashal; print(mashal.__version__)' > "$out/VERSION"
echo "$pyver" > "$out/PYTHON"
if [ -n "$key" ]; then cp "$key" "$out/keys/"; fi
echo "Kit ready in $out ($(cat "$out/VERSION"), $platform). Add a Python .pkg in $out/python/ for Macs without Python 3.11+."
