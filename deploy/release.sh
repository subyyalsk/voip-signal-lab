#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
test -s .env || { echo 'Run sh deploy/init.sh first'; exit 1; }
export RELEASE_TAG="${1:-$(date -u +%Y%m%d%H%M%S)}"
docker compose config --quiet
docker compose build --pull app
docker compose up --no-build --wait --wait-timeout 90
curl -fsS --max-time 5 http://127.0.0.1:8114/healthz
echo
echo "Checked release $RELEASE_TAG. Record this tag for rollback."
