# I659 自動テスト: 要らないテストを作らない基準を広げる

実行コマンド（例）: なし（変えるのは文書だけ。pytest・Vitest・E2E は CI が PR ごとに流す）

結果:
- backend: 変更なし（CI の結果を test-gate で記録）
- frontend: 変更なし（CI の結果を test-gate で記録）

## 決定論ゲート（自動実走）
- 置かない。変えるのは手順書・レビュー役・スキル・ひな形・規約の文言だけで、`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」（この計画で直す基準）のとおり、文言の書き換えはゲートにせずレビューと手動テスト（`docs/tests/open/I659_manual_test.md`）で見る

## 実行記録
- 2026-11-30 test-gate: `bash scripts/claude/gate-check.sh I659` → exit 0。決定論ゲートは無い。pytest・Jest・E2E は CI が成功（`CI_WAIT: OK`・`docs/reviews/I659_code_review_20261130_1640.md`）で、手元では流し直さない
