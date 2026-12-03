# I683 手動テスト: 画面の Node.js を 26 に上げ、React Router を 7 に上げて本番の high の脆弱性を消す

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | ブランチの `frontend/` の写しを `node:26-alpine@sha256:0b8e30cad39525bc7475b098af04fae90f37a981945a51bc129288087ec9129f` の中に移し、`npm ci` の後に `npm audit --omit=dev --json > /tmp/a.json` を流し、`node -e 'const d=require("/tmp/a.json");const n=Object.keys(d.vulnerabilities).filter(k=>k.includes("react-router")).length;console.log(n,d.metadata.vulnerabilities.critical);process.exit(n===0&&d.metadata.vulnerabilities.critical===0?0:1)'` で数える | 出力が `0 0` で終了コード 0（`react-router` を含む項目が 0 個・critical が 0 件）。今の develop で流すと `2 0` で終了コード 1 | Claude | OK（2026-12-03 test-gate・fa1d50ed）: 出力 `0 0`・終了コード 0 | 受け入れ条件 1・V3 |
| 2 | ブランチの `frontend/` で本番の Dockerfile を組み立てる（`docker build -f frontend/Dockerfile frontend`）。同じことを develop の `frontend/` の写しでも行い、落ちたときの文言を比べる | 土台に `node:26-alpine` を取り込む。落ちる場合、ブランチと develop の両方で落ちる理由が `eslint-plugin-security` を読めないこと（ESLint の設定の読み込みの失敗）だけで、Node.js や `react-router` の名前を含む新しいエラーが出ない | Claude | OK（2026-12-03）: ブランチは `node:26-alpine@sha256:0b8e30…129f` を取り込み、`npm ci --only=production` は通り、`npm run build` が `[eslint] Failed to load plugin 'security' declared in 'package.json': Cannot find module 'eslint-plugin-security'` で落ちた。develop の写し（`node:18-alpine`）も同じ段・同じ文言で落ちた。Node.js・react-router の名前を含む新しいエラーは無い | 受け入れ条件 2（前からの不具合は #551） |
| 3 | 開発の Docker を標準の起動（`docker compose up -d --build --renew-anon-volumes`）で作り直し、`docker compose exec frontend node --version` と `docker compose exec frontend npm ls react-router-dom` を流す | `v26.` で始まる。`react-router-dom@7.18.7` | Claude | OK（2026-12-03）: `v26.14.0`・`react-router-dom@7.18.7`（画面のポート 3030） | 受け入れ条件 2 |
| 4 | Playwright MCP で、ログインしないで `/statistics` を開く。ログインの画面で `e2e_user_a@example.com` でログインする | `/login` に移り、ログインの画面が出る。ログインすると `/statistics` に戻り、統計の画面が出る | Claude | 途中（2026-12-03）: ログインしないで `/statistics` を開くと `/login` に移り、ログインの画面が出た。ログインは `POST /api/auth/login/` が 400 で進めず。このワークツリーの DB に `e2e_` の利用者がいない（利用者は 1 人だけ）ため。`seed_e2e` の後に続ける | 受け入れ条件 3（戻り先・守られたページ） |
| 5 | No.4 に続けて、メニューから「ダッシュボード」「問題管理」「設定」を順に押す。最後に `/no-such-page` を開く | 押すたびに URL が `/dashboard`・`/quiz-management`・`/settings` に変わり、各画面の見出しが出る。`/no-such-page` は `/dashboard` に移る。コンソールに `error` が無い（ログイン前の `/api/settings/` の 401 は既知） | Claude |  | 受け入れ条件 3（移動・知らない道筋） |
| 6 | ログアウトして、`/login` から `e2e_user_c@example.com`（一般ユーザー）でログインし、`/quiz-management` を開く | ログインすると `/dashboard` が開く。`/quiz-management` を開くと、URL は `/quiz-management` のまま、問題管理の一覧は出ず、赤い注意の枠に「このページにアクセスする権限がありません。管理者権限が必要です。」が出る（`OrgAdminRoute` の今の遮り方） | Claude |  | 受け入れ条件 3（守られたページへの入り方） |
| 7 | `gh issue view 551 --json title,body` と `gh issue view 562 --json title,body` を読む | #551 のタイトル・実装対象・受け入れ条件に Node.js 26 への版上げが無く、関連資料に「I683（#683）で済んだ」とある。#562 のタイトルと本文が「7 から」で、手引きが 7→8 | Claude |  | 受け入れ条件 4 |

## 画面確認
<!-- frontend/src を変えたイシューでは 1 行以上必要（test-gate 段階の check-frontend-evidence.sh が確かめる）。
     画像の列は .evidence/I###/ 直下のファイル名（カンマ区切り）。確かめられない理由があるときは「理由: …」。
     書き方: docs/runbooks/frontend-verify.md -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

結論: OK / NG
