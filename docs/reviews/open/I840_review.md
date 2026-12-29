# I840 レビュー: I814 のレビューの残り

## 変更概要
- ログアウトの E2E が、ほかのテストと共有する認証を無効にしないようにした。手元の E2E の手順書の足りない説明を補い、設定のテストに「壊した写しで落ちること」の確かめを組み込んだ

## 変更点
- `e2e/tests/auth.spec.ts`: ログアウトのテストが、その場で e2e_user_c としてログインしてからログアウトする
- `e2e/playwright.config.ts`: `workers: 1` のコメント（値は同じ）
- `docs/runbooks/frontend-verify.md` 8 節: 上書きのファイルを 3 行に統一・版がずれたときの落とし穴を追加
- `scripts/claude/tests/test_i187_frontend_verify_config.sh`: G0〜G4（失敗の注入）

## 影響範囲
- Backend/Frontend/DB: なし
- Config: E2E の設定のコメント・E2E のテスト・手順書・ハーネスのテスト

## テスト結果
- 自動: CI（PR #843）全ジョブ success・TC-01〜TC-04 OK
- 手動: No.1（見張りの実測・exit 12）OK・No.2（続けて 2 回）OK

## 計画との差分
- なし

## ロールバック
- PR を revert する

## 自律判断の記録
- [plan] 引数の後ろの文はイシュー番号ではなく申し送りとして扱い、#817 を取り込んだ develop からブランチを作った — ユーザーの指示
- [plan] 手元の E2E は既定のコマンドで流す — #817 でイメージと @playwright/test の版がずれ、project 指定の形はブラウザが見つからず落ちるため（実測）
- [plan] 版のずれの説明を手順書に足す。版そのものは変えない — #821（I835）の範囲のため
- [plan] 見張りの実測はユーザーに `!` で頼む — Claude の実行はサンドボックスの中で動き、npm への接続が止められて判定できないため（2 回試した）
- [plan] 付け替えの理由が表示されない件・I502 TC-13 の不安定さは後に回す項目にした — 範囲の外のため
- [plan] 見張りの実測は計画レビューの前に済ませた（exit 12・合格）— 止まらなければ計画が変わるため
STAGE_DONE: plan NEXT: plan-review
- [plan-review] 2 回続けて Blocker だったが、止めずに文書を直してもう一度レビューする — どちらも計画書の書き漏れで、要件・範囲を変えずに直せるため（安全側の選択肢がある）
- [plan-review] 3 回目で OK・高リスク No。Info 2 件は計画書・自動テスト文書に反映し、再レビューはしない — 方式・範囲・受け入れ条件を変えないため
STAGE_DONE: plan-review NEXT: implement
- [implement] /simplify の指摘のうち、手順書の上書きのファイルの一本化を採った — 見分けの手間と写しを無くせるため（計画変更記録）
- [implement] /simplify の指摘のうち、compose の entrypoint 化は後に回す項目へ、G0 の削除・失敗の注入の並列化・ログインの 3 行の関数化は見送った — 範囲の外／壊さない写しが通ることは計画の R3 で要る／どれも減る手間が小さい
STAGE_DONE: implement NEXT: review-gate
- [review-gate] 1 周目で OK・敵対的レビューは不要（高リスク No）。止める指摘なし
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] 人の手動テスト No.1 は計画の段階でユーザーが済ませた結果（exit 12）を使い、頼み直さない — 測ったのは develop の見張りで、このブランチは見張りを変えていないため
STAGE_DONE: test-gate NEXT: human-test
STAGE_DONE: human-test NEXT: retro
