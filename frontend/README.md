# 画面（frontend）

React + TypeScript の画面。組み立てと開発のサーバーは Vite、テストは Vitest（I551 で Create React App・Jest から移した）。
ふだんは Docker で動かす（`docker compose up -d --build --renew-anon-volumes`・`docs/runbooks/common-commands.md`）。

## コマンド

| コマンド | すること |
|---|---|
| `npm start` | 開発のサーバー（`http://localhost:3000`）。`/api` は `BACKEND_URL`（既定 `http://localhost:8000`）へ代理で渡す |
| `npm test` | テストを 1 回流す（`vitest run`）。1 つのファイルだけなら `npm test -- <ファイル>`、見張り続けるなら `npm run test:watch` |
| `npm run build` | 型チェックの後に本番用を `build/` に組み立てる |
| `npm run preview` | 組み立てた `build/` を手元で開く |
| `npm run lint` | ESLint（警告も 0 件でないと失敗） |
| `npm run typecheck` | 型チェックだけ（Vite の開発のサーバーは型を見ない） |

## 環境変数

- 画面に埋め込まれるのは `VITE_` で始まる値だけ: `VITE_API_BASE_URL`（API の基点。空なら同じ場所の `/api`）・`VITE_API_TIMEOUT`（ミリ秒）・`VITE_ENABLE_API_LOGGING`（`true` で通信をコンソールに出す）
- これらは画面を開いた誰でも読めるので、秘密を入れない（`rules/react-coding-standards-integrated.md` §11）
- I551 で名前を `REACT_APP_` から `VITE_` に変えた。手元の `.env.local` などに `REACT_APP_` の名前で置いた値は、名前を変えないと効かない
- 開発のサーバーの設定だけで使う値（画面には渡らない）: `BACKEND_URL`（代理の先）・`CHOKIDAR_USEPOLLING`（`true` で変更を見回りで見つける。WSL の Docker 向け）
