#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
umask 077
mkdir -p backups
file=backups/tracker-$(date -u +%Y%m%dT%H%M%SZ)-$$.dump
docker compose exec -T db pg_dump -U tracker -Fc tracker > "$file.tmp"
mv "$file.tmp" "$file"
echo "$file"
