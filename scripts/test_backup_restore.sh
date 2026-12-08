#!/usr/bin/env bash
# Dry-run-friendly round-trip test for scripts/backup.sh and scripts/restore.sh.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

db="$work/jarvis_system.db"
backup_dir="$work/backups"
restore_dir="$work/restored"

sqlite3 "$db" <<'SQL'
CREATE TABLE memory_entries (entry_id TEXT PRIMARY KEY);
INSERT INTO memory_entries (entry_id) VALUES ('e1'), ('e2'), ('e3');
CREATE TABLE missions (mission_id TEXT PRIMARY KEY);
INSERT INTO missions (mission_id) VALUES ('m1');
SQL

key="$work/provider-keys.key"
head -c 32 /dev/urandom >"$key"

export JARVIS_DB_PATH="$db"
export JARVIS_SECRETS_KEY_PATH="$key"
export JARVIS_BACKUP_DIR="$backup_dir"

"$ROOT/scripts/backup.sh"
archive="$(ls -1 "$backup_dir"/jarvis-*.tar.gz 2>/dev/null | head -1)"
[[ -n "$archive" ]] || { echo "backup archive not created" >&2; exit 1; }

"$ROOT/scripts/restore.sh" --into "$restore_dir" "$archive"

counts="$(sqlite3 "$restore_dir/jarvis_system.db" "SELECT COUNT(*) FROM memory_entries; SELECT COUNT(*) FROM missions;")"
[[ "$counts" == $'3\n1' ]] || { echo "unexpected counts after restore: $counts" >&2; exit 1; }

# Altered DB bytes must fail checksum verification (manifest unchanged).
tamper_dir="$work/tamper"
mkdir -p "$tamper_dir"
tar -xzf "$archive" -C "$tamper_dir"
printf 'x' >> "$tamper_dir/files/jarvis_system.db"
bad="$work/tampered.tar.gz"
tar -czf "$bad" -C "$tamper_dir" manifest.json files
if "$ROOT/scripts/restore.sh" --into "$work/bad-restore" "$bad" 2>/dev/null; then
  echo "expected restore to fail on tampered backup" >&2
  exit 1
fi

echo "backup_restore_round_trip ok"