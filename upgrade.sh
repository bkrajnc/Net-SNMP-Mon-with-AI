#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

git pull origin main
docker compose build api-backend frontend
docker compose up -d

docker compose ps
docker compose logs --tail 10 api-backend
