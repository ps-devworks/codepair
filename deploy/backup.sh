#!/usr/bin/env bash
# Consistent SQLite backup (safe while the app is running); keeps 14 days.
set -euo pipefail
. /etc/codepair.env
OUT=/var/backups/codepair
mkdir -p "$OUT"
sqlite3 "$CODEPAIR_DB" ".backup '$OUT/codepair-$(date +%F).db'"
gzip -f "$OUT/codepair-$(date +%F).db"
find "$OUT" -name 'codepair-*.db.gz' -mtime +14 -delete
