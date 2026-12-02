#!/usr/bin/env bash
# Copy one immutable Git release to the development EC2 host and activate it.
set -Eeuo pipefail

readonly SHA="${1:-${GITHUB_SHA:-}}"
readonly HOST="${EC2_HOST:-}"
readonly USER="${EC2_USER:-}"
readonly PRIVATE_KEY="${EC2_SSH_KEY:-}"

if [[ ! $SHA =~ ^[a-f0-9]{40}$ ]]; then
  echo "deployment requires a full 40-character commit SHA" >&2
  exit 2
fi
if [[ ! $HOST =~ ^[A-Za-z0-9.-]+$ || ! $USER =~ ^[A-Za-z_][A-Za-z0-9_-]*$ ]]; then
  echo "EC2_HOST or EC2_USER is missing or invalid" >&2
  exit 2
fi
if [[ $PRIVATE_KEY != *"BEGIN"* || $PRIVATE_KEY != *"PRIVATE KEY"* ]]; then
  echo "EC2_SSH_KEY is missing or does not look like an SSH private key" >&2
  exit 2
fi

readonly ARCHIVE="jarvis-${SHA}.tar.gz"
readonly CHECKSUM="${ARCHIVE}.sha256"
readonly ARCHIVE_PATH="$RUNNER_TEMP/$ARCHIVE"
readonly CHECKSUM_PATH="$RUNNER_TEMP/$CHECKSUM"
readonly KEY_PATH="$RUNNER_TEMP/jarvis_deploy_key"
readonly KNOWN_HOSTS="$RUNNER_TEMP/jarvis_known_hosts"
readonly REMOTE="${USER}@${HOST}"

cleanup() {
  rm -f "$ARCHIVE_PATH" "$CHECKSUM_PATH" "$KEY_PATH" "$KNOWN_HOSTS"
}
trap cleanup EXIT
umask 077
printf '%s\n' "$PRIVATE_KEY" > "$KEY_PATH"
chmod 600 "$KEY_PATH"

# Pin the host key for this job so SCP and SSH reject a changed key.
ssh-keyscan -T 10 -H "$HOST" > "$KNOWN_HOSTS" 2>/dev/null
if [[ ! -s $KNOWN_HOSTS ]]; then
  echo "could not read an SSH host key from EC2_HOST" >&2
  exit 1
fi

git archive --format=tar.gz --output="$ARCHIVE_PATH" "$SHA"
(cd "$RUNNER_TEMP" && sha256sum "$ARCHIVE" > "$CHECKSUM_PATH")

ssh_options=(
  -i "$KEY_PATH"
  -o "UserKnownHostsFile=$KNOWN_HOSTS"
  -o BatchMode=yes
  -o StrictHostKeyChecking=yes
  -o ConnectTimeout=15
)
scp "${ssh_options[@]}" "$ARCHIVE_PATH" "$CHECKSUM_PATH" "$REMOTE:/tmp/"

ssh "${ssh_options[@]}" "$REMOTE" bash -s -- "$SHA" "$ARCHIVE" "$CHECKSUM" <<'REMOTE'
set -Eeuo pipefail
sha="$1"
archive="$2"
checksum="$3"
if [[ ! $sha =~ ^[a-f0-9]{40}$ || $archive != "jarvis-${sha}.tar.gz" || $checksum != "${archive}.sha256" ]]; then
  echo "invalid release arguments" >&2
  exit 2
fi
trap 'rm -f "/tmp/$archive" "/tmp/$checksum"' EXIT
cd /tmp
sha256sum -c "$checksum"
release="/opt/jarvis/releases/$sha"
sudo install -d -o root -g root -m 0750 "$release"
sudo tar --no-same-owner -xzf "/tmp/$archive" -C "$release"
sudo bash "$release/scripts/deploy/activate_ec2_dev.sh" "$sha"
REMOTE
