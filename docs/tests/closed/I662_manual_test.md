# I662 手動テスト: 画面の依存の致命的な脆弱性を 0 件にする（npm audit）

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | 本番の組み立てを Node.js 18 で流す: レビュー済みの HEAD（324e785f 以降は記録の場所だけ）の `frontend/` を `git archive HEAD frontend` で一時ディレクトリに出し、`docker run --rm -v <写し>:/app -w /app node:18-alpine@sha256:8d6421d6…（`frontend/Dockerfile:2` と同じ指紋） sh -c "npm ci --no-audit --no-fund && npm run build"` | 終了コード 0。ログに `Compiled successfully.` か `Compiled with warnings.` が出て、`Failed to compile` が出ない | Claude | OK（2026-12-02。exit 0・`added 1418 packages`・`Compiled successfully.`・`The build folder is ready to be deployed.`） | 当初の手順（`docker build -f frontend/Dockerfile`）は、この変更の前の develop でも `[eslint] Failed to load plugin 'security' … Cannot find module 'eslint-plugin-security'` で落ちた（本番の Dockerfile が `npm ci --only=production` で devDependencies を入れないのに、`package.json` の `eslintConfig` が devDependencies の `eslint-plugin-security` を使う。I013 から）。今回の変更と関係ない前からの不具合なので、確かめる中身（Node.js 18 で新しいロックファイルから本番の組み立てが通るか）を保ったまま手順を替えた。不具合は計画書の後に回す表へ |

## 画面確認
<!-- frontend/src を変えないイシューのため、画面確認の行は無し（依存の版だけの変更。開発サーバーを通る画面は CI の E2E が見る） -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  | 理由: `frontend/src` を変えない（依存の版だけ）。開発サーバーで画面が開けることは CI の E2E（`docker compose up` の frontend を通る）が見る |  |  |  |  |

結論: OK
