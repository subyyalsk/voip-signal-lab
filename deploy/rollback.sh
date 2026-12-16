#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export RELEASE_TAG="${1:?Provide an earlier compatible local image tag}"
docker image inspect "voip-signal-lab:$RELEASE_TAG" >/dev/null
docker compose up -d --no-build --pull never --wait --wait-timeout 90
curl -fsS http://127.0.0.1:8114/healthz
