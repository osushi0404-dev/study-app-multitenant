# I662 自動テスト: 画面の依存の致命的な脆弱性を 0 件にする（npm audit）

実行コマンド（例）: 依存の版だけを変えるので、新しいテストは作らない（理由は計画書の 6）。pytest・Jest・E2E は CI が PR ごとに流すのを正とする

結果:
- backend: 変更なし（CI の結果を見る）
- frontend: TC-01・TC-02 とも OK（下の表）

## 実行記録
- 2026-12-02 implement: `npm audit --prefix frontend --audit-level=critical --omit=dev` → exit 0
- 2026-12-02 review-gate: `bash scripts/claude/code-review.sh I662` → CI_WAIT: OK（324e785f）・FINAL_VERDICT: OK
- 決定論ゲート（自動実走）: 無し（計画書 6）

| TC | 対象 | 確かめ方 | 期待値 | 実行の時点 | 結果 |
|---|---|---|---|---|---|
| TC-01 | 監査の判定（受け入れ条件 1） | 手元: `frontend/` で `npm audit --audit-level=critical --omit=dev`（ステップ 3 で 1 回）。CI: `ci.yml` の `frontend-lint` ジョブの `npm audit` の段 | 手元・CI とも exit 0。`npm audit --omit=dev --json` の `metadata.vulnerabilities.critical` が 0 | 実装のステップ 3・review-gate の CI 待ち | OK: 手元（2026-12-02 implement・exit 0）・CI の `Frontend Lint & Security` success（review-gate の CI_WAIT: OK・324e785f） |
| TC-02 | 動きが変わらない（受け入れ条件 2） | CI の `Frontend Type Check`・`Frontend Lint & Security`・`Frontend Tests`・E2E のジョブ | すべて success（`npm ci` がロックファイルと食い違わずに通ることを含む） | review-gate の CI 待ち | OK: CI の全ジョブ success（review-gate の CI_WAIT: OK・324e785f） |
