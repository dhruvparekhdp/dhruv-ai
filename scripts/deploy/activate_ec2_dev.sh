#!/usr/bin/env bash
# Called by Systems Manager Run Command as root after a verified source archive
# has been extracted into /opt/jarvis/releases/<commit-sha>.
set -Eeuo pipefail

readonly ROOT=/opt/jarvis
readonly RELEASES="$ROOT/releases"
readonly CURRENT="$ROOT/app"
readonly SERVICE=jarvis.service
readonly ENV_FILE=/etc/jarvis.env
readonly SHA="${1:-}"
readonly RELEASE="$RELEASES/$SHA"
readonly HEALTH_URL=http://127.0.0.1:8000/health
readonly READY_URL=http://127.0.0.1:8000/ready

if [[ $EUID -ne 0 ]]; then
  echo "must run as root" >&2
  exit 2
fi
if [[ ! $SHA =~ ^[a-f0-9]{40}$ ]]; then
  echo "invalid release id" >&2
  exit 2
fi
if [[ ! -d $RELEASE || ! -f $RELEASE/requirements.txt || ! -f $RELEASE/app/__main__.py ]]; then
  echo "release contents are incomplete" >&2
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
if ! systemctl is-active --quiet "$SERVICE"; then
  echo "jarvis.service must be active before an automatic deployment" >&2
  exit 2
fi
if [[ ! -e $CURRENT ]]; then
  echo "expected existing application at $CURRENT; automatic bootstrap is not supported" >&2
  exit 2
fi

install -d -o jarvis -g jarvis -m 0750 "$ROOT" "$RELEASES"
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
runuser -u jarvis -- "$RELEASE/.venv/bin/python" -m pip install --disable-pip-version-check -r "$RELEASE/requirements.txt"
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

activated=0
rollback() {
  status=$?
  if (( status != 0 && activated == 1 )); then
    echo "deployment failed; restoring previous application release" >&2
    set +e
    if [[ -e $CURRENT || -L $CURRENT ]]; then
      rm -f "$CURRENT"
    fi
    if [[ -n $previous_target && -e $previous_target ]]; then
      ln -s "$previous_target" "$CURRENT"
      systemctl restart "$SERVICE"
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
next_link="$ROOT/app.next.$$"
rm -f "$next_link"
ln -s "$RELEASE" "$next_link"
mv -Tf "$next_link" "$CURRENT"
systemctl restart "$SERVICE"

healthy=0
for _attempt in $(seq 1 36); do
  if health_response=$(curl --silent --show-error --fail --max-time 3 "$HEALTH_URL" 2>/dev/null); then
    if ready_response=$(curl --silent --show-error --fail --max-time 3 "$READY_URL" 2>/dev/null); then
      if printf '%s' "$health_response" | python3 -c 'import json,sys; data=json.load(sys.stdin); sys.exit(0 if data.get("auth_enabled") is True else 1)' 2>/dev/null &&
        printf '%s' "$ready_response" | python3 -c 'import json,sys; data=json.load(sys.stdin); sys.exit(0 if data.get("status") == "ready" and data.get("checks", {}).get("database") == "ok" else 1)' 2>/dev/null; then
        healthy=1
        break
      fi
    fi
  fi
  sleep 5
done
if (( healthy != 1 )); then
  echo "health or database readiness check failed after deployment" >&2
  exit 1
fi

activated=0
trap - EXIT
echo "deployed $SHA; authenticated service health check passed"
