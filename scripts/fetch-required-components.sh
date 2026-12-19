#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
  cat >&2 <<'USAGE'
Usage: scripts/fetch-required-components.sh <https-url> <expected-sha256> <vendor-filename>

Downloads one explicitly pinned artifact into vendor/ and verifies its SHA-256
before making it visible at the destination. Repeat the command for each artifact.
USAGE
  exit 2
}

[[ $# -eq 3 ]] || usage
COMPONENT_URL=$1
EXPECTED_HASH=${2,,}
OUTPUT_NAME=$3

if [[ ! "$COMPONENT_URL" =~ ^https:// ]]; then
  echo "ERROR: only HTTPS component URLs are accepted." >&2
  exit 2
fi

if [[ ! "$EXPECTED_HASH" =~ ^[a-f0-9]{64}$ ]]; then
  echo "ERROR: expected SHA-256 must be exactly 64 hexadecimal characters." >&2
  exit 2
fi

# Keep the destination directly inside vendor/ to prevent path traversal.
if [[ ! "$OUTPUT_NAME" =~ ^[A-Za-z0-9][A-Za-z0-9._+-]*$ || "$OUTPUT_NAME" == "." || "$OUTPUT_NAME" == ".." ]]; then
  echo "ERROR: output must be a simple filename (no paths) inside vendor/." >&2
  exit 2
fi

if [[ -L vendor ]]; then
  echo "ERROR: vendor/ must not be a symbolic link." >&2
  exit 2
fi
mkdir -p vendor

if command -v sha256sum >/dev/null 2>&1; then
  sha256_file() { sha256sum "$1" | awk '{print tolower($1)}'; }
elif command -v shasum >/dev/null 2>&1; then
  sha256_file() { shasum -a 256 "$1" | awk '{print tolower($1)}'; }
else
  echo "ERROR: sha256sum or shasum is required." >&2
  exit 127
fi

OUTPUT_FILE="vendor/$OUTPUT_NAME"
TEMP_FILE=$(mktemp "vendor/.${OUTPUT_NAME}.download.XXXXXX")
cleanup() { rm -f -- "$TEMP_FILE"; }
trap cleanup EXIT

printf 'Downloading %s...\n' "$COMPONENT_URL"
curl --fail --location --silent --show-error \
  --proto '=https' --proto-redir '=https' \
  --retry 3 --retry-delay 1 \
  --output "$TEMP_FILE" "$COMPONENT_URL"

printf 'Verifying SHA-256...\n'
ACTUAL_HASH=$(sha256_file "$TEMP_FILE")
if [[ "$ACTUAL_HASH" != "$EXPECTED_HASH" ]]; then
  echo "ERROR: SHA-256 mismatch; refusing to install artifact." >&2
  echo "Expected: $EXPECTED_HASH" >&2
  echo "Actual:   $ACTUAL_HASH" >&2
  exit 1
fi

mv -f -- "$TEMP_FILE" "$OUTPUT_FILE"
printf 'Verified component installed: %s\n' "$OUTPUT_FILE"
