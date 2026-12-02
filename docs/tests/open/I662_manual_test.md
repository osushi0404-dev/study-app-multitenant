# I662 手動テスト: 画面の依存の致命的な脆弱性を 0 件にする（npm audit）

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | 本番のイメージを組み立てる: `docker build -f frontend/Dockerfile -t i662-frontend-prod frontend`（Node.js 18・`npm ci --only=production` → `npm run build`） | 終了コード 0。組み立てのログに `Compiled successfully.` か `Compiled with warnings.` が出て、`Failed to compile` が出ない。組み立てた後、`docker image rm i662-frontend-prod` で片付ける | Claude |  | CI に本番の組み立てのジョブが無く、本番の組み立てで使う terser の更新は CI を通らないため（計画書の調査結果 7） |

## 画面確認
<!-- frontend/src を変えないイシューのため、画面確認の行は無し（依存の版だけの変更。開発サーバーを通る画面は CI の E2E が見る） -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  | 理由: `frontend/src` を変えない（依存の版だけ）。開発サーバーで画面が開けることは CI の E2E（`docker compose up` の frontend を通る）が見る |  |  |  |  |

結論: OK / NG
