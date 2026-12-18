# I808 レビュー: CI 全体（E2E を含む）の見直しと個別イシューの振り分け

## 変更概要
- CI 全体を 4 つの観点で洗い出し、既存の個別イシュー 13 件を振り分ける（記録: `docs/proposals/I808_ci_inventory.md`）

## 変更点
- `docs/proposals/I808_ci_inventory.md`（新規）: E2E が守る操作（足りない操作は高 2・中 4・低 5）・3 種のテストの重なり（無駄な重なりなし）・ジョブごとの時間（CI 中央値 286 秒・E2E 206 秒）・止め方（必須 9 件・E2E は必須済み）・13 件の振り分け（閉じる 2〔#576・#443〕・まとめる 2〔#606・#739〕・残す 9）・道具の調査（入れるもの無し）

## 影響範囲
- Backend/Frontend/DB/Config: なし（記録だけ）

## テスト結果
- 自動: 決定論のテストは作らない（`docs/tests/open/I808_auto_test.md`）
- 手動: No.1〜3 すべて OK（Claude・2026-12-18）。Human の項目なし
- CI: 成功（review-gate で確認）

## 計画との差分
- あり: 成果物の置き場所を docs/reviews/open/ から docs/proposals/ に変えた（fix-loop・計画変更記録）

## ロールバック
- 記録ファイルを revert する。各イシューへのコメントは訂正のコメントを足す

## 自律判断の記録
- [plan] イシュー本文の「E2E が必須チェックに入っていない」は誤り（2026-12-06 に登録済み・`gh pr checks 804 --required` で確認）。計画の調査結果 4 に訂正を書き、#576 を「確かめて閉じる」の候補にした — 設計確認メモの「止める」はすでに満たされており、要件は変わらないため止めずに進めた
- [plan] 結果の正を記録ファイルに置き、各イシューへのコメントは retro で投稿する — GitHub への書き込みの時点の決まり（`docs/runbooks/workflow.md`）に合わせるため
- [plan] 規約（rules/ の 2 つ）は、アプリのコードを変えないので当たる節が無い — 計画の調査結果 5
- [plan-review] 計画レビュー OK。Warning 2 件は計画書に追記で対応し、再レビューはしない — 方式・範囲・受け入れ条件を変えないため
- [implement] /simplify の 4 つのレビュー役は起こさなかった — 差分が記録の文書（Markdown）だけで、コードの重複・効率・深さの観点が当たらないため
- [implement] 道具の調査の結果、入れる道具は無し。計画変更記録・計画レビューのやり直しは不要 — 計画のステップ 6 の「入れるものが出たら」に当たらないため
- [fix-loop] F2（科目を作るの誤り）を案 A で直した。同じ原因の「組織の情報を直す」も直し、件数を数え直した（F1 の件数の誤りもこれで解消） — 同じ原因の誤りを retro でコメントしないため。F3・F4 は止める指摘ではないので fix-loop では直さず、retro でコメントの前に直す
- [fix-loop] 成果物を docs/proposals/ に移した（案 A） — 記録の場所の中の直しを差分のレビューが見ず、F2 が閉じないため
- [fix-loop] 止める指摘ではない台帳の F3（#443 の数字）・F4（#429 の理由の矛盾）も直した — 移した後は retro が記録の場所の外を書けず、各イシューに投稿するコメントの誤りを直せる最後の段階がここになるため（止める指摘だけを直す決まりからの逸脱）
- [test-gate] gate-check の dirty は、作業の前からあるユーザーのメモ（docs/proposals/simple_pattern_check_20261212.md・未追跡）だった。確かめの間だけスクラッチパッドへ移し、終わったら戻した（中身は触っていない） — このメモの扱いの前例（I757・I759）に合わせた
- [test-gate] 手動テスト No.3 の期待結果に docs/proposals/ の成果物を足した（台帳の F5） — fix-loop で置き場所を変えた計画変更記録に合わせるため

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
