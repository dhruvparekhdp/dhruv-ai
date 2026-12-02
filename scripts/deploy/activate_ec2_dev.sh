#!/usr/bin/env bash
# Called by CI/CD (SSH or SSM) as root to activate an immutable release under
# /opt/jarvis/releases/<commit-sha> or roll back to the previous release.
set -Eeuo pipefail

readonly ROOT=/opt/jarvis
readonly RELEASES="$ROOT/releases"
readonly CURRENT="$ROOT/app"
readonly STATE="$ROOT/.previous-release"
readonly PIP_CACHE="$ROOT/.pip-cache"
readonly BACKUP_DIR=/var/backups/jarvis
readonly SERVICE=jarvis.service
readonly ENV_FILE=/etc/jarvis.env
readonly TARGET="${1:-}"

if [[ $EUID -ne 0 ]]; then
  echo "must run as root" >&2
  exit 2
fi
if ! id jarvis >/dev/null 2>&1; then
  echo "expected system user jarvis is missing" >&2
  exit 2
fi
if [[ ! -r $ENV_FILE ]]; then
  echo "required environment file /etc/jarvis.env is missing" >&2
  exit 2
fi
if ! grep -Eq '^[[:space:]]*JARVIS_PASSCODE=.' "$ENV_FILE"; then
  echo "JARVIS_PASSCODE must be configured before deployment" >&2
  exit 2
fi
if ! grep -Eq '^[[:space:]]*(DATABASE_URL=postgres|JARVIS_DB_PATH=)' "$ENV_FILE"; then
  echo "configure a persistent DATABASE_URL or JARVIS_DB_PATH before deployment" >&2
  exit 2
fi
if grep -Eq '^[[:space:]]*JARVIS_DB_PATH=["\047]?(/opt/jarvis/app|jarvis_system\.db|\./)' "$ENV_FILE"; then
  echo "SQLite state must be outside the replaceable application directory" >&2
  exit 2
fi
if [[ "$(systemctl show -p WorkingDirectory --value "$SERVICE" 2>/dev/null || true)" != "$CURRENT" ]]; then
  echo "jarvis.service must use WorkingDirectory=/opt/jarvis/app" >&2
  exit 2
fi
if ! systemctl cat "$SERVICE" >/dev/null 2>&1; then
  echo "jarvis.service is not installed" >&2
  exit 2
fi

env_value() {
  local key="$1"
  local raw
  raw=$(grep -E "^[[:space:]]*${key}=" "$ENV_FILE" | tail -n 1 | cut -d= -f2- || true)
  raw="${raw%\"}"
  raw="${raw#\"}"
  raw="${raw%\'}"
  raw="${raw#\'}"
  printf '%s' "$raw"
}

PROBE_HOST=$(env_value JARVIS_HOST)
if [[ -z $PROBE_HOST || $PROBE_HOST == "0.0.0.0" || $PROBE_HOST == "::" ]]; then
  PROBE_HOST="127.0.0.1"
fi
PROBE_PORT=$(env_value JARVIS_PORT)
if [[ ! $PROBE_PORT =~ ^[0-9]+$ ]]; then
  PROBE_PORT="8000"
fi
readonly HEALTH_URL="http://${PROBE_HOST}:${PROBE_PORT}/health"
readonly READY_URL="http://${PROBE_HOST}:${PROBE_PORT}/ready"

wait_for_healthy() {
  local health_response ready_response
  for _attempt in $(seq 1 36); do
    if health_response=$(curl --silent --show-error --fail --max-time 3 "$HEALTH_URL" 2>/dev/null); then
      if ready_response=$(curl --silent --show-error --fail --max-time 3 "$READY_URL" 2>/dev/null); then
        if printf '%s' "$health_response" | python3 -c 'import json,sys; data=json.load(sys.stdin); sys.exit(0 if data.get("auth_enabled") is True else 1)' 2>/dev/null &&
          printf '%s' "$ready_response" | python3 -c 'import json,sys; data=json.load(sys.stdin); checks=data.get("checks", {}); sys.exit(0 if data.get("status") == "ready" and checks.get("database") == "ok" and checks.get("memory_database") == "ok" else 1)' 2>/dev/null; then
          return 0
        fi
      fi
    fi
    sleep 5
  done
  return 1
}

switch_to() {
  local target="$1"
  local next_link="$ROOT/app.next.$$"
  rm -f "$next_link"
  ln -s "$target" "$next_link"
  mv -Tf "$next_link" "$CURRENT"
  systemctl restart "$SERVICE"
}

if [[ $TARGET == "--rollback" ]]; then
  previous_release=$(cat "$STATE" 2>/dev/null || true)
  if [[ -z $previous_release || ! -d $previous_release ]]; then
    echo "no previous release available for rollback" >&2
    exit 1
  fi
  echo "rolling back to $previous_release"
  switch_to "$previous_release"
  if wait_for_healthy; then
    echo "rollback succeeded: $previous_release"
    exit 0
  fi
  echo "rollback target failed health/readiness checks" >&2
  journalctl -u "$SERVICE" -n 60 --no-pager || true
  exit 1
fi

readonly SHA="$TARGET"
readonly RELEASE="$RELEASES/$SHA"

if [[ ! $SHA =~ ^[a-f0-9]{40}$ ]]; then
  echo "invalid release id" >&2
  exit 2
fi
if [[ ! -d $RELEASE || ! -f $RELEASE/requirements.txt || ! -f $RELEASE/app/__main__.py ]]; then
  echo "release contents are incomplete" >&2
  exit 2
fi
if ! systemctl is-active --quiet "$SERVICE"; then
  echo "jarvis.service must be active before an automatic deployment" >&2
  exit 2
fi
if [[ ! -e $CURRENT ]]; then
  echo "expected existing application at $CURRENT; automatic bootstrap is not supported" >&2
  exit 2
fi

install -d -o jarvis -g jarvis -m 0750 "$ROOT" "$RELEASES" "$PIP_CACHE"
install -d -o root -g root -m 0750 "$BACKUP_DIR"
chown -R jarvis:jarvis "$RELEASE"

# Refuse to start a release if the volume is nearly full. Keep a rollback
# release, so the threshold includes the new virtual environment plus headroom.
available_kb=$(df -Pk "$ROOT" | awk 'NR == 2 {print $4}')
if [[ ! $available_kb =~ ^[0-9]+$ ]] || (( available_kb < 2097152 )); then
  echo "less than 2 GiB free under /opt/jarvis; deployment stopped" >&2
  exit 2
fi

if [[ ! -x $RELEASE/.venv/bin/python ]]; then
  runuser -u jarvis -- python3.12 -m venv "$RELEASE/.venv"
fi
runuser -u jarvis -- env PIP_CACHE_DIR="$PIP_CACHE" "$RELEASE/.venv/bin/python" -m pip install -q --upgrade pip
runuser -u jarvis -- env PIP_CACHE_DIR="$PIP_CACHE" "$RELEASE/.venv/bin/python" -m pip install -q --disable-pip-version-check -r "$RELEASE/requirements.txt"
runuser -u jarvis -- "$RELEASE/.venv/bin/python" -m compileall -q "$RELEASE/app" "$RELEASE/agency"

previous_target=""
if [[ -L $CURRENT ]]; then
  previous_target=$(readlink -f "$CURRENT")
elif [[ -d $CURRENT ]]; then
  # Preserve the existing deployment as the rollback target on the first run.
  if find "$CURRENT" -maxdepth 1 -type f \( -name '*.db' -o -name '*.sqlite' -o -name '*.sqlite3' \) -print -quit | grep -q .; then
    echo "database file found inside /opt/jarvis/app; move it to persistent state before deployment" >&2
    exit 2
  fi
  previous_target="$RELEASES/legacy-$(date -u +%Y%m%dT%H%M%SZ)"
elif [[ -e $CURRENT ]]; then
  echo "unexpected application path type at $CURRENT" >&2
  exit 2
fi

# Back up local SQLite state files before switching releases (keep latest 10).
stamp=$(date -u +%Y%m%dT%H%M%SZ)
while IFS= read -r -d '' db_file; do
  backup_file="$BACKUP_DIR/$(basename "$db_file" .db)-$stamp.db"
  python3 - "$db_file" "$backup_file" <<'PY'
import sqlite3
import sys

src = sqlite3.connect(sys.argv[1])
dst = sqlite3.connect(sys.argv[2])
with dst:
    src.backup(dst)
dst.close()
src.close()
PY
done < <(find /var/lib/jarvis -maxdepth 2 -type f -name '*.db' -print0 2>/dev/null || true)
ls -1t "$BACKUP_DIR"/* 2>/dev/null | tail -n +11 | xargs -r rm -f

activated=0
rollback() {
  status=$?
  if (( status != 0 && activated == 1 )); then
    echo "deployment failed; restoring previous application release" >&2
    journalctl -u "$SERVICE" -n 60 --no-pager || true
    set +e
    if [[ -n $previous_target && -e $previous_target ]]; then
      switch_to "$previous_target"
    else
      echo "no previous release was available for automatic rollback" >&2
    fi
    set -e
  fi
  exit "$status"
}
trap rollback EXIT

# Mark activation before moving the initial directory so the trap restores it
# if any subsequent link/restart/health step fails.
activated=1
if [[ -d $CURRENT && ! -L $CURRENT ]]; then
  mv "$CURRENT" "$previous_target"
fi
if [[ -n $previous_target ]]; then
  printf '%s\n' "$previous_target" > "$STATE"
fi
switch_to "$RELEASE"

if ! wait_for_healthy; then
  echo "health or database readiness check failed after deployment ($HEALTH_URL / $READY_URL)" >&2
  exit 1
fi

activated=0
trap - EXIT

# Keep the 5 newest releases; never delete the active or previous release.
active_target=$(readlink -f "$CURRENT" || true)
for old_dir in $(ls -1dt "$RELEASES"/*/ 2>/dev/null | tail -n +6); do
  old_clean="${old_dir%/}"
  if [[ $old_clean != "$active_target" && $old_clean != "$previous_target" ]]; then
    rm -rf "$old_clean"
  fi
done

echo "deployed $SHA; authenticated service health and readiness checks passed"
