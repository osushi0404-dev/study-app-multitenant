# I801 レビュー: 記事「Rethinking Claude Code best practices」の勧めとハーネスの照合の一覧を作る

## 変更概要
- 記事の 10 領域の勧めとハーネスの照合の一覧（`docs/proposals/I801_bp_article_audit.md`）を作る

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config: なし（一覧の文書と記録だけ）

## テスト結果
- 自動: なし（計画書 6）。CI は成功（review-gate の CI_WAIT: OK）
- 手動: No.1〜No.3・No.5（Claude）は OK（2 回）。No.4（Human）は develop の値を確かめた（main と 10-1 は未確認で残し、#805・#798 で確かめる）

## 計画との差分
- なし

## ロールバック
- PR を閉じる、またはマージ後に一覧のファイルを消す

## 自律判断の記録
- [plan] 控えを取った（backup_I801_before_20261218_023603.sql）
- [plan] `git push -u` の上流の設定が `.git/config.lock`（12-09 からある読み取り専用の空のファイル）で書けなかった。push そのものは成功。消すのはファイルの削除で承認制なので触らず、以後の push は `git push origin feature/I801-bp-article-harness-audit` の形にする — 上流が無くても push の宛先を明示すれば動く
- [plan-review] 計画レビュー OK（高リスク No）。Warning 3・Info 1 を直した（起票の時点・差分の範囲の TC・No.4 の対象・No.3 の終了コード）。方式・範囲・受け入れ条件は変えないので再レビューしない — findings への追記だけのため
- [implement] 記事は読み直さず、同じ日の全文の要約を使った — 同じ版を同じ日に読んでいるため（計画変更記録）
- [implement] 守りの違う点 6 つ（2-2・2-4・3-4・3-5・4-2・4-3）は既存のイシューに当たらないので、#805 を起票した — #786 は I774 のレビューの残りで範囲が違い、#787 は docker に絞っているため
- [implement] 8-4（人のレビューの数をリスクで変える）は見送りにした — 公開の個人のリポジトリで、ユーザーの承認がマージの唯一の守りのため
- [implement] /simplify は呼んだが、4 つの見直し役は起こさなかった — 差分は文書（一覧と記録）だけで、再利用・効率・深さの観点が当たるコードが無いため。一覧の中の重複（記事の要約がイシューと一覧の両方にある）は、一覧を自己完結させるために残した
- [review-gate] コードレビューの止めない指摘 F1〜F5（一覧の判定の誤り）は、手動テスト No.4 の結果を反映する fix-loop で一緒に直す — 判定の正しさは受け入れ条件 2 に関わり、retro では一覧（docs/proposals/）を直せないため（計画変更記録）
- [review-gate] コードレビュー OK（CI 成功・高リスクでない・敵対的レビューは不要）
- [human-test] No.4 はユーザーの返信（develop の画面の写し）を結果にした。main と 10-1 は返信が無いので未確認で残す（受け入れ条件どおり、確かめる先のイシューを一覧に書く）。結果を一覧に反映するため、計画のステップ 5 どおり fix-loop に進める（NG ではない）
- [fix-loop] 診断レビュー PASS の案 A で直した（一覧の判定を記事の勧めの形に揃え、F1〜F5 と手で確かめた結果を反映）— 案 B（結果だけ書く）は誤った判定が残り、受け入れ条件 2 を満たさないため
- [review-gate] 差分のレビュー OK（2 回目・CI 成功）
- [test-gate] 2 回目: Claude の分（No.1〜No.3・No.5）を流し直して OK。No.4（人）は前回の返信の結果をそのまま使い、依頼し直さない — NG ではなく、結果を一覧に反映するための fix-loop だったため
- [test-gate] 2 回目のコードレビューの止めない指摘 F6（6-3 の根拠の行）・F7（見張りが gh pr merge を許す形に入れている）・F8（7-4・7-5 も main は未確認）は、もう一周回さず retro に回す — どれも止める指摘ではなく、F7・F8 は #805 で扱う中身のため
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: human-test
STAGE_DONE: human-test NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
