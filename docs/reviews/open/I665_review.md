# I665 レビュー: 「公式」の組織と、ひとりの利用者に公式の科目・問題を見せる仕組み

## 変更概要
- （実装後に書く）

## 変更点
- （実装後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: 計画書 3 のとおり（実装後に差分を書く）

## テスト結果
- CI: 全ジョブ合格（review-gate 3 回目・CI_WAIT: OK）。1 回目は E2E の auth.spec.ts（I539 の流れ）が落ち、fix-loop で書き換えた
- 手元: backend 全体 1049 passed・Vitest 70 passed・`npm run build` 成功・TC-16c の失敗注入を確かめた
- 手動テスト（すべて Claude・Playwright MCP）: No 1〜6 と 1b すべて OK（`docs/tests/open/I665_manual_test.md`）

## 計画との差分
- なし（実装後に更新）

## ロールバック
- 計画書 7 のとおり（PR の revert・`migrate accounts 0027`）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 例外の条件を `learning_org_id` の 1 か所にし、読み取りの 6 か所を置き換える — 条件を散らすと境界が食い違う（規約 §5）
- [plan] ひとりの利用者は `role='user'`・書き込みは `IsOrgAdmin` で本人だけの組織を断る — 設計書 2・9.1、画面を変えずに管理の入口が出ない
- [plan] 公式の組織のカテゴリーは無効の `official`・種類は `corporate` — `category` は必須で、「個人利用」と呼ばない（#665 のコメントの訂正）・`/signup` の選択肢に出さない
- [plan] 操作の記録・自動削除などからの除外・以前の形の利用者のメニュー・2 人目の管理者は後に回す — 幹を先に（I708）
- [plan-review] 2 回目の計画レビュー（HIGHRISK）の Warning はテストの書き方だけを直し、再レビューしない — 方式・範囲・受け入れ条件を変えない（plan-review の決まり）
- [design-security-review] Blocker 0 件。科目の一覧のキャッシュのキーと絞り込みに同じ読む組織を使うことを必須の防御条件に加えた — キャッシュが当たったときは組織で絞り直さないため

- [implement] `IsOrgAdmin` は本人だけの組織の利用者だけを断り、組織の無い管理者は今までどおり通す（絞り込みで何も当たらない） — 計画 4-4 の範囲。最初の形は組織の無い管理者も 403 にして既存の I446 のテスト（200・[]）を落とした
- [implement] /simplify の指摘のうち、tenant_scope の使われない再エクスポート・公式のカテゴリーの定数の分け方・組織名の長さをモデルから読む、の 3 つを直した — 振る舞いを変えない整理
- [implement] /simplify の指摘のうち見送ったもの: 共有の「個人用」組織の管理コマンドの削除（片付けは #668 の範囲）／learning_org_id の結果を覚えておく（tenant_scope の「境界の判定にキャッシュを使わない」方針。増えるのはひとりの利用者だけの小さな 1 クエリ）／画面の印を「頼める管理者がいるか」に替える・IsOrgAdmin を User のプロパティにする（計画 4-4・4-6 の方式を変える）／公式の組織を探す処理の共通化（is_active を見るかどうかが用途で違う）／登録用リンクの出力の共通化（既存の 2 コマンドにまたがる）／subject_service の二重の確認（警告のログの出し方が変わる） — 計画の範囲・方式を保つ
- [review-gate] CI の E2E Tests (Playwright) が失敗（run 47997766839）。fix-loop に回す — review-gate の決まり（CI_WAIT: FAIL）
- [fix-loop] CI の E2E の失敗（auth.spec.ts の I539 の流れ）は、テストを I665 の決めごとに合わせて書き換える案 A で直した（診断レビュー PASS）。TC-30 の flaky は既知の不安定さで I665 と関係しないので直さない — アプリは決めたとおりに動いていて、テストが古い前提を確かめていた
- [fix-loop] コードレビュー F2 は案 A（`seed_e2e` が管理者のいない公式の組織に E2E の管理者を足す・開発で入る手順を手順書に書く・開発の公式の組織に E2E の科目が足されるのは受け入れ）で直した（診断レビュー PASS）。台帳の F1（問題の作者の ID が組織をまたいで見える・Medium・止めない）は直さず retro に回す — fix-loop が直すのは止める指摘だけ
- [review-gate] 基本レビュー OK（3 回目・止める指摘なし）、敵対的レビュー 1 周目 OK（`docs/reviews/I665_adversarial_review_20261208_1526.md`）。PR コメントの投稿は PR を取れず失敗したが、止めない決まりなので進む — review-gate §3-4
- [test-gate] 手動テスト 1b（公式の科目が 0 件）は、implement の画面確認（公式の組織が無い状態）の結果で OK とし、test-gate では作り直さなかった — 0 件の状態を作るには開発の DB の E2E の科目を消す必要があり（データの削除）、同じ表示は TC-11・TC-19・TC-20 で固定済み

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
