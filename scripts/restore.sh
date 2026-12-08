#!/usr/bin/env bash
# OPS-G3: restore a backup archive into a scratch directory and verify integrity.
set -euo pipefail

usage() {
  echo "Usage: $0 --into <dir> <backup.tar.gz[.enc|.age]>" >&2
  exit 2
}

into=""
archive=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --into)
      [[ $# -ge 2 ]] || usage
      into="$2"
      shift 2
      ;;
    -h|--help)
      usage
      ;;
    *)
      [[ -z "$archive" ]] || usage
      archive="$1"
      shift
      ;;
  esac
done

[[ -n "$into" && -n "$archive" ]] || usage
[[ -f "$archive" ]] || { echo "Backup not found: $archive" >&2; exit 1; }

tmpdir="$(mktemp -d)"
trap 'rm -rf "$tmpdir"' EXIT

payload="$tmpdir/payload.tar.gz"
case "$archive" in
  *.age)
    command -v age >/dev/null || { echo "age required to decrypt .age backup" >&2; exit 1; }
    age -d -o "$payload" "$archive"
    ;;
  *.enc)
    [[ -n "${JARVIS_BACKUP_PASSPHRASE:-}" ]] || { echo "Set JARVIS_BACKUP_PASSPHRASE to decrypt" >&2; exit 1; }
    openssl enc -d -aes-256-cbc -pbkdf2 -in "$archive" -out "$payload" -pass "pass:$JARVIS_BACKUP_PASSPHRASE"
    ;;
  *)
    cp "$archive" "$payload"
    ;;
esac

tar -xzf "$payload" -C "$tmpdir"
[[ -f "$tmpdir/manifest.json" ]] || { echo "manifest.json missing from backup" >&2; exit 1; }

mkdir -p "$into"
cp -p "$tmpdir/files/"* "$into/"

python3 - "$tmpdir/manifest.json" "$into" <<'PY'
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

manifest = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
dest = Path(sys.argv[2])
files = manifest.get("files", {})
row_counts = manifest.get("row_counts", {})

for name, meta in files.items():
    path = dest / name
    if not path.is_file():
        raise SystemExit(f"restored file missing: {path}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    expected = meta.get("sha256")
    if digest != expected:
        raise SystemExit(f"checksum mismatch for {name}: expected {expected}, got {digest}")

for db_name, expected_counts in row_counts.items():
    db_path = dest / db_name
    if not db_path.is_file():
        raise SystemExit(f"database missing for row-count verify: {db_name}")
    conn = sqlite3.connect(db_path)
    try:
        for table, expected in expected_counts.items():
            try:
                actual = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            except sqlite3.OperationalError as exc:
                raise SystemExit(f"cannot verify {table} on {db_name}: {exc}") from exc
            if int(actual) != int(expected):
                raise SystemExit(
                    f"row count mismatch {db_name}.{table}: expected {expected}, got {actual}"
                )
    finally:
        conn.close()

print("restore ok:", dest)
for db_name, counts in row_counts.items():
    for table, n in counts.items():
        print(f"  {db_name} {table}={n}")
PY