# I652 レビュー: 解説の改行を画面に出す

## 変更概要
- 解説の文を改行の位置で行を分けて出す部品 `ExplanationText` を足し、クイズの画面・問題管理のプレビュー・AI の問題作成の 3 か所で使う。手順書の古い 1 文を直す

## 変更点
- `frontend/src/components/ExplanationText.tsx`（新規）: `Typography body2` に `white-space: pre-line`・`overflow-wrap: anywhere`
- `frontend/src/pages/QuizSession.tsx`・`frontend/src/components/ProblemPreview.tsx`・`frontend/src/components/AIQuestionGenerator.tsx`: 解説の文を `ExplanationText` に置き換え
- テスト: `ExplanationText.test.tsx`（新規・TC-01〜03）・`ProblemPreview.test.tsx`（TC-04）・`QuizSession.test.tsx`（TC-05）
- `docs/runbooks/worktree.md:270`: 「画面は今のところ解説の改行を出さない…」→「画面は解説の改行をそのまま改行として出す（#652）」

## 影響範囲
- Backend/Frontend/DB/Config: Frontend の 3 画面の解説の表示だけ。Backend・DB・設定は変えない

## テスト結果
- 自動: 手元で対象 3 ファイル 26 件合格・FG 済み。CI 成功（review-gate の `CI_WAIT: OK`）。TC-06・TC-07 は exit 0。gate-check OK
- 手動: Playwright MCP で 3 画面・改行なし・幅 360px を確かめて OK（`docs/tests/open/I652_manual_test.md`）

## 計画との差分
- なし（テストの要素の探し方を、計画の関数から Testing Library の `getDefaultNormalizer` の指定に替えた。確かめる中身は同じ）

## ロールバック
- PR を戻す（revert）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 3 か所を共通の部品 `ExplanationText` に置き換え、`white-space: pre-line`・`overflow-wrap: anywhere` で出す — 出し方をそろえ、改行の無い解説の見た目を変えないため（計画書 9）
- [plan] AI の問題作成の画面は部品のテストを足さず、画面の確かめで応答を差し替えて見る — 今テストが無く、作ると範囲に比べて重いため（計画書 6）
- [plan-review] 判定 OK・Info 3 件は直さない — 行番号の指し先・FG の記録・360px の切り分けで、どれも実装と test の記録で足りる
- [implement] テストの要素の探し方を `getDefaultNormalizer({ collapseWhitespace: false })` にそろえた — /simplify の指摘（同じ関数の探し方が 3 か所にあった）。公式の指定で済み、確かめる中身は変わらない
- [implement] /simplify の残りの指摘は直さない — TC-01 と TC-03 をまとめる案は TC の番号を保つため、画面のテストの `pre-line` の確かめを外す案は再発防止（TC-04・TC-05）を保つため、`sx` を外に出す案は効果がほぼ無いため
- [implement] TC-02 の確かめを `container.querySelector` から `not.toContainHTML` に替えた — ESLint（testing-library/no-container・no-node-access）。部品を一時的に HTML として読み込む形にして落ちることを確かめた
- [implement] ビルドは ESLint を別に流したうえで `DISABLE_ESLINT_PLUGIN=true` で確かめた — ビルドの ESLint が古い結果（`AIQuestionGenerator.tsx` の行番号が 1 ずれた「未定義」）を出した。同じファイルを `npx eslint` で直接見て問題が無いことを確かめた
- [implement] 画面の確かめ用の科目と 3 問は API で作って消した — 開発の DB の組織 A だけ。消した結果はどれも 204

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
- [review-gate] 判定 OK・高リスクでない（敵対的レビューは不要）。Low 2 件（F1 TC-03 の名前と入力・F2 TC-02 の 2 つ目の確かめの守りの弱さ）は直さず retro に回す — 止める指摘ではなく、台帳に残る
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] 画面の確かめは implement で行った結果を使う — 確かめた画面のコードとレビュー済みの HEAD（b8d5ace9）の frontend の差分が空（git diff で確認）。Human の項目は無い
STAGE_DONE: test-gate NEXT: retro
