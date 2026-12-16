#!/usr/bin/env bash
# run-all.sh: ハーネスのテスト（scripts/claude/tests/test_*.sh）を順に全部流す（I193・I185 P8）。
# 呼び出し元: .github/workflows/ci.yml の Harness Tests ジョブ・test-gate・決定論ゲート
# 使い方: bash scripts/claude/tests/run-all.sh [テストのファイル ...]   # 引数を渡せばそれだけを流す（I211）
#         bash scripts/claude/tests/run-all.sh --shard K/N               # 全部を N 組に分けた K 番目だけを流す（I727・CI の Harness Tests K/N）
#         組は shard.py が重み（shard-weights.txt）で決める。どのテストもちょうど 1 つの組に入る。--shard はファイルの指定と一緒に使えない
# 終了コード: 全部合格で 0、1 本でも失敗すれば 1（組の指定が違うときも、テストを流さずに 1）。TEST_DIR で対象のフォルダを差し替えられる（失敗を入れた確認用）
# uv の環境（scripts/claude/tests/.venv）の外で呼ばれたら、uv run --locked で版をそろえて流し直す（I211。版の正は pyproject.toml・uv.lock・.python-version）
# 最初に、テストが頼る道具を一覧（required-tools.txt）で確かめ、合わなければテストを流さずに 1（I204。TEST_DIR によらない）
set -uo pipefail

cd "$(git rev-parse --show-toplevel)" || exit 1
REPO_ROOT="$(pwd -P)"
PROJ="scripts/claude/tests"
# I727: --shard K/N を読む（uv の流し直しの前に確かめ、壊れた指定ではテストを 1 本も流さない）
SHARD=""
if [ "${1:-}" = "--shard" ]; then
  SHARD="${2:-}"
  if ! [[ "$SHARD" =~ ^[1-9][0-9]*/[1-9][0-9]*$ ]] || [ "${SHARD%/*}" -gt "${SHARD#*/}" ]; then
    echo "⛔ --shard の値が違います（${SHARD:-なし}）。形は K/N で、1 ≤ K ≤ N の整数。テストは流していません"
    exit 1
  fi
  if [ "$#" -gt 2 ]; then
    echo "⛔ --shard はテストのファイルの指定と一緒に使えません。テストは流していません"
    exit 1
  fi
fi
if [ "${VIRTUAL_ENV:-}" != "$REPO_ROOT/$PROJ/.venv" ]; then
  if [ -n "${HARNESS_UV_REEXEC:-}" ]; then
    echo "⛔ uv で流し直しても uv の環境に入れませんでした（VIRTUAL_ENV=${VIRTUAL_ENV:-}）"
    exit 1
  fi
  if ! command -v uv >/dev/null 2>&1; then
    echo "⛔ uv がありません。入れ方: docs/runbooks/onboarding.md「手元の準備（ハーネスのテスト）」。テストは流していません"
    exit 1
  fi
  # uv のキャッシュの置き場が指定されておらず、既定の置き場に書けないとき（サンドボックスの中など）だけ、書ける一時の
  # 置き場に向ける（I610）。CI は UV_CACHE_DIR を指定するので変わらない。共有の /tmp の決まった名前は使わない
  if [ -z "${UV_CACHE_DIR:-}" ]; then
    uv_default="${XDG_CACHE_HOME:-$HOME/.cache}/uv"
    if ! { mkdir -p "$uv_default" 2>/dev/null && probe=$(mktemp -p "$uv_default" .w.XXXXXX 2>/dev/null) && rm -f "$probe"; }; then
      if [ -n "${TMPDIR:-}" ]; then UV_CACHE_DIR="$TMPDIR/uv-cache"; else UV_CACHE_DIR=$(mktemp -d) || exit 1; fi
      export UV_CACHE_DIR
      echo "（uv のキャッシュ ${uv_default} に書けないので ${UV_CACHE_DIR} を使います・サンドボックスの中など）" >&2
    fi
  fi
  HARNESS_UV_REEXEC=1 exec uv run --locked --project "$PROJ" bash "$PROJ/run-all.sh" "$@"
fi
if ! bash "$PROJ/check-tools.sh"; then
  echo "⛔ ハーネスのテストが頼る道具がそろっていません（一覧: $PROJ/required-tools.txt）。テストは流していません"
  exit 1
fi
TEST_DIR="${TEST_DIR:-$PROJ}"
if [ -n "$SHARD" ]; then
  ALL=()
  for t in "$TEST_DIR"/test_*.sh; do [ -f "$t" ] && ALL+=("$t"); done
  if [ "${#ALL[@]}" -eq 0 ]; then
    echo "⛔ テストが 1 本も見つかりません: ${TEST_DIR}/test_*.sh"
    exit 1
  fi
  # 組の分け方の正は shard.py（重みは shard-weights.txt・I727）
  if ! SELECTED="$(python3 "$PROJ/shard.py" --weights "$PROJ/shard-weights.txt" "${SHARD%/*}" "${SHARD#*/}" "${ALL[@]}")"; then
    echo "⛔ 組を分けられませんでした（shard.py）。テストは流していません"
    exit 1
  fi
  TESTS=()
  [ -n "$SELECTED" ] && mapfile -t TESTS <<< "$SELECTED"
  echo "run-all: shard ${SHARD}（${#TESTS[@]} 本・全部で ${#ALL[@]} 本）"
  if [ "${#TESTS[@]}" -eq 0 ]; then
    echo "run-all: shard ${SHARD} は 0 本（テストが組の数より少ない。ほかの組が全部を流す）"
    exit 0
  fi
elif [ "$#" -gt 0 ]; then
  for t in "$@"; do [ -f "$t" ] || { echo "⛔ テストのファイルがありません: $t"; exit 1; }; done
  TESTS=("$@")
else
  TESTS=("$TEST_DIR"/test_*.sh)
fi

pass=0; fail=0; failed=(); times=()
LOG="$(mktemp)"
trap 'rm -f "$LOG"' EXIT
for t in "${TESTS[@]}"; do
  [ -f "$t" ] || continue
  started=$SECONDS
  if bash "$t" >"$LOG" 2>&1; then
    pass=$((pass + 1))
  else
    fail=$((fail + 1)); failed+=("$t")
    echo "FAIL $t"
    # CI のログで原因が分かるよう、失敗した項目と最後の数行を出す（PASS の行は出さない）
    grep -vE '^(PASS|OK:)' "$LOG" | tail -20 | sed 's/^/    /'
  fi
  times+=("$((SECONDS - started)) $t")
done

echo "run-all: pass=${pass} fail=${fail}"
# I727: 組の重み（shard-weights.txt）を見直すための表示。判定には使わない
if [ "${#times[@]}" -gt 0 ]; then
  echo "run-all: 遅いテスト（秒）:"
  printf '%s\n' "${times[@]}" | sort -rn | head -5 | sed 's/^/  /'
fi
if [ "$pass" -eq 0 ] && [ "$fail" -eq 0 ]; then
  echo "⛔ テストが 1 本も見つかりません: ${TEST_DIR}/test_*.sh"
  exit 1
fi
if [ "$fail" -ne 0 ]; then
  echo "失敗したテスト（個別に実行すると詳細が出ます）:"
  printf '  bash %s/run-all.sh %s\n' "$PROJ" "${failed[@]}"
  exit 1
fi
exit 0
