#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
umask 077
set -C
if [ -e .env ]; then echo "Existing .env preserved."; exit 1; fi
command -v openssl >/dev/null
{
  printf "APP_TOKEN=%s\n" "$(openssl rand -hex 32)"
} > .env
echo "Generated private .env. Set any required target URLs before releasing."
