#!/usr/bin/env bash
# close 段階の記録の移し方（.claude/skills/close/SKILL.md の手順 1 から呼ぶ・I710）。
# イシュー・計画書・テスト文書・レビュー文書・時刻つきの監査記録を open/ から closed/ へ git mv し、計画書の
# 「## レビュー結果」のリンクを closed/ 向きに直す。
# スクリプトにした理由: 見張り（pretooluse_guard.py・I710）は git の引数に変数（"$f"）を書いた形を止めるので、
# ループで git mv する塊を Bash ツールに直接書けない。スクリプトの中の git はサンドボックスの中で動く（作業ツリーと
# 共有の .git にだけ書く。gh・docker・claude -p は使わない）。
# 使い方: bash scripts/claude/close-move-records.sh <番号（3 桁以上の数字・I は付けない）>
# 終了コード: 0 = 移した（イシューファイルが無いときは知らせて続ける）・1 = 番号の形が違う（何も動かさない）
set -uo pipefail
ISSUE_NUM="${1:-}"
# 番号が 3 桁以上の数字であることを確認（パストラバーサル防止）
if ! [[ "$ISSUE_NUM" =~ ^[0-9]{3,}$ ]]; then
  echo "⚠️ ISSUE_NUM が 3 桁以上の数字ではありません: $ISSUE_NUM" >&2
  exit 1
fi
cd "$(git rev-parse --show-toplevel)" || exit 1

# イシューファイル（I###.md 形式優先、旧 ###.md 形式にも対応）
if [ -f "docs/issues/open/I${ISSUE_NUM}.md" ]; then
  git mv -- "docs/issues/open/I${ISSUE_NUM}.md" docs/issues/closed/
elif [ -f "docs/issues/open/${ISSUE_NUM}.md" ]; then
  git mv -- "docs/issues/open/${ISSUE_NUM}.md" docs/issues/closed/
else
  echo "⚠️ イシューファイルが見つかりません（I${ISSUE_NUM}.md / ${ISSUE_NUM}.md）"
fi

# 計画書
if [ -f "docs/plans/open/plan_I${ISSUE_NUM}.md" ]; then
  git mv -- "docs/plans/open/plan_I${ISSUE_NUM}.md" docs/plans/closed/
fi

# テストケース（auto_test・manual_test の両ファイルを一括移動）
for f in docs/tests/open/I"${ISSUE_NUM}"_*.md; do
  [ -f "$f" ] && git mv -- "$f" docs/tests/closed/
done

# レビュー（ライフサイクルファイル IXXX_review.md）
for f in docs/reviews/open/I"${ISSUE_NUM}"_*.md; do
  [ -f "$f" ] && git mv -- "$f" docs/reviews/closed/
done

# timestamped 監査記録（直下）を closed/ へ回収（I065）
# glob は IXXX_{code,plan,issue}_review_<ts>.md に一致。
# IXXX_review.md（lifecycle・_review_ を含まない）には非マッチ＝誤回収しない。
PLAN="docs/plans/closed/plan_I${ISSUE_NUM}.md"
for f in docs/reviews/I"${ISSUE_NUM}"_*_review_*.md; do
  [ -f "$f" ] || continue
  base="$(basename "$f")"
  esc="${base//./\\.}"   # sed LHS 用に正規表現メタ文字 . をエスケープ
  # 案B(I069): 未追跡（issue-review 等＝案A' 経路）でも git mv が "fatal: not under version control" で
  # 失敗しないよう、mv の直前にその1ファイルのみを追跡化する。追跡済みファイルには no-op。
  git add -- "$f"
  git mv -- "$f" docs/reviews/closed/
  # plan 内 ## レビュー結果 リンクを closed/ 向きに更新（リンク切れ防止・Q3）
  if [ -f "$PLAN" ]; then
    sed -i "s#(\.\./\.\./reviews/${esc})#(../../reviews/closed/${base})#g" "$PLAN"
  fi
done
exit 0
