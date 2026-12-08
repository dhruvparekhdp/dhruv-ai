#!/usr/bin/env bash
# OPS-G3: bundle local SQLite state + secrets key into a timestamped archive.
# Postgres production backups use pg_dump (see docs/LENOVO-DAY1-RUNBOOK.md); this
# script is for the host's SQLite layout under data/ by default.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DATA_ROOT="${JARVIS_DATA_ROOT:-$ROOT/data}"

# JARVIS_DB is a shorthand; JARVIS_DB_PATH is what the app reads.
primary_db="${JARVIS_DB:-${JARVIS_DB_PATH:-$DATA_ROOT/jarvis_system.db}}"
agency_db="${JARVIS_AGENCY_DB:-$DATA_ROOT/agency.db}"
memory_db="${JARVIS_MEMORY_DB:-$DATA_ROOT/memory.db}"

secrets_key="${JARVIS_SECRETS_KEY_PATH:-${JARVIS_SECRET_KEY_FILE:-$DATA_ROOT/secrets/provider-keys.key}}"
if [[ ! -f "$secrets_key" && -f "$HOME/.jarvis/provider-keys.key" ]]; then
  secrets_key="$HOME/.jarvis/provider-keys.key"
fi

backup_root="${JARVIS_BACKUP_DIR:-$DATA_ROOT/backups}"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
work="$backup_root/.work-$stamp"
bundle_name="jarvis-$stamp"
archive="$backup_root/$bundle_name.tar.gz"
dry_run="${JARVIS_BACKUP_DRY_RUN:-0}"

mkdir -p "$backup_root"

if [[ -n "${DATABASE_URL:-}" ]] && [[ "$DATABASE_URL" == postgres* ]]; then
  echo "DATABASE_URL is Postgres; SQLite file backup skipped. Use pg_dump for durable storage." >&2
fi

declare -a to_copy=()
if [[ -z "${DATABASE_URL:-}" || "$DATABASE_URL" != postgres* ]]; then
  [[ -f "$primary_db" ]] && to_copy+=("$primary_db")
  [[ -f "$agency_db" && "$agency_db" != "$primary_db" ]] && to_copy+=("$agency_db")
  [[ -f "$memory_db" && "$memory_db" != "$primary_db" && "$memory_db" != "$agency_db" ]] && to_copy+=("$memory_db")
fi
[[ -f "$secrets_key" ]] && to_copy+=("$secrets_key")

if [[ ${#to_copy[@]} -eq 0 ]]; then
  echo "Nothing to back up (no SQLite files or secrets key found)." >&2
  exit 1
fi

if [[ "$dry_run" == "1" ]]; then
  echo "DRY RUN: would archive ${#to_copy[@]} path(s) to $archive"
  printf '  %s\n' "${to_copy[@]}"
  echo "Off-host stub: rsync -av $archive user@backup-host:/backups/jarvis/"
  exit 0
fi

rm -rf "$work"
mkdir -p "$work/files"

manifest="$work/manifest.json"
python3 - "$manifest" "${to_copy[@]}" <<'PY'
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

manifest_path = Path(sys.argv[1])
paths = [Path(p) for p in sys.argv[2:]]
files: dict[str, dict] = {}
row_counts: dict[str, dict[str, int]] = {}

TRACK = ("memory_entries", "missions", "agy_brands")

for src in paths:
    name = src.name
    data = src.read_bytes()
    files[name] = {
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "source": str(src.resolve()),
    }
    if src.suffix == ".db" or src.name.endswith(".db"):
        counts: dict[str, int] = {}
        conn = sqlite3.connect(src)
        try:
            for table in TRACK:
                try:
                    n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                    counts[table] = int(n)
                except sqlite3.OperationalError:
                    pass
        finally:
            conn.close()
        if counts:
            row_counts[name] = counts

payload = {
    "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "schema_version": 1,
    "files": files,
    "row_counts": row_counts,
}
manifest_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
PY

for src in "${to_copy[@]}"; do
  cp -p "$src" "$work/files/$(basename "$src")"
done

tar -czf "$archive" -C "$work" manifest.json files
rm -rf "$work"

encrypted="$archive"
if command -v age >/dev/null 2>&1 && [[ -n "${JARVIS_BACKUP_AGE_RECIPIENT:-}" ]]; then
  encrypted="${archive}.age"
  age -r "$JARVIS_BACKUP_AGE_RECIPIENT" -o "$encrypted" "$archive"
  rm -f "$archive"
elif [[ -n "${JARVIS_BACKUP_PASSPHRASE:-}" ]]; then
  encrypted="${archive}.enc"
  openssl enc -aes-256-cbc -pbkdf2 -salt -in "$archive" -out "$encrypted" -pass "pass:$JARVIS_BACKUP_PASSPHRASE"
  rm -f "$archive"
fi

echo "Wrote $encrypted"
echo "Off-host copy (stub): rsync -av $encrypted user@backup-host:/backups/jarvis/"