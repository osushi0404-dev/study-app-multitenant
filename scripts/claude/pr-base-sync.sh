#!/bin/bash
# I113: /close 用 base 追従チェック（mergeStateStatus 単一ソース・fail-closed）。I803: Dependabot の PR の取り込み・CI 待ちと、マージの待ちも持つ
# 使い方: bash scripts/claude/pr-base-sync.sh <sync|final> [PR番号]
#          bash scripts/claude/pr-base-sync.sh <dependabot|merged> <PR番号>（I803。番号は必須）
#   sync  = /close step 0 用: BEHIND なら origin/<base> を merge するだけ（push/CI なし）
#   final = gh pr ready 直後用: BEHIND なら merge→push→CI 待機。
#           合格条件は「BEHIND/DIRTY でない ＋ CI のジョブが全部そろって合格」（CLEAN は要求しない＝Approve 待ちの BLOCKED は正常）。
#           CI の判定は code-review.sh の wait_ci の 1 か所（I530）
#   dependabot = I803: Dependabot の PR を「マージしてよい」状態まで進める。BEHIND なら GitHub の上で取り込み（gh pr update-branch）、
#           PR の最新のコミットに対する CI を待ち、合格の前に状態と最新のコミットを読み直す（CI の途中で develop が進んだら繰り返す）。
#           手順は docs/runbooks/dependency-audit.md「続けてマージするとき（I803）」
#   merged = I803: ユーザーのマージを待つ。0=マージされた / 1=マージされずに閉じられた・取得の失敗 / 3=待ちの上限
# 終了コード: 0=続行OK / 1=STOP（コンフリクト・CI fail・DRAFT 残留・未知値） / 2=UNKNOWN 上限（続行可否をユーザー確認）
set -u

MODE="${1:?Usage: pr-base-sync.sh <sync|final|dependabot|merged> [PR番号]}"
case "$MODE" in sync|final|dependabot|merged) ;; *) echo "⚠️ MODE は sync / final / dependabot / merged のみ: $MODE"; exit 1 ;; esac
PR_NUM="${2:-}"
if [ "$MODE" = "dependabot" ] || [ "$MODE" = "merged" ]; then
  # 今のブランチの PR を推し量らない（別の PR に取り込み・合格を出さない）
  case "$PR_NUM" in ''|*[!0-9]*) echo "⛔ ${MODE} には PR 番号（数字）が要ります"; exit 1 ;; esac
elif [ -z "$PR_NUM" ]; then
  PR_NUM=$(gh pr view --json number -q .number) || { echo "⚠️ PR を特定できません"; exit 1; }
fi

RETRY_INTERVAL="${PBS_RETRY_INTERVAL:-5}"   # UNKNOWN/DRAFT 再取得間隔（秒）＝イシュー確定値
RETRY_MAX="${PBS_RETRY_MAX:-6}"             # 再取得回数（計30秒）＝イシュー確定値
LOOP_MAX="${PBS_LOOP_MAX:-3}"               # final・dependabot の BEHIND 追従再チェック上限
HEAD_WAIT_MAX="${PBS_HEAD_WAIT_MAX:-24}"    # dependabot: update-branch の後、最新のコミットが変わるまでの読み直し回数（既定 2 分）
MERGED_WAIT_TIMEOUT="${MERGED_WAIT_TIMEOUT:-3600}"   # merged: マージを待つ上限（秒）
MERGED_POLL_INTERVAL="${MERGED_POLL_INTERVAL:-30}"   # merged: 読み直しの間隔（秒）
# CI 待ちの判定・上限・間隔は code-review.sh の wait_ci（CI_WAIT_TIMEOUT・CI_POLL_INTERVAL）の 1 か所（I498・I530）
CR_SCRIPT="$(dirname "${BASH_SOURCE[0]}")/code-review.sh"

# PR の 1 つの欄（get_pr_field <欄> [jq の式]）。取得失敗・空値は return 1（fail-closed）。
# エラーメッセージは >&2（$() にキャプチャさせない）
get_pr_field() {
  local v
  v=$(gh pr view "$PR_NUM" --json "$1" -q "${2:-.$1}") || { echo "⚠️ $1 取得失敗" >&2; return 1; }
  [ -n "$v" ] || { echo "⚠️ $1 が空値" >&2; return 1; }
  printf '%s\n' "$v"
}

# I803: merged はユーザーのマージを待つだけ（取り込み・push をしない）ので、fork の確かめ・base の取得より前に分ける
if [ "$MODE" = "merged" ]; then
  waited=0
  while :; do
    ST=$(get_pr_field state) || { echo "⛔ state が取得できません"; exit 1; }
    case "$ST" in
      MERGED) echo "✅ #${PR_NUM} はマージされました"; exit 0 ;;
      CLOSED) echo "⛔ #${PR_NUM} はマージされずに閉じられました"; exit 1 ;;
      OPEN)   ;;
      *)      echo "⛔ state が想定外の値です: '${ST}'"; exit 1 ;;
    esac
    if [ "$waited" -ge "$MERGED_WAIT_TIMEOUT" ]; then
      echo "⚠️ #${PR_NUM} は ${MERGED_WAIT_TIMEOUT} 秒たってもマージされていません"; exit 3
    fi
    sleep "$MERGED_POLL_INTERVAL"
    waited=$((waited + MERGED_POLL_INTERVAL))
  done
fi

# I146: cross-repo（fork）PR ガード。MODE 分岐より前＝sync/final 共通で必ず走る。
# 自前でない PR に base 追従・push をしない（fail-closed: 取得失敗・空値・想定外値も STOP）。
CROSS=$(gh pr view "$PR_NUM" --json isCrossRepository -q .isCrossRepository) \
  || { echo "⛔ isCrossRepository の取得に失敗しました。STOP してユーザーに報告"; exit 1; }
case "$CROSS" in
  false) ;;   # 自前 PR → 続行
  true)
    echo "⛔ PR #${PR_NUM} は fork（外部リポジトリ）由来です。base 追従・push・CI 対応はしません。"
    echo "   外部からのコード寄稿は受け付けていません（CONTRIBUTING.md）。"
    echo "   方針コメント付きで close してください（docs/runbooks/workflow.md）。"
    exit 1 ;;
  *)
    echo "⛔ isCrossRepository が想定外の値です: '${CROSS}'。STOP してユーザーに報告"; exit 1 ;;
esac

BASE=$(gh pr view "$PR_NUM" --json baseRefName -q .baseRefName) || { echo "⚠️ baseRefName 取得失敗"; exit 1; }

get_status() { get_pr_field mergeStateStatus; }

# UNKNOWN（と final の DRAFT）は反映ラグの可能性があるためリトライして確定値を得る。
# 途中の取得失敗も return 1 で呼び出し元へ伝播する（fail-closed）
resolve_status() {
  local s i=0
  s=$(get_status) || return 1
  while [ "$i" -lt "$RETRY_MAX" ]; do
    case "$s" in
      UNKNOWN) ;;                                # 常にリトライ対象
      DRAFT) [ "$MODE" = "final" ] || break ;;   # sync では DRAFT は確定値（step 0 の正常状態）
      *) break ;;
    esac
    sleep "$RETRY_INTERVAL"; i=$((i+1))
    s=$(get_status) || return 1
  done
  echo "$s"
}

merge_base() {
  git fetch origin "$BASE" || { echo "⚠️ git fetch 失敗"; exit 1; }
  if ! git merge "origin/$BASE" --no-edit; then
    echo "⛔ マージコンフリクト。自動解決しません（fail-closed）。競合ファイル:"
    git diff --name-only --diff-filter=U
    git merge --abort
    echo "（作業ツリーは merge 前の状態に復元済み。解決方針をユーザーに確認してから再実行）"
    exit 1
  fi
}

# I530: CI 待ち。code-review.sh を関数だけ読み込む形（REVIEW_LIB_SOURCE_ONLY=1）で別の bash に読ませ、wait_ci を呼ぶ
# （同じシェルで読むと code-review.sh の set -euo pipefail がこのスクリプトに入るため）。
# 合格（戻り値 0 かつ CI_WAIT: OK）なら return 0。それ以外は理由を出して exit 1（止まる側）
# 2 つ目の引数（I803）: 比べるコミット。省くと wait_ci は手元の HEAD と比べる
run_wait_ci() {
  local log rc result limit
  log=$(mktemp) || { echo "⛔ 一時ファイルを作れません。STOP してユーザーに報告"; exit 1; }
  # 待ちの途中で止められても一時ファイルを残さない（I530 F2）。読み終えたら消して外す
  # shellcheck disable=SC2064  # 今の log の値で消す
  trap "rm -f '$log'" EXIT
  # shellcheck disable=SC2016  # 単一引用符の中は子の bash が展開する
  REVIEW_LIB_SOURCE_ONLY=1 bash -c '
    . "$1" || exit 4
    rc=0; wait_ci "$2" "$3" || rc=$?
    [ "$rc" -ne 3 ] || echo "CI_WAIT_LIMIT: ${CI_WAIT_TIMEOUT:-$CI_WAIT_TIMEOUT_DEFAULT}"
    exit "$rc"' _ "$CR_SCRIPT" "$PR_NUM" "${1:-}" 2>&1 | tee "$log"
  rc=${PIPESTATUS[0]}
  result=$(grep '^CI_WAIT: ' "$log" | tail -1)
  limit=$(sed -n 's/^CI_WAIT_LIMIT: //p' "$log" | tail -1)
  rm -f "$log"; trap - EXIT
  case "${rc}:${result}" in
    "0:CI_WAIT: OK")         return 0 ;;
    "3:CI_WAIT: TIMEOUT")    echo "⚠️ CI タイムアウト（${limit}秒）"; exit 1 ;;
    "1:CI_WAIT: FAIL")       echo "⛔ CI 失敗（上のチェックの一覧を見る）"; exit 1 ;;
    "1:CI_WAIT: NOT_PUSHED") echo "⛔ 手元のコミットが PR に送られていません（CI_WAIT: NOT_PUSHED）。push してから final をやり直す"; exit 1 ;;
    "1:CI_WAIT: NO_JOBS")    echo "⛔ PR で動くワークフローのジョブ名を読めません（CI_WAIT: NO_JOBS）。STOP してユーザーに報告"; exit 1 ;;
    4:*)                     echo "⛔ CI 待ちの処理（${CR_SCRIPT}）を読み込めません。STOP してユーザーに報告"; exit 1 ;;
    *)                       echo "⛔ CI 待ちが想定外の終わり方をしました（rc=${rc} ${result:-CI_WAIT 行なし}）。STOP してユーザーに報告"; exit 1 ;;
  esac
}

# I803: update-branch の後、PR の最新のコミットが OLD から変わるまで待ち、新しい値を出す。変わらなければ exit 1
wait_head_change() {
  local new i=0
  while :; do
    new=$(get_pr_field headRefOid) || { echo "⛔ PR の最新のコミットが取得できません" >&2; exit 1; }
    [ "$new" = "$1" ] || { printf '%s\n' "$new"; return 0; }
    i=$((i+1))
    if [ "$i" -gt "$HEAD_WAIT_MAX" ]; then echo "⛔ 取り込みの後も PR の最新のコミットが変わりません" >&2; exit 1; fi
    sleep "$RETRY_INTERVAL"
  done
}

if [ "$MODE" = "dependabot" ]; then
  AS=$(get_pr_field author,state '"\(.author.login) \(.state)"') || { echo "⛔ author・state が取得できません"; exit 1; }
  AUTHOR="${AS% *}"; ST="${AS##* }"
  [ "$AUTHOR" = "app/dependabot" ] || { echo "⛔ #${PR_NUM} は Dependabot の PR ではありません（author='${AUTHOR}'）"; exit 1; }
  [ "$ST" = "OPEN" ] || { echo "⛔ #${PR_NUM} は開いていません（state='${ST}'）"; exit 1; }
  [ "$BASE" = "develop" ] || { echo "⛔ #${PR_NUM} の宛先が develop ではありません（base='${BASE}'）"; exit 1; }
  # PASSED: CI が全部緑だった最新のコミット。CI の後はループの先頭で状態（BEHIND・UNKNOWN・DIRTY）を読み直し、
  # 最新のコミットが PASSED のままのときだけ合格にする（CI の途中で develop か PR が進んだら合格を出さずにやり直す）
  n=0; PASSED=""
  while :; do
    S=$(resolve_status) || { echo "⛔ mergeStateStatus が取得できません。STOP してユーザーに報告"; exit 1; }
    case "$S" in
      BLOCKED|UNSTABLE|CLEAN|HAS_HOOKS|BEHIND)
        H=$(get_pr_field headRefOid) || { echo "⛔ PR の最新のコミットが取得できません"; exit 1; }
        if [ "$S" != "BEHIND" ] && [ "$H" = "$PASSED" ]; then
          echo "✅ #${PR_NUM} はマージしてよい（develop を取り込み済み・CI 全部緑・${H}）"; exit 0
        fi
        if [ "$S" = "BEHIND" ] || [ -n "$PASSED" ]; then
          n=$((n+1))
          if [ "$n" -gt "$LOOP_MAX" ]; then echo "⛔ develop か PR が進み続けています（${LOOP_MAX} 回やり直し済み）。STOP してユーザーに報告"; exit 1; fi
        fi
        if [ "$S" = "BEHIND" ]; then
          gh pr update-branch "$PR_NUM" || { echo "⛔ gh pr update-branch に失敗しました"; exit 1; }
          NEW=$(wait_head_change "$H") || exit 1
          echo "✅ develop を取り込みました（${H} → ${NEW}）"
        else
          [ -z "$PASSED" ] || echo "↻ CI の途中で状態が変わりました（${PASSED} → ${H}）。待ち直します"
          run_wait_ci "$H"; PASSED="$H"
        fi ;;
      DIRTY)   echo "⛔ DIRTY（develop と食い違い、取り込めない）。ユーザーに PR へ @dependabot recreate のコメントを頼む"; exit 1 ;;
      DRAFT)   echo "⛔ DRAFT のままです。STOP してユーザーに報告"; exit 1 ;;
      UNKNOWN) echo "⚠️ UNKNOWN が ${RETRY_MAX} 回リトライ後も継続。少し置いてやり直す"; exit 2 ;;
      *)       echo "⚠️ 未知の mergeStateStatus: ${S}。STOP してユーザーに報告"; exit 1 ;;
    esac
  done
fi

if [ "$MODE" = "sync" ]; then
  # $() はサブシェルのため、resolve_status 内の失敗は || で親に伝播させる（fail-open 防止）
  S=$(resolve_status) || { echo "⛔ mergeStateStatus が取得できません。STOP してユーザーに報告"; exit 1; }
  case "$S" in
    BEHIND)  merge_base; echo "✅ base（origin/${BASE}）を取り込みました（push は step 3 の close コミットに相乗り）" ;;
    DIRTY)   echo "⛔ DIRTY（マージ不能・コンフリクト予測）。STOP してユーザーに報告"; exit 1 ;;
    UNKNOWN) echo "⚠️ UNKNOWN が ${RETRY_MAX} 回リトライ後も継続。続行可否をユーザーに確認"; exit 2 ;;
    *)       echo "✅ 追従不要（mergeStateStatus=${S}）" ;;   # CLEAN/HAS_HOOKS/BLOCKED/UNSTABLE/DRAFT
  esac
  exit 0
fi

# final モード
n=0
while :; do
  S=$(resolve_status) || { echo "⛔ mergeStateStatus が取得できません。STOP してユーザーに報告"; exit 1; }
  case "$S" in
    BEHIND)
      n=$((n+1))
      if [ "$n" -gt "$LOOP_MAX" ]; then echo "⛔ base が進み続けています（${LOOP_MAX} 回追従済み）。STOP してユーザーに報告"; exit 1; fi
      merge_base
      git push || { echo "⚠️ git push 失敗"; exit 1; }
      run_wait_ci ;;                               # 追従後に再チェック（ループ先頭へ）
    DIRTY)   echo "⛔ DIRTY（コンフリクト）。STOP してユーザーに報告"; exit 1 ;;
    DRAFT)   echo "⛔ Ready 化後も DRAFT のまま（gh pr ready が効いていない可能性）。STOP してユーザーに報告"; exit 1 ;;
    UNKNOWN) echo "⚠️ UNKNOWN が ${RETRY_MAX} 回リトライ後も継続。続行可否をユーザーに確認"; exit 2 ;;
    BLOCKED|UNSTABLE) run_wait_ci; echo "✅ CI 全グリーン（${S}＝Approve 待ち等）。マージ依頼へ進めます"; exit 0 ;;
    CLEAN|HAS_HOOKS)  run_wait_ci; echo "✅ ${S}（マージ可・CI 通過）。マージ依頼へ進めます"; exit 0 ;;
    *)       echo "⚠️ 未知の mergeStateStatus: ${S}。STOP してユーザーに報告"; exit 1 ;;
  esac
done
