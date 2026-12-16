# I551 計画書: 画面のビルドとテストの土台を Vite・Vitest に移す（Create React App・Jest をやめる）

## 基本情報
- **計画書ID**: plan_I551
- **関連イシュー**: #551
- **Draft PR**: #690
- **作成根拠資料**: docs/issues/open/I551.md（起点イシュー・GitHub #551 の本文の写し）
- **実装後評価**: docs/reviews/open/I551_review.md
- **作成日**: 2026-12-04

## 1. 背景/目的
- 画面は Create React App（`react-scripts` 5.0.1・非推奨で更新が止まっている）で組み立て、Jest 27 でテストしている。規約（`rules/react-coding-standards-integrated.md` §1・§14・§16）の前提の Vite・Vitest・user-event 14 に移す。画面の動きは変えない
- あわせて、イシューのコメントで同梱した分（本番の Dockerfile が組み立てで落ちる・CI に本番の組み立てのジョブが無い・`overrides` の見直し・`@types/node` のずれ・`ExplanationText.test.tsx` の 2 件・I683 の Jest のつなぎ）を片付ける
- 監査の合格の線は「指摘 0 件（重さを問わない）」、CI が止める水準は high に上げる。対応するブラウザは Vite の標準にする（イシューの設計確認メモ・2026-12-04）

### 調査結果
**原因の概要**: 画面を組み立てる道具（Create React App）が古くなって更新が止まり、その中の部品に弱点が 24 件たまっている。道具を今の標準（Vite・Vitest）に取り替えれば、弱点は 0 件になり、規約とのずれも無くなる。

**詳細**:
1. **監査**（`frontend/` で `npm audit`・2026-12-04）: 24 件（high 10・moderate 4・low 10・critical 0）。`package-lock.json` から依存元をたどると、24 件と `overrides` の 4 つ（`nth-check`・`postcss`・`underscore`・`websocket-driver`）はすべて `react-scripts` の下。`--omit=dev` でも同じ 24 件になるのは、テストの道具・型・`react-scripts` が `dependencies` にあるため（`frontend/package.json:5-35`）
2. **写しでの移行の試し**（`frontend/` を作業用の場所に写して実施・手元の Node.js 24.14.1・2026-12-04）:
   - 入れた組み合わせ: vite 8.4.1・@vitejs/plugin-react 6.3.1・vitest 5.1.2・jsdom 31.0.1・@testing-library/react 16.3.3・@testing-library/user-event 14.6.14・eslint 10.16.0・typescript-eslint 8.74.0・eslint-plugin-react-hooks 7.1.1・eslint-plugin-security 4.2.1・eslint-plugin-testing-library 7.16.3・eslint-plugin-import-x 4.18.1・globals 17.15.0。`npm install` は前提の食い違い（peer）なしで入り、**`npm audit` は 0 件**
   - 型チェック（TypeScript 4.9.5 のまま・`tsconfig.json` は変えない）: `vitest/globals`・`vite/client` の型は `/// <reference types>` で読め、`import type { Mock, Mocked } from 'vitest'` も解決する。テストの `jest.` を `vi.` に、jest-dom を `@testing-library/jest-dom/vitest` にすると **exit 0**
   - Vitest: 機械的な置き換え（`jest.fn`→`vi.fn` など・`jest.requireActual` → `await vi.importActual`）だけで 234 件中 214 件が通った。落ちた 20 件（7 ファイル）は、user-event 14 の操作が Promise を返すのに待たずに次を確かめていたため（例: `Statistics.test.tsx:170-171` の `userEvent.click` の直後の `toHaveBeenCalledWith`）。操作を `await` にすると **33 ファイル・234 件すべて通り、処理されない例外も 0**。I683 が `setupTests.ts` に足した `TextEncoder`・`TextDecoder` と Web Crypto の補いは、jsdom 31 では要らなかった（消しても通る）
   - @testing-library/react 14 のままだと、その下に @testing-library/dom 9 が別に入り（user-event 14 は dom 10 を使う）2 つの版が並ぶ。16（React 18 にも対応・peer は dom ^10）に上げると 1 つにそろう
   - 組み立て（`vite build`）: 通る（1.8 秒）。出力は 1 つの塊が 1.6MB（gzip 480KB）で、500KB を超えると警告が出る（失敗にはならない。画面ごとの分割〔規約 §10 の `lazy`〕はこのイシューの範囲外・下の「後に回す項目」）
   - 環境変数: `VITE_API_BASE_URL=`（空）を環境に置いて開発の形で組み立てると、`.env.development` の `http://localhost:8000` は使われない（環境の値が `.env` の値より優先される。今の `docker-compose.yml:125` の `REACT_APP_API_BASE_URL=` と同じ働き）。置かないと `.env.development` の値が入る
   - ESLint 10: Create React App の規則（`eslint-config-react-app` 7.0.1 の `index.js`・`jest.js`）を取り出して移すと、`src/` で違反 0。警告は「使われていない無視の注記」10 件だけ（ESLint 9 から既定で知らせる）: `security/detect-object-injection` 6 件（`AIQuestionGenerator.tsx:90`・`AccessibilityProvider.tsx:125`・`UserCreate.tsx:60,69`・`UserEdit.tsx:112,121`。セキュリティのプラグイン 4 で誤検知が減った）と `no-bitwise` 4 件（`Login.test.tsx`・`Settings.test.tsx`。この規則はもともと有効でない）。CI の書式 `-f github-actions`（`eslint-formatter-github-actions`）も ESLint 10 で動く
   - 型チェックで `vite.config.ts` を見ようとすると、TypeScript 4.9 の `moduleResolution: node` では `vite`・`@vitejs/plugin-react`（`exports` だけで型を出す）を解決できない。TypeScript 5 の `bundler` が要る（#560）
3. **ESLint の土台の選び方**（npm の公開情報・2026-12-04）:
   - ESLint 9 系の最後の公開は 9.39.5（2026-07-10）。10.0.0 は 2026-02-06 公開で、前の大きな版の保守は 6 か月なので 9 系は保守が終わっている → 10 系にする
   - ESLint 10 に対応をうたうもの: `typescript-eslint`・`eslint-plugin-react-hooks`・`eslint-plugin-testing-library`・`eslint-plugin-import-x`（`eslint-plugin-import` の後継）。うたわないもの: `eslint-plugin-react`（peer `^9.7` まで）・`eslint-plugin-jsx-a11y`（`^9` まで）・`eslint-plugin-import`（`^9` まで）。Vitest 用の `@vitest/eslint-plugin` は TypeScript 6 以上を求める（TypeScript 4.9 と入れると `ERESOLVE`）
   - Create React App の規則 159 個のうち、移せるのは 104 個（基本 74 のうち非推奨の書式の規則 5 個を除く 69＋置き換え 2・`@typescript-eslint` 7・`react-hooks` 2・`import` 4 → `import-x` 4・`testing-library` 19 のうち 17〔改名 2・廃止 2〕）。移せないのは `react` 13・`jsx-a11y` 17・`flowtype` 3（Flow は使っていない）・`jest` 10
4. **CRA の名残と消費の箇所**（`grep -rnE "react-scripts|REACT_APP_|setupProxy|WATCHPACK|CHOKIDAR|jest|Jest|watchAll|npm test|audit-level|%PUBLIC_URL%"`。閉じた記録・`dev_diary`・`node_modules` を除く）:
   - 画面: `frontend/package.json`（scripts・`jest`・`eslintConfig`・`browserslist`・`overrides`）・`frontend/src/setupProxy.js`・`frontend/src/setupTests.ts`・`frontend/src/react-app-env.d.ts`・`frontend/src/services/api.ts:22,23,50,69,82,142,146`・`frontend/src/utils/apiResponseUtils.ts:127`（`process.env.NODE_ENV`）・`frontend/.env.development`・`frontend/.env.production`・`frontend/public/index.html`（`%PUBLIC_URL%` 13 か所）・`frontend/README.md`（CRA のひな形の説明）・テスト 33 ファイル（`jest.` 345 か所・`userEvent.` 167 か所〔16 ファイル〕）
   - Docker: `docker-compose.yml:125-128`（`REACT_APP_API_BASE_URL`・`CHOKIDAR_USEPOLLING`・`WATCHPACK_POLLING`）・`frontend/Dockerfile:11`（`npm ci --only=production`）・`frontend/docker-entrypoint.sh:4-5`（webpack のキャッシュ `node_modules/.cache` を消す）。`frontend/` に `.dockerignore` が無く、手元で組み立てると `COPY . .` がホストの `node_modules` を持ち込む
   - CI: `.github/workflows/ci.yml:128`（監査 `--audit-level=critical --omit=dev`）・`:144-145`（`Jest`・`CI=true npm test`）・`.github/workflows/dependency-audit.yml:76`（PR の監査と同じ条件の定期の監査）
   - 文書・スキル: `docs/runbooks/dependency-audit.md:11`・`docs/runbooks/common-commands.md:79`（「react-scripts 5 の制約で TypeScript 4.9」）・`docs/runbooks/frontend-verify.md:29,80`（型エラーのオーバーレイ。Vite の開発サーバーは型を見ない）・`.claude/skills/implement/SKILL.md:31`（`--watchAll=false --testPathPattern`）・`:91`（`react-scripts build`）・`.claude/skills/fix-loop/SKILL.md:53`・`.claude/skills/test-gate/SKILL.md:3,30`（「Jest」）・`rules/react-coding-standards-integrated.md:208`（§16 の #551 の行）
   - ハーネスのテスト: `scripts/claude/tests/test_i109_dependency_audit.sh:49` が、`dependency-audit.yml` と `ci.yml` の両方に `--audit-level=critical --omit=dev` がそのまま入っていることを確かめている（PR の監査と定期の監査の条件が同じかのペアの確かめ・I109）。条件を変えると落ちるので、新しい条件に直す（変更点 10）。`scripts/claude/tests/test_pretooluse_container_guard.sh:577` の `npm audit --audit-level=critical --omit=dev` は見張りが通すかを確かめる見本のコマンドで、監査の条件とは関係しないので変えない
   - 変えないもの: `docs/runbooks/common-commands.md:43`（`CI=true frontend npm test -- <ファイル>` は Vitest でもそのまま動く）・`scripts/claude/lint-frontend.sh`（`npm run lint` を呼ぶだけ）・`.pre-commit-config.yaml`（同じ）・`e2e/`（別の道具）・閉じた記録
5. **E2E の入口**: CI の E2E は `http://localhost:3000`（`.github/workflows/e2e.yml:55`）、手元の e2e コンテナは `http://frontend:3000`（`docker-compose.yml:217`）で画面を開く。Vite 6 以降の開発サーバーは、`localhost`・IP 以外の名前（Host ヘッダー）を既定で 403 で断る（`server.allowedHosts`・DNS リバインディングの対策）。そのため `frontend` を許す名前に足す。手元で開発サーバーを起こして確かめる試しは、自動の承認の判定で止められたので、test-gate の手動テスト No.6（手元の e2e コンテナ）で確かめる
6. **規約との照合**: §0（Vite 8.3・Vitest 5.1）・§1（ビルドは Vite・テストは Vitest＋RTL＋user-event 14）・§11（`VITE_` の値は誰でも読める。今の 3 つ〔API の基点・時間切れ・通信のログ〕に秘密は無い）・§14（`userEvent.setup()`）・§16（#551 の行）。TypeScript 4.9 は #560 の範囲で、このイシューでは上げない（調査結果 2 で 4.9 のまま型チェックが通ることを確かめた）。MSW（§14）は #511
7. **今の CI の状態**: develop の最新の CI（I683 のマージ後）は画面のジョブがすべて緑。Jest は 33 ファイル・234 件

## 2. 受け入れ条件
- [ ] `frontend/package.json` に `react-scripts`・Jest の設定（I683 のつなぎを含む）・`browserslist`・`overrides` が無く、`npm run build`・`npm test`・`npm run typecheck`・`npm run lint` が Vite・Vitest・ESLint 10 で通る
- [ ] 画面のテストがすべて Vitest で通り、数が減っていない（33 ファイル・234 件以上）
- [ ] 開発の Docker で、画面から API への通信が今と同じ道筋（画面と同じ場所の `/api` → `backend:8000`）で通り、ログインするとダッシュボードが開く
- [ ] E2E が CI（`localhost:3000`）でも手元の e2e コンテナ（`frontend:3000`）でも通る
- [ ] `frontend` で `npm audit`（devDependencies を含む全部）の指摘が 0 件。CI と定期の監査が、devDependencies を含めて high 以上で止める
- [ ] 本番の `frontend/Dockerfile` が組み立てまで通り、CI のジョブが PR ごとにそれを確かめる
- [ ] ESLint が今の規則（移せる 104 個と `react-hooks/exhaustive-deps` の error・セキュリティの推奨）で `src/` のコードとテストを実際に見ている（違反を入れると落ちる）
- [ ] 対応するブラウザが Vite の標準（`build.target` の既定）で、`@vitejs/plugin-legacy` を入れていない

## 3. 影響範囲
- Backend: なし
- Frontend:
  - 依存と設定: `frontend/package.json`・`frontend/package-lock.json`・`frontend/vite.config.ts`（新規）・`frontend/eslint.config.mjs`（新規）・`frontend/index.html`（`frontend/public/index.html` から移す）・`frontend/src/vite-env.d.ts`（新規・`frontend/src/react-app-env.d.ts` を消す）・`frontend/src/setupProxy.js`（消す）・`frontend/src/setupTests.ts`・`frontend/.env.development`・`frontend/.env.production`・`frontend/README.md`・`frontend/.dockerignore`（新規）
  - コード: `frontend/src/services/api.ts`・`frontend/src/utils/apiResponseUtils.ts`・無視の注記を消す 6 ファイル（`frontend/src/components/AIQuestionGenerator.tsx`・`frontend/src/components/AccessibilityProvider.tsx`・`frontend/src/pages/UserCreate.tsx`・`frontend/src/pages/UserEdit.tsx`・`frontend/src/pages/__tests__/Login.test.tsx`・`frontend/src/pages/__tests__/Settings.test.tsx`）
  - テスト: `frontend/src/**/__tests__/*.test.ts(x)` の 33 ファイル（`jest` → `vi`・user-event 14）・`frontend/src/components/__tests__/ExplanationText.test.tsx`（I652 の F1・F2）
- DB: なし
- Config/Infra:
  - `docker-compose.yml`（画面の環境変数）・`frontend/Dockerfile`（`npm ci` で全部入れる）・`frontend/Dockerfile.dev`（変えない。入口のスクリプトと、新しい `.dockerignore` が `COPY . .` に効くが、開発のコンテナはフォルダごと重ねるので動きは変わらない）・`frontend/docker-entrypoint.sh`（Vite のキャッシュを消して `npm start`）
  - `.github/workflows/ci.yml`（テストの手順・監査の水準・本番の組み立てのジョブ）・`.github/workflows/dependency-audit.yml`（監査の水準）・`scripts/claude/tests/test_i109_dependency_audit.sh`（監査の条件のペアの確かめを新しい条件に）
  - 依存の変更の波及: 開発の Docker（`Dockerfile.dev` の `npm install`）と本番の Docker（`Dockerfile` の `npm ci`）が `package*.json` を読む。開発の Docker は `node_modules` を名前の無い保存領域に置く（`docker-compose.yml:131`）ので、標準の起動（`docker compose up -d --build --renew-anon-volumes`・`docs/runbooks/frontend-verify.md` 3）で入れ替わる。取り込んだ後、ほかのワークツリーも同じ起動で入れ替わる
- 文書・スキル: `rules/react-coding-standards-integrated.md`（§16）・`docs/runbooks/dependency-audit.md`・`docs/runbooks/common-commands.md`・`docs/runbooks/frontend-verify.md`・`.claude/skills/implement/SKILL.md`・`.claude/skills/fix-loop/SKILL.md`・`.claude/skills/test-gate/SKILL.md`・軽い指摘の一覧（`docs/reviews/backlog/I432.md`・`docs/reviews/backlog/I659.md`）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 組み立てを Vite、テストを Vitest、ESLint を 10 の flat config に替える。画面のコード（部品・画面）は環境変数の読み方だけを変え、動きは変えない
- テストは中身（確かめていること）を変えず、道具の呼び方だけを替える（`jest` → `vi`、user-event 14 の `userEvent.setup()` と `await`）
- 部品の置き場所を役割で分ける: 本番の画面に入るものだけを `dependencies`、組み立て・テスト・型・リントの道具を `devDependencies` に置き、本番の Dockerfile は組み立てのために全部入れる（最後の nginx の段には組み立ての結果だけが入る）
- 監査は、組み立ての道具も含めて high 以上で止める（PR の CI と定期の監査を同じ条件にそろえる）

1. **依存を入れ替える**（`frontend/package.json`・`frontend/package-lock.json`）
   - 消す: `react-scripts`・`@types/jest`・`jest` の欄・`eslintConfig` の欄・`browserslist` の欄・`overrides` の欄（4 つとも `react-scripts` の下にしか無い・調査結果 1）・`eject` の script
   - `devDependencies` に移す（版はそのまま）: `@testing-library/dom`・`@testing-library/jest-dom`・`@types/react`・`@types/react-dom`・`typescript`（4.9.5）
   - 上げて `devDependencies` に: `@testing-library/react` を `^16.3.3`（調査結果 2 の dom の重なり）・`@testing-library/user-event` を `^14.6.14`・`@types/node` を `^24.0.0`（Vite・Vitest の peer は `^20.19 || >=22.12` と `^22 || >=24`。26 の型は TypeScript 4.9 の型の読み方と合うかが未確かめなので、両方を満たす 24 にする。26 の型へは #560 で TypeScript と一緒に上げる）
   - 足す（`devDependencies`・試しで入れた版の `^`）: `vite`・`@vitejs/plugin-react`・`vitest`・`jsdom`・`eslint`・`@eslint/js` は入れない（推奨の規則の集まりは使わず、CRA の規則を移すため）・`typescript-eslint`・`eslint-plugin-react-hooks`・`eslint-plugin-security`（3 → 4）・`eslint-plugin-testing-library`・`eslint-plugin-import-x`・`globals`
   - そのまま `dependencies`: 画面が使う部品（MUI・React・React Router・axios・chart.js・recharts・web-vitals など）
   - `scripts`: `start`=`vite`・`build`=`tsc --noEmit && vite build`（Create React App の組み立ては型の誤りで止まったので、同じ守りを残す）・`preview`=`vite preview`・`test`=`vitest run`・`test:watch`=`vitest`・`typecheck`=`tsc --noEmit`・`lint`=`eslint src/ --max-warnings 0`（ESLint 10 は `--ext` が無く、対象は設定の `files` で決める）
   - lock は `rm package-lock.json` をせず、`npm uninstall`・`npm install -D` で作り直す（ほかの部品の版を動かさない）
2. **Vite の設定**（`frontend/vite.config.ts` 新規）: 次のことを達成する
   - `@vitejs/plugin-react` を使う
   - 開発のサーバー: `host: true`（コンテナの外から届く）・`port: 3000`・`strictPort: true`・`allowedHosts: ['frontend']`（手元の e2e コンテナの名前だけを足す。`true`〔全部許す〕にしない）・`proxy: { '/api': { target: BACKEND_URL か 'http://localhost:8000', changeOrigin: true } }`（今の `setupProxy.js` と同じ道筋）・`watch.usePolling`（環境変数 `CHOKIDAR_USEPOLLING` が `true` のとき。Windows のフォルダを WSL の Docker で開くと変更の通知が届かないため）
   - 環境変数は `loadEnv(mode, process.cwd(), '')` で `BACKEND_URL`・`CHOKIDAR_USEPOLLING` を読む（設定の中だけで使い、画面には出さない。画面に出るのは `VITE_` で始まるものだけ）
   - 組み立て: `build.outDir: 'build'`（本番の Dockerfile・`.gitignore`・nginx の置き場所を変えないため）。`build.target` は既定のまま（設計確認メモ）
   - テスト: `test: { globals: true, environment: 'jsdom', setupFiles: ['./src/setupTests.ts'] }`（今のテストは `describe`・`it`・`expect` を import せずに使う）
   - 先頭に `/// <reference types="vitest/config" />`
   - `vite.config.ts` は型チェック（`tsconfig.json` の `include: ["src"]`）の外のままにする（TypeScript 4.9 では解決できない・調査結果 2。#560 で `tsconfig.node.json` を足す）
3. **入口の HTML**（`frontend/index.html`・`frontend/public/index.html` から移す）: `%PUBLIC_URL%` を消して `/` からの道筋にし、`<div id="root"></div>` の後に `<script type="module" src="/src/index.tsx"></script>` を足す。中身（メタ情報・アイコンの参照）はほかに変えない（`public/` に無いアイコンを参照している行は前からのもの・下の「後に回す項目」）。`public/` の残り（`favicon.ico`・`manifest.json`・`robots.txt`・ロゴの画像）はそのまま
4. **型の宣言**（`frontend/src/vite-env.d.ts` 新規・`frontend/src/react-app-env.d.ts` を消す）: `/// <reference types="vite/client" />`・`/// <reference types="vitest/globals" />` と、`ImportMetaEnv`（`readonly VITE_API_BASE_URL?: string`・`readonly VITE_API_TIMEOUT?: string`・`readonly VITE_ENABLE_API_LOGGING?: string`）
5. **環境変数の読み方**（`frontend/src/services/api.ts`・`frontend/src/utils/apiResponseUtils.ts`・`frontend/.env.development`・`frontend/.env.production`・`docker-compose.yml`）
   - `api.ts` の `process.env.REACT_APP_X` を `import.meta.env.VITE_X` に（7 か所。既定値〔`?? ''`・`|| '10000'`〕と使い方は変えない）
   - `apiResponseUtils.ts:127` の `process.env.NODE_ENV === 'development'` を `import.meta.env.DEV` に
   - `.env.development`・`.env.production` の 3 つの名前の `REACT_APP_` を `VITE_` に（値は変えない）
   - `docker-compose.yml` の画面: `REACT_APP_API_BASE_URL=` を `VITE_API_BASE_URL=` に（空のまま。調査結果 2 のとおり `.env.development` より優先され、通信は代理を通る）。`WATCHPACK_POLLING=true` を消す（webpack 用）。`BACKEND_URL`・`CHOKIDAR_USEPOLLING` はそのまま（`vite.config.ts` が読む）
6. **代理とテストの準備**（`frontend/src/setupProxy.js` を消す・`frontend/src/setupTests.ts`）: 代理は変更点 2 に移る（`http-proxy-middleware` は `react-scripts` の下にしか無いので一緒に消える）。`setupTests.ts` は `import '@testing-library/jest-dom/vitest';` だけにし、Web Crypto・`TextEncoder` の補い（jsdom 16 のつなぎ・I683）を消す（調査結果 2）
7. **テストを Vitest の書き方にする**（33 ファイル）: 確かめている中身は変えない
   - `jest.fn`・`jest.mock`・`jest.clearAllMocks`・`jest.spyOn`・`jest.mocked` → `vi.` の同じ名前
   - `jest.mock(名前, () => ({ ...jest.requireActual(名前), … }))`（10 か所・`react-router-dom`）→ `vi.mock(名前, async () => ({ ...(await vi.importActual<typeof import(名前)>(名前)), … }))`
   - 型の `jest.Mock`・`jest.Mocked<T>` → `import type { Mock, Mocked } from 'vitest'` の `Mock`・`Mocked<T>`
   - `jest.setTimeout(20000)`（`QuizManagement.source.test.tsx`）→ `vi.setConfig({ testTimeout: 20000 })`
   - user-event（16 ファイル・167 か所）: 各テストで `const user = userEvent.setup();` を作り、`userEvent.click(…)` などを `await user.click(…)` にする（規約 §14）。テストの関数は `async` にする。`fireEvent` は変えない（`prefer-user-event` への置き換えは #517）
   - コメントの中の `jest.mock(...)`（`frontend/src/hooks/__mocks__/useMediaImage.ts:5`）も `vi.mock(...)` に直す
8. **ESLint を flat config にする**（`frontend/eslint.config.mjs` 新規）: 今の規則（`eslint-config-react-app` 7.0.1 と `frontend/package.json` の `eslintConfig`）を、ESLint 10 に対応をうたうプラグインで移す
   - 対象: `src/**/*.{ts,tsx}`（パーサーは `typescript-eslint`・ブラウザと Node の globals）。テスト（`src/**/__tests__/**`・`src/**/*.{test,spec}.*`）は Vitest の globals（`globals.vitest`）と testing-library の規則を足す。`build/` は無視
   - 規則: CRA の基本・TypeScript の上書き・テストの上書きの 104 個を、同じ重さ（warn・error）と同じ設定で、設定ファイルにそのまま書く（取り出し方: `eslint-config-react-app` の `index.js`・`jest.js` の `rules`）。名前の変わったものは新しい名前にする（`import/*` → `import-x/*`・`testing-library/await-async-query` → `await-async-queries`・`no-await-sync-query` → `no-await-sync-queries`・`no-new-object` → `no-object-constructor`・`no-new-symbol` → `no-new-native-nonconstructor`）。プラグインから消えた `testing-library/no-render-in-setup`・`no-wait-for-empty-callback` と、非推奨の書式の規則 5 個（`dot-location`・`new-parens`・`no-mixed-operators`・`no-whitespace-before-property`・`rest-spread-spacing`）は入れない。`react/*`・`jsx-a11y/*`・`jest/*` は入れない（調査結果 3・下の「後に回す項目」）
   - 今の追加の規則: `react-hooks/exhaustive-deps` を `error`・`eslint-plugin-security` の `configs.recommended`。`no-restricted-imports` の vitest の禁止は消す
   - `--max-warnings 0` のまま。使われていない無視の注記の知らせ（ESLint 10 の既定）も警告として止まるので、調査結果 2 の 10 か所の注記を消す（6 ファイル。コードは変えない）
9. **本番の Dockerfile と Docker の周り**（`frontend/Dockerfile`・`frontend/.dockerignore` 新規・`frontend/docker-entrypoint.sh`）
   - `Dockerfile` の `RUN npm ci --only=production` を `RUN npm ci` に（組み立てに要る道具は devDependencies にあるので全部入れる。最後の nginx の段に写すのは `/app/build` だけで、`node_modules` は入らない）。ほかの行（土台のイメージの指紋・nginx の段）は変えない
   - `.dockerignore`: `node_modules`・`build`・`coverage`・`.env.local`・`.env.*.local`（手元の組み立てでホストの部品と古い出力・手元の秘密の設定を持ち込まない）。開発の `Dockerfile.dev` の `COPY . .` にも効くが、開発のコンテナは `docker-compose.yml` でフォルダごと重ねる（`./frontend:/app`）ので動きは変わらない（`node_modules` はイメージの中の `npm install` のものが名前の無い保存領域に入る・今と同じ）
   - `docker-entrypoint.sh`: 消すキャッシュを webpack の `node_modules/.cache` から Vite の `node_modules/.vite` に替え、表示の文を直す。続けて `exec npm start`（変えない）
10. **CI**（`.github/workflows/ci.yml`・`.github/workflows/dependency-audit.yml`）: イシューの実装対象に書かれた 3 つだけを変える（`docs/runbooks/workflow.md`「止めて聞く条件」2 の GitHub Actions の変更は、grill-me でユーザーが決めたこの範囲の承認に当たるとみなす）
    - `ci.yml` の `frontend-test`: 手順の名前 `Jest` を `Vitest` に、`run: CI=true npm test` を `run: npm test`（`vitest run`）に
    - `ci.yml` の `frontend-lint` と `dependency-audit.yml:76`: `npm audit --audit-level=critical --omit=dev` を `npm audit --audit-level=high` に（定期の監査は PR の監査と同じ条件という決まり・`docs/runbooks/dependency-audit.md:9-12`）
    - 上の監査の条件を確かめるハーネスのテスト `scripts/claude/tests/test_i109_dependency_audit.sh` を新しい条件に直す（確かめの数は減らさない）: 49 行のペアの確かめを「`dependency-audit.yml` と `ci.yml` の両方に `npm audit --audit-level=high` がある」にし、続けて「どちらにも `--audit-level=critical` と `--omit=dev` が無い」を 1 つ足す（`ci.yml` には API の型のジョブの `npm audit --audit-level=high` もあり、文字列があるだけでは画面の行を直し忘れても通るため、古い条件の不在で直し忘れを止める）。`ci.yml` の場所も `I109_TEST_CI_WF` で一時の写しに差し替えられるようにする（`I109_TEST_WF` と同じ形。失敗の注入の確かめのため・TC-05）
    - `ci.yml` にジョブ `frontend-build`（`name: Frontend Production Build`）を足す: `actions/checkout`（ほかのジョブと同じ SHA）の後に `docker build --tag frontend-production-check frontend` を流すだけ。secrets・`permissions` の追加・push・登録先へのログインはしない（ワークフロー全体の `permissions: contents: read` のまま）
11. **文書・スキル**
    - `rules/react-coding-standards-integrated.md` §16: 「Create React App・Jest・user-event 13（§1・§14）| #551」の行を消す
    - `docs/runbooks/dependency-audit.md:11`: 「`npm audit --audit-level=critical --omit=dev`（critical のみ fail 対象）」を「`npm audit --audit-level=high`（devDependencies を含め high 以上を fail 対象）」に
    - `docs/runbooks/common-commands.md:79`: 「画面は `react-scripts` 5 の制約で TypeScript 4.9 のまま」を「画面は #560 で上げるまで TypeScript 4.9」に
    - `docs/runbooks/frontend-verify.md:29,80`: 型の誤りは Vite の開発サーバーでは画面を覆わない（実行時の誤りだけが出る）ので、「型チェックを通す」理由を「型の誤りを画面の確かめの前に見つけるため」に直す
    - `.claude/skills/implement/SKILL.md:31`: `npm test -- --watchAll=false --testPathPattern=<対象テスト>` を `npm test -- <対象テストのファイル>` に。`:91`: `react-scripts build` を `npm run build`（型チェック＋`vite build`）に
    - `.claude/skills/fix-loop/SKILL.md:53`・`.claude/skills/test-gate/SKILL.md:3,30`: 「Jest」を「Vitest」に
    - `frontend/README.md`: CRA のひな形の説明を、Vite の `npm start`・`npm test`・`npm run build`・`npm run lint`・`npm run typecheck` の短い説明に置き換える。「環境変数」の節を設け、画面の値は `VITE_` で始まる名前（`VITE_API_BASE_URL`・`VITE_API_TIMEOUT`・`VITE_ENABLE_API_LOGGING`。I551 で `REACT_APP_` から変えた）で、誰でも読めるので秘密を入れないこと（規約 §11）と、手元の `.env.local` などに `REACT_APP_` の名前で置いた値は名前を変えないと効かないことを書く（R7 の案内の置き場。PR の説明にも同じことを書く）
12. **`ExplanationText.test.tsx` の 2 件**（I652 の F1・F2）
    - F1: TC-03 の入力を、区切りの無い長い英数字（`'A'.repeat(200)`）にする（名前のとおり長い英数字で折り返しの指定を持つことを確かめる）
    - F2: TC-02 の `expect(el).not.toContainHTML('<b>太字</b>')` を消し、`getByText` が守り（読み込まれると見つからない）であることは今の注記（22 行）に残す（`docs/runbooks/plan-writing-rules.md`「作らない」のフレームワークが既定で守ることだけの確かめ）
13. **軽い指摘の一覧**: `docs/reviews/backlog/I432.md` の F3 と `docs/reviews/backlog/I659.md` の F3 の行を消す（9 の一覧の判断）

## 5. 実装手順（ステップ）
1. 依存を入れ替え、Vite・Vitest の設定・入口の HTML・型の宣言・テストの準備を作る（変更点 1〜4・6）。ここで本物の `frontend/` で型チェックと組み立てが通ることを確かめる（試しは写しでしか通していないため・未知のリスクを先に） → TC-01・TC-02
2. 環境変数の読み方を替える（変更点 5）（ステップ 1 の後） → TC-02
3. テストを Vitest の書き方にする（変更点 7・12）（ステップ 1 の後） → TC-03
4. ESLint を flat config にする（変更点 8）（ステップ 1 の後・3 と並行してよい） → TC-04
5. 本番の Dockerfile・`.dockerignore`・入口のスクリプト（変更点 9）（ステップ 1 の後） → 手動 No.3・No.4
6. CI とハーネスのテスト（変更点 10）（ステップ 1〜5 の後） → TC-05
7. 文書・スキル・一覧（変更点 11・13）（ステップ 1〜6 の後）
8. `/simplify` で整理し、commit（push は review-gate の最初）
9. 画面の確かめと手元の E2E は test-gate で行う。開発の Docker は標準の起動（`--renew-anon-volumes`）で作り直す（**実装後にサービスの再起動〔作り直し〕が必要**。`setupProxy.js` を消し、依存が入れ替わるため）

## 6. テスト計画
### 自動
- テストのレベル: 画面の部品・画面のテスト（Vitest＋RTL・既存の 33 ファイル）は中身を変えず道具だけを替え、CI の `Frontend Tests` が流す。画面を通す流れは E2E（CI の `E2E Tests`・手元の e2e コンテナ）。新しい振る舞いは無いので新しいテストは作らない
- 本番の組み立ては、新しい CI のジョブ `Frontend Production Build` が PR ごとに確かめる（I662 で 3 年近く見つからなかった不具合の再発を止める。常設にする理由: 普通の変更〔組み立てに要る部品を devDependencies に置く〕で気づかずに壊れ、CI のほかのジョブでは気づけない）
- 決定論ゲート（review-gate で 1 回流すもの）は、直す既存のハーネスのテスト `scripts/claude/tests/test_i109_dependency_audit.sh` だけ（TC-05・失敗の注入つき）。PR の監査と定期の監査の条件がずれると、どちらかだけが止める状態に気づきにくい（常設のテストで CI も流す）。消したもの（`react-scripts`・`jest` の欄・`browserslist`）の不在は意図的な変更でしか戻らず、レビューで見る（`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）
- 実装中に流す（手元・本物の `frontend/`）: 型チェック・組み立て・Vitest・ESLint（auto_test の TC-01〜TC-04）
### 手動
- すべて Claude が test-gate で行う（`docs/tests/open/I551_manual_test.md`）: 監査 0 件・ESLint が違反を本当に止めるか（標準入力で違反を流す）・本番の組み立ての中身と環境変数・開発の Docker でのログイン〜ダッシュボード（Playwright MCP）・手元の e2e コンテナでの E2E・CI の結果の数
- 人の手動テストは無い（どれも Claude がコマンド・画面で確かめられる）

## 7. ロールバック
- PR を revert する（依存・設定・テスト・CI・文書が 1 つの PR に入る）。revert の後は、開発の Docker を標準の起動（`--renew-anon-volumes`）で作り直す（`node_modules` を前の依存に戻すため）
- データ・DB には触れないので、戻す作業はコードだけ

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: ESLint の設定が対象のファイルに当たらず、違反があっても通る（設定の形が変わるので気づきにくい） | 手動 No.2 で、違反を含むコードを標準入力で流し（`--stdin-filename` でコードとテストの両方の場所を名乗る）、落ちることを確かめる | 回避 |
| R2: user-event 14 で操作を待たずに確かめるテストが、たまたま通る形で残る | 全部の操作を `await user.x()` にそろえる（変更点 7）。`testing-library` の規則（`await-async-events` は CRA に無い）は #517 で足す | 回避 |
| R3: Vite の開発サーバーが `frontend` の名前を断り、手元の e2e コンテナの E2E が全部落ちる（CI は `localhost` なので気づけない） | `allowedHosts: ['frontend']`（変更点 2）。手動 No.6 で手元の e2e コンテナの E2E を流す | 回避 |
| R4: Windows のフォルダを WSL の Docker で開くと、ファイルの変更が開発サーバーに届かない | `CHOKIDAR_USEPOLLING` で `watch.usePolling` を有効にする（変更点 2）。届かないときは開発者がすぐ気づく（画面が変わらない）ので、手動のテストにはしない | 回避 |
| R5: `react`・`jsx-a11y`・`jest` の ESLint の規則（13＋17＋10＝40 個）が一時的に効かなくなる | ESLint 10 に対応をうたうプラグインが無い（調査結果 3）。今の違反は 0。#517（`jsx-a11y`・`react` の推奨を入れる）・#560（TypeScript 6 の後に `@vitest/eslint-plugin`）に引き継ぐ。その間はレビュー（規約 §13・§14）で見る | 受け入れ |
| R6: `vite.config.ts` が型チェックの外になる（設定の型の誤りに CI の型チェックで気づけない） | 設定を誤ると `npm run build`・`npm test`・開発の Docker がすぐ落ちる。#560 で `tsconfig.node.json` を足す | 受け入れ |
| R7: 手元に `REACT_APP_` の名前で値を置いている人（`frontend/.env.local` など）の設定が効かなくなる | リポジトリで値を置く場所は `docker-compose.yml` と `.env.development`・`.env.production` だけで、どれもこの PR で直す（調査結果 4）。手元の上書きは `frontend/README.md` の「環境変数」の節と PR の説明で名前の変更を知らせる（変更点 11）。データは失わず、名前を変えれば戻る（効かない間も既定値〔代理を通る空の基点・時間切れ 10 秒〕で動く）。イシューの「制約・引き継ぎ情報」に、名前が変わるので案内の置き場を計画で決めると書かれている | 受け入れ |
| R8: 本番の Dockerfile が devDependencies まで入れるので、組み立ての段が大きくなる | 最後の nginx の段には組み立ての結果だけが入る（多段の組み立て）。配る画面の大きさは変わらない | 受け入れ |
| R9: 取り込んだ後、ほかのワークツリーの開発の Docker に古い `node_modules`（名前の無い保存領域）が残ると、`vite` が無く `npm start` が落ちる | 標準の起動（`docker compose up -d --build --renew-anon-volumes`・`docs/runbooks/frontend-verify.md` 3）で入れ替わる。PR の説明とマージ依頼の報告に、取り込んだ後はこの起動で作り直すことを書く | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- Vite（`@vitejs/plugin-react`）・Vitest・user-event 14 に移す。環境変数は `VITE_`、代理は `server.proxy`、ESLint の vitest の禁止を外す
- 監査の受け入れ条件は「devDependencies を含む全部で 0 件」、CI の止める水準は high（`docs/runbooks/dependency-audit.md` も直す）
- 対応するブラウザは Vite の標準。`@vitejs/plugin-legacy` は入れず、`browserslist` を消す
- 同梱: 本番の Dockerfile の組み立て・CI の本番の組み立てのジョブ・`overrides` の見直し・`@types/node`・`ExplanationText.test.tsx` の F1・F2・I683 の Jest のつなぎ
- React・TypeScript・MUI・React Router の版上げはしない（#560 など）。MSW は #511

Claude が決めた（技術的な選択と理由）:
- ESLint は 10 系にする — 9 系は保守が終わっている（調査結果 3）。規約 §0 の「公式が組み合わせに対応をうたうもの」に合わせ、10 に対応をうたわないプラグイン（`react`・`jsx-a11y`・`import`）を互換の包み（`@eslint/compat`）や前提の上書きで無理に入れない
- ESLint の規則は推奨の集まり（`@eslint/js`・`typescript-eslint` の recommended）を使わず、CRA の規則をそのまま移す — 推奨の集まりは今のコードに 100 件を超える違反を出し（#517 の測定）、「動きは変えない」範囲を超える。規則を足すのは #517〜#519
- 監査の CI の水準から `--omit=dev` も外す — 移行の後は組み立ての道具（Vite など）が devDependencies にあり、本番に配る画面を作る道具なので監査の対象に入れる。受け入れ条件（全部で 0 件）と同じ範囲にそろえる。強める向きの変更
- `@testing-library/react` を 14 から 16 に上げる — user-event 14 と同じ `@testing-library/dom` 10 にそろえる（調査結果 2）。React 18 に対応している
- `@types/node` は 24 系 — Vite・Vitest の peer を満たし、TypeScript 4.9 で通ることを確かめた（26 の型は #560）
- `npm test` は `vitest run`（1 回で終わる）、見張りは `npm run test:watch` — CI と手元の 1 回の実行が同じ形になり、`CI=true` に頼らない
- Vitest の `mockReset` は設定しない — CRA の Jest は既定で `resetMocks: true` だが、Vitest の `mockReset` は戻し方が違う（`vi.fn(実装)` の実装に戻す）。今のテストは `beforeEach` でモックの値を決めていて、設定なしで 234 件が通った（調査結果 2）。設定を足すと別の違いを持ち込む
- R7（手元の `REACT_APP_` の値）の受け入れは、PR の説明とマージ依頼の報告で触れる（イシューは案内の置き場を計画で決めるとだけ書いている）
- 手元の e2e コンテナでの `allowedHosts` の確かめ（手動 No.6）は、implement の段階で開発の Docker を作り直した後に一度流して前倒しで確かめてよい（落ちたら implement の中で直す。正式な記録は test-gate）
- 組み立ての出力は今と同じ `build/` — 本番の Dockerfile・`.gitignore`・nginx の置き場所を変えずに済む
- `npm run build` に型チェックを含める — CRA の組み立ては型の誤りで止まった。同じ守りを本番の組み立て（Dockerfile）に残す
- 開発サーバーの許す名前は `frontend` だけ — `true`（全部許す）は DNS リバインディングの守りを外すため使わない
- 新しい CI のジョブは `docker build` だけ（secrets・push なし）— 本番の Dockerfile そのものを通すことが目的（I662 の 4）。必須のチェックに加えるかは GitHub の設定（ブランチ保護）で、ユーザーの操作が要る（下の「後に回す項目」）
- `.dockerignore` を足す — 手元の組み立てでホストの `node_modules` が `COPY . .` で入るのを防ぐ（本番の組み立てを確かめる手動 No.3 の前提）
- Node.js の版を 1 か所で決める形（`.nvmrc` と `node-version-file`・I432 のコメント）は入れない — I683 で 7 か所すべてを 26 にそろえ済み。土台のイメージは指紋で固定するため `.nvmrc` から読めず、1 か所にはならない（CI の 5 か所だけが減る）。次に上げるときは I683 の調査結果 3 の grep で全件を拾える。このイシューの目的（道具の入れ替え）とも関係しない
- 新しい CI のジョブ `Frontend Production Build` を必須のチェック（ブランチ保護）に加えるかは、GitHub の設定でユーザーの操作が要る（`docs/runbooks/branch-protection-setup.md`）。起票せず、close の報告でユーザーに頼む

セキュリティ・BP の確認:
- 入力の検証・認証・認可・テナントの境界: 変えない（画面の通信の道筋〔`services/api.ts` の axios のインスタンス・トークンの扱い〕は同じ）
- 機密データ: `VITE_` の値は画面に埋め込まれ誰でも読める（規約 §11）。今の 3 つ（API の基点・時間切れ・通信のログの有無）に秘密は無い。`BACKEND_URL`・`CHOKIDAR_USEPOLLING` は `vite.config.ts` の中だけで読み、`VITE_` を付けないので画面に入らない
- 開発サーバー: `allowedHosts` を `frontend` だけに絞る（DNS リバインディング）。代理は `/api` だけ（今と同じ）
- CI: 新しいジョブは secrets を使わず、`permissions` を足さない。action はほかのジョブと同じ SHA で固定
- 依存の脆弱性: 試しの組み合わせで `npm audit` 0 件（調査結果 2）。止める基準は high 以上（CI・定期の監査）。bandit は対象外（Python を変えない）
- OWASP: XSS の守り（React の既定・`dangerouslySetInnerHTML` を使わない）は変えない

P3/P5/P8: DB・外部 API・非同期処理は変えない（影響なし）。依存の変更の Dockerfile・docker-compose への波及は 3 の影響範囲に書いた
P6: 画面の表示・操作は変えない（影響なし）。組み立ての出力の大きさは同じ程度（1 つの塊が 1.6MB。分割は後に回す）
P9: 個人情報・テナントのデータの扱いは変えない（影響なし）

設計判断の明示（イシューに明記 / 仮定で決めた）:
- Vite・Vitest・user-event 14・環境変数の名前・代理の置き場所・監査の水準・ブラウザの範囲: イシューに明記
- ESLint 10・規則の移し方・`--omit=dev` を外す・RTL 16・`@types/node` 24・scripts の形・`build/`・`allowedHosts`・CI のジョブの形・`.dockerignore`: 仮定で決めた（どれも技術的な選択。要件・画面・操作の流れは変えない）

台帳の残りの一覧:
- 一覧 docs/reviews/backlog/I432.md F3: 同梱 — §16 の #551 の行に混ざっていた E2E の例外は I683 で消えており、このイシューで行ごと消すので、指摘の対象が無くなる。行を消す
- 一覧 docs/reviews/backlog/I659.md F3: 同梱 — 「今の画面のテストは Jest なのに Vitest と書いている」ずれは、このイシューで Vitest に移すと無くなる（文書は直さない）。行を消す
- 一覧 docs/reviews/backlog/I659.md F4: 残す — 決定論テストの例の書き方で、このイシューの変更と関係しない
- 一覧 docs/reviews/backlog/I545.md F4・F6・F10: 残す — 規約のほかの節の差で、このイシューの変更と関係しない
- 一覧 docs/reviews/backlog/I545.md F7: 残す — 「つなぎの期間に従う先」のうち Jest の分はこのイシューで無くなるが、yup・トークンの置き場所の分が残る
- 一覧 docs/reviews/backlog/I209.md F1・F3・F5・docs/reviews/backlog/I224.md F9・docs/reviews/backlog/I223.md B1〜B4・docs/reviews/backlog/I213.md F11・docs/reviews/backlog/I493.md F4・docs/reviews/backlog/I586.md S1: 残す — どれもハーネス・GitHub の設定の指摘で、このイシューの変更（画面の道具の入れ替え）と関係しない

Danger Ops（有無）:
- 無（依存・設定・テストの書き方・CI の手順の変更。データに触れず、revert で戻せる）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| ESLint の `react`・`jsx-a11y` の規則（30 個）を ESLint 10 に対応した形で入れ直す | #517 | #517 が `jsx-a11y`・`react` の推奨を入れる範囲。ESLint 10 に対応をうたうプラグインが今は無い（調査結果 3） |
| Vitest 用の ESLint の規則（`@vitest/eslint-plugin`・CRA の `jest` 10 個の代わり）と、`vite.config.ts` の型チェック（`tsconfig.node.json`・`moduleResolution: bundler`）と `@types/node` 26 | #560 | どれも TypeScript 5〜6 が要る（調査結果 2・3） |
| なし | なし | 新しい CI のジョブ `Frontend Production Build` を必須のチェック（ブランチ保護）に加えるかは、起票ではなく GitHub の設定をユーザーに頼む項目（9 の確定事項）。close の報告で頼む |
| 画面ごとの分割の読み込み（規約 §10 の `lazy`。組み立ての 500KB を超える警告） | #693 | 今の CRA でも同じ大きさで、道具の入れ替えと関係しない。画面の読み込み方を変えるので別に確かめる。行き先は retro で起票して番号を書く |
| `index.html` が `public/` に無いアイコン（`icon-192x192.png` など 6 つ）を参照している | #693 | 前からの名残で、道具の入れ替えと関係しない。行き先は retro で決める（上の分割のイシューへの同梱か起票） |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | `.github/workflows/ci.yml`・`dependency-audit.yml` の変更が変更点 10 の 3 つだけで、新しいジョブが secrets・`permissions` の追加・push・登録先へのログインを使わず、action がほかのジョブと同じ SHA で固定されている |
| V2 | 3 | 読んで可 | PR の監査（`ci.yml`）と定期の監査（`dependency-audit.yml`）と `docs/runbooks/dependency-audit.md` の条件が同じ（`--audit-level=high`・`--omit=dev` なし）。TC-05（`test_i109_dependency_audit.sh`）が、片方だけを古い条件に戻すと落ちる（失敗の注入の記録） |
| V3 | 2 | 読んで可 | ESLint の設定が `src/` のコードとテストに当たり、違反で落ちることを手動 No.2 が確かめている（標準入力の場所の名乗りが `src/` の中・違反の種類がコード・フック・セキュリティ・テストの 4 つ） |
| V4 | 1 | 読んで可 | 画面に埋め込まれる値が `VITE_` の 3 つだけで、`BACKEND_URL` など設定の中だけの値が画面の組み立ての結果に入らない（手動 No.4。開発のコンテナは空の `VITE_API_BASE_URL` が優先されるので、環境変数の無い本番のイメージで見る） |
| V5 | 3 | 読んで可 | 開発サーバーの `allowedHosts` が `true` でなく名前を絞っていて、代理が `/api` だけ |
| V6 | 1 | 読んで可 | 本番の Dockerfile の最後の段に写すのが組み立ての結果（`/app/build`）だけで、`.dockerignore` が `.env.local` などの手元の設定を持ち込まない |

## 計画変更記録
- 2026-12-04 plan-review: 計画書の記載: [監査の条件を変える（変更点 10）。決定論ゲートは作らない] → 採った方法: 監査の条件を確かめる既存のテスト `scripts/claude/tests/test_i109_dependency_audit.sh` を新しい条件に直し（古い条件の不在の確かめを 1 つ足す・`ci.yml` も写しに差し替えられるように）、決定論ゲート TC-05（失敗の注入つき）にする。あわせて R7 の案内の置き場（`frontend/README.md`・PR の説明）・手動 No.3 の合否を終了コードの形に・後に回す項目の行き先の決め方・`.nvmrc` を入れない理由・必須のチェックの依頼を確定事項へ — 理由: 計画レビューの Blocker（テストの消費箇所の漏れ）と Warning・Info。計画レビューのやり直し: 要（変更の範囲にファイルを足した）
- 2026-12-04 plan-review（2 回目）: 計画書の記載: [手動 No.3 で開発のコンテナの `npm run build` の出力を調べる] → 採った方法: 本番のイメージ（環境変数なし）を No.3 で作り、No.4 でその中の組み立ての結果を調べる（開発のコンテナは `docker-compose.yml` の空の `VITE_API_BASE_URL` が `.env.production` より優先され、正しく実装しても落ちるため）。あわせて `.dockerignore` の開発側への効き方を影響範囲に、必須のチェックの依頼を後に回す項目の表に「なし」の行で書いた — 理由: 計画レビュー（2 回目）の Blocker と Warning。計画レビューのやり直し: 要（受け入れ条件を確かめる手順を変えた）
- 2026-12-04 plan-review（3 回目）: 計画書の記載: [Risk の表は R8 まで・モックのコメントは対象外] → 採った方法: R9（ほかのワークツリーの古い `node_modules`）を足し、`__mocks__/useMediaImage.ts` のコメントを変更点 7 に、`mockReset` を設定しない理由・R7 を PR の説明で触れること・No.6 の前倒しを確定事項に書いた — 理由: 計画レビュー（3 回目・判定は完了）の Warning・Info。計画レビューのやり直し: 不要（findings への対応の追記だけで、方式・範囲・受け入れ条件は変えない）
- 2026-12-04 implement: 計画書の記載: [package.json の欄の削除と scripts の置き換え（変更点 1）] → 採った方法: あわせて `"type": "module"` を足した（Vite の設定ファイルを ES モジュールとして読ませる。無いと組み立てのたびに「CommonJS として読んでいる」の警告が出る。画面のフォルダに `.js`・`.cjs` は無く、ほかの動きは変わらない）。`MemberManagement.test.tsx` は、user-event 14 の `userEvent.setup()` が `navigator.clipboard` を読み取り専用の代わりの物に替えるため、`beforeEach` の差し替えをやめ、`setup()` の後に `vi.spyOn(navigator.clipboard, 'writeText')` で差し替える（変更点 7 の範囲。確かめる中身は同じ）。`test_i109_dependency_audit.sh` の確かめは、ワークフローの画面のジョブ（`frontend-audit`・`frontend-lint`）の行だけを見る形にした（`ci.yml` の `api-types` の `npm audit --audit-level=high` に引っかからないため。変更点 10 の意図どおり） — 理由: 実装で分かったこと。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件は変えない）

## セキュリティレビュー結果

**実施日**: 2026-12-04

バックエンドのコード変更なし（`backend/` に触れない）。画面のコードは環境変数の読み方だけを変える。

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Low | 機密情報 | `VITE_` で始まる値は組み立ての結果に埋め込まれ誰でも読める。設定の中だけの値（`BACKEND_URL` など）に `VITE_` を付けると画面に漏れる | 禁止: 秘密の値・内部の宛先に `VITE_` を付けない（規約 §11）。`loadEnv` で読んだ値は `vite.config.ts` の中だけで使い、`define` で画面に渡さない。手動 No.4 で本番の組み立ての中に `backend:8000`・`BACKEND_URL`・`CHOKIDAR` が無いことを確かめる（V4） |
| Low | セキュリティ設定ミス | 開発サーバーの `allowedHosts` を `true`（全部許す）にすると、DNS リバインディングで外のページから開発サーバーの中身を読まれうる | 禁止: `allowedHosts: true`。許すのは `frontend` だけ（V5） |
| Low | セキュリティ設定ミス | 開発サーバーは `host: true` で全部の宛先で待つ。`docker-compose.yml` の `ports` がホストの全部の宛先に出すので、同じネットワークの機械から開発サーバーに届く | 今の Create React App の開発サーバー（`0.0.0.0` で待つ）と同じで、新しく広がらない。代理は `/api` だけ（今と同じ）。本番は nginx の段だけを使い、開発サーバーを使わない |
| Low | 依存ライブラリ | 本番の Dockerfile が devDependencies まで入れる（`npm ci`）ので、組み立ての段で動く部品が増える | 監査を devDependencies を含めて high 以上で止める（CI・定期の監査）。最後の nginx の段には組み立ての結果だけを写す（V6）。試しの組み合わせで `npm audit` 0 件 |
| Low | 外部通信（CI） | 新しい CI のジョブが PR のコードで `docker build`（中で `npm ci` が部品の導入の処理を動かす）を流す | 今の画面のジョブ（`npm ci`）と同じ範囲。secrets を使わず、`permissions: contents: read` のまま、push・登録先へのログインをしない（V1） |
| なし | 認証・認可 | なし（画面の通信の道筋・トークンの扱いを変えない） | — |
| なし | マルチテナント | なし（データの取り方を変えない） | — |
| なし | 入力検証 | なし（入力の扱いを変えない） | — |
| なし | ファイル操作 | なし | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | 開発サーバー（Host ヘッダー） | 未認証（開発者が開いた外のページ） | DNS リバインディングで開発サーバーの中身（ソース・`/api` の代理）を読む | `allowedHosts` が `localhost`・IP と `frontend` だけ | No（Vite の既定の働き。設定は V5 をレビューで見る） | Yes: 手動 No.6 で `frontend` の名前が通ること | `frontend` という名前を外の DNS で引かせる攻撃は、開発者の機械の名前解決に頼るので残る（開発の環境だけ） | Low |
| 2 | 組み立ての結果（本番の画面） | 未認証（誰でも） | 画面の JS から内部の宛先・設定の値を読む | 埋め込まれるのは `VITE_` の 3 つだけ | No | Yes: 手動 No.4 | なし | Low |
| 3 | CI の新しいジョブ | PR を出せる人 | PR の `Dockerfile`・`package.json` を書き換えて CI の中で任意の処理を動かす | 鍵を読めない（secrets なし・読み取りだけの権限） | No | No（V1 をレビューで見る） | 今の `npm ci` のジョブと同じ | Low |
| 4 | 依存の部品 | 部品の作者 | 組み立ての道具に弱点・悪い処理が入る | 監査で high 以上を止める・Dependabot の待ち日数 | Yes: CI の監査（`--audit-level=high`） | Yes: 手動 No.1 | 公開前の弱点は監査で見えない（今と同じ） | Low |

## レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 0件 | 0件 |
| Low     | 5件 | 4件 |

### 残余リスク処遇
（retro 段階で決定する）

## レビュー結果
- [20261204_0922 判定: ✅ 完了](../../reviews/closed/I551_plan_review_20261204_0922.md)
- [20261204_0919 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I551_plan_review_20261204_0919.md)
- [20261204_0917 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I551_plan_review_20261204_0917.md)
