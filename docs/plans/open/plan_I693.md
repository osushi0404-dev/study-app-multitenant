# I693 計画書: 画面の分割読み込み・アプリのアイコン・Vitest のモックの後片付け

## 基本情報
- **計画書ID**: plan_I693
- **関連イシュー**: #693
- **Draft PR**: #696
- **作成根拠資料**: docs/issues/open/I693.md（起点イシュー）
- **実装後評価**: docs/reviews/open/I693_review.md
- **作成日**: 2026-12-04

## 1. 背景/目的
- #551 で画面の組み立てを Vite に、テストを Vitest に移したときに後に回した 4 点（画面の分割読み込み・アイコンの参照切れ・開発だけの出力の条件・モックの後片付け）を片付ける。あわせて #551 のコメントで同梱した、必須のチェックの一覧の追従（`Frontend Production Build`）を行う

### 調査結果
**原因の概要**: 全部の画面を最初に 1 つの大きなファイルで読み込んでいて、ログイン画面を開くだけでも重い。アイコンは作成ツールの初めの React のロゴのままで、無いファイルへの参照も多い。テストの道具を入れ替えたとき、前の道具が自動でしていたモックの片付けと出力の条件が引き継がれなかった。

**詳細**:
1. 塊の大きさ（2026-12-04 にコンテナで `vite build` を実行）: 今は `index-*.js` 1 つが 1,566.52 kB（gzip 469.80 kB）で「500 kB を超える」警告が出る。`frontend/src/App.tsx:20-36` が全部の画面を静的に import している
   - 一時コピーで `Login` 以外の画面を `React.lazy` にすると、入口の塊は 695.29 kB（gzip 225.86 kB）で、まだ警告が出た（Statistics 427 kB・Dashboard 189 kB は別の塊に分かれた）
   - さらに `build.rolldownOptions.output.codeSplitting.groups` で React 系（`react`・`react-dom`・`react-router`・`react-router-dom`・`scheduler`）と MUI 系（`@mui`・`@emotion`）を別の塊にすると、最大は Statistics 411.52 kB・vendor-mui 401.21 kB・Dashboard 185.55 kB・vendor-react 178.95 kB・入口 162.43 kB で、警告は出なかった（成立）
2. アイコン: `frontend/public/` は `favicon.ico`・`logo192.png`・`logo512.png`（中身は Create React App の React のロゴ）・`manifest.json`・`robots.txt`。`frontend/index.html:26-33,47,53` は無い `icon-192x192.png`・`favicon-32x32.png`・`favicon-16x16.png`・`icon-144x144.png`・`icon-72x72.png`・`icon-512x512.png` を参照。`frontend/public/manifest.json` は無い `icon-72x72.png`〜`icon-512x512.png` の 8 個とショートカットの画像 3 個、無い画面 `/review`（実際の今日の復習は `/quiz?mode=review`・`frontend/src/components/TodayReviewCard.tsx:59`）を参照。サービスワーカーは無い。`favicon.ico` は `frontend/src/services/notification.service.ts:74-75` が通知のアイコンに使う（名前は変えない）
   - アイコンの作り方の実証（成立）: バックエンドのコンテナの Pillow 13.0.0 と Noto Sans JP（SIL OFL・可変フォントの `Bold`）で、#1976d2 の上に白の「学」の 512px と 32px の PNG を作り、見た目を確かめた。ホストには Pillow・ImageMagick・fontTools が無い（SVG の図形にする道具が無いので、SVG のアイコンは作らない）
   - 本番の `frontend/nginx.conf:14-16` は png・ico を 1 年キャッシュする（名前に指紋が無い）。本番の環境はまだ無い
3. `frontend/src/utils/apiResponseUtils.ts:127` の `import.meta.env.DEV` は Vitest（mode が `test`）でも真。使うのは `frontend/src/services/subjectService.ts:39` の 1 か所
4. モックの後片付け: `frontend/vite.config.ts` の `test` に設定が無い。36 のテストのファイルのうち 19 ファイル 20 か所が `beforeEach` で `vi.clearAllMocks()`、2 ファイル（`services/__tests__/auth.service.test.ts:31`・`services/__tests__/api.refresh.test.ts:42`）が `afterEach` で `vi.restoreAllMocks()` を呼ぶ。`as Mock` を使うファイルは 20、`vi.mocked` は 2
   - 実証（成立）: コンテナの中で、元の設定に `test: { mockReset: true, restoreMocks: true }` を重ねた一時の設定（`node_modules/.i693/` に置いた。リポジトリは変えていない）で全部を流し、36 ファイル 266 件が通った
   - #551 の計画書（`docs/plans/closed/plan_I551.md:187`）は「Vitest の `mockReset` は `vi.fn(実装)` の実装に戻す違いがあり、最小の移行のため設定しない」とした。上の実証で、今のテストはその違いで落ちないことを確かめた
5. 描画の例外を受ける Error Boundary は今どこにも無い（`grep -rn ErrorBoundary frontend/src` が 0 件。規約 §10 の差）。画面を分けて読み込むと、読み込みの失敗（通信の切れ・公開し直しで古い塊が消えた）が描画の例外として出て、何も受けないと画面全体が白くなる
6. 必須のチェック: 直近の PR #692 の `gh pr checks 692 --required` が出す必須は 7 つ（Backend Lint & Security・Backend Tests・Frontend Lint & Security・Frontend Production Build・Frontend Tests・Frontend Type Check・Harness Tests）。`docs/runbooks/branch-protection-setup.md` §2 の一覧は 8 つ（`Frontend Production Build` が無く、GitHub で必須になっていない `API Types Up To Date`・`E2E Tests (Playwright)` がある）。E2E のほうは一覧の `docs/reviews/backlog/I546.md` F10 と同じ（GitHub の登録は管理者だけができる。bot は保護の設定を読めない・403）
7. 今のテストの状態: develop の最新の CI（PR #692 のマージ・2026-12-04）は CI・E2E とも success

## 2. 受け入れ条件
- [ ] `npm run build` の出力に「500 kB を超える塊」の警告が出ない
- [ ] `frontend/index.html` と `frontend/public/manifest.json` が参照するファイルがすべて組み立ての結果（`build/`）にあり、React のロゴ（`logo192.png`・`logo512.png` と React のロゴの `favicon.ico`）がどこにも残っていない
- [ ] ログインの後の画面を初めて開くとき（メニューなどで別の画面へ移ったとき・直接開いたとき）、上のバーと左のメニューは表示されたまま、中身の場所の中央に読み込み中の印（「画面を読み込んでいます」と読み上げられる回る印）が出る。300 ミリ秒より早く読み終わるときは印が出ない。同じ画面の中の移動（ID や `?mode=` だけが違う）では画面の状態を保つ
- [ ] 画面のファイルを読み込めなかったとき、白い画面にならず、その場所に「画面を表示できませんでした。再読み込みしてください。」と「再読み込み」のボタンが出る。ログインの後なら上のバーと左のメニューは残る。別の画面へ移るとその表示は消える
- [ ] ログインの前の画面（登録・パスワードの再設定など）を直接開くとき・読み直したときも、読み込み中の印と読み込めなかったときの表示が、画面全体の中央に出る
- [ ] Vitest でモックが各テストの前に片付けられ（`mockReset`・`restoreMocks`）、`npm test` が全部通る
- [ ] 開発だけの出力（`debugLog`）がテストの実行中（mode が `test`）に出ない。開発のサーバー（mode が `development`）では今までどおり出る
- [ ] ログイン → ダッシュボード → 各画面の移動が今までどおり動く（E2E が全部通る）
- [ ] `docs/runbooks/branch-protection-setup.md` の必須のチェックの一覧に `Frontend Production Build` がある

## 3. 影響範囲
- Backend: なし（アイコンを作るときに、バックエンドのコンテナの Pillow を一時的に使うだけ。コードは変えない）
- Frontend: 画面の読み込み方（`App.tsx`・`Layout.tsx`）・新しい部品 2 つ・組み立ての設定（`vite.config.ts`）・`index.html`・`public/` のアイコンと `manifest.json`・`apiResponseUtils.ts`・テストの設定とテストのファイル 21 個（片付けの重複を消す）・既存の `frontend/src/App.test.tsx`（`render(<App />)` を同期で呼ぶ。画面を分けると読み込み待ちの更新がテストの後に残り `act` の警告が出うる。実装のときに警告を見て、出れば `findBy` で待つ形に直す）・新しいテストのファイル 4 個・新しい `utils/screenKey.ts`
- DB: なし
- Config/Infra: `docs/runbooks/branch-protection-setup.md`（一覧の 1 行と説明）。依存のファイル（`package.json`）は変えない

## 4. 変更点一覧（具体）

### 修正アプローチ
- 画面は React の公式の `lazy`＋`Suspense` で分け、よく使うライブラリ（React 系・MUI 系）は組み立ての設定で別の塊にする。読み込み中の印と読み込みの失敗の表示は、小さな部品 2 つにまとめて、ログインの後（`Layout` の中身の場所）とログインの前（画面全体）の 2 か所で使う
- アイコンは「学」の画像をコンテナで 1 回作ってリポジトリに置き、`index.html` と `manifest.json` を、今のブラウザで要る最小の組（favicon.ico・apple-touch-icon・192・512・maskable 512）に合わせる。古い Windows のタイル用の指定は消す
- テストは Vitest の設定でモックを毎回片付け、各ファイルの重複した片付けの呼び出しを消す

### 変更点 1: 読み込み中の印 `frontend/src/components/PageLoading.tsx`（新規）
- 達成すること: 画面のファイルを読み込んでいる間、300 ミリ秒たっても終わらないときだけ、回る印を出す（一瞬で終わるときのちらつきを防ぐ）
- `export const PAGE_LOADING_DELAY_MS = 300;`
- `export default function PageLoading({ fullScreen = false }: { fullScreen?: boolean })`: `useState(false)` と `useEffect` の `setTimeout(PAGE_LOADING_DELAY_MS)` で表示を切り替え、アンマウントで `clearTimeout`。表示するときは `Box`（`display: flex`・中央寄せ・`minHeight`: `fullScreen` なら `'100vh'`、そうでなければ `'50vh'`）の中に `<CircularProgress aria-label="画面を読み込んでいます" />`。300 ミリ秒までは `null`
- 規約 §4（関数の部品・`React.FC` を使わない）・§9（`sx`/props で見た目）に合わせる

### 変更点 2: 読み込みの失敗を受ける `frontend/src/components/RouteErrorBoundary.tsx`（新規）
- 達成すること: 画面の読み込みの失敗と描画の例外を受け、その場所に理由と「再読み込み」のボタンを出す（規約 §10・ux-rules §1）。別の画面へ移ったら表示を戻す
- React の Error Boundary はクラスの部品でしか書けない（`getDerivedStateFromError`）ので、この部品だけクラスにする（依存は足さない）
- props: `children: ReactNode`・`resetKey: string`（今の道筋。変わったら失敗の表示を消す）・`fullScreen?: boolean`・`onRetry?: () => void`（既定は `() => window.location.reload()`。公開し直しで塊の名前が変わったときに新しい `index.html` を読み直すため、再描画でなく読み直しにする。テストでは差し替えを渡す）
- state: `{ hasError: boolean }`。`static getDerivedStateFromError()` で `{ hasError: true }`。`componentDidCatch(error)` で `console.error('画面の表示に失敗しました:', error)`（個人情報は含まない・規約 §11）。`componentDidUpdate(prevProps)` で `resetKey` が変わり `hasError` なら `{ hasError: false }`
- 失敗の表示: `Box`（中央寄せ・`fullScreen` なら `minHeight: '100vh'`）の中に `<Alert severity="error" action={<Button color="inherit" onClick={onRetry}>再読み込み</Button>}>画面を表示できませんでした。再読み込みしてください。</Alert>`
- 道筋が変わったときに部品を作り直す（`key`）方式は採らない。`/quiz/1` から `/quiz/2` のような同じ画面の中の移動で、今は保たれている画面の状態を失うため

### 変更点 3: `frontend/src/App.tsx` 画面を分けて読み込む
- 達成すること: 最初に開く `Login` 以外の画面を、開いたときに読み込む
- `Login` 以外の 16 の画面（Register・Dashboard・QuizManagement・QuizSession・Statistics・Settings・PasswordReset・EmailVerification・Monitoring・UserManagement・UserCreate・UserEdit・SubjectManagement・SubjectDetail・MemberManagement・PasskeySetup）の静的な import を `const Dashboard = lazy(() => import('./pages/Dashboard'));` の形にする（各画面は default export 済み）
- `<Routes>` を `<RouteErrorBoundary resetKey={location.pathname} fullScreen><Suspense fallback={<PageLoading fullScreen />}>…</Suspense></RouteErrorBoundary>` で包む。`useLocation` は `Router` の中でしか使えないので、`<Routes>` の部分を同じファイルの関数の部品 `AppRoutes` に切り出す（道筋の中身は変えない）
- `Layout`・`ProtectedRoute`・`AdminRoute`・`OrgAdminRoute` は分けない（ログインの後の枠として先に要る）

### 変更点 4: `frontend/src/components/Layout.tsx` 中身の場所だけを待たせる
- 達成すること: ログインの後の画面を読み込む間、上のバーと左のメニューを出したままにする
- `<Outlet />`（241 行）を `<RouteErrorBoundary resetKey={location.pathname}><Suspense key={toScreenKey(location.pathname)} fallback={<PageLoading />}><Outlet /></Suspense></RouteErrorBoundary>` にする（`location` は既に `useLocation()` で持っている）。中の `Suspense` が先に受けるので、外（`App.tsx`）の画面全体の印には切り替わらない
- `Suspense` の `key`（実装中に分かったこと・計画変更記録）: React Router 7 は画面の移動を React の遷移（`startTransition`）として行い、遷移の間、React は表示済みの中身を待ち表示に替えない。そのままだと、メニューで別の画面へ移ると、読み込みが終わるまで前の画面が出たままになり、印が出ない（実測: ダッシュボードから「学習統計」へ。読み込みを 2.5 秒遅らせても印は 0 個で、前の画面が残った）。React の公式の書き方（https://react.dev/reference/react/Suspense#resetting-suspense-boundaries-on-navigation ）どおり、別の画面へ移るときは `key` を替えて新しい境界にし、待ち表示を出させる。同じ画面の中の移動（`/quiz/1` から `/quiz/2`・`?mode=review` の付け替え）で画面の状態を失わないよう、鍵は道筋そのものでなく、ID の部分を伏せた「画面の鍵」（変更点 12）にする
- `Layout.tsx` は 247 行で規約 §4 の 200 行を超えているが、この変更は数行で、分けるのは範囲外（後に回す項目）

### 変更点 12: `frontend/src/utils/screenKey.ts`（新規）画面の鍵
- 達成すること: 道筋から、どの画面かだけを表す鍵を作る（ID が違っても同じ画面なら同じ鍵）
- `export function toScreenKey(pathname: string): string`: `pathname` を `/` で分け、数字だけの部分と UUID の形（`/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i`）の部分を `:id` に置き換えてつなぎ直す。末尾の `/` は落とす（`/statistics/` と `/statistics` は同じ鍵）
- 例: `/quiz/12` と `/quiz/34` → `/quiz/:id`／`/subject-management` → `/subject-management`、`/subject-management/5` → `/subject-management/:id`（一覧から詳細へ移るときは印が出る）／`/admin/users/7/edit` → `/admin/users/:id/edit`
- 今の画面の ID は数字（`SubjectManagement.tsx:186`・`UserManagement.tsx:254`）。UUID は今は使わないが、ID の形を変えたときに同じ画面の中の移動で状態を失わないよう、伏せる対象に入れる
- ログインの前の画面（`App.tsx` の外の `Suspense`）には鍵を付けない。外の `Suspense` は `Layout` を含む道筋全体を包むので、鍵を替えると `Layout` ごと作り直してしまう。ログインの前の画面の間の移動（ログインから登録へ）では、読み込みが終わるまで前の画面が出たままになる（React の既定の振る舞い・R6）。直接開いたとき・読み直したときは画面全体の中央に印が出る

### 変更点 5: `frontend/vite.config.ts` ライブラリの塊と、Vitest のモックの片付け
- 達成すること: どの塊も 500 kB を超えないようにする／テストのモックを毎回片付ける
- `build` に `rolldownOptions: { output: { codeSplitting: { groups: [{ name: 'vendor-react', test: /node_modules[\\/](react|react-dom|react-router|react-router-dom|scheduler)[\\/]/ }, { name: 'vendor-mui', test: /node_modules[\\/](@mui|@emotion)[\\/]/ }] } } }` を足す（調べの 1 で成立を確かめた形。分けた理由を 1 行の注釈に書く）。警告の上限（`chunkSizeWarningLimit`）は上げない
- `test` に `mockReset: true`（呼び出しの記録と、`mockReturnValueOnce` などの一度だけの値・後から足した実装を、テストの前に消す。`vi.fn(実装)` の実装には戻る。CRA の Jest の既定 `resetMocks: true` に当たる）と `restoreMocks: true`（`vi.spyOn` の差し替えを元に戻す）を足す
- `clearMocks` は足さない（`mockReset` が含む）

### 変更点 6: テストのファイルの重複した片付けを消す
- 達成すること: 設定と同じことをする呼び出しを消し、片付けの置き場所を設定の 1 か所にする
- `beforeEach` の中の `vi.clearAllMocks()` を消す（19 ファイル 20 か所。調べの 4 の一覧: `components/settings/__tests__/PasskeyReauthDialog.test.tsx`（`beforeEach` ごと消す）・`LearningSubjectsCard.test.tsx`・`PasskeysCard.test.tsx`・`components/__tests__/TodayReviewCard.test.tsx`・`contexts/__tests__/AuthContext.passkey.test.tsx`・`NotificationContext.test.tsx`・`pages/__tests__/` の `MemberManagement`・`PasskeySetup`・`QuizSession.source`・`QuizSession.review`・`QuizSession.start`・`QuizSession`・`Login`（2 か所）・`Dashboard`・`QuizManagement.source`・`Statistics`・`Settings`・`Register`・`QuizSession.weak`）。`beforeEach` に他の処理が残るものは、その行だけを消す。中身が空になった `beforeEach` は消す
- `afterEach` の `vi.restoreAllMocks()` を消す（`services/__tests__/auth.service.test.ts`・`api.refresh.test.ts`。同じ `afterEach` の `mock.restore()`〔axios-mock-adapter〕は残す）
- `as Mock` から `vi.mocked` へのそろえと、`userEvent.setup()` の共通の描画の補助は行わない（9 を参照）

### 変更点 7: `frontend/src/utils/apiResponseUtils.ts` 開発だけの出力の条件
- 達成すること: テストの実行中は出さず、開発のサーバーでだけ出す（#551 の前の `NODE_ENV === 'development'` と同じ範囲）
- 127 行の `import.meta.env.DEV` を `import.meta.env.MODE === 'development'` にする。先に TC-05（変更前の条件で落ちる）を書いてから直す

### 変更点 8: アイコン `frontend/public/`
- 達成すること: React のロゴを、アプリの「学」のアイコンに替える。参照されるファイルを全部そろえる
- 作るファイル（すべて背景 #1976d2・白の「学」・Noto Sans JP の Bold・字は中央）:
  | ファイル | 大きさ | 字の大きさ（辺に対する比） | 使い道 |
  |---|---|---|---|
  | `frontend/public/favicon.ico` | 16・32・48 を 1 つに | 0.8 | タブのアイコン・通知のアイコン（置き換え） |
  | `frontend/public/apple-touch-icon.png` | 180 | 0.62 | iPhone のホーム画面 |
  | `frontend/public/icon-192.png` | 192 | 0.62 | manifest（any） |
  | `frontend/public/icon-512.png` | 512 | 0.62 | manifest（any）・SNS で共有したときの画像 |
  | `frontend/public/icon-maskable-512.png` | 512 | 0.46（端末が丸く切り抜いても字が欠けない、中心から 40% の円に収まる） | manifest（maskable） |
- 消すファイル: `frontend/public/logo192.png`・`frontend/public/logo512.png`
- 作り方（1 回だけ。生成のスクリプトはリポジトリに置かない）: Windows の `NotoSansJP-VF.ttf` を `docker compose cp` でバックエンドのコンテナの `/tmp` に写し、スクラッチパッドに書いた Pillow のスクリプト（`ImageFont.truetype(...).set_variation_by_name("Bold")`・`ImageDraw.text(..., anchor="mm")`・ICO は `Image.save(..., sizes=[(16,16),(32,32),(48,48)])`）を写して実行し、`docker compose cp` で `frontend/public/` に取り出す。作り直すときの手がかりとして、上の表の値をこの計画書に残す

### 変更点 9: `frontend/index.html` アイコンの参照
- 達成すること: 実在するファイルだけを参照し、今のブラウザで要る指定だけにする
- `<link rel="icon" href="/favicon.ico" />`（5 行）を `<link rel="icon" href="/favicon.ico" sizes="any" />` に
- 26-28 行（`apple-touch-icon`・`favicon-32x32.png`・`favicon-16x16.png`）を `<link rel="apple-touch-icon" href="/apple-touch-icon.png" />` の 1 行に
- 30-33 行（Microsoft Tiles の 3 行と見出しの注釈）と 10 行の `msapplication-TileColor`・11 行の `msapplication-navbutton-color` を消す（古い Windows・IE 向けで今は使われない）
- 47 行の `og:image`・53 行の `twitter:image` を `/icon-512.png` に

### 変更点 10: `frontend/public/manifest.json`
- 達成すること: 実在するアイコンと実在する画面だけを参照する
- `icons` を 3 つにする: `{ "src": "/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any" }`・`{ "src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any" }`・`{ "src": "/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable" }`
- `shortcuts`: 3 つとも `icons` を消す（画像を作らない。ショートカットの画像は任意）。「復習」の `url` を `/review` から `/quiz?mode=review` にする（`TodayReviewCard.tsx:59` と同じ道筋）。「新しい学習セッション」（`/quiz`）・「統計」（`/statistics`）は今の道筋にあるので残す
- ほかの項目（名前・色・`display` など）は変えない

### 変更点 11: `docs/runbooks/branch-protection-setup.md` §2（同梱・#693 のコメント）
- 達成すること: 必須のチェックの正の一覧に、GitHub で必須になった `Frontend Production Build` を足す
- コードブロックの `API Types Up To Date` の次に `Frontend Production Build` を足し、「上の 7 つは `.github/workflows/ci.yml`」を「上の 8 つは」に直す。説明に 1 行足す: 「`Frontend Production Build`（I551）は、本番の画面の画像（`frontend/Dockerfile`）を組み立てられるかを見る。テスト・リントが通っても組み立てで落ちるものを止める」
- 一覧のうち `API Types Up To Date`・`E2E Tests (Playwright)` は GitHub でまだ必須になっていない（調べの 6）。一覧は「登録すべきもの」の正なのでそのまま残し、登録は close のときに管理者へ 1 つの依頼として頼む（9 の一覧の行）

## 5. 実装手順（ステップ）
1. アイコンを作る（変更点 8）。作った PNG を Read で見て、字が欠けていないか・中央にあるかを確かめる → 手動 No.2
2. `index.html`・`manifest.json` を直す（変更点 9・10）。ステップ 1 の後
3. 部品 2 つとテストを書く（変更点 1・2）→ TC-01〜TC-04。ステップ 1・2 と並行してよい
4. `App.tsx`・`Layout.tsx` で画面を分ける（変更点 3・4・12）→ TC-07。ステップ 3 の後
5. `vite.config.ts` の塊の分け方とモックの片付け（変更点 5）、テストのファイルの片付け（変更点 6）、`apiResponseUtils.ts`（変更点 7）。ステップ 4 と並行してよい。テストの片付けは変更点 5 の `test` の設定と同じコミットにする（片付けの無い時点を作らない）
6. 手順書（変更点 11）。いつでもよい
7. 組み立ての確かめ → 手動 No.1。ステップ 1〜5 の後

## 6. テスト計画
### 自動
- Vitest（新規 `frontend/src/components/__tests__/PageLoading.test.tsx`・`RouteErrorBoundary.test.tsx`・`frontend/src/utils/__tests__/apiResponseUtils.test.ts`・`frontend/src/utils/__tests__/screenKey.test.ts`）: TC-01〜TC-07（TC-05 はテストの実行中に `debugLog` が出ないことの再発防止。TC-07 は画面の鍵）（`docs/tests/open/I693_auto_test.md`）。部品の単体のテストにする（利用者に見える振る舞いの要＝印の出る時機と、失敗の表示・やり直し・道筋が変わったときの戻り。画面を通す流れは E2E と画面の確かめで見る）
- 既存の Vitest 全部（CI の Frontend Tests）・E2E（CI の E2E Tests）: 変更点 3〜7 で既存の振る舞いが変わらないこと
- 決定論ゲート: 無し（設定値の写しの照合は作らない・`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）
### 手動
- `docs/tests/open/I693_manual_test.md`。組み立ての警告と参照の実在（No.1）・アイコンの見た目（No.2）・画面での読み込み中の印と失敗の表示（Playwright MCP で画面のファイルの読み込みを遅らせる・止める。No.3〜No.5）・テストの出力に `debugLog` が出ないこと（No.6）。すべて Claude

## 7. ロールバック
- PR を revert する（DB・API の変更は無い）。アイコンは revert で React のロゴに戻る

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: `mockReset` で、テストの外（ファイルの先頭・`beforeAll`）で付けたモックの実装が 2 件目から消え、テストが落ちる | 調べの 4 で設定を重ねて全 266 件が通ることを確かめた。CI の Frontend Tests で再び確かめる | 回避 |
| R2: 公開し直した後、開いたままの画面が古い塊の名前を読みにいき失敗する | 変更点 2 の失敗の表示と「再読み込み」（`index.html` から読み直す）で回復できる。自動の読み直しは繰り返しの恐れがあるので入れない | 回避 |
| R3: 本番の nginx が png・ico を 1 年キャッシュするので、一度アイコンを見た端末は古い React のロゴを出し続ける | 本番の環境はまだ無く、見た端末が無い。アイコンを今後変えるときの扱い（名前を変える）は後に回す項目 | 受け入れ |
| R4: ライブラリの塊の分け方が、依存の版上げ（#560〜#562）で合わなくなり、また 500 kB を超える | 警告の上限は上げないので、超えたら組み立ての出力に警告が出て気づける。分け方の注釈に理由を書く | 受け入れ |
| R5: 読み込み中の印が E2E の待ち方と合わず、E2E が不安定になる | 印は 300 ミリ秒の後に出るだけで、画面の要素の出る順は変わらない。Playwright は要素が出るまで待つ。CI の E2E で確かめる | 回避 |
| R6: ログインの前の画面の間の移動（ログインから登録へなど）では、React の遷移の既定で、読み込みが終わるまで前の画面が出たままになり、印が出ない | ログインの前の画面は小さい（登録 13.5 kB・パスワードの再設定 4.8 kB）ので待ちは短い。外の `Suspense` に鍵を付けると `Layout` ごと作り直すので付けない（変更点 12） | 受け入れ |
| R7: 画面の鍵が ID の形（数字・UUID）以外の値を含む道筋で、同じ画面の中の移動のたびに画面を作り直す | 今の道筋の値は数字の ID だけ（変更点 12）。新しい形の値を道筋に足すときは `toScreenKey` を直す（TC-07 に例を足す）。`quiz/:id?` の ID の有無（`/quiz` と `/quiz/12`）は別の鍵になるが、今は `/quiz` から `/quiz/<id>` へ移る箇所が無い（`grep -rn "navigate(\`/quiz/" frontend/src` が 0 件） | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 読み込み中は `Layout` の上のバーと左のメニューを残し、中身の場所の中央に `CircularProgress`。ちらつきを防ぐ短い遅れを入れる。ログインの前の画面は画面全体の中央。`Login` は分けない
- アイコンはテーマの青 #1976d2 の上に白の「学」。React のロゴは差し替える／消す。`manifest.json` の壊れた参照（無いアイコン・ショートカットの画像・無い画面 `/review`）も直す
- 同梱: `docs/runbooks/branch-protection-setup.md` に `Frontend Production Build` を足す
Claude が決めた（技術的な選択と理由。要件・基本設計・UI/UX の仮定は計画レビューの前にユーザーに確認する）:
- 遅れは 300 ミリ秒（0.1 秒より短い待ちは気づかれず、1 秒を超えると待ちを示す必要がある、という応答の時間の目安の間。ちらつきを防ぎつつ、遅いときにはすぐ出す）。読み上げの名前は「画面を読み込んでいます」— ユーザーの委任（「BP の観点で最善の方法で」）の範囲の細部
- 読み込みの失敗の表示を足す（変更点 2）。文言「画面を表示できませんでした。再読み込みしてください。」とボタン「再読み込み」— イシューには書かれていないが、画面を分けると新しく起きうる失敗で、規約 §10（ルートごとの Error Boundary とやり直しの操作）と ux-rules §1（同じ画面で何が起きたかと次にすることを出す）に従う形。ユーザーの委任（BP で）の範囲として決め、止めない
- Error Boundary はクラスの部品で自作する（`react-error-boundary` を足さない）— 1 か所だけで使い、依存を増やすほどの機能が要らない。React の公式の書き方（https://react.dev/reference/react/Component#catching-rendering-errors-with-an-error-boundary）
- 道筋が変わったら失敗の表示を戻す方式は `componentDidUpdate` の `resetKey` の比較にする（`key` で作り直すと同じ画面の中の移動で画面の状態を失う）
- 塊の分け方は Vite 8（rolldown）の `build.rolldownOptions.output.codeSplitting.groups` で React 系と MUI 系の 2 つ。警告の上限は上げない（警告の役目を保つ）。グラフのライブラリは Statistics・Dashboard の塊に入ったままにする（その画面でしか使わない）
- Vitest は `mockReset: true`＋`restoreMocks: true`（Jest の `resetMocks` に当たり、一度だけの値の持ち越しまで消す。`clearMocks` は呼び出しの記録しか消さず、イシューの問題 4 の `mockResolvedValueOnce` の残りを防げない）。各ファイルの重複した呼び出しは消す
- 開発だけの出力は `MODE === 'development'`（#551 の前と同じ範囲に戻す。テストの出力に出す理由が無い）
- アイコンの組は、今のブラウザで要る最小（favicon.ico・apple-touch-icon 180・manifest の 192・512・maskable 512）。72〜384 の各大きさ・favicon の PNG・Microsoft のタイルは作らない（端末が 192・512 から縮める。タイルは古い Windows 向け）。SVG のアイコンは作らない（字を図形にする道具がホストに無く、フォントに頼る SVG は端末で見え方が変わる）
- フォントは Noto Sans JP（SIL OFL。フォントで描いた画像の配布は許されている）
- `as Mock` → `vi.mocked` のそろえと `userEvent.setup()` の共通の補助は行わない — 規約に決まりが無く、動きが変わらない書き換えを 20 ファイルに広げると差分が大きくなるだけ。`userEvent.setup()` は規約 §14 どおり各テストで呼ぶ形が user-event 14 の推奨
- 一覧 docs/reviews/backlog/I546.md F10: 同梱 — 一覧の E2E（と、調べで見つけた API Types）が GitHub で必須になっていない件。手順書は「登録すべきもの」として残し、close のとき管理者に登録を 1 つの依頼で頼み、`gh pr checks <PR> --required` で登録を確かめてから一覧の行を消す
- 一覧 docs/reviews/backlog/I224.md F9・I223.md B1〜B4（`FILE=-`）: 残す — ハーネスの測定・bot の停止中の後始末で、このイシューの変更と関係しない
- セキュリティ: 入力・認証・認可・個人情報の扱いは変えない。`console.error` に出すのは描画の例外だけ（規約 §11）。`dangerouslySetInnerHTML` は使わない。依存の追加・更新は無い（npm audit の対象は変わらない）。セキュリティ影響なし
- P3/P5/P8 影響なし（DB・外部 API・非同期・新しいインフラが無い）。P9 影響なし（個人情報・テナントのデータを扱わない）
- 高リスク判定: 当たらない（認証・認可・テナント境界・管理画面の権限・ファイルのアップロード・外部公開 API を変えない。`.github/*` などの例外のファイルも変えない）
Danger Ops（有無。有りのときは 影響範囲・代替案・ロールバック・実行コマンド を書く。条件と手順は docs/runbooks/danger-ops.md）:
- 無（リポジトリの画像 2 つを消すだけで、データ・環境には触れない）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| `Layout.tsx`（247 行）を規約 §4 の 200 行以内に分ける | | このイシューの変更は数行で、部品の分け方の見直しは範囲外 |
| GitHub の必須のチェックに `API Types Up To Date`・`E2E Tests (Playwright)` を登録する（管理者の操作。close で依頼し、`gh pr checks <PR> --required` で確かめる） | I546 F10（`docs/reviews/backlog/I546.md`） | GitHub の保護の設定は管理者だけが変えられる。手順書の一覧はすでに登録すべきものとして書いてある |
| 名前に指紋の無い静的ファイル（アイコン・`manifest.json`）のキャッシュの扱い（nginx の 1 年の `immutable`） | | 本番の環境を作るときに決める（R3）。今は見た端末が無い |

## 13. 性能・UX設計
- 性能: 最初に読む JavaScript は入口 162 kB＋vendor-react 179 kB＋vendor-mui 401 kB（計 約 742 kB・gzip 約 232 kB）。今の 1,567 kB（gzip 470 kB）の半分。統計・ダッシュボードのグラフの部品は、その画面を開いたときだけ読む
- 読み込み中: ログインの後は中身の場所の中央、ログインの前は画面全体の中央に `CircularProgress`。300 ミリ秒の後に出す。読み上げの名前「画面を読み込んでいます」
- 失敗: 同じ場所に `Alert`（error）と「再読み込み」のボタン。ログインの後は上のバーと左のメニューが残るので、ほかの画面へ移れる。移ると表示は消える
- 空の状態・削除の確認: 該当なし（データを出す画面の中身は変えない）
- アクセシビリティ: 回る印に `aria-label`。`Alert` は `role="alert"` で読み上げられる。ボタンはキーボードで押せる（MUI の `Button`）。白の字と #1976d2 の明るさの比は 4.6:1

## 計画変更記録
- 2026-12-05 plan-review（3 回目）: 計画書の記載: [手動 No.1・No.2 の確かめ方・R7・後に回す項目の表] → 採った方法: No.1 の対象と不在の判定を exit 0 の形に、No.2 に `textbbox` の測定を、TC-07 と R7 に `/quiz` と `/quiz/12` が別の鍵になることを、表に必須のチェックの登録の行を足した — 理由: 計画レビュー（判定 OK）の Warning 4 件。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-05 implement: 計画書の記載: [変更点 4 は `Suspense` で `Outlet` を包むだけ] → 採った方法: `Suspense` に画面の鍵（`toScreenKey`・変更点 12）を付け、AC 3・5 の文言と R6・R7・TC-07 を足した — 理由: 画面での確かめで、React Router 7 の画面の移動が React の遷移になり、メニューで移ると前の画面が残って印が出なかった（AC 3 を満たさない）。比べた案: (a) 道筋そのものを鍵にする — `/quiz/1` から `/quiz/2` のような同じ画面の中の移動で状態を失う (b) 鍵を付けず React の既定（前の画面を残す）を受け入れる — 設計確認メモ（中身の場所に印を出す）と ux-rules §2（処理中を必ず見せる）に合わない (c) ID の部分を伏せた画面の鍵 — React の公式の書き方で、同じ画面の中の状態も保てる。(c) を採った。計画レビューのやり直し: 要（方式を変え、受け入れ条件の文言を足す）
- 2026-12-04 plan-review: 計画書の記載: [失敗の表示の文言「画面を読み込めませんでした。通信の状態を…」・手動 No.6 の `grep -c`・App.test.tsx に触れない] → 採った方法: 文言を描画の例外にも合う「画面を表示できませんでした。再読み込みしてください。」に、`debugLog` の確かめを単体テスト TC-05・TC-06（`vi.stubEnv`）に、`App.test.tsx` の `act` の警告の扱いを影響範囲に書いた — 理由: 計画レビュー（判定 OK）の Warning 3 件。計画レビューのやり直し: 不要（findings への対応の追記だけで、方式・範囲・受け入れ条件は変えない）

## レビュー結果
- [20261205_0224 判定: ✅ 完了](../../reviews/I693_plan_review_20261205_0224.md)
- [20261204_2001 判定: ✅ 完了](../../reviews/I693_plan_review_20261204_2001.md)
