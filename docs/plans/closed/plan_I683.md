# I683 計画書: 画面の Node.js を 26 に上げ、React Router を 7 に上げて本番の high の脆弱性を消す

## 基本情報
- **計画書ID**: plan_I683
- **関連イシュー**: #683
- **Draft PR**: #688
- **作成根拠資料**: docs/issues/open/I683.md（起点イシュー・GitHub #683 の本文の写し）
- **実装後評価**: docs/reviews/open/I683_review.md
- **作成日**: 2026-12-03

## 1. 背景/目的
- 本番の画面に入る `react-router` 6.30.6 に high の脆弱性が 4 件ある。直る 7 系は Node.js 20 以上が条件なので、画面の Node.js を 18（サポート終了済み）から 26 LTS に上げ、`react-router-dom` を 7 系に上げる。画面の道筋と動きは変えない（イシューの設計確認メモ・2026-12-03）

### 調査結果
**原因の概要**: 画面の部品の 1 つ（ページの移動を受け持つ React Router）の古い版に、高い危険度の弱点が見つかった。直った版は新しい Node.js でしか動かないので、Node.js と React Router を一緒に上げる。

**詳細**:
1. 監査の結果（`frontend/` で `npm audit --omit=dev`・2026-12-03）: 26 件（low 10・moderate 5・high 11・critical 0）。そのうち `react-router`（high・GHSA-wrjc-x8rr-h8h6 ほか 3 件）と `react-router-dom`（moderate・`react-router` の下）が対象。残りは `react-scripts` の下の開発用の部品（webpack-dev-server など）で #551 の範囲
2. 試した結果（作業用の写しに `npm ci`。grill-me と本計画で実施・2026-12-03）:
   - Node.js 24.14.1（手元）・今の部品: 型チェック・Jest（33 ファイル・234 件）・`react-scripts build` がすべて通る
   - Node.js 24.14.1・`react-router-dom` 7.18.7: 監査の react-router・react-router-dom は 0 件（全体 22 件）。型チェック・本番の組み立ては直しなしで通る。Jest は 16 ファイルが落ちる。原因は 2 つ: (a) Jest 27 が `package.json` の `exports` を読めず `react-router-dom` の中の `require('react-router/dom')` を解決できない（`Cannot find module 'react-router/dom'`）、(b) jsdom に `TextEncoder` が無い（`ReferenceError: TextEncoder is not defined`）。`jest.moduleNameMapper` と `setupTests.ts` で直すと 234 件すべて通る
   - **Node.js 26.14.0**（`node:26-alpine@sha256:0b8e30cad39525bc7475b098af04fae90f37a981945a51bc129288087ec9129f` の中で。Docker はサンドボックスの外で動く形〔`docker` を単体で呼ぶ〕で使えた）・`react-router-dom` 7.18.7・上の 2 つの直し: `npm ci`・型チェック・Jest（234 件）・`react-scripts build`（Compiled successfully）がすべて通る。ESLint は `setupTests.ts` の import の位置（`import/first`）の 2 件だけ落ちた（写しで import を本体の後ろに足したため。実装では先頭に置く）。監査の react-router・react-router-dom は 0 件
   - `tools/api-types`（`ci.yml:157` の API の型のジョブ）: Node.js 26 の中で `npm ci --ignore-scripts`・`npm run check` が通る
   - → Node.js は 26 にする（イシューの解決方針 1 の「26 で動かなければ 24」には当たらない）
3. Node.js 18 の指定の全件（`grep -rn "node:18\|node-version"`）: `.github/workflows/ci.yml:101,118,138,157`（型チェック・ESLint と監査・Jest・API の型）・`.github/workflows/dependency-audit.yml:67`・`frontend/Dockerfile:2`・`frontend/Dockerfile.dev:2`。E2E（`.github/workflows/e2e.yml:43`）はすでに 26。`docker-compose.yml`・`.nvmrc`・`engines` には指定が無い
4. 土台のイメージの指紋（`docker buildx imagetools inspect node:26-alpine` の `Digest:`・2026-12-03）: `sha256:0b8e30cad39525bc7475b098af04fae90f37a981945a51bc129288087ec9129f`（複数の CPU 向けの目次の指紋。今の 18 の行と同じ種類）。Dependabot は `frontend` の docker の `node` の major を出さない設定（`.github/dependabot.yml:101-103`）なので、指紋の更新だけが来る
5. React Router 6→7 の破壊的な変更の当たり方（公式の手引き https://reactrouter.com/upgrading/v6 の future flag ごと）:
   - 画面は宣言型のモード（`frontend/src/App.tsx:2` の `BrowserRouter`）で、`createBrowserRouter`・loader・action・fetcher・`json()`・`defer()` を使っていない → `v7_fetcherPersist`・`v7_normalizeFormMethod`・`v7_partialHydration`・`v7_skipActionErrorRevalidation` は当たらない
   - `v7_relativeSplatPath`: 星の道筋は `App.tsx:92` の `path="*"` だけで、移動先は絶対パス（`<Navigate to="/" replace />`）。相対の移動先（`navigate('..')`・`/` で始まらない `to`）は `frontend/src` に無い（grep の結果 0 件。`StartQuizCard.tsx` の `to` は `constants/routes.ts` の絶対パス）→ 動きは変わらない
   - `v7_startTransition`: 7 は移動の状態の更新を `React.startTransition` で包む。`lazy`・`Suspense` を使っていない（grep 0 件）ので、表示の待ちの変化は無い
   - 任意の区切り `quiz/:id?`（`App.tsx:78`）は 7 でも使える
   - import する名前（`useNavigate` 17・`MemoryRouter` 8・`useLocation` 5・`BrowserRouter` 5・`useParams` 4・`Navigate` 4・`useSearchParams` 3・`Routes` 3・`Route` 3・`Link` 3・`Outlet` 1）はすべて 7 の `react-router-dom` にある（型チェックが通った）
6. 本番の Dockerfile（`frontend/Dockerfile`）は `npm ci --only=production` の後に `npm run build` を流すので、devDependencies の `eslint-plugin-security` が入らず組み立てが落ちる（前からの不具合・#551 に同梱済み・イシューのスコープ外）。この計画では土台を 26 に替え、落ちる理由が前と同じこの 1 つだけであることを確かめる
7. 開発の Docker は `docker-compose.yml:129-131` で `node_modules` を名前の無い保存領域に置く。標準の起動（`docker compose up -d --build --renew-anon-volumes`・`docs/runbooks/frontend-verify.md` 3）は保存領域を作り直すので、取り込んだ後もほかのワークツリーで古い部品が残らない
8. 規約との照合: `rules/react-coding-standards-integrated.md` §0（Node.js 26）・§1（ルーティングは `react-router` の包み・`react-router-dom` の新しい import をしない）・§16（Node.js 18 の行は #551・React Router 6 の行は #562）。このイシューは新しい import を足さず版だけを上げ、§16 の 2 行を直す。Jest（§1 で「使わない」）はつなぎの期間の道具として設定だけを足す（新しい道具は入れない。#551 で Vitest に移すときに一緒に消える）

## 2. 受け入れ条件
- [ ] `frontend/` の `npm audit --omit=dev` に、react-router・react-router-dom の指摘が 1 件も出ない
- [ ] 画面の CI（型チェック・ESLint と監査・Jest・API の型）・定期の依存監査・開発と本番の Docker が Node.js 26 を使い、CI の型チェック・ESLint・Jest・E2E と `npm run build` が通る。本番の Dockerfile の組み立ては、落ちる場合も理由が前からの `eslint-plugin-security`（#551）だけで、Node.js 26 や React Router 7 による新しい失敗が無い
- [ ] 画面の道筋と動きが変わらない: ログインしていないで守られたページを開くとログインの画面に移り、ログインすると元のページに戻る／ログインするとダッシュボードが開く／メニューの移動で各ページが開く／知らない道筋は `/` を経てダッシュボードに移る
- [ ] 規約 §16 の表と、#551・#562 の本文の範囲が、このイシューで済んだ分（Node.js 26・React Router 7）に合っている

## 3. 影響範囲
- Backend: なし
- Frontend: `frontend/package.json`（`react-router-dom` の版・Jest の設定）・`frontend/package-lock.json`・`frontend/src/setupTests.ts`。画面のコード（`react-router-dom` を import する 39 ファイル）は直さない（調査結果 5）
- DB: なし
- Config/Infra: `.github/workflows/ci.yml`・`.github/workflows/dependency-audit.yml`・`frontend/Dockerfile`・`frontend/Dockerfile.dev`。依存の変更の波及: 開発の Docker（`Dockerfile.dev` の `npm install`）と本番の Docker（`npm ci --only=production`）は `package*.json` を読むので、どちらも新しい版を入れる。`docker-compose.yml` は変えない（ビルドの対象は同じ `Dockerfile.dev`）。取り込んだ後、各ワークツリーは標準の起動（`--renew-anon-volumes`）で部品が入れ替わる
- 文書: `rules/react-coding-standards-integrated.md` §16。GitHub の #551・#562 の本文

## 4. 変更点一覧（具体）

### 修正アプローチ
- 画面の Node.js の指定を、CI・定期の監査・Docker の全部で 18 から 26 にそろえる（調査結果 3 の全件）
- `react-router-dom` を 7 系の最新（7.18.7）に上げる。画面のコードは直さず、テストの道具（Jest 27）が 7 系を読めるようにする設定だけを足す
- 規約 §16 の表と、範囲が重なる #551・#562 の本文を、済んだ分に合わせて直す

1. **画面の CI を Node.js 26 で動かす**（`.github/workflows/ci.yml`）: `frontend-typecheck`・`frontend-lint`・`frontend-test`・`api-types` の 4 つのジョブの `actions/setup-node` の `node-version: '18'` を `'26'` にする（101・118・138・157 行）。ほかの行（action の SHA・`permissions`・secrets・コマンド）は変えない
2. **定期の依存監査を Node.js 26 で動かす**（`.github/workflows/dependency-audit.yml:67`）: `node-version: '18'` を `'26'` に
3. **Docker の土台を Node.js 26 にする**（`frontend/Dockerfile:2`・`frontend/Dockerfile.dev:2`）: `node:18-alpine@sha256:8d6421…` を `node:26-alpine@sha256:0b8e30cad39525bc7475b098af04fae90f37a981945a51bc129288087ec9129f` に（タグ＋指紋・`docs/runbooks/dependency-audit.md`「固定の決まり」）。`Dockerfile` の `as build` はそのまま
4. **React Router を 7 にする**（`frontend/package.json`・`frontend/package-lock.json`）: `"react-router-dom": "^6.26.1"` を `"^7.18.7"` に。`npm install react-router-dom@^7.18.7` で lock を作り直す（入るのは `react-router-dom` 7.18.7 と `react-router` 7.18.7。ほかの部品の版は動かさない）
5. **Jest 27 が React Router 7 を読めるようにする**（`frontend/package.json` の `jest`・`frontend/src/setupTests.ts`）:
   - `jest.moduleNameMapper` に `"^react-router/dom$": "<rootDir>/node_modules/react-router/dist/development/dom-export.js"` を足す（Jest 27 は `exports` を読まないため。行き先は `react-router` の `exports["./dom"].node.default`・`exports["./dom"].default.default` と同じファイル。今ある `transformIgnorePatterns` はそのまま）
   - `setupTests.ts` の先頭の import の並びに `import { TextDecoder, TextEncoder } from 'util';` を足し、import の後で `Object.assign(global, { TextDecoder, TextEncoder });` を足す（jsdom に無いため。ESLint の `import/first` を満たす位置）。それぞれに「Jest 27（jsdom）のつなぎ・#551 で Vitest に移すときに見直す」のコメントを付ける
6. **規約 §16 の表を直す**（`rules/react-coding-standards-integrated.md`）:
   - Node.js の行: 「Node.js 18（画面〔`frontend/`〕のビルド・テスト・監査。E2E のジョブ〔…〕は…先に 26 にした・#432）・Create React App・Jest・user-event 13（§0・§1・§14）| #551」→「Create React App・Jest・user-event 13（§1・§14）| #551」（Node.js は I683 で 26 にしたので差でなくなる。E2E の例外の書き込みも要らなくなる・一覧 I432 F3）
   - React Router の行: 「React Router 6・`react-router-dom`（§0・§1）| #562」→「React Router 7・`react-router-dom`（§0・§1）| #562」
7. **#551・#562 の本文を直す**（GitHub・`gh issue edit <番号> --body-file`。本文の下書きはスクラッチパッドに置き、手元のリポジトリには残さない）:
   - #551: タイトルと本文から Node.js 26 への版上げを外し、「Node.js 26 は I683（#683）で済んだ」と関連資料に書く。実装対象の `frontend/Dockerfile`・`.github/workflows/ci.yml` の行から Node.js 26 を外す（テストのコマンドの変更は残す）。受け入れ条件「`frontend/Dockerfile`・CI の Node.js が 26 LTS」を消す。制約の「Node.js を先に（同時に）上げる」を「I683 で済み」にする。I683 が足した Jest のつなぎの設定（`jest.moduleNameMapper`・`setupTests.ts` の `TextEncoder`）を Vitest に移すときに消すことを実装対象に書く
   - #562: 「6 から」を「7 から」に（タイトルと本文）。背景の版を `react-router-dom` 7.18.7 に、手引きを「7→8」に。関連資料に「6→7 は I683（#683）で済んだ」と書く

## 5. 実装手順（ステップ）
1. 依存を上げ、Jest のつなぎを足す（変更点 4・5）→ TC-01・TC-02
2. Node.js の指定を 26 にする（変更点 1〜3）→ TC-03（ステップ 1 と並行してよい）
3. 規約 §16 を直す（変更点 6）（ステップ 1・2 の後）
4. `/simplify` で整理し、commit（push は review-gate の最初）
5. #551・#562 の本文を直す（変更点 7）（ステップ 1〜3 の後。GitHub への書き込みなので、実装のコミットの後にまとめて 1 回ずつ）
6. 画面の確かめ（手動テスト No.3〜6）は test-gate で行う。開発の Docker は標準の起動（`--renew-anon-volumes`）で作り直す（実装後にサービスの再起動〔作り直し〕が必要）

## 6. テスト計画
### 自動
- 新しく足すテストは無い。理由: 画面のコードと振る舞いを変えない版上げで、壊れたときは既存の Jest（234 件）・E2E（ログイン・ダッシュボード・クイズ・設定・組織の境界・パスキー・登録用リンク）・型チェック・ESLint が CI で落とす（`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」の「壊れたとき CI で気づけるか」が「気づける」）。土台のイメージの指紋の固定は既存の CI の検査（`dependency-audit.md` の I1）が止める
- CI が正（review-gate の CI 待ち）: Frontend Type Check・Frontend Lint & Security（ESLint・`npm audit --audit-level=critical --omit=dev`）・Frontend Tests（Jest・234 件以上で数が減らない）・API Types Up To Date・E2E（Node.js 26 の画面を `Dockerfile.dev` で作って流す）
- 自動テスト文書の TC-01〜TC-03 は、実装の中で確かめる手元の確かめ（Node.js 26 の Docker の中で流す重いもの）。決定論ゲートは無い
### 手動
- `docs/tests/open/I683_manual_test.md`（実施者はすべて Claude）: 監査の結果（No.1）・本番の Dockerfile の組み立て（No.2）・画面の道筋の確かめ（No.3〜6・Playwright MCP）・#551・#562 の本文（No.7）

## 7. ロールバック
- PR を revert すれば、Node.js 18・`react-router-dom` 6 に戻る（DB・データの変更は無い）。手元の開発環境は標準の起動（`--renew-anon-volumes`）で部品が戻る
- #551・#562 の本文は GitHub の編集の履歴から戻せる

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: React Router 7 の `startTransition` などで、画面の移動の動きが変わる | 調査結果 5 で当たり方を確かめた。CI の Jest・E2E と、手動テスト No.3〜6（Playwright MCP）で道筋を確かめる | 回避 |
| R2: Jest のつなぎの設定（`moduleNameMapper` の行き先）が、`react-router` の小さな版上げで中のファイルの名前が変わると壊れる | 壊れると Jest が `Cannot find module` で全部落ちるので CI で気づける。#551（Vitest へ）で設定ごと消える（CI で必ず気づける・つなぎの期間だけなので受け入れる） | 受け入れ |
| R3: Node.js 26 で react-scripts 5.0.1・Jest 27 が動かない | Node.js 26 の Docker の中で型チェック・Jest・組み立て・ESLint を流して確かめた（調査結果 2） | 回避 |
| R4: ワークフローの変更（`.github/workflows/`）で secrets・権限が広がる | 変えるのは `node-version` の値だけ。`permissions`・secrets・`pull_request_target`・action の SHA を変えない（必ず確かめる項目 V1） | 回避 |
| R5: 取り込んだ後、ほかのワークツリーの開発の Docker に古い `node_modules`（React Router 6）が残る | 標準の起動が `--renew-anon-volumes` で作り直す（調査結果 7）。イシューの影響範囲に「手元の開発環境は取り込んだ後に作り直す」と書いてある | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 画面の Node.js を 18 から 26 に上げ、React Router を 7 系に上げる。Vite・Vitest は #551、React Router 8 と `react-router` への置き換えは #562 に残す。規約 §16 と #551・#562 の範囲もこのイシューで直す（ユーザー・2026-12-03）
- このイシューを #684 より先に着手する（ユーザー・2026-12-03）
- 26 で動かなければ 24 LTS にする（→ 26 で動いたので 26・調査結果 2）
- CI・定期の監査のワークフローの `node-version` を変える（イシューの実装対象に明記・ユーザーが選んだ範囲。`docs/runbooks/workflow.md`「止めて聞く条件」2 の GitHub Actions の変更は、この範囲の承認に当たるとみなし、値の書き換えだけに限る）
Claude が決めた（技術的な選択と理由）:
- `react-router-dom` は 7 系の最新 7.18.7（`^7.18.7`）— 直る版 7.18.3 以上のうち最新。8 は Node.js 22.22 以上と React 19 の前提で #562 の範囲
- Jest のつなぎは `moduleNameMapper`＋`setupTests.ts` — 比べた案: (a) Jest を 28 以上に上げる（`exports` を読む）→ react-scripts 5 が Jest 27 に固定で、#551 で Jest ごとやめるので二度手間 (b) `react-router-dom` の代わりに `react-router` から import する → §16 で #562 の範囲。(c) が最小で、#551 で消える
- 画面のコード（39 ファイル）は直さない — 調査結果 5 で破壊的な変更が当たらず、型チェック・Jest が通った
- 土台のイメージは複数の CPU 向けの目次の指紋 — 今の 18 の行と同じ形
- `api-types` のジョブ（`ci.yml:157`）も 26 にする — イシューの「画面の Node.js 18 の指定」に含まれ、26 で通ることを確かめた（調査結果 2）
- #551・#562 の本文の書き換えは実装の段階で行う — 受け入れ条件 4 を test-gate で確かめるため
- 新しい自動テストを足さない — 6 の理由
- 一覧 rules/react-coding-standards-integrated.md I432 F3: 同梱 — §16 の Node.js の行を直すと、E2E の例外の書き込みが要らなくなる（変更点 6）
- 一覧 rules/react-coding-standards-integrated.md I545 F4・F6・F7・F10: 残す — §16 のほかの行・ほかの節の話で、このイシューの 2 行と関係しない
- 一覧 .github/workflows/ci.yml I493 F4: 残す — API の型の失敗の注入の判定の話で、Node.js の版と関係しない
- 一覧 FILE=- の行（I223 B1〜B4・I224 F9）: 残す — ハーネスの bot・測定の話で関係しない
- 要件適合性: 受け入れ条件の範囲を超える仕様の追加は無い（画面の動きを変えない）。マルチテナント・ステータス遷移の変更は無い
- セキュリティ: 画面の入力の扱い・認証・認可・機密データの扱いは変えない。外から来た値を移動先に使う箇所が無いこと（`Login.tsx:49` の戻り先は `location.state`）は変えない。追加する依存は `react-router-dom`・`react-router` 7.18.7 だけで、`npm audit` の既知の脆弱性は 0 件（調査結果 2）。重大度の基準: npm audit は high/critical を直す対象（このイシューは react-router の high を消す。残る high は react-scripts の下の開発用の部品で #551 の範囲・CI の止める水準は critical のまま）。bandit は Backend の変更が無いので当たらない。ワークフローの変更は値だけ（R4・V1）
- P3/P5/P8 影響なし（DB・外部 API・非同期処理・新しいインフラは無い）。依存の変更の Dockerfile・docker-compose への波及は 3 の影響範囲に書いた
- P6 影響なし（画面の表示・操作の流れ・データ量は変えない）
- P9 影響なし（個人情報・未成年データ・テナントデータの扱いは変えない）
- 設計品質: 新しいコードは `setupTests.ts` の 2 行だけ。設定値は `package.json` の Jest の設定に置く
Danger Ops（有無。有りのときは 影響範囲・代替案・ロールバック・実行コマンド を書く。条件と手順は docs/runbooks/danger-ops.md）:
- 無（依存とビルドの設定の変更。revert で戻せる）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| Jest のつなぎの設定（`moduleNameMapper`・`TextEncoder`）を Vitest への移行で消す | #551 | Vitest に移すと要らなくなる。変更点 7 で #551 の本文に書く |
| Vite・Vitest への移行（Create React App・Jest をやめる） | #551 | イシューのスコープ外（設計確認メモ）。#551 に元からある |
| 本番の Dockerfile の組み立てが `eslint-plugin-security` を読めず落ちる不具合と、CI に本番の組み立てのジョブを足すこと | #551 | イシューのスコープ外。#551 に同梱済み（調査結果 6） |
| React Router 8 と `react-router` への import の置き換え | #562 | イシューのスコープ外（設計確認メモ）。#562 に元からある |
| react-scripts の下に残る開発用の部品の監査の指摘（high 10 件ほか） | #551 | react-scripts をやめると消える（調査結果 1） |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 3 | 読んで可 | `.github/workflows/ci.yml`・`.github/workflows/dependency-audit.yml` の差分が `node-version` の値（'18'→'26'）だけで、`permissions`・secrets の参照・トリガー（`pull_request_target` など）・action の SHA・実行するコマンドが変わっていない |
| V2 | 3 | 読んで可 | `frontend/Dockerfile`・`frontend/Dockerfile.dev` の土台が `node:26-alpine@sha256:0b8e30cad39525bc7475b098af04fae90f37a981945a51bc129288087ec9129f`（タグ＋指紋）で、ほかの行が変わっていない |
| V3 | 1 | 読んで可 | `frontend/package-lock.json` で `react-router` と `react-router-dom` が 7.18.3 以上（7.18.7）で、6 系が残っていない。手動テスト No.1 の監査の記録に react-router の指摘が無い |
| V4 | 3 | 読んで可 | 外から来た値（URL のクエリ・パラメータ）を `navigate`・`<Navigate to>`・`<Link to>` の移動先に使う箇所が、差分で増えていない（`frontend/src` の変更は `setupTests.ts` だけ） |

## 計画変更記録
- 2026-12-03 plan-review: 計画レビュー（20261203_0208）の指摘への対応。TC-03 を合格＝exit 0 の形（`! grep`）に・TC-01 を `set -e` に・手動 No.1 に数え方のコマンドを書いた・「後に回す項目」の表にスコープ外の 4 行を足した — 理由: findings への対応で、方式・範囲・受け入れ条件は変えない。計画レビューのやり直し: 要（Blocker の確認のため 1 回やり直す）
- 2026-12-03 plan-review: 計画レビュー（20261203_0209）の Warning への対応。TC-03 を `-e` を 2 つ並べる形に（表の `\|` に頼らない）・TC-01 の写しの移し方を具体的なコマンドにした — 理由: findings への対応で、方式・範囲・受け入れ条件は変えない。計画レビューのやり直し: 不要
- 2026-12-03 implement: 計画書の記載: 「import の後で `Object.assign(global, { TextDecoder, TextEncoder });` を足す」→ 採った方法: 同じファイルの既存の Web Crypto の補い方にそろえ、`globalThis` に、無いときだけ `Object.assign(globalThis, { TextDecoder, TextEncoder })` で足す — 理由: 書き方を既存とそろえ、jsdom が将来持ったときに上書きしない。振る舞いは同じ。計画レビューのやり直し: 不要（findings への対応相当の書き方の違いだけ）
- 2026-12-03 implement: lock の作り直しで、`react-router` 7 の依存の `cookie` 1.1.1（`react-router` の下）と `set-cookie-parser` 2.7.3 が入り、`@remix-run/router` 1.23.4 が抜けた（変更点 4 の「ほかの部品の版は動かさない」は、既存の部品の版を動かさない意味で守った）— 理由: 7 の必須の依存。監査の指摘は無い（手動 No.1 で確かめる）。計画レビューのやり直し: 不要

## レビュー結果
- [20261203_0209 判定: ✅ 完了](../../reviews/closed/I683_plan_review_20261203_0209.md)
- [20261203_0208 判定: 差し戻し（Blocker 2件）](../../reviews/closed/I683_plan_review_20261203_0208.md)

## セキュリティレビュー結果

**実施日**: 2026-12-03

バックエンド: コード変更なし（`backend/` を変えない。permissions・serializers・models・urls の確認は対象外）

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Low | 依存ライブラリ | `react-router`・`react-router-dom` を 7.18.7 に替える。別の版・別の取得元の部品が lock に入ると、本番の画面に入る | lock の 2 つの部品は `https://registry.npmjs.org/` の取得元と `integrity` を持つ（計画の写しで確かめた）。`npm audit` の react-router の指摘 0 件を手動 No.1 で確かめる（V3）。ほかの部品の版を動かさない（変更点 4） |
| Low | OWASP Top 10（オープンリダイレクト） | 今の 6.30.6 の high（`<Link>`・`useNavigate`・`redirect()` の移動先の正規化の回避で外のサイトへ飛ぶ）。版上げで消えるが、外から来た値を移動先に使う書き方を足すと、7 系でも別の穴になりうる | 禁止: 外から来た値（クエリ・パラメータ）を移動先に使う書き方を足さない。`frontend/src` の変更は `setupTests.ts` だけ（V4）。`Login.tsx:49` の戻り先は `location.state`（アプリが `ProtectedRoute.tsx:28` で持たせる値）のまま |
| Low | OWASP Top 10（セキュリティ設定ミス） | `.github/workflows/` の変更は、PR を出した時点で secrets 付きで動く。権限・トリガー・secrets の参照を変えると、マージ前に影響が出る | 必須: 差分は `node-version` の値だけ（V1）。`permissions`（`ci.yml:10`・`dependency-audit.yml:22`）・`on:`・secrets の参照・action の SHA を変えない |
| Low | OWASP Top 10（部品の固定） | 土台のイメージをタグだけで書くと、タグの差し替えで別のイメージが入る | 必須: タグ＋指紋（`node:26-alpine@sha256:0b8e30…129f`・V2）。指紋は `docker buildx imagetools inspect` の `Digest:` から取った |
| なし | 認証・認可 | なし（認証・認可の部品と道筋の守り〔`ProtectedRoute`・`OrgAdminRoute`・`AdminRoute`〕は変えない。手動 No.4〜6 で今と同じ動きを確かめる） | — |
| なし | マルチテナント | なし（API・データの扱いを変えない） | — |
| なし | 入力検証 | なし（入力の扱いを変えない） | — |
| なし | 機密情報 | なし（ログ・応答・CI の出力に出す値を変えない） | — |
| なし | ファイル操作 | なし | — |
| なし | 外部通信 | なし（新しい通信先は無い。CI・Docker の取得元は今と同じ npm の registry と Docker Hub） | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | 画面のリンク・移動（`Link`・`navigate`・`Navigate`） | 未認証（細工した URL を踏ませる人） | 戻り先や移動先に外のサイトを入れた URL を踏ませ、ログインの後に外のサイトへ飛ばす | 移動先は アプリの中の絶対パスか `location.state` だけ。外から来た値を移動先に使わない（V4）。React Router は 7.18.3 以上（V3） | No（既存の E2E のログインの流れが CI で通ること。新しいテストは足さない・計画書 6） | Yes: 手動 No.4（ログインの後に元のページに戻る）・No.1（監査に react-router の指摘が無い） | 将来のコードが外の値を移動先に使う書き方を足すこと（規約 §11 とレビューで見る） | Low |
| 2 | `matchPath` の ReDoS（GHSA の 1 件） | 未認証 | 長い URL で道筋の照合を遅くし、画面を固まらせる | 7.18.3 以上で直る（V3） | No | Yes: 手動 No.1 | 利用者の端末の中だけの影響 | Low |
| 3 | PR のワークフロー（`ci.yml`・`dependency-audit.yml`） | PR を出せる人 | 書き換えたワークフローで secrets を外に出す・権限を広げる | 差分は `node-version` の値だけ（V1）。最上位の `permissions` は変えない | No（読んで確かめる・敵対的レビューの V1） | No | なし | Low |
| 4 | Docker の土台のイメージ | Docker Hub のタグを差し替えられる人 | `node:26-alpine` のタグに別のイメージを置き、組み立ての中で動かす | 指紋で固定（V2）。指紋の更新は Dependabot の PR でだけ来る | No（既存の CI の固定の検査） | No | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 0件 | 0件 |
| Low     | 4件 | 4件 |

### 残余リスク処遇
（retro 段階で決定する）
