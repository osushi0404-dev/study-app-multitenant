#!/usr/bin/env bash
# 本番の構成（docker-compose.prod.yml）を手元で起動する（I828）。使い方: bash scripts/prod-local.sh
# 仮の証明書と乱数の秘密の値を .prod-local/（gitignore）に無ければ作り、https://localhost:8443 で開けるようにする。
# プロジェクト名を分けるので、開発環境・本物の本番（study-prod）のデータには触らない。
# 確かめ方・片付け方: docs/runbooks/frontend-verify.md §13
set -euo pipefail
umask 077
cd "$(dirname "${BASH_SOURCE[0]}")/.."

DIR="$PWD/.prod-local"
mkdir -p "$DIR/certs"

if [ ! -f "$DIR/certs/privkey.pem" ]; then
  openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj /CN=localhost -addext subjectAltName=DNS:localhost \
    -keyout "$DIR/certs/privkey.pem" -out "$DIR/certs/fullchain.pem"
fi

if [ ! -f "$DIR/prod.env" ]; then
  cat > "$DIR/prod.env" <<ENV
SECRET_KEY=$(openssl rand -hex 32)
DB_PASSWORD=$(openssl rand -hex 16)
SITE_DOMAIN=localhost
SITE_ORIGIN=https://localhost:8443
TLS_CERT_DIR=$DIR/certs
HTTP_PORT=8080
HTTPS_PORT=8443
ENV
fi

docker compose -p study-prod-local -f docker-compose.prod.yml --env-file "$DIR/prod.env" up -d --build --wait
