# I502 計画書: 画面のトークン更新を直す（URL・新しい refresh の保存・ログアウトの失敗・期限切れの後の戻り先）

## 基本情報
- **計画書ID**: plan_I502
- **関連イシュー**: #502
- **Draft PR**: #692
- **作成根拠資料**: docs/issues/open/I502.md（起点イシュー・GitHub #502 の本文の写し）
- **実装後評価**: docs/reviews/open/I502_review.md
- **作成日**: 2026-12-04

## 1. 背景/目的
- 画面がログインの期限（アクセストークン 60 分）を延ばす通信の宛先を間違えていて、延長が毎回失敗し、期限の後の最初の操作でログアウトされる。宛先を直し、延長で返る新しい refresh トークンを保存する
- ログアウトの API が失敗したときの扱いを決まったとおりにし（手元は必ず消す・「ログアウトしました」・失敗は記録に残す）、記録にトークンが混ざらないようにする
- 延長もできずにログイン画面に移ったとき、「セッションが期限切れです。再度ログインしてください。」を確実に見せ、ログインし直したら元の画面に戻す

### 調査結果
**原因の概要**: 画面は `/api/auth/token/refresh/` に延長を頼むが、サーバーの窓口は `/api/auth/refresh/` なので、毎回「見つからない（404）」になる。この食い違いは最初にリポジトリへ資材を入れたとき（I004・2026-03-20）からあり、画面とサーバーの宛先を突き合わせる確かめが無かったので見つからなかった。

**詳細**:
1. 宛先の食い違い: `frontend/src/services/api.ts:142` と `frontend/src/services/auth.service.ts:56` が `/api/auth/token/refresh/`。サーバーは `backend/accounts/urls.py:31` の `auth/refresh/`（`TokenRefreshView`）。`git log -S` で、両方とも `8b6a3399`（I004）から変わっていない
2. 起きる流れ（#502 の 2 件目のコメント・I636 の test-gate のトレース）: API が 401 → 画面の延長 `/api/auth/token/refresh/` が 404 → `handleAuthFailure` でトークンを消してログイン画面へ。普段の利用でも 60 分を過ぎた最初の操作で起きる。計画の実装ステップ 1 で、直す前の develop で Playwright で再現する
3. 新しい refresh トークンを捨てている: `api.ts:151` は応答の `access` だけを保存する。サーバーは `ROTATE_REFRESH_TOKENS=True`（`backend/core/settings.py:181`）で毎回新しい `refresh` を返す。型 `TokenRefreshResponse`（`frontend/src/services/types.ts:57`）にも `refresh` が無い
4. 延長の経路が 2 つ: 401 のときの `api.ts` の `refreshAccessToken`（実際に動く）と、`auth.service.ts:54` の `refreshToken` → `AuthContext.tsx:237` の `refreshToken`。後者はどこからも呼ばれていない（`grep -rn "refreshToken()" frontend/src` が 0 件・`useAuth()` の利用側も 0 件）
5. 同時の 401: `api.ts:91-129` は `refreshingToken` の旗と `refreshPromise` で 1 回にまとめるつもりだが、待つ側は `_retry` を付けずにやり直すので、やり直しがまた 401 だと 2 回目の延長に入る
6. ログアウトの失敗: `auth.service.ts:34-51` は失敗しても手元を消し、`console.error('Logout API call failed:', error)` で記録している。`AuthContext.tsx:226-235` は「ログアウトしました」を出す。決めた扱い（設計確認メモ）はほぼ満たしているが、記録の `error`（axios のエラー）は送った本文 `{"refresh":"…"}` を中に持つので、refresh トークンがコンソールに出る（規約 `rules/react-coding-standards-integrated.md` §11「`console` に個人情報・トークンを出さない」に反する）。同じく `api.ts:154` の延長の失敗・`AuthContext.tsx:65` の `Token validation failed`（送ったヘッダーにアクセストークン）・`frontend/src/pages/Login.tsx` の `Login error:`（送った本文にパスワード）・`frontend/src/components/ErrorToast.tsx:14-16` の `console.log`（失敗の応答と要求の中身）も axios のエラーを丸ごと出している。テストは無い
7. 期限切れの知らせが見えない: `api.ts:159-175` の `handleAuthFailure` は `toast.error(...)` の直後に `window.location.href = '/login'` で読み込み直すので、通知は次の画面に残らない。戻り先も渡していないので、ログインの後は `/dashboard` に行く（`Login.tsx:49` は `location.state?.from?.pathname` だけを見て、クエリも捨てる）
8. ログイン前に保護された画面を開いたときの戻り先は、`frontend/src/components/ProtectedRoute.tsx:28` が `state={{ from: location }}` を渡し、`Login.tsx:49` が使う（ルーターの状態なので、読み込み直しをまたいで渡せない）
9. 読み込み直しの直後の延長の失敗: `AuthContext.tsx:47-77` の `initializeAuth` は `getCurrentUser` が失敗すると `setUser(null)` するので、`ProtectedRoute` が同時にルーターでログイン画面へ移る。`handleAuthFailure` の読み込み直しとぶつかる（どちらが勝つかはブラウザ次第）
10. 延長の通信は `axios.post`（共通のインスタンスの外）で送っている。規約 §1「axios のインスタンス 1 つ」・§6「トークンの更新は `services/api.ts`」。共通のインスタンスで送ると、テストで `ApiClient` に渡したインスタンスで差し替えられる（`frontend/src/services/__tests__/api.test.ts` の作り）。延長の窓口 `TokenRefreshView` は simplejwt の `TokenViewBase` で、`authentication_classes = ()` なので、期限切れのアクセストークンのヘッダーが付いても 401 にならない
11. テストの道具（規約と依存の照合）: 規約 §1・§14 は Vitest・MSW だが、今は Jest（`frontend/package.json:40` の `react-scripts test`）と axios-mock-adapter（`frontend/package.json:54`）。規約 §16 の表で、移行は #551・#511 が受け持ち、それまで新しいテストは今の道具で書く（ほかのイシューで先に入れない）。E2E は CI で `RATELIMIT_ENABLE=false`（`.github/workflows/e2e.yml:32`）なので、ログインを足しても回数制限に当たらない
12. 規約 §11（トークンを localStorage に置かない）との差は #553 が直す（規約 §16 の表の行・設計確認メモ）。本イシューは置き場所を変えない

## 2. 受け入れ条件
- [ ] アクセストークンが期限切れ（401）になったとき、画面が `POST /api/auth/refresh/` で延長し、元の操作がそのまま成功する（Jest・E2E）
- [ ] 延長で返った新しい refresh トークンが保存され、次の延長ではそれが送られる（Jest・E2E）
- [ ] 同時に複数の 401 が来ても、延長の通信は 1 回だけで、全部の操作が成功する（Jest）
- [ ] 延長の通信そのものが 401 のとき、延長をもう一度試さない（Jest）
- [ ] 別のタブが先に延長して refresh トークンが入れ替わっていたとき、このタブの延長の失敗でログアウトしない（Jest）
- [ ] ログアウトの API が失敗しても、手元の `accessToken`・`refreshToken`・`user` は消え、「ログアウトしました」が出て、失敗がコンソールに記録される（Jest・画面の確認）
- [ ] アクセストークンが期限切れのときにログアウトしても、延長を起こさず、アクセストークンのヘッダーを付けずに、手元の今の refresh トークンをログアウトの API に送る（Jest）
- [ ] 延長・ログアウト・ログイン・利用者の確かめの失敗の記録に、トークンもパスワードも出ない（Jest・画面の確認）
- [ ] 延長もできずに保護された画面からログイン画面に移ったとき、「セッションが期限切れです。再度ログインしてください。」が見え、ログインし直すと元の画面（パスとクエリ）に戻る。画面を読み込み直した直後でも同じ（Jest・E2E）
- [ ] 戻り先が同じサイトの中のパスでない（`//` で始まる・`http` で始まる・`/\` で始まる・`javascript:` など）ときは `/dashboard` に移る（Jest）
- [ ] 既存のテスト・E2E に退行が無い（CI）

## 3. 影響範囲
- Backend: なし
- Frontend: 通信の土台（`services/api.ts`）・認証のサービス（`services/auth.service.ts`・`services/types.ts`）・認証の状態（`contexts/AuthContext.tsx`）・ログイン画面（`pages/Login.tsx`）・通知の部品（`components/ErrorToast.tsx`）・道筋の定数（`constants/routes.ts`）・戻り先の小さな関数（`utils/redirect.ts`・新規）・テスト（`services/__tests__/`・`utils/__tests__/`・`pages/__tests__/Login.test.tsx`・`e2e/tests/auth.spec.ts`）
- DB: なし
- Config/Infra: なし（依存の追加なし）
- `frontend/src/components/ProtectedRoute.tsx`: 変えない（今の `state={{ from: location }}` をそのまま使う。`Login.tsx` の側でクエリも読むようにする）
- 規約: 変えない（`rules/react-coding-standards-integrated.md` §11 との差は #553）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 延長は `services/api.ts` の 1 か所だけにし、宛先は定数 1 つ（`TOKEN_REFRESH_URL = '/api/auth/refresh/'`）にする。通信は共通のインスタンスで送り、延長の通信自体の 401 では延長しない
- 延長の中身（今の refresh を読む → 送る → access と新しい refresh を保存）は 1 つの関数にし、同時の 401 は同じ Promise を待たせて 1 回にまとめる
- 延長もできないときは、トークンを消して `/login?reason=session_expired&next=<元のパスとクエリ>` へ読み込み直す（読み込み直しで画面の状態・取得の控えも捨てる）。知らせはログイン画面が `reason` を見て出す。戻り先は `next`（読み込み直しの後）と、今の `state.from`（ルーターの中の移動）の両方を同じ関数で確かめてから使う
- 記録には状態の番号（HTTP の status）か短い文だけを出し、axios のエラーを丸ごと出さない
- 差し替え無しでテストできるように、`ApiClient` に「移動の関数」を、`AuthService` に「使う `ApiClient`」を渡せるようにする（既定は今の動き）

### 4-1. `frontend/src/services/api.ts`
達成すること: 宛先の直し・新しい refresh の保存・延長の 1 本化・同時の 401 で 1 回・別タブの延長に負けない・期限切れの戻り先と理由を渡す・記録にトークンを出さない。
- `declare module 'axios'` の `AxiosRequestConfig` に `_retry?: boolean`（この要求は延長しない・延長の後のやり直しの印）と `skipAuthHeader?: boolean`（アクセストークンのヘッダーを付けない）を足し、`error.config as AxiosRequestConfig & { _retry?: boolean }` の型の付け足しを消す
- `export const TOKEN_REFRESH_URL = '/api/auth/refresh/';`
- 要求のインターセプタ: `config.skipAuthHeader` が true なら `localStorage` のトークンを付けず、`config.headers.delete('Authorization')` で既定のヘッダー（`setAuthToken` が入れたもの）も外す。延長の通信（`TOKEN_REFRESH_URL`）にも `skipAuthHeader: true` を付ける（窓口は認証を見ないので、送らなくてよいものは送らない）
- コンストラクタを `constructor(instance?: AxiosInstance, redirect: (url: string) => void = (url) => window.location.assign(url))` にし、`private readonly redirect` に持つ
- `refreshingToken` の旗を消し、`private refreshPromise: Promise<string> | null = null` だけにする。`private redirectingToLogin = false` と、読むだけの `public get isRedirectingToLogin(): boolean` を足す
- 応答のインターセプタの 401 の分岐を次にする:
  ```ts
  if (error.response?.status === 401 && originalRequest && !originalRequest._retry) {
    originalRequest._retry = true;
    try {
      const newToken = await this.refreshAccessTokenOnce();
      originalRequest.headers.Authorization = `Bearer ${newToken}`;
      return this.instance(originalRequest);
    } catch (refreshError) {
      this.handleAuthFailure();
      return Promise.reject(refreshError);
    }
  }
  ```
- `private refreshAccessTokenOnce(): Promise<string>`: `refreshPromise` が無ければ `this.refreshAccessToken().finally(() => { this.refreshPromise = null; })` を入れて返す。あればそれを返す
- `private async refreshAccessToken(): Promise<string>`:
  ```ts
  const usedRefresh = localStorage.getItem('refreshToken');
  if (!usedRefresh) throw new Error('No refresh token available');
  try {
    const { data } = await this.instance.post<TokenRefreshResponse>(
      TOKEN_REFRESH_URL, { refresh: usedRefresh }, { _retry: true, skipAuthHeader: true },
    );
    localStorage.setItem('accessToken', data.access);
    if (data.refresh) localStorage.setItem('refreshToken', data.refresh);
    return data.access;
  } catch (error) {
    // 別のタブが先に延長して refresh を入れ替えていたら、そのタブが保存した access を使う
    const currentRefresh = localStorage.getItem('refreshToken');
    const currentAccess = localStorage.getItem('accessToken');
    if (currentRefresh && currentRefresh !== usedRefresh && currentAccess) return currentAccess;
    console.error('Token refresh failed:', describeError(error));
    throw error;
  }
  ```
- `describeError(error: unknown): number | string`（このファイルの中の関数・export して auth.service.ts・AuthContext.tsx・Login.tsx からも使う）: axios のエラーで応答があれば `error.response.status`、応答が無ければ `error.code ?? 'network'`、axios のエラーでなければ `'unknown'`。トークン・本文・ヘッダーを返さない
- `handleAuthFailure()`: `accessToken`・`refreshToken`・`user` を消す。今の公開の画面（`/login`・`/register`・`PASSKEY_SETUP_PATH`）の判定はそのまま。公開の画面でなければ、`redirectingToLogin` が false のときだけ true にして `this.redirect(buildSessionExpiredLoginPath(window.location.pathname + window.location.search))` を呼ぶ（同時の失敗で 1 回だけ移る）。`toast.error('セッションが期限切れです…')` はここから消す（ログイン画面が出す）
- 開発の通信の記録（`REACT_APP_ENABLE_API_LOGGING` が `'true'` のとき・`frontend/.env.development`）の 3 か所（要求・応答・失敗）で、URL に `/auth/` を含む通信は `data` を出さず `'(認証の通信は中身を出さない)'` にする（`const loggableData = (url: string | undefined, data: unknown) => …` をこのファイルの中に置く）。延長を共通のインスタンスに移すと、延長で送る refresh と返る新しいトークンがこの記録に出るため。ログインのパスワードも同じく出なくなる
- `handleApiError` は変えない（`/auth/` を含む URL は通知しないので、延長の失敗の 401 も通知しない）

### 4-2. `frontend/src/services/types.ts`
- `TokenRefreshResponse` に `refresh?: string`（`ROTATE_REFRESH_TOKENS` が True のときだけ返る）を足す

### 4-3. `frontend/src/services/auth.service.ts`
達成すること: 使われていない 2 本目の延長を消し、ログアウトの失敗の記録からトークンを外す。
- `class AuthService` を `export class AuthService` にし、`constructor(private readonly client: ApiClient = apiClient)` を足して、中の `apiClient.` を `this.client.` にする（既定の `export default new AuthService()` は今と同じ）
- `refreshToken()`（54-60 行）を消し、`TokenRefreshResponse` の import を消す
- `logout()` のログアウトの通信を `this.client.post(`${this.AUTH_BASE_URL}/logout/`, { refresh }, { _retry: true, skipAuthHeader: true })` にする — ログアウトの窓口（`backend/accounts/views.py:660-673` の `logout_view`）は `AllowAny` で、本人の確かめは送った refresh トークンそのもの。アクセストークンのヘッダーを付けると、期限切れのとき `JWTAuthentication` が 401 を返して延長が走り、refresh が入れ替わった後に古い refresh でログアウトをやり直すので、新しい refresh がサーバーで無効にならない（#501 の後に効く穴・セキュリティレビュー S1）
- `logout()` の `console.error('Logout API call failed:', error)` を `console.error('Logout API call failed:', describeError(error))` にする。手元を消す処理は今のまま（失敗しても必ず消える）

### 4-4. `frontend/src/contexts/AuthContext.tsx`
達成すること: 使われていない延長を消し、読み込み直しの直後の延長の失敗でルーターの移動とぶつからないようにし、記録からトークンを外す。
- `AuthContextType` の `refreshToken: () => Promise<void>;`・`const refreshToken = async () => {…}`・`value` の `refreshToken,` を消す
- `initializeAuth` の `catch` の先頭で `if (apiClient.isRedirectingToLogin) return;`（ログイン画面への読み込み直しが始まっているので、`loading` を true のまま残し、`ProtectedRoute` に移動させない）。`console.error('Token validation failed:', error)` を `describeError(error)` に替える
- `logout()` は変えない（`authService.logout()` は失敗を投げないので「ログアウトしました」が出る）

### 4-5. `frontend/src/utils/redirect.ts`（新規）
達成すること: 戻り先を同じサイトの中のパスだけに絞る判定を 1 か所に置く。
```ts
export const SESSION_EXPIRED_REASON = 'session_expired';

/** 戻り先に使ってよい値なら、そのパス（パス＋クエリ＋#）を返す。だめなら null */
export function safeNextPath(value: string | null | undefined): string | null {
  if (!value || !value.startsWith('/') || value.startsWith('//') || value.startsWith('/\\')) return null;
  try {
    const url = new URL(value, window.location.origin);
    if (url.origin !== window.location.origin) return null;
    if (url.pathname === LOGIN_PATH) return null; // ログインの後にログイン画面へ戻さない
    return `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return null;
  }
}

/** 期限切れでログイン画面に移るときの道筋（戻り先が使えなければ next を付けない） */
export function buildSessionExpiredLoginPath(next: string): string {
  const params = new URLSearchParams({ reason: SESSION_EXPIRED_REASON });
  const safe = safeNextPath(next);
  if (safe) params.set('next', safe);
  return `${LOGIN_PATH}?${params.toString()}`;
}
```
- `new URL` の origin の比べで、タブ・改行を混ぜた `/\t/evil.example` のような形（URL の読み取りで `//evil.example` になる）も落とす

### 4-6. `frontend/src/constants/routes.ts`
- `export const LOGIN_PATH = '/login';` を足す（`utils/redirect.ts` が使う。`App.tsx` のルートの文字列は今回変えない）

### 4-7. `frontend/src/components/ErrorToast.tsx`
- `export const SESSION_EXPIRED_MESSAGE = 'セッションが期限切れです。再度ログインしてください。';` と `export const showSessionExpiredToast = () => toast.error(SESSION_EXPIRED_MESSAGE, { id: 'session-expired', duration: 5000 });` を足す（`id` で、開発の StrictMode の 2 回の実行でも 1 つだけ出す）
- `showErrorToast` の先頭の 3 行の `console.log`（失敗の応答・要求の中身を丸ごと出す・14-16 行）を消す

### 4-8. `frontend/src/pages/Login.tsx`
達成すること: 期限切れの知らせを出し、読み込み直しの後（`next`）とルーターの中の移動（`state.from`）のどちらからも、元の画面に戻す。
```ts
const params = new URLSearchParams(location.search);
const stateFrom = location.state?.from as { pathname?: string; search?: string } | undefined;
const from =
  safeNextPath(params.get('next')) ??
  safeNextPath(stateFrom?.pathname ? `${stateFrom.pathname}${stateFrom.search ?? ''}` : null) ??
  '/dashboard';
const sessionExpired = params.get('reason') === SESSION_EXPIRED_REASON;
useEffect(() => {
  if (sessionExpired) showSessionExpiredToast();
}, [sessionExpired]);
```
- `onSubmit` の `console.error('Login error:', error)` を `describeError(error)` に替える（送った本文のパスワードを出さない）
- `react-router-dom` から新しい名前を import しない（`useSearchParams` を使わず、今の `useLocation` の `search` を読む。規約 §1）

### 4-9. テスト
- `frontend/src/services/__tests__/api.refresh.test.ts`（新規）: TC-01〜TC-07
- `frontend/src/services/__tests__/auth.service.test.ts`（新規）: TC-08・TC-15
- `frontend/src/utils/__tests__/redirect.test.ts`（新規）: TC-09
- `frontend/src/pages/__tests__/Login.test.tsx`（追記）: TC-10〜TC-12
- `e2e/tests/auth.spec.ts`（追記）: TC-13・TC-14

## 5. 実装手順（ステップ）
1. 再現（未知の確かめ）: コードを変える前の作業ツリー（feature ブランチ・画面のコードは develop と同じ）でアプリを起動し、ログインした後に `localStorage.accessToken` を壊して保護された画面を開き、`POST /api/auth/token/refresh/` が 404 になってログイン画面に移ることを Playwright MCP で確かめ、結果をレビュー文書に書く（→ 手動テスト No.0）。再現しなければ計画を見直す
2. 戻り先の関数: `constants/routes.ts`・`utils/redirect.ts` とテストを先に書いて通す（→ TC-09）
3. 延長の直し（縦の一本）: `services/types.ts`・`services/api.ts` を直し、テストを先に書いてから直す（直す前のコードで TC-01・TC-02・TC-04 が落ちることを確かめる）（→ TC-01〜TC-07）。ステップ 2 の後
4. 認証のサービスと状態: `auth.service.ts`・`AuthContext.tsx` を直す（→ TC-08・TC-15）。ステップ 3 の後（`describeError` と `isRedirectingToLogin` を使う）
5. ログイン画面と通知: `ErrorToast.tsx`・`Login.tsx` を直す（→ TC-10〜TC-12）。ステップ 2 の後（ステップ 3・4 と並行してよい）
6. E2E: `e2e/tests/auth.spec.ts` に足す（→ TC-13・TC-14）。ステップ 3〜5 の後。直す前のコードで落ちることは、ステップ 1 で TC-13・TC-14 と同じ操作（手動 No.0。アクセストークンだけ壊す・両方壊す）を直す前の画面で行い、`/login`（クエリなし）に移ることで確かめる。手元で E2E が流せるときは、直した後に `services/api.ts` の `TOKEN_REFRESH_URL` を一時的に `/api/auth/token/refresh/` に戻して TC-13 が落ちることも 1 回流して確かめ、レビュー文書に書く
7. 画面の確認（Claude・Playwright MCP）: 手動テスト No.1〜No.5。ステップ 6 の後（test-gate）

## 6. テスト計画
### 自動
- Jest（単体・部品）: TC-01〜TC-12（`docs/tests/open/I502_auto_test.md`）。API は `ApiClient` に渡した axios のインスタンスを axios-mock-adapter で差し替える（今の `api.test.ts` と同じ作り。MSW への移行は #511）。移動は `ApiClient` に渡す関数で受ける（`window.location` を書き換えない）
- E2E（Playwright）: TC-13（延長が本物のサーバーで通る。画面とサーバーの宛先の食い違いを止める唯一のテスト）・TC-14（期限切れ → 知らせ → ログイン → 元の画面。読み込み直しの直後のぶつかりも確かめる）。どちらもテストの中で新しくログインし、ほかのテストと共有する `user_a.json` の refresh トークンを入れ替えない
- 再発防止: TC-01・TC-02・TC-13 は直す前のコードで落ちる（ステップ 3 で TC-01・TC-02 の失敗を確かめる）
- テストの段の選び方: 判定と並び（1 回にまとめる・別タブ・戻り先の判定）は Jest、画面とサーバーの宛先の一致と、読み込み直しをまたぐ流れは E2E
- 失敗の注入（FG）の記録: テスト文書の FG の列にある TC は、実装の中で 1 回ずつ対象を壊して落ちることを確かめ、`docs/reviews/open/I502_review.md` の「## テスト結果」に `TC-xx: 壊した箇所 → 落ちたテストの名前` の形で 1 行ずつ残す（ステップ 3〜5 の終わりに行う）
- 決定論ゲート（review-gate で 1 回流す grep など）は作らない（守りたい振る舞いは Jest・E2E が CI で毎回確かめる）
### 手動
- `docs/tests/open/I502_manual_test.md`（実施者は全部 Claude・Playwright MCP）: No.0 再現（実装前）・No.1 延長して操作が続く・No.2 期限切れ → 知らせ → 元の画面・No.3 ログアウトの API の失敗・No.4 よそのサイトの戻り先・No.5 コンソールにトークンが出ない

## 7. ロールバック
- PR を revert する（画面だけの変更・DB とサーバーの変更なし）。revert の後は延長が 404 の状態に戻る（今と同じ）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 戻り先 `next` によそのサイトを入れたリンクで、ログインの後によそへ飛ばされる（開いたままの転送） | `safeNextPath` で `/` 始まり・`//`／`/\` 始まりを拒み、`new URL` の origin がこのサイトと同じものだけを使う。だめなら `/dashboard`（TC-09・TC-11） | 回避 |
| R2: 同時の 401 で延長が 2 回走り、#501 の後は古い refresh が無効になって片方がログアウトする | 延長を 1 つの Promise にまとめ、やり直しに `_retry` を付ける（TC-03・TC-04） | 回避 |
| R3: 2 つのタブがほぼ同時に延長し、#501 の後は遅い方が失敗してログアウトする | 失敗したときに localStorage の refresh が送ったものと違えば、別のタブが保存した access を使う（TC-05）。完全な調停（タブ間の鍵）は #553 の作り直しで扱う | 回避 |
| R4: 延長の通信の 401 で、また延長に入って止まらない | 延長の通信に `_retry: true` を付ける（TC-04） | 回避 |
| R5: 読み込み直しの直後に延長が失敗すると、ルーターの移動と読み込み直しがぶつかり、知らせと戻り先が消える | `isRedirectingToLogin` のときは `initializeAuth` が `setUser(null)` しない（TC-14 で本物のブラウザで確かめる） | 回避 |
| R6: 失敗の記録にトークン・パスワードが出る | `describeError` で status か短い文だけを出す（TC-06・TC-08・手動 No.5） | 回避 |
| R9: 期限切れのアクセストークンでログアウトすると延長が走り、古い refresh でログアウトをやり直して、新しい refresh がサーバーで無効にならない（#501 の後） | ログアウトの通信は `_retry`・`skipAuthHeader` で延長もヘッダーも無しにする（TC-15） | 回避 |
| R10: 期限切れでの読み込み直しが何らかの理由で効かないと、読み込み中のまま残る | トークンは先に消しているので、読み込み直せばログイン画面に移る。このアプリは移動を止める処理を持たない。TC-14 で本物のブラウザで移ることを確かめる | 受け入れ |
| R7: E2E が共有する `user_a.json` の refresh トークンを、延長が入れ替える。#501（失効）の後は、並行で走るほかのテストの延長が古い refresh で失敗しうる（今は失効の仕組みが無いので起きない） | 本イシューの E2E は自分でログインして共有の状態を使わない。#501 の計画で E2E の扱いを決めてもらう（後に回す項目） | 受け入れ |
| R8: トークンは localStorage に置いたまま（規約 §11 との差） | #553 で置き場所を変える（設計確認メモ・規約 §16 の表） | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 置き場所は変えず、本イシューを先に単独で直す。置き場所は #553
- ログアウトの API の失敗: 手元のトークン（`accessToken`・`refreshToken`・`user`）は必ず消す・「ログアウトしました」だけを出す・失敗は `console.error` に残す（画面の通知・外への送信はしない）
- 期限切れで延長もできないとき: 文言「セッションが期限切れです。再度ログインしてください。」は今のまま・ログインし直したら元の画面（パスとクエリ）に戻す・同じサイトの中のパスだけ・だめなら `/dashboard`
- 延長の経路を 1 つにまとめる。宛先を 1 か所の定数にする

Claude が決めた（技術的な選択と理由）:
- 延長は `services/api.ts` の `ApiClient` に残し、`AuthContext.refreshToken`・`authService.refreshToken` を消す — 実際に動いているのは 401 の経路だけで、規約 §6 が「トークンの更新は `services/api.ts`」と決めている
- 延長の通信は共通の axios のインスタンスで送る（`axios.post` をやめる） — 規約 §1「インスタンス 1 つ」。テストで差し替えられる。窓口の `TokenRefreshView` は認証を見ないので、古いアクセストークンのヘッダーが付いても 401 にならない（調査結果 10）
- 戻り先の渡し方は、読み込み直しの道筋のクエリ `?reason=session_expired&next=<パスとクエリ>` — 読み込み直しをまたぐのでルーターの状態は使えない。sessionStorage より見て分かり、試しやすい。読み込み直しは残す（前の利用者の取得の控えを捨てる。規約 §5。今のコードにほかの捨て方が無い）
- 戻り先にはパスとクエリを入れ、`#` は入れない — 設計確認メモの「パスとクエリ」どおり。`safeNextPath` は渡された `#` を残す（`state.from` の経路は今も `#` を渡さない）
- 知らせはログイン画面で `reason` を見て出し、`id: 'session-expired'` で 1 つにする — 読み込み直しの前に出す通知は消える（調査結果 7）。文言・出し方（エラーの通知）は今のまま
- `Login.tsx` は今の `state.from` もクエリまで読む — 設計確認メモ「ログイン前の画面を開いたときと同じ仕組みに合わせ」「パスとクエリ」。`ProtectedRoute.tsx` は今の `from: location` で足りるので変えない
- `ApiClient` に移動の関数、`AuthService` に使う `ApiClient` を渡せるようにする — テストで `window.location` やモジュールを書き換えずに済む（計画書の書き方 6）
- 別のタブとの延長のぶつかりは「localStorage の refresh が変わっていたら、そちらの access を使う」だけにする — #501 の後に起きうる事故を安く防ぐ。タブ間の鍵（Web Locks など）は #553 の作り直しで要否を決める
- 記録からトークンを外す範囲は、本イシューで触る失敗の記録（延長・ログアウト・利用者の確かめ・ログイン）と、ログイン失敗で必ず通る `ErrorToast.showErrorToast` の `console.log` 3 行まで — どれも axios のエラーを丸ごと出し、トークンかパスワードを含む（規約 §11）。ほかのファイルの `console` は本イシューの外（42 か所。後に回す項目の表）
- テストは Jest＋axios-mock-adapter で書く — 規約 §16 の表で Vitest・MSW への移行は #551・#511 が受け持ち、ほかのイシューで先に入れない
- `LOGIN_PATH` を `constants/routes.ts` に足す — 規約 §2「画面の道筋は `constants/routes.ts`」。`App.tsx` の文字列の置き換えは本イシューの外（振る舞いを変えないので手を広げない）

セキュリティ・BP の確認:
- 入力の確かめ: 外から来る値は `next`・`reason` のクエリだけ。`next` は `safeNextPath` で同じサイトのパスだけを通す（R1）。`reason` は決まった 1 つの値と比べるだけで、画面に出さない
- 認証・認可: 延長の宛先と保存の直しだけで、権限の判定は変えない。サーバーの変更なし
- 機密データ: トークンをコンソールに出さない（R6）。置き場所の差は #553（R8）
- OWASP: 開いたままの転送（A01 の一部）を R1 で防ぐ。XSS は画面に値を HTML として出さないので新しい面なし。CSRF はヘッダーで送るトークンの作りのままで変化なし
- 依存の追加なし（npm audit の対象の変化なし）。止める水準は npm audit の high/critical（変わらない）
- フレームワークの推奨: 通信は共通の axios のインスタンス 1 つ（規約 §1・§6）。`dangerouslySetInnerHTML` なし

要件適合性・業務ロジック: 受け入れ条件の外の仕様の追加なし（ログインの前の戻り先がクエリまで戻るのは、設計確認メモの「パスとクエリ」の範囲）。マルチテナントの閲覧範囲・ステータスの遷移は変えない（トークンの中身・権限の判定に触らない）。端の値: refresh が無い・応答に refresh が無い・`next` が空／よそのサイト／壊れた URL を扱う

P3/P5/P8 影響なし（DB・外部 API・非同期・新しいインフラ・依存の変更なし）。P9 影響なし（個人情報の新しい扱いなし。記録から外す方向だけ）。P6 は 13 に書く

一覧（`docs/reviews/backlog/`）: 実装対象のファイルに当たる行なし。`FILE=-` の行（I223 B1〜B4・I224 F9）はどれもハーネスの bot・測定の話で本イシューと関係ないので残す
- 一覧 docs/reviews/backlog/I223.md B1〜B4: 残す — bot の停止とハーネスの話で、画面のトークンと関係ない
- 一覧 docs/reviews/backlog/I224.md F9: 残す — ハーネスの測定の話で関係ない

Danger Ops（有無）:
- 無（データの削除・破壊的な変更・大量の更新なし）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| E2E が共有する `user_a.json` の refresh トークンを、並行のテストの延長が入れ替えると、#501 の失効の後は古い refresh の延長が失敗しうる（R7）。#501 の計画で、E2E の共有の状態の扱いを決める | #501 | #501 で失効を入れるまで起きない。#501 の範囲で直すのが自然 |
| `App.tsx` などに残る `'/login'` の文字列を `LOGIN_PATH` に置き換える | #694 | 振る舞いが変わらない整理で、本イシューの受け入れ条件の外 |
| 複数タブの延長の完全な調停（タブ間の鍵・Web Locks など）の要否（R3） | #553 | 本イシューは localStorage の refresh の比べだけで足りる範囲に絞る。置き場所を作り直す #553 で決める |
| 本イシューで触らないファイルで、axios のエラーを丸ごと `console` に出す 42 か所（2026-12-04 の grep。`pages/QuizManagement.tsx` 7・`pages/QuizSession.tsx` 5・`pages/Register.tsx` 3〔送った本文にパスワード〕ほか。どれも要求のヘッダーにアクセストークンを含む）を、`describeError` を使う形にそろえる（規約 §11） | #484 | 本イシューの受け入れ条件の外で、触るファイルが多い。新しいイシューにする |

## 13. 性能・UX設計
- 読み込み中: 読み込み直しの直後に延長が失敗したときは、`ProtectedRoute` の今の読み込み中の表示（`CircularProgress`）のまま、ログイン画面に移る。`window.location.assign` はふつう失敗しない（このアプリは `beforeunload` で移動を止めない）。万一移れなかったときは読み込み中のまま残るが、利用者が読み込み直せば、トークンが消えているので `ProtectedRoute` がログイン画面へ移す（受け入れ・R10）
- エラー: 期限切れはログイン画面でエラーの通知（今の文言・5 秒）。ログアウトの API の失敗は画面に出さない（設計確認メモ）
- 空の状態・削除の確認の導線: 変化なし
- 性能: 延長は同時でも 1 回にまとめる（通信が増えない）
- アクセシビリティ: 通知は今の react-hot-toast（`AppToaster`）のまま。画面の部品は増やさない

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | よそのサイトへの戻り先（`//evil.example`・`https://evil.example`・`/\evil.example`・`/\t/evil.example`・`javascript:alert(1)`・`%2F%2Fevil.example`）がどれも `/dashboard` になる。TC-09・TC-11 が本当にその値でログイン画面の移り先まで確かめているか |
| V2 | 2 | 読んで可 | 同時の 401 で延長が 1 回（TC-03）・延長の 401 で延長しない（TC-04）が、まとめ・`_retry` を外すと落ちるか（失敗の注入は TC の記録にある） |
| V3 | 3 | 読んで可 | 延長・ログアウト・利用者の確かめ・ログインの失敗の記録に、トークン・パスワードの文字が出ないか（TC-06・TC-08・手動 No.5）。本イシューで触る範囲に、axios のエラーを丸ごと `console` に出す箇所が残っていないか |
| V5 | 1 | 読んで可 | 期限切れのアクセストークンでのログアウトが延長を起こさず、ヘッダー無しで今の refresh を送ることを TC-15 が確かめているか（`setAuthToken` の既定のヘッダーも外れているか） |
| V4 | 1 | 読んで可 | 画面とサーバーの宛先の一致を、本物のサーバーで確かめているのが TC-13 で、TC-13 が延長の応答 200 と refresh の入れ替わりを見ているか |

## 計画変更記録
- 2026-12-04 plan-review: 計画書の記載: [ステップ 1「直す前の develop の画面で」・ステップ 6「E2E に足す」] → 採った方法: ステップ 1 は変更前の作業ツリーで起動すると明記・ステップ 6 に E2E の直す前の失敗の確かめ方を足した — 理由: 計画レビューの Warning（P4・P7）への対応。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-04 implement: 計画書の記載: [4-1 に開発の通信の記録の扱いが無い] → 採った方法: 開発の通信の記録で `/auth/` の通信の `data` を出さない — 理由: 画面の確認（手動 No.5 の準備）で、延長を共通のインスタンスに移したことで、`.env.development` の通信の記録に延長の refresh と新しいトークンが出ると分かった（ログインのパスワードは前から出ていた）。受け入れ条件「記録にトークン・パスワードを出さない」の中の直しで、方式・範囲・受け入れ条件は変えない。計画レビューのやり直し: 不要（受け入れ条件を満たすための実装の追記だけ）
- 2026-12-04 design-security-review: 計画書の記載: [ログアウトの通信は今のまま（アクセストークンのヘッダー付き・401 で延長）] → 採った方法: ログアウトの通信と延長の通信に `_retry`・`skipAuthHeader` を付け、受け入れ条件に「期限切れでのログアウトは延長を起こさず、ヘッダー無しで今の refresh を送る」を足した。`safeNextPath` がログイン画面自身を戻り先にしないようにした — 理由: セキュリティ設計レビューで、期限切れのログアウトで新しい refresh がサーバーで無効にならない穴（S1）を見つけた。ログアウトの窓口は refresh そのもので本人を確かめるので、ヘッダーを外すのが最小の直し。計画レビューのやり直し: 要（受け入れ条件を変える）
- 2026-12-04 plan-review（2 回目）: 計画書の記載: [R3・§9「タブ間の鍵は #553」・「ほかのファイルの `console` は本イシューの外」が後に回す項目の表に無い] → 採った方法: 表に 2 行足した — 理由: 計画レビューの Blocker（P1）と Warning（P1・P2）への対応。計画レビューのやり直し: 要（Blocker の解消を確かめる）
- 2026-12-04 plan-review（3 回目）: 計画書の記載: [FG の結果の残し方が無い・読み込み直しが効かないときの扱いが無い] → 採った方法: テスト計画に FG の記録の形を足し、§13・R10 に読み込み直しが効かないときの扱いを書いた — 理由: 計画レビューの Warning（P4・P6）への対応。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-04 implement（/simplify）: 計画書の記載: [延長とログアウトで `{ _retry: true, skipAuthHeader: true }` を直接書く] → 採った方法: `services/api.ts` に定数 `REFRESH_TOKEN_REQUEST` を置いて両方から使う。あわせて、使われなくなった `authService.getRefreshToken()` を消し、`handleAuthFailure` の `'/login'` を `LOGIN_PATH` に、延長の本文に既存の型 `TokenRefreshRequest` を使った — 理由: 2 つの印は必ず一緒に使うので、片方の付け忘れ（ログアウトの穴 S1 が戻る）を防ぐ。どれも振る舞いを変えない整理。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件は変えない）
- 2026-12-04 review-gate（敵対的レビュー 1 周目の Medium 2 件）: 計画書の記載: [`safeNextPath` は入り口の文字列だけ `//` を確かめる・延長の後のやり直しが 401 のときのテストが無い] → 採った方法: `new URL` で畳んだ後の `pathname` が `//` で始まるときも null にし、TC-09 に `/.//evil.example`・`/./\\evil.example`・`/a/..//evil.example` を足した。TC-16（延長は 200 でもやり直しがまた 401 なら延長を繰り返さない）を足した — 理由: 敵対的レビューの指摘（R1 の不変条件・元の要求の `_retry` の false-green）。計画レビューのやり直し: 不要（findings への対応の追記だけ）

## レビュー結果
- [20261204_1307 判定: ✅ 完了](../../reviews/closed/I502_plan_review_20261204_1307.md)
- [20261204_1305 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I502_plan_review_20261204_1305.md)
- [20261204_1301 判定: ✅ 完了](../../reviews/closed/I502_plan_review_20261204_1301.md)

## セキュリティレビュー結果

**実施日**: 2026-12-04

**再実施**: 2026-12-04（計画レビュー 3 回目の後）。前回からの計画の変更（後に回す項目の表の 2 行・FG の記録の形・R10）は新しい入口・データの扱いを増やさないので、下の表は変わらない。Blocker 0 件

バックエンドのコード変更なし（読んだもの: `backend/accounts/urls.py`・`backend/accounts/views.py` の `logout_view`・`backend/core/settings.py` の認証の設定。画面が呼ぶ窓口の振る舞いの確かめだけ）。

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | 認証・認可 | S1: 期限切れのアクセストークンでログアウトすると、ヘッダーの期限切れで 401 → 延長（refresh が入れ替わる）→ 古い refresh の本文でログアウトをやり直す。新しい refresh はサーバーで無効にならず、#501 の後も盗まれていれば 7 日使える | ログアウトの通信は `_retry: true`・`skipAuthHeader: true`（延長しない・ヘッダーを付けない）。窓口は `AllowAny` で refresh そのもので確かめる（計画 4-1・4-3・TC-15）。計画に反映済み |
| Medium | 入力検証 | S2: 戻り先 `next` によそのサイト・スキーム・制御文字を混ぜた値（開いたままの転送） | `safeNextPath` で `/` 始まり・`//`／`/\` 拒否・`new URL` の origin 一致・ログイン画面自身を拒否。だめなら `/dashboard`（TC-09・TC-11・手動 No.4） |
| Medium | 機密情報 | S3: 延長・ログアウト・利用者の確かめ・ログインの失敗の記録に、axios のエラーごとトークン・パスワードが出る | `describeError` で status か短い文だけを出す。`ErrorToast` の `console.log` 3 行を消す（TC-06・TC-08・手動 No.5） |
| Low | 認証・認可 | S4: 2 つのタブの延長のぶつかりで、別タブが保存した access を使う | 攻撃者が localStorage を書けるなら既にトークンを読めるので新しい面ではない。値は同じ localStorage から読むだけ（TC-05） |
| Low | OWASP Top 10 | S5: 401 の後に元の要求を送り直す（POST の二重実行） | 401 は認証の段で断られ、ビューの処理は走っていないので二重にならない。送り直しは 1 回だけ（`_retry`） |
| Low | 機密情報 | S6: トークンは localStorage のまま（XSS で読まれうる） | 規約 §11 との差として受け入れ、#553 で直す（R8） |
| - | マルチテナント | なし（トークンの中身・権限の判定に触らない） | - |
| - | ファイル操作 | なし | - |
| - | 外部通信 | なし（同じサイトの API だけ。延長の通信も共通のインスタンスの `baseURL`） | - |
| - | 依存ライブラリ | なし（追加・更新なし） | - |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | ログイン画面 `/login?next=` | 未認証（リンクを踏ませる攻撃者） | `next=https://evil.example`・`//evil.example`・`/\evil.example`・`/%09/evil.example`・`javascript:` のリンクを送り、ログインの後によそのサイトへ飛ばして偽のログイン画面で入力させる | 同じサイトのパスだけに移る。だめなら `/dashboard` | Yes: TC-09・TC-11 | Yes: 手動 No.4 | ブラウザごとの URL の読み取りの差（origin の比べで吸収） | Medium |
| 2 | ログアウト（期限切れのアクセストークン） | 本人（トークンを盗まれた利用者） | 期限切れの状態でログアウトし、サーバーに新しい refresh が有効のまま残る | ログアウトの通信は延長せず、今の refresh を送る | Yes: TC-15 | No | #501 が入るまでは、どの refresh もログアウトで無効にならない（#501 の範囲） | Medium |
| 3 | ブラウザのコンソール・画面の記録 | 画面を見られる人・記録を集める拡張機能 | 失敗の記録からトークン・パスワードを読む | 記録は status か短い文だけ | Yes: TC-06・TC-08 | Yes: 手動 No.5 | 本イシューで触らないファイルの `console`（範囲外） | Medium |
| 4 | 延長の窓口 `POST /api/auth/refresh/` | 盗んだ refresh を持つ攻撃者 | 画面と関係なく窓口を直接呼んで延長し続ける | 画面の変更で新しい入口を作らない（窓口は既存） | No | No | 古い refresh の失効は #501（範囲外） | Low |
| 5 | `/login?reason=session_expired` | 未認証 | `reason` に任意の文字を入れて画面に出させる | `reason` は決まった値と比べるだけで、画面に出さない | Yes: TC-10（決まった文言だけが出る） | No | なし | Low |

### 残余リスク処遇
（2026-12-04 retro で決定）
- High 以上の残余リスク: なし（設計レビュー・攻撃シナリオ・敵対的レビュー 2 周とも High 以上なし）
- 戻り先の判定（シナリオ 1〜3）: `safeNextPath` で origin の比べと、`.` の区間を畳んだ後の `//` の確かめまで入れて解消（敵対的レビュー 1 周目の Medium を直した）。`/login/` を通す細部は #694
- 記録への秘密の露出（S3）: 本イシューで触った経路は `describeError` で解消。触らない 42 か所と `Register.tsx`・`AuthContext.logout`・要求インターセプタのエラー側は #484 に同梱
- 複数タブの競合（R3・台帳 F1）: #553 に同梱
- E2E の共有の保存状態と失効（R7）: #501 に同梱
- 移動の印が戻らない（R10・台帳 F3）: 受け入れたまま、細部の直しを #694 に
