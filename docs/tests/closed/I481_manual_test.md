# I481 手動テスト: アプリの「今日」を日本時間の日付にそろえ、書き方の誤りを機械で止める

手動テストは無し。日付の決め方は時刻を固定した自動テスト（TC-01〜TC-11）で、書き方の誤りの止め方は構文木のテスト（TC-12）と CI の ruff（TC-13）・失敗の注入（TC-14）で確かめる。画面（`frontend/`）は変えない。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | （手動の確かめは無い） | 自動テストの結果（`docs/tests/open/I481_auto_test.md`）と CI の Backend Tests・backend-lint が合格 | Claude | OK（2026-12-16・`gh pr checks 782` で Backend Tests・Backend Lint & Security を含む 13 件すべて pass。コミット 6ca29e7b） | 人の手動テストは無い |

結論: OK
