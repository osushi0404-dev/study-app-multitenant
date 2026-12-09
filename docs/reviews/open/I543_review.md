# I543 レビュー: 新しく作った科目を組織の全員の「学ぶ科目」に入れる

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動: CI（PR #738・ebe163e3）が成功（review-gate の CI_WAIT: OK）。手元でも I543 の 11 件と関係する既存のテスト計 88 件が通った。失敗の注入 3 件（TC-04・05・07）は守りを外すと落ちた（`docs/tests/open/I543_auto_test.md`）
- 手動: Claude が Playwright MCP で No.1・No.2 とも OK（`docs/tests/open/I543_manual_test.md`）。人の手動テストは無い

## 計画との差分
- なし / あり（理由）

## ロールバック
-

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 上流のブランチの設定（`git push -u` の upstream）は `.git/config.lock` が残っていて書けなかったので、設定しないまま進めた（push は `origin <ブランチ>` を明示する）— ロックはほかの作業が持っている可能性があり、消すと壊しうるため
- [plan] I539 の TC-12（作った科目は学ぶ科目に増えない）を消す — 12-09 の grill-me のユーザー判断で決まりが逆になったため（確かめは I543 の TC-01）
- [plan] AC1 の画面の流れは E2E にせず、API の結合テストと Claude の画面確認で見る — E2E で組織 A に科目を作ると、TC-27（`user_c` の学ぶ科目 0 件）の前提を崩すため

STAGE_DONE: plan NEXT: plan-review
- [plan-review] Warning（TC-04・05・07 の失敗の注入の結果を記録に残す）は計画どおり実装の段階で結果欄に書く — 計画の方式・範囲は変わらないので再レビューしない

STAGE_DONE: plan-review NEXT: design-security-review
- [design-security-review] Blocker・High なし。Medium は計画の変更点 1・TC-02・TC-05・TC-09 で塞いでいるので計画は変えない — 組織は本文から決められない（SubjectSerializer に組織の欄が無い）ことを確かめた

STAGE_DONE: design-security-review NEXT: implement
- [implement] TC-04 の下準備を直した（先に 1 科目を持たせ、キャッシュに入ったことも確かめる）— 0 件はキャッシュに入らず、最初の形は守りを外しても通ったため（計画変更記録に記載）
- [implement] E2E の TC-10（TC-25 の直し）は手元で流さず CI で確かめる — 手元の e2e コンテナはパスキーの設定の上書きが要り、CI が PR ごとに流すため
- [implement] /simplify の 4 つの点検役の指摘のうち、キャッシュの消し方の重複（2 つの点検役が指摘）と計画に無い空の分岐だけ直した。2 関数の共通化・戻り値の削除・batch_size・組織の版数のキャッシュは見送った — 計画の形から外れるか、量の対策（後に回す項目）に当たるため
- [implement] 後から加わるメンバーに科目を選ぶ場所が無いと分かり、ユーザーに聞いた。「生徒が登録の画面で選ぶ形を別イシューで」と決まり、#744 を起票した（I543 の範囲は変えない）

STAGE_DONE: implement NEXT: review-gate
- [review-gate] 基本レビュー OK（Low 3 件は台帳へ）・敵対的レビュー 1 周目 OK（V1〜V3 確認済み）。develop に I735（I733）が入ったが、重なるファイルが無いので取り込みはマージ前の pr-base-sync に任せた

STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] No.2 は科目が 1 つだと保存できない（I494 の最低 1 つ）ので、2 つ目の科目を作ってから外す手順に調整した — 不具合ではなく今の決まりのため。クイズの画面のコンソールの ImageModal.tsx:48 の警告は既存のもので、retro で扱う

STAGE_DONE: test-gate NEXT: retro
