# I808 レビュー: CI 全体（E2E を含む）の見直しと個別イシューの振り分け

## 変更概要
- CI 全体を 4 つの観点で洗い出し、既存の個別イシュー 13 件を振り分ける（記録: `docs/reviews/open/I808_ci_inventory.md`）

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config: なし（記録だけ）

## テスト結果
- 自動: 決定論のテストは作らない（`docs/tests/open/I808_auto_test.md`）
- 手動:

## 計画との差分
- なし

## ロールバック
- 記録ファイルを revert する。各イシューへのコメントは訂正のコメントを足す

## 自律判断の記録
- [plan] イシュー本文の「E2E が必須チェックに入っていない」は誤り（2026-12-06 に登録済み・`gh pr checks 804 --required` で確認）。計画の調査結果 4 に訂正を書き、#576 を「確かめて閉じる」の候補にした — 設計確認メモの「止める」はすでに満たされており、要件は変わらないため止めずに進めた
- [plan] 結果の正を記録ファイルに置き、各イシューへのコメントは retro で投稿する — GitHub への書き込みの時点の決まり（`docs/runbooks/workflow.md`）に合わせるため
- [plan] 規約（rules/ の 2 つ）は、アプリのコードを変えないので当たる節が無い — 計画の調査結果 5
- [plan-review] 計画レビュー OK。Warning 2 件は計画書に追記で対応し、再レビューはしない — 方式・範囲・受け入れ条件を変えないため

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
