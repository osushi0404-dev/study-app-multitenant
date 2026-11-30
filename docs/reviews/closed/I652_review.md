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

## 振り返り

### かんたんなまとめ
#### 良かった点
- 3 つの画面の解説を、小さな部品 1 つにまとめて直した（理由: 3 か所の出し方がずれず、テストも部品で 1 回守れる）
- 先にテストを書き、直す前は落ち、わざと壊すとまた落ちることを確かめた（理由: 見かけだけ合格するテストにならない）
- 3 つの画面と、スマホの幅（360px）を、実際のブラウザで確かめた。AI の問題作成は、外の AI を呼ばずに応答を差し替えて確かめた（理由: 人に頼まずに、全部の画面の見え方を見られた）

#### 今回の問題への直接の対処
- レビューで、テストの名前と中身が少し合っていない点が 2 つ見つかった（どちらも軽い）。止めるほどではないため、テストを全部書き換える予定の #551 に「一緒に直す」とコメントした

#### 同じ問題を次回から防ぐ改善
- なし。途中のつまずき（ファイルの改行の種類が変わった・ビルドの点検が古い結果を出した・パイプを付けたコマンドが失敗した）は、どれもその場で気づいて直し、手戻りが無かったため、新しい決まりは足さない

### 詳細
#### 良かった点
- 共通の部品 `ExplanationText` で 3 か所をそろえた。テーマで変える案は問題文・選択肢まで変わるので採らなかった（/simplify の高さの点検も同じ判断）
- TDD（Red → Green）と FG（指定を外す・HTML として読み込む形にする）で、TC-01〜TC-05 が仕様を確かめていることを確かめた
- Playwright MCP で 3 画面・改行なし・幅 360px を確かめた（`page.route` で生成の応答を差し替え）

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | ドキュメント（テスト） | TC-03 の名前と入力・TC-02 の 2 つ目の確かめが、守る中身と少しずれた（F1・F2・Low） | #551 にコメントで同梱（Vitest への移行で同じファイルを書き換える） |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| - | - | 該当なし（どのつまずきも、その場で捕まり手戻りが無かった。手順 2.7 の 2 問目で見送り） | - | - |

#### 見送り
- 文字列で書き直すと CRLF が LF に変わる: 差分の行数ですぐ気づいた（実害なし）
- ビルドの ESLint の古い結果: `npx eslint` ですぐ切り分けた（実害なし・1 回だけ）
- パイプ付きの docker・gh・git: 既知の決まり（I599）で、その場で直した
- 観点の確かめ: セキュリティ（文字のまま出す・TC-02）・規約（MUI の `sx`・部品の分け方）・アクセシビリティ（文字の色と大きさは同じ）に残りなし。security-review は高リスクでないため走っておらず、残余リスクの処遇・設計ルールの昇格は対象外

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

- [retro] 台帳の残り: F1・F2（どちらも Low・再現なし・アプリ本体のテスト）→ #551 にコメントで同梱 — テストを Vitest に移すときに同じファイルを書き換えるので、そこで直すのがいちばん手間が少ない
- [retro] 計画の後に回した項目 0 件（`check-plan-followups.sh` exit 0）
- [retro] 改善案「Python の文字列で書き直すと CRLF のファイルの改行が LF に変わる」: 見送り — 差分の行数ですぐ気づいて元に戻し、手戻りが無かった。pre-commit・レビューでも見える
- [retro] 改善案「ビルドの ESLint が古い結果を出した」: 見送り — `npx eslint` で直接確かめてすぐ切り分けられ、実害が無かった。起きた回数も 1 回
- [retro] 改善案「`| tail` などを付けた docker・gh・git がサンドボックスの中で動いて失敗した」: 見送り — 既知の決まり（I599・コマンドを単体で流す）で、その場で直した
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
- [review-gate] 判定 OK・高リスクでない（敵対的レビューは不要）。Low 2 件（F1 TC-03 の名前と入力・F2 TC-02 の 2 つ目の確かめの守りの弱さ）は直さず retro に回す — 止める指摘ではなく、台帳に残る
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] 画面の確かめは implement で行った結果を使う — 確かめた画面のコードとレビュー済みの HEAD（b8d5ace9）の frontend の差分が空（git diff で確認）。Human の項目は無い
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
- [close] develop への追従は不要（BLOCKED＝承認待ち）・gate-check OK。記録を closed へ移し、PR の説明をひな形で埋めた
STAGE_DONE: close NEXT: merge
