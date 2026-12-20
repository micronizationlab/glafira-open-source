#!/usr/bin/env bash
set -Eeuo pipefail

# Install the pinned system runtimes on Ubuntu 24.04 (Noble) amd64.
# APT verifies Ubuntu and PGDG package metadata/packages with repository GPG
# signatures. Exact package versions are selected below; no unsigned APT source
# or globally trusted third-party key is introduced.
#
# OpenTelemetry Collector is distributed as an upstream DEB. Its official
# versioned release checksum manifest is checked before the package is passed
# to APT. The manifest is fetched from the same release; this detects transfer
# corruption but is not an independent publisher signature.

readonly PODMAN_VERSION="4.9.3+ds1-1ubuntu0.2"
readonly POSTGRESQL_MAJOR="16"
readonly PGDG_KEY_URL="https://www.postgresql.org/media/keys/ACCC4CF8.asc"
readonly PGDG_KEY_FINGERPRINT="B97B0AFCAA1A47F044F244A07FCC7D46ACCC4CF8"
readonly OTEL_VERSION="0.105.0"
readonly OTEL_DEB="otelcol_${OTEL_VERSION}_linux_amd64.deb"
readonly OTEL_DEB_URL="https://github.com/open-telemetry/opentelemetry-collector-releases/releases/download/v0.105.0/otelcol_0.105.0_linux_amd64.deb"
readonly OTEL_SHA256="d47b0ab0a253f209d3db7604dd4d4f50ed2ff0eb01c568f86252bd6b892fa992"
readonly OTEL_RELEASE_URL="https://github.com/open-telemetry/opentelemetry-collector-releases/releases/download/v${OTEL_VERSION}"

log() { printf '[runtime-setup] %s\n' "$*"; }
die() { printf '[runtime-setup] ERROR: %s\n' "$*" >&2; exit 1; }

if [[ "${EUID}" -ne 0 ]]; then
  if ! command -v sudo >/dev/null 2>&1; then
    die "Run as root or install sudo."
  fi
  exec sudo -- "$0" "$@"
fi

[[ -r /etc/os-release ]] || die "/etc/os-release is unavailable."
# shellcheck disable=SC1091
. /etc/os-release
[[ "${ID:-}" == "ubuntu" && "${VERSION_ID:-}" == "24.04" && "${VERSION_CODENAME:-}" == "noble" ]] ||
  die "This installer supports Ubuntu 24.04 (Noble) only."
[[ "$(dpkg --print-architecture)" == "amd64" ]] ||
  die "This installer supports amd64 only."

export DEBIAN_FRONTEND=noninteractive
log "Installing prerequisites."
apt-get update
apt-get install -y --no-install-recommends ca-certificates curl gnupg

# Configure PGDG with a dedicated keyring and verify its full published
# fingerprint before allowing it to authenticate repository metadata.
log "Configuring the official PostgreSQL PGDG repository."
install -d -m 0755 /etc/apt/keyrings
pgdg_key_tmp="$(mktemp)"
pgdg_gnupg_home="$(mktemp -d)"
trap 'rm -f -- "${pgdg_key_tmp:-}"; rm -rf -- "${pgdg_gnupg_home:-}"' EXIT
chmod 0700 "$pgdg_gnupg_home"
curl --fail --location --silent --show-error --proto '=https' --proto-redir '=https' \
  --output "$pgdg_key_tmp" "$PGDG_KEY_URL"

# Import into an isolated keyring, require exactly one primary key, and export
# only the verified fingerprint. This prevents an appended unverified key from
# being trusted by APT through the Signed-By keyring.
gpg --homedir "$pgdg_gnupg_home" --batch --import "$pgdg_key_tmp" >/dev/null 2>&1 ||
  die "Unable to import the downloaded PGDG signing key."
primary_key_data="$(gpg --homedir "$pgdg_gnupg_home" --batch --with-colons --list-keys)"
primary_key_count="$(printf '%s\\n' "$primary_key_data" | awk -F: '$1 == "pub" { count++ } END { print count+0 }')"
actual_fingerprint="$(printf '%s\\n' "$primary_key_data" |
  awk -F: '$1 == "pub" { want_fpr=1; next } want_fpr && $1 == "fpr" { print toupper($10); want_fpr=0 }')"
[[ "$primary_key_count" == "1" && "$actual_fingerprint" == "$PGDG_KEY_FINGERPRINT" ]] ||
  die "PGDG key file must contain exactly the expected primary key; refusing to trust it."
gpg --homedir "$pgdg_gnupg_home" --batch --export "$PGDG_KEY_FINGERPRINT" \
  > /etc/apt/keyrings/pgdg.gpg
[[ -s /etc/apt/keyrings/pgdg.gpg ]] || die "Failed to export the verified PGDG signing key."
chmod 0644 /etc/apt/keyrings/pgdg.gpg
rm -f -- "$pgdg_key_tmp"
rm -rf -- "$pgdg_gnupg_home"
trap - EXIT

cat > /etc/apt/sources.list.d/pgdg.sources <<'PGDG'
Types: deb
URIs: https://apt.postgresql.org/pub/repos/apt
Suites: noble-pgdg
Architectures: amd64
Components: main
Signed-By: /etc/apt/keyrings/pgdg.gpg
PGDG

log "Refreshing signed Ubuntu and PGDG package indexes."
apt-get update

# Resolve the newest published PostgreSQL 16 PGDG build for Noble, then install
# that exact version (not a wildcard that APT might interpret ambiguously).
postgresql_version="$(
  apt-cache madison "postgresql-${POSTGRESQL_MAJOR}" |
    awk -F'|' '{ gsub(/^[ \t]+|[ \t]+$/, "", $2); if ($2 ~ /^16\.[0-9]+-1\.pgdg24\.04\+1$/) print $2 }' |
    sort -Vu | tail -n 1
)"
[[ -n "$postgresql_version" ]] ||
  die "No signed PostgreSQL 16 PGDG package matching the Noble version policy is available."
log "Installing PostgreSQL ${postgresql_version}."
apt-get install -y --no-install-recommends "postgresql-${POSTGRESQL_MAJOR}=${postgresql_version}"

# Require the exact Ubuntu package version requested; fail closed if the
# configured Noble repositories no longer publish it.
podman_available="$(apt-cache madison podman | awk -F'|' '{ gsub(/^[ \t]+|[ \t]+$/, "", $2); print $2 }')"
printf '%s\n' "$podman_available" | grep -Fxq "$PODMAN_VERSION" ||
  die "Pinned Podman version ${PODMAN_VERSION} is not available from the configured signed Ubuntu repositories."
log "Installing Podman ${PODMAN_VERSION}."
apt-get install -y --no-install-recommends "podman=${PODMAN_VERSION}"

# Fetch the upstream DEB and its release checksum manifest into a private
# temporary directory. Never install until the checksum format and digest pass.
log "Downloading and verifying OpenTelemetry Collector ${OTEL_VERSION}."
tmpdir="$(mktemp -d)"
cleanup() { rm -rf -- "$tmpdir"; }
trap cleanup EXIT
curl --fail --location --silent --show-error --proto '=https' --proto-redir '=https' \
  --output "$tmpdir/$OTEL_DEB" "$OTEL_DEB_URL"
curl --fail --location --silent --show-error --proto '=https' --proto-redir '=https' \
  --output "$tmpdir/checksums.txt" "$OTEL_RELEASE_URL/opentelemetry-collector-releases_otelcol_checksums.txt"

# The v0.105.0 release publishes a distribution-wide checksums manifest rather
# than a per-DEB .sha256 sidecar. Select only the exact amd64 DEB entry.
checksum="$(awk -v name="$OTEL_DEB" '$2 == name { print $1 }' "$tmpdir/checksums.txt")"
[[ "$checksum" =~ ^[A-Fa-f0-9]{64}$ ]] ||
  die "The official Collector checksums manifest has no valid digest for $OTEL_DEB."
[[ "${checksum,,}" == "$OTEL_SHA256" ]] ||
  die "The official Collector manifest digest differs from the pinned SHA-256; refusing installation."
printf '%s  %s\n' "$OTEL_SHA256" "$tmpdir/$OTEL_DEB" | sha256sum --check --status - ||
  die "OpenTelemetry Collector SHA-256 verification failed; package will not be installed."

log "Installing the verified OpenTelemetry Collector DEB."
apt-get install -y --no-install-recommends "$tmpdir/$OTEL_DEB"

log "PostgreSQL, Podman, and OpenTelemetry Collector installation completed."
