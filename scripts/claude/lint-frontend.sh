#!/usr/bin/env bash
# pre-commit の ESLint のフック（I468）。ワークツリーではホストに node_modules が無い（docs/runbooks/worktree.md §5）ので、
# Docker が使えればコンテナの中で流し、使えなければ止める（黙って通さない）。
# I600: ホストの frontend/ のコード（package.json の scripts・eslint の設定）は git commit から外で動くので、ホストでは流さない。
# 呼び出し元: .pre-commit-config.yaml の eslint のフック（起動役 .claude/hooks/unreviewed.py が写しの版で流す）。引数は読まない。
# 終了コード: lint の終了コード・流せないとき 1。説明: docs/runbooks/pre-commit.md「ESLint のフックの流し方」
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 1

# I710（I600 V1/V9）: compose が docker-compose.yml より先に読む・重ねて読むファイルや、.env の COMPOSE_ で始まる変数
# （設定の場所・名前を変える）があれば、人の見ていない設定で動くので docker を呼ばずに止める（見張りの
# _COMPOSE_ALT_FILES・_COMPOSE_ENV_KEY_RE と同じ一覧）
for f in compose.yaml compose.yml docker-compose.yaml docker-compose.override.yml docker-compose.override.yaml \
         compose.override.yml compose.override.yaml; do
  if [ -e "$f" ] || [ -L "$f" ]; then
    echo "⛔ 人の見ていない compose の設定があるので ESLint を流しません: 最上位に $f があります（docker-compose.yml の代わりに読まれる・I710）。消してからコミットしてください" >&2
    exit 1
  fi
done
if [ -e .env ] && grep -qE '^[[:space:]]*(export[[:space:]]+)?COMPOSE_[A-Za-z0-9_]*[[:space:]]*=' .env; then
  echo "⛔ 人の見ていない compose の設定があるので ESLint を流しません: .env に COMPOSE_ で始まる変数があります（compose の設定の場所・名前を変える・I710）" >&2
  exit 1
fi

# デーモンに届くか（docker info より軽い。デーモンが止まっていれば 0 以外）
if command -v docker >/dev/null 2>&1 && docker version --format '{{.Server.Version}}' >/dev/null 2>&1; then
  # パイプにしない（pipefail の下で grep -q の早い終了が前のコマンドを落としうる・I210）。1 行ちょうどの一致で見る
  running=$(docker compose ps --status running --services 2>/dev/null || true)
  if grep -qx frontend <<<"$running"; then
    echo "ESLint: 起動中の frontend コンテナで流します" >&2
    exec docker compose exec -T frontend npm run lint
  fi
  echo "ESLint: 使い捨ての frontend コンテナで流します（初回はイメージの準備に数分かかることがあります）" >&2
  # --entrypoint npm: frontend/Dockerfile.dev の入口は引数を無視して npm start するため
  # --build: package*.json が変わったら依存を作り直す（変わっていなければ層の再利用で数秒）
  exec docker compose run --rm --no-deps -T --build --entrypoint npm frontend run lint
fi

echo "⛔ ESLint を流せません: Docker が使えません（docker が無い・Docker が起動していない）。ホストの frontend/ では流しません（I600）" >&2
echo "   対処: Docker（Docker Desktop）を起動してから、もう一度コミットしてください（docs/runbooks/pre-commit.md「ESLint のフックの流し方」）" >&2
exit 1  # 流せない（黙って通さない）
