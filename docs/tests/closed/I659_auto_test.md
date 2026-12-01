# I659 自動テスト: 要らないテストを作らない基準を広げる

実行コマンド（例）: なし（変えるのは文書だけ。pytest・Vitest・E2E は CI が PR ごとに流す）

結果:
- backend: 変更なし（CI の結果を test-gate で記録）
- frontend: 変更なし（CI の結果を test-gate で記録）

## 決定論ゲート（自動実走）
- 置かない。変えるのは手順書・レビュー役・スキル・ひな形・規約の文言だけで、`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」（この計画で直す基準）のとおり、文言の書き換えはゲートにせずレビューと手動テスト（`docs/tests/open/I659_manual_test.md`）で見る

## 実行記録
- 2026-11-30 test-gate: `bash scripts/claude/gate-check.sh I659` → exit 0。決定論ゲートは無い。pytest・Jest・E2E は CI が成功（`CI_WAIT: OK`・`docs/reviews/I659_code_review_20261130_1640.md`）で、手元では流し直さない
- 2026-11-30 fix-loop（手動テスト No1 (b)・No3 の NG・code-review F1・F2）:
  - なぜ失敗したか: 「守りは規約と ESLint」をイシューの文から写し、ESLint の設定を開いて照らさなかった（`dangerouslySetInnerHTML` を止める規則は無い）。I652 の TC-02 の参照を例外の文の後ろに置き、「作る」例に読めた
  - 何を変えたか: `docs/runbooks/plan-writing-rules.md` の「作らない」の 4 つ目を「守りは規約 §11 とレビュー（§15 のレビューで見る範囲）」にし、TC-02 の参照を例の括弧の中へ移した。計画書の AC2・4 と手動テスト No1 の期待値も同じに直した（計画レビュー `docs/reviews/I659_plan_review_20261130_1652.md` OK）
  - セキュリティ上の考慮点: コードの守りは変わらない。事実でない守り（ESLint）を書くと、`dangerouslySetInnerHTML` のテストを省く誤解を招くので消した
  - 次回どう防ぐか: 手順書に「〜が守る」と書くときは、その道具の設定を開いて実在を確かめる（`plan-writing-rules.md`「規約と依存の照合」）。retro で扱う
  - 確かめた結果: 流すテストは無い（文書だけ）。手動テスト No1・No3 は次の test-gate でやり直す
- 2026-11-30 test-gate（2 回目）: `bash scripts/claude/gate-check.sh I659` → exit 0。決定論ゲートは無い。CI 成功（`CI_WAIT: OK`・`docs/reviews/I659_code_review_20261130_1703.md`）。手動テスト No1〜No3 は OK
- 2026-11-30 test-gate（3 回目・develop〔#656 の PR #660〕を取り込んだ後）: `bash scripts/claude/gate-check.sh I659` → exit 0。CI 成功（`CI_WAIT: OK`・`docs/reviews/I659_code_review_20261130_1752.md`）。手動テストの対象（手順書の「決定論テストの対象の選び方」の節・レビュー役 2 つの観点の行・スキル・ひな形・規約の参照）は、取り込みの前のコミット 740fd8aa と同じ（節は中身の指紋が一致・ほかのファイルの取り込みの差分は別の行だけ）。手動テスト No1〜No3 の 2 回目の結果（OK）をそのまま使う
