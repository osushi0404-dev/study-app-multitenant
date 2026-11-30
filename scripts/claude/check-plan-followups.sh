#!/usr/bin/env bash
# check-plan-followups.sh — 計画書の「### 後に回す項目」の表の行に、行き先の番号が付いているかを確かめる（I639・I656）
#
# 使い方: bash scripts/claude/check-plan-followups.sh I###
#   計画書は git ルートの docs/plans/{open,closed}/plan_I###.md（連番 plan_I###_N.md があれば最新）。呼び出し元は retro の手順 4-1。
#   表の書き方の決まりは docs/runbooks/plan-writing-rules.md の 9（形はひな形 docs/plans/templates/plan_template.md）。
# 読むのは、行頭の「### 後に回す項目」の見出しから次の見出しまでの、行頭の | で始まる行だけ（表の外の文・字下げした行は読まない）。
# 拾う行:
#   - 行き先（2 つ目の列）が #数字 1 つでない行。ただし項目と行き先の両方が「なし」の行は通す（1 つ目の列が「項目」の行は見出しとして飛ばす）
#   - 見出しが無い・表に項目の行が無い計画書（パスだけの行で知らせる）
# 出力: 拾った行ごとに「<計画書のパス>:<行番号>: <行>」。gh・ネットワークを使わない。書くのは標準出力・標準エラーだけ。
# 終了コード: 0=拾う行なし / 1=拾う行あり / 2=使えない（引数の形・計画書が無い・git の外）
set -uo pipefail

HEADING='### 後に回す項目'

die() { echo "⛔ check-plan-followups: $*" >&2; exit 2; }

ISSUE="${1:-}"
[[ "$ISSUE" =~ ^I[0-9]{3,}$ ]] || die "不正なイシュー番号です（期待する形: I###）: '${ISSUE}'"
ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || die "git リポジトリの中で実行してください"
cd "$ROOT" || die "git ルートに移れません: $ROOT"

# 計画書の探し方（open/closed・連番の plan_I###_N.md の最新）は code-review.sh の find_plan_file の 1 か所にそろえる
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=scripts/claude/code-review.sh disable=SC1091  # -x なしの単体の検査でもたどらない（読み込み先は別に検査される）
REVIEW_LIB_SOURCE_ONLY=1 . "$SCRIPT_DIR/code-review.sh" || die "code-review.sh を読み込めません"
PLAN="$(find_plan_file "$ISSUE")"
[ -n "$PLAN" ] || die "計画書が見つかりません: plan_${ISSUE}.md"

hits="$(awk -v path="$PLAN" -v heading="$HEADING" '
  function trim(s) { gsub(/^[[:space:]]+|[[:space:]]+$/, "", s); return s }
  /^#/ {
    insec = (trim($0) == heading)
    if (insec) found = 1
    next
  }
  !insec || !/^\|/ { next }
  /^\|[-:| ]*-[-:| ]*\|[[:space:]]*$/ { next }  # 区切りの行（- を含む。空の行〔|  |  |  |〕は区切りにしない）
  {
    split($0, col, "|")
    item = trim(col[2]); dest = trim(col[3])
    if (item == "項目") next                    # 見出しの行
    rows++
    if (dest ~ /^#[0-9]+$/) next
    if (item == "なし" && dest == "なし") next
    print path ":" NR ": " $0
  }
  END {
    if (!found) print path ": 「" heading "」の表がありません"
    else if (!rows) print path ": 「" heading "」の表に行がありません"
  }
' "$PLAN")" || die "計画書を読めません: $PLAN"

[ -z "$hits" ] && exit 0
printf '%s\n' "$hits"
echo "→ 各行の行き先に、起票か同梱をした先の #番号 を 1 つ書く。表が無い・行が無いときは docs/runbooks/plan-writing-rules.md の 9 の形で表を足す（retro の手順 4-1）" >&2
exit 1
