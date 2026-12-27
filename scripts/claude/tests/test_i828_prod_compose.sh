#!/usr/bin/env bash
# I828: 本番の構成（docker-compose.prod.yml）の、気づかずに壊すと危ない決まりを見る（docs/tests の I828_auto_test.md）。
#   TC-03 要る値が 1 つでも無ければ、起動の前に止まる
#   TC-04 ホストにポートを開くのは frontend（nginx）だけ・DEBUG は False
#         （backend は nginx が付ける接続元・https の印を信じるので、ポートが開くと印を偽れる）
#   TC-06 本番のイメージは、DEBUG を渡し忘れても開発モードで動かない
# 実行: bash scripts/claude/tests/test_i828_prod_compose.sh（docker のデーモンは要らない）
set -uo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel)"
COMPOSE="$REPO_ROOT/docker-compose.prod.yml"
NAMES=(SECRET_KEY DB_PASSWORD SITE_DOMAIN SITE_ORIGIN TLS_CERT_DIR)
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

pass=0; fail=0
ck() { if [ "$2" = "$3" ]; then printf 'PASS %s\n' "$1"; pass=$((pass+1));
       else printf 'FAIL %s expected=[%s] got=[%s]\n' "$1" "$2" "$3"; fail=$((fail+1)); fi; }

# $1=compose のファイル $2=値のファイル $3…=config のオプション。シェルの環境の同じ名前の値は外す
render() {
  local file="$1" envfile="$2" unset_args=() n; shift 2
  for n in "${NAMES[@]}"; do unset_args+=(-u "$n"); done
  env "${unset_args[@]}" docker compose -f "$file" --project-directory "$REPO_ROOT" --env-file "$envfile" config "$@" 2>/dev/null
}
# $1=書き出し先 $2=欠く名前（空なら全部そろえる）
write_env() { local n; : > "$1"; for n in "${NAMES[@]}"; do [ "$n" = "$2" ] || echo "$n=/dummy" >> "$1"; done; }

# 欠いた名前のうち、止まらなかったもの（$1=compose のファイル）
not_stopped() {
  local n
  for n in "${NAMES[@]}"; do
    write_env "$TMP/missing.env" "$n"
    if render "$1" "$TMP/missing.env" --quiet; then printf '%s ' "$n"; fi
  done
}
# ポートを開くサービスと、DEBUG を持つサービスの値（$1=compose のファイル）
exposure() {
  render "$1" "$TMP/full.env" --format json | python3 -I -c '
import json, sys
services = json.load(sys.stdin)["services"]
ports = sorted(n for n, s in services.items() if s.get("ports"))
debug = [n + ":" + s["environment"]["DEBUG"] for n, s in sorted(services.items()) if "DEBUG" in (s.get("environment") or {})]
print("ports=" + ",".join(ports), "debug=" + ",".join(debug))'
}
# 本番の段にある DEBUG の行（$1=Dockerfile）
image_debug() { sed -n "/ AS production$/,\$p" "$1" | grep "^ENV DEBUG="; }
OK_EXPOSURE="ports=frontend debug=backend:False,celery:False,celery-beat:False"

write_env "$TMP/full.env" ""
render "$COMPOSE" "$TMP/full.env" --quiet; ck "TC-03 全部そろえば読める" 0 "$?"
ck "TC-03 1 つでも欠けると止まる" "" "$(not_stopped "$COMPOSE")"
ck "TC-04 ポートは frontend だけ・DEBUG は False" "$OK_EXPOSURE" "$(exposure "$COMPOSE")"
ck "TC-06 本番のイメージの DEBUG は False" "ENV DEBUG=False" "$(image_debug "$REPO_ROOT/backend/Dockerfile")"

# 失敗の注入: 守りを外した写しで落ちること
sed 's/:?}/:-}/g' "$COMPOSE" > "$TMP/optional.yml"
ck "FG-03 必須を外した写しは止まらない" "SECRET_KEY " "$(not_stopped "$TMP/optional.yml" | grep -o 'SECRET_KEY ')"
sed '0,/^  redis:$/s//  redis:\n    ports: ["6379:6379"]/' "$COMPOSE" > "$TMP/port.yml"
ck "FG-04a ポートを足した写しを見つける" "${OK_EXPOSURE/ports=frontend/ports=frontend,redis}" "$(exposure "$TMP/port.yml")"
sed 's/DEBUG: "False"/DEBUG: "True"/' "$COMPOSE" > "$TMP/debug.yml"
ck "FG-04b DEBUG を変えた写しを見つける" "${OK_EXPOSURE//False/True}" "$(exposure "$TMP/debug.yml")"
sed '/^ENV DEBUG=/d' "$REPO_ROOT/backend/Dockerfile" > "$TMP/Dockerfile"
ck "FG-06 DEBUG の行を消した写しを見つける" "" "$(image_debug "$TMP/Dockerfile")"

printf -- '---\npass=%s fail=%s\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
