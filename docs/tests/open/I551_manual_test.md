# I551 手動テスト: 画面のビルドとテストの土台を Vite・Vitest に移す

前提: 開発の Docker を標準の起動（`docker compose up -d --build --renew-anon-volumes`・`docs/runbooks/frontend-verify.md` 3）で作り直してから行う。違反の見本などの一時のファイルはスクラッチパッドに置き、作業ツリーに作らない。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `docker compose exec -T frontend npm audit` | 最後の行が `found 0 vulnerabilities`・終了コード 0（受け入れ条件 5） | Claude |  |  |
| 2 | 違反を 1 つずつ含む 4 つの見本を、`docker compose exec -T frontend npx eslint --max-warnings 0 --stdin --stdin-filename <名乗る場所>` に標準入力で流す: (a) `src/components/LintProbe.tsx` に `useEffect` の中で使う値を依存の配列に入れない部品 (b) `src/components/LintProbe.tsx` に `if` の中で `useState` を呼ぶ部品 (c) `src/utils/lintProbe.ts` に `eval(input)` を書いた関数 (d) `src/components/__tests__/LintProbe.test.tsx` に `const { getByText } = render(<div>a</div>);` を書いたテスト | どれも終了コード 1。出力の規則の名前が (a) `react-hooks/exhaustive-deps` (b) `react-hooks/rules-of-hooks` (c) `security/detect-eval-with-expression` (d) `testing-library/prefer-screen-queries`（受け入れ条件 7・計画書 V3） | Claude |  |  |
| 3 | `docker compose exec -T frontend npm run build` の後、次の 4 つを 1 つずつ流す: `grep -rqF your-production-domain.com frontend/build/assets`・`! grep -rqF backend:8000 frontend/build/assets`・`! grep -rqF BACKEND_URL frontend/build/assets`・`! grep -rqF CHOKIDAR frontend/build/assets` | 4 つとも終了コード 0（1 つ目: `.env.production` の `VITE_API_BASE_URL` が埋め込まれている。2〜4 つ目: 設定の中だけの値が入っていない・計画書 V4）。終わったら `frontend/build/` を消す | Claude |  |  |
| 4 | `docker build --tag i551-production-check frontend` の後、`docker run --rm --entrypoint ls i551-production-check /usr/share/nginx/html` と `docker run --rm --entrypoint sh i551-production-check -c "test ! -e /app"` | 組み立てが終了コード 0。`ls` に `index.html` と `assets` が出る。`/app`（組み立ての段の部品の置き場）が無い（終了コード 0）。終わったらイメージを消す（受け入れ条件 6・計画書 V6） | Claude |  |  |
| 5 | Playwright MCP で `http://localhost:<docker compose port frontend 3000 のポート>/login` を開き、確かめ用の利用者でログインする（`docs/runbooks/frontend-verify.md` 5） | ダッシュボード（見出し「ダッシュボード」）が開く。`browser_network_requests` で、ログインとダッシュボードの通信が画面と同じ場所の `/api/...` で 200 を返す。`browser_console_messages` に error が無い（受け入れ条件 3） | Claude |  |  |
| 6 | `docker compose --profile e2e run --rm e2e`（手元の e2e コンテナ・画面を `http://frontend:3000` で開く） | Playwright の結果がすべて passed（失敗 0）。画面が 403（`Blocked request. This host ("frontend") is not allowed.`）で開けない失敗が無い（受け入れ条件 4・計画書 R3） | Claude |  |  |
| 7 | PR の CI の結果を `gh pr checks` と各ジョブのログで見る | `Frontend Tests` のログに `Test Files  33 passed (33)` と 234 以上の `passed`。`Frontend Production Build`・`Frontend Lint & Security`・`Frontend Type Check`・`E2E Tests` が成功。`Frontend Lint & Security` のログの監査のコマンドが `npm audit --audit-level=high`（受け入れ条件 1・2・4・5・6） | Claude |  |  |

## 画面確認
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

結論: OK / NG
