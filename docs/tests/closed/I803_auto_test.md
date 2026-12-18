# I803 自動テスト: Dependabot の PR を続けてマージするときの進め方

実行コマンド（例）: `bash scripts/claude/tests/test_pr_base_sync.sh`

結果:
- backend: 対象外（変更なし）
- frontend: 対象外（変更なし）
- ハーネス（TC-01）: OK（`RESULT: OK (26+20 cases, 72 assertions)`）

| TC | 内容 | 期待 | 結果 |
|---|---|---|---|
| TC-01 | `test_pr_base_sync.sh`: 既存の T1〜T26・FG1・FG2 に、D1〜D13（`dependabot`）・M1〜M3（`merged`）・W1（`wait_ci` の比べる相手）と失敗の注入 FG3（合格の前の読み直しを消した写しで D4・D5 が NG）・FG4（作者の確かめを消した写しで D7 が NG）を足す。ケースごとの期待は計画書 4 の変更 3 の表 | exit 0（`RESULT: OK`）。FG3・FG4 は壊した写しが合格してしまうことを確かめて OK を出す | OK |

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_pr_base_sync.sh
```

## 実行記録
- 2026-12-18 implement: `bash scripts/claude/tests/test_pr_base_sync.sh` → exit 0（`RESULT: OK (26+20 cases, 72 assertions)`）
- 2026-12-18 review-gate: 決定論ゲート `bash scripts/claude/tests/test_pr_base_sync.sh` を `code-review.sh` が実走して合格（`docs/reviews/I803_code_review_20261218_0256.md`）。CI（Harness Tests を含む）も全部緑
- 2026-12-18 test-gate: 委譲された重いテストは無い（追加の実行なし）
