#!/usr/bin/env bash
set -Eeuo pipefail

# Download only the explicitly selected base artifacts and verify their pinned
# SHA-256 digests before making them available to downstream audit steps.
readonly ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
readonly MANIFEST="$ROOT/docs/dependencies/verified-source-artifacts.json"
readonly OUTPUT_DIR="${1:-$ROOT/.artifacts/verified}"
command -v curl >/dev/null 2>&1 || { echo "curl is required" >&2; exit 1; }
command -v sha256sum >/dev/null 2>&1 || { echo "sha256sum is required" >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "python3 is required" >&2; exit 1; }
[[ -f "$MANIFEST" ]] || { echo "Artifact manifest not found: $MANIFEST" >&2; exit 1; }

mkdir -p -- "$OUTPUT_DIR"
chmod 0755 "$OUTPUT_DIR"
tmpdir="$(mktemp -d)"
trap 'rm -rf -- "$tmpdir"' EXIT

python3 - "$MANIFEST" <<'PY' > "$tmpdir/artifacts.tsv"
import json
import re
import sys
from pathlib import Path
data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
artifacts = data.get("artifacts")
if not isinstance(artifacts, list) or len(artifacts) != 2:
    raise SystemExit("manifest must contain exactly the two selected artifacts")
seen = set()
for item in artifacts:
    name, url, digest = item.get("filename"), item.get("url"), item.get("sha256")
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9._+-]+", name):
        raise SystemExit("invalid artifact filename")
    if name in seen:
        raise SystemExit("duplicate artifact filename")
    seen.add(name)
    if not isinstance(url, str) or not url.startswith("https://"):
        raise SystemExit(f"{name}: HTTPS URL required")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise SystemExit(f"{name}: lowercase SHA-256 required")
    print(f"{name}\t{url}\t{digest}")
PY

while IFS=$'\t' read -r filename url expected_sha256; do
  [[ -n "$filename" && -n "$url" && "$expected_sha256" =~ ^[a-f0-9]{64}$ ]] || {
    echo "Invalid artifact manifest record" >&2
    exit 1
  }
  target="$tmpdir/$filename"
  echo "[verified-artifacts] downloading $filename"
  curl --fail --location --silent --show-error --proto '=https' --proto-redir '=https' \
    --output "$target" "$url"
  printf '%s  %s\n' "$expected_sha256" "$target" | sha256sum --check --status - || {
    echo "[verified-artifacts] SHA-256 mismatch: $filename" >&2
    exit 1
  }
  install -m 0644 -- "$target" "$OUTPUT_DIR/$filename"
  echo "[verified-artifacts] verified $filename"
done < "$tmpdir/artifacts.tsv"

echo "[verified-artifacts] all selected artifacts verified in $OUTPUT_DIR"
