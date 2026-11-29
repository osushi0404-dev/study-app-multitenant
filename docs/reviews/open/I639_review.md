# I639 レビュー: イシューのコメントを流れの入力に入れ、計画の「別イシュー」の番号を確かめる

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動: CI 全緑（PR #646・1b6e024d。Harness Tests に test_i639_issue_comments.sh・test_i639_plan_followups.sh・test_i221_issue_source.sh を含む）。決定論ゲートは code-review（20261127_2033）が実走して OK
- 手動: No.2・No.3（Claude）OK。No.1（Human・`!` で実物の GitHub）OK（#645・#644）

## 計画との差分
- なし / あり（理由）

## ロールバック
-

## 自律判断の記録
- [plan] コメントは引用（`> `）にして「## GitHub のコメント」の節の下に置き、外の人・隠されたコメントは中身を出さない — 公開リポジトリで誰でもコメントでき、写しの節の切り出し（check-memo-body-paths.sh）と混ざらないため
- [plan] grill-me の書き戻し用に `raw-body` を足し、写しのファイルも新しいイシューの経路で扱う — `body` にコメントを付けると書き戻しで本文に二重に入るため（plan_I639.md 調査結果 4・5）
- [plan] 拾う語は「別イシュー・別のイシュー・後続」だけにし、誤検出は `起票しない: 理由` で通す — 直近 25 本の計画書で `起票` は 36 行の誤検出になるため（調査結果 6）
- [plan] 一覧 I221 の F5・F6・F9 と I546 の F9 を同梱し、ほかは残す — 計画書 9 の「一覧」の行
- [plan-review] Warning 3 件（手動 No.1 の件数の固定・自分の計画書の印・写しの判定が外れたとき）を計画書とテスト文書に反映し、再レビューはしない — 方式・範囲・受け入れ条件を変えない追記のため（計画変更記録）
- [implement] 既存の `test_i221_issue_source.sh` の FG-S3 の sed の式だけを `render body` の行に直した — 消した `field body` の行に当てていたため。守るものは同じ（計画変更記録）
- [implement] 自分の計画書の仕様の説明の 6 行に `（起票しない: このイシューの仕様の説明）` を付けた — 計画のステップ 5・手動 No.3
- [implement] /simplify で直した: 計画書の探し方を `find_plan_file` にそろえた・`body`/`raw-body` の枝を 1 つに・S4 を本物の `check-memo-body-paths.sh` で確かめる・S7 の重なった実行を外す・P9 の空の引数の渡し方（テストの誤り）— 重複と食い違いを減らすため
- [implement] /simplify で見送った: 後に回す項目の決まった節をひな形に作る案（方式と AC5 が変わる。今ある散文の計画書〔I466〕を拾えない）・写しの判定を番号の境だけにする案（I427 以上にも題名が `I###: ` の今までのイシューファイルがあり、分けられない）・`body` を本文のままにして `comments` を足す案（イシューの解決方針と違う）・python3 を 1 回にまとめる案（url と題名の検査を本文を出す前に行う順が崩れ、複雑になる。3 回 → 2 回で I221 F5 の主旨は満たす）・`raw-body` でコメントを読まない案（gh の呼び方が 2 つになるだけで得が小さい）・テストの共通部品化（既存の約 10 本も自前で持つ流儀。範囲の外）
- [review-gate] 1 回目の code-review.sh は CI_WAIT: TIMEOUT（exit 3）。実際の CI（run 45982288136）は 10 分で終わっていて Harness Tests が失敗していた（test_i569 の TC-09: check-plan-followups.sh の `I[0-9][0-9][0-9]` が 3 桁固定の書き方に当たった）。`I[0-9]+` に直して手元で test_i569・test_i639_plan_followups が PASS。待ち側が終わった実行を未完了と読み続けた原因は未調査（retro で扱う）。手順どおり 1 回だけ実行し直す — exit 3 の決まり
- [review-gate] code-review（20261127_2033）は FINAL_VERDICT: OK・RISK: NO・敵対的レビューは不要。台帳の Low 4 件（F1〜F4）は止めない指摘なので retro で振り分ける
- [test-gate] 手動 No.1 のコメントの無いイシューを #645（今はコメント 2 件）から #644（0 件）に替えた — 計画で決めた替え方（No.1 の手順）どおり

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: human-test
STAGE_DONE: human-test NEXT: retro
