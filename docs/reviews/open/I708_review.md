# I708 レビュー: 「幹を先に・細部は後」をアプリ開発の原則にし、計画・レビュー・grill-me に当てはめる

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config: なし（手順書・レビュー役の指示・grill-me・ひな形・提案の文書だけ）

## テスト結果
- 自動: TC-01 OK（参照 10 か所すべて exit 0）・TC-02 OK（CI の Harness Tests を含む全ジョブ pass・fix-loop で固定した文章を作り直した後）
- 手動: 1・2 とも OK（Claude・新しい計画レビュー役に見本の計画を読ませ、後に回したレート制限は止めず、組織で絞ることを後に回した計画は Blocker で止めた）

## 計画との差分
- なし

## ロールバック
- このブランチのコミットを revert する（文書だけ）

## 自律判断の記録
- [plan] 原則の本文の置き場所を `docs/runbooks/plan-writing-rules.md` の新しい節にした — 計画を書く側と計画レビュー役が必ず読む文書で、後に回す項目の表の決まりと同じ場所に置けば写しが要らない。workflow.md・品質基準の文書には参照の 1 行だけを足す
- [plan] レビュー役がアプリのイシューかを見分ける手がかりを変更のパスにした — レビュー役は GitHub のラベルを読めない
- [plan] コードレビュー役・敵対的レビュー役は、後に回した項目で止めうると確かめたので観点を足す — 計画書の調査結果 3・4
- [plan-review] 計画レビューの Warning 2 件（混在の扱い・TC-01 のまとめた grep）は計画書とテスト文書に入れ、Info 2 件は対応不要とした（grill-me は 1 文の追加で 500 行を超えない・効き目の測定は retro の中の確認）— 方式・範囲・受け入れ条件を変えないので再レビューしない
- [implement] `/simplify` は 4 つの手分けを起こさず、自分で差分（文書 10 ファイル・41 行）を読んだ — 文書だけの小さな差分で、手分けの費用に見合わない。直す点なし（レビュー役 3 つと grill-me の後に回す側の短い一覧は、各役が自分のファイルだけで判断できるよう計画 4-3〜4-6 で決めたもの）
- [fix-loop] CI の Harness Tests の失敗（TC-14pin workflow_stop_conditions）は、固定した文章を `--update` で作り直す案 A で直した（診断レビュー PASS）— workflow.md の段落は計画で決めた意図した変更で、固定の仕組みが想定する更新の手順どおり。段落を消す案は止める条件の正と原則が食い違って読まれる
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
