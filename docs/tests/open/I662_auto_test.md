# I662 自動テスト: 画面の依存の致命的な脆弱性を 0 件にする（npm audit）

実行コマンド（例）: 依存の版だけを変えるので、新しいテストは作らない（理由は計画書の 6）。pytest・Jest・E2E は CI が PR ごとに流すのを正とする

結果:
- backend: 変更なし（CI の結果を見る）
- frontend: TC-01・TC-02 を CI で見る

| TC | 対象 | 確かめ方 | 期待値 | 実行の時点 | 結果 |
|---|---|---|---|---|---|
| TC-01 | 監査の判定（受け入れ条件 1） | 手元: `frontend/` で `npm audit --audit-level=critical --omit=dev`（ステップ 3 で 1 回）。CI: `ci.yml` の `frontend-lint` ジョブの `npm audit` の段 | 手元・CI とも exit 0。`npm audit --omit=dev --json` の `metadata.vulnerabilities.critical` が 0 | 実装のステップ 3・review-gate の CI 待ち | 実装前のため未実行（計画時の写しでの試しは exit 0・critical 0） |
| TC-02 | 動きが変わらない（受け入れ条件 2） | CI の `Frontend Type Check`・`Frontend Lint & Security`・`Frontend Tests`・E2E のジョブ | すべて success（`npm ci` がロックファイルと食い違わずに通ることを含む） | review-gate の CI 待ち | 実装前のため未実行 |
