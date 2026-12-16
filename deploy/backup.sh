#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
umask 077
mkdir -p snapshots
name="backup-$(date -u +%Y%m%dT%H%M%SZ).sqlite"
test ! -e "snapshots/$name"
docker compose exec -T app python scripts/snapshot.py "/var/lib/service/$name"
docker compose cp "app:/var/lib/service/$name" "snapshots/$name"
docker compose exec -T app rm "/var/lib/service/$name"
echo "Saved snapshots/$name"
