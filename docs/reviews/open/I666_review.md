# I666 レビュー: /signup の登録の流れ（シンプルな形）

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動: CI（PR #715・コミット 5fd1f155）で pytest・Vitest・E2E・型・リント・ビルドがすべて合格（review-gate の code-review.sh が CI_WAIT: OK を確かめた）。I666 の TC-01〜TC-25（TC-02b・TC-07b・TC-23d を含む）。決定論ゲートは無し（計画で作らない）
- 手動: Claude の 4 件はすべて OK（2026-12-08 10:18〜10:19・コミット 142f72cc・Playwright MCP）。No4 は前提（共有組織の科目 0 件）を満たせず、科目 1 件の状態で確かめた（0 件の案内は既存の分岐で、画面のテストが確かめる）。Human の項目は無い

## 計画との差分
- なし / あり（理由）

## ロールバック
-

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] ひとりで使う人の入れ先の組織はデータマイグレーションで用意し、登録の入力は challenge の行に持つ — 新しい表は第 3 段のメールの確認で作る。入力の差し替えを防ぐ
- [plan] `User.email` の一意は変えず、重複は「このメールアドレスは使えません」で止める — 重なりを許す変更は #622（メールアドレスで利用者を引く今の処理が壊れうる）
- [plan] 登録後の行き先はどちらもダッシュボード・画面の文言は設計書 4.2 に合わせる — ユーザーの指示「BP・UI/UX でベストなやり方」に基づく
- [plan-review] 計画レビュー（20261208_1000・HIGHRISK）の Warning 3 件は、方式・範囲を変えない追記なので計画変更記録に書き、再レビューはしない — plan-review のスキルの決まり
- [design-security-review] Blocker・High は 0 件。手動テスト No3 に組織名の文字の出力の確かめを足した — 攻撃シナリオ 9 は React の既定の守りで、決定論テストにしない（計画書の決まり）ので画面で見る
- [implement] ログインしていない人が /signup を直に開くとログイン画面へ移される件は、ログイン前の画面の一覧（`api.ts` の `publicPaths`）に `/signup` を足して通した。通知の Context がログイン前にも設定を読みにいく根本は直さない — 計画の範囲（登録）を守る。根本の直し（ログインしているときだけ読む）は retro で起票を判断する
- [implement] /simplify の指摘のうち、challenge の行を 1 回の INSERT にする・使わない定数と既定の書き出しを消す・使い方の名前と kind の値を 1 か所にする・管理コマンドの文を定数にする、を直した — 差分の中で閉じる整理
- [implement] /simplify の指摘のうち、パスキーの検証を組織・利用者を作る前に出す・登録直後の last_login の保存をまとめる・E2E の仮想の認証器・ユーザーID の検証・400 の欄の理由の読み取りの共通化は見送った — 今の差分の外（既存のパスキー・登録用リンク・会員登録の画面）に手が入る。retro で起票か一覧かを決める
- [implement] 手元の E2E で登録用リンクの TC-30 が落ちた（メンバーの表の 1 ページ目に新しい人が出ない）。今回の変更と関係しない既知の事情（I636 の記録・手元の DB にメンバーが溜まる）なので直さない — CI は毎回空の DB で流す
- [review-gate] CI の E2E（Playwright）が失敗したので fix-loop に回す — code-review.sh が CI_WAIT: FAIL（Backend Tests・Harness Tests はまだ動いていた）
- [fix-loop] CI の E2E の失敗（I539 の会員登録が古い入口の文を押していた）は、その E2E の入口を `/register` の直接の表示に変える案 A で直した — 診断レビュー PASS（docs/reviews/I666_fix_diagnosis_review_20261208_0936.md）。古い入口を残す案は計画の UI に反し、E2E を消す案は #668 まで回帰を失う
- [review-gate] 2 回目: E2E は合格・CI の Backend Tests が 2 件失敗（スロットルの設定の確定値・全経路の表に /signup の 3 本が無い）ので fix-loop に回す — CI_WAIT: FAIL
- [fix-loop] 2 回目: スロットルの確定値と全経路の表に /signup を足す案 A で直した。経路は表の決まり（番号を受け取らず中身も返さない → OUT_OF_SCOPE）に従い、境界は test_I666_signup.py が確かめると理由に書いた — 診断レビュー PASS（docs/reviews/I666_fix_diagnosis_review_20261208_0945.md）。ListCheck に入れる案は公開の共通の一覧に当てはまらず、テストを緩める案は守りを弱める
- [review-gate] 3 回目: CI は合格。コードレビュー（docs/reviews/I666_code_review_20261208_0950.md）が HIGH で、止める指摘 F1〜F3 を fix-loop に回す（F4〜F7 の Low は台帳に残し retro）
- [fix-loop] 3 回目: F1 は計画変更記録に理由を書く（テストは変えない）、F2 は 0027 で無効の共有組織を有効に戻す、F3 は complete でカテゴリーを行ロックで引き直して 400 にする案で直した — 診断レビュー PASS（docs/reviews/I666_fix_diagnosis_review_20261208_1002.md）。無効の組織も拾う案は is_active の意味を壊し、IntegrityError を受けるだけの案は無効化を防げない
- [review-gate] 4 回目: 差分のコードレビュー OK（docs/reviews/I666_code_review_20261208_1006.md）・敵対的レビュー 1 周目 OK（docs/reviews/I666_adversarial_review_20261208_1017.md・未検証 0・新しい High 以上 0）。残った Low 3 件（TC-09 の区別・ユーザー ID とメールの登録済みが分かる・共有組織の管理者から見える）は計画の後に回す項目・受け入れた残余リスクと同じなので retro で扱う
- [test-gate] 手動テスト No4 の前提（共有組織の科目 0 件）は、開発の DB に E2E の種データの科目が 1 件あって満たせなかった。科目を消すのはデータの削除（Danger Ops）なので行わず、今の状態で「メンバーとして入り、管理のメニューが出ない」ことを確かめた — 0 件の案内は I539 の既存の分岐で、画面のテストが確かめる。開発と E2E が同じ DB を使うので、手動テストの前提に E2E の種データが入り込む点は retro で扱う
- [test-gate] 確かめで作った利用者（tg_i666_org・tg_i666_solo）と組織「<b>太字</b>塾」は開発の DB に残した — 消すのはデータの削除。開発の DB の確かめ用のデータで害は無い
- [test-gate] 360px の科目管理で［科目を追加］のボタンの文字が 3 行に折り返して見えた（tg-no3-subject-mgmt-360.png）。I666 の変更ではない既存の画面なので retro で扱う

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
