<!--
## 自動テスト品質基準
各テストケースが以下を満たすことを確認してください:
- アサーションに具体的な期待値（status_code の数値・body の具体フィールド等）があるか
- 「正常レスポンスを確認」のような曖昧な記述になっていないか
- 他テナントデータへのアクセス拒否テストが含まれているか（認可変更がある場合）
- テストが実装詳細をトレースするだけでなく、仕様を検証する形になっているか
-->

# I502 自動テスト: 画面のトークン更新を直す

実行コマンド（例）: `docker compose exec frontend npm test -- --watchAll=false src/services/__tests__/api.refresh.test.ts src/services/__tests__/auth.service.test.ts src/utils/__tests__/redirect.test.ts src/pages/__tests__/Login.test.tsx` / E2E は CI（`.github/workflows/e2e.yml`）

結果:
- backend: 対象外（変更なし）
- frontend: 実装前のため未実行

## 共通の準備（Jest）
- `api.refresh.test.ts`: `const instance = axios.create(); const mock = new MockAdapter(instance); const redirect = jest.fn(); const client = new ApiClient(instance, redirect);`。`beforeEach` で `localStorage.clear()`・`localStorage.setItem('accessToken', 'old-access')`・`localStorage.setItem('refreshToken', 'old-refresh')`・`window.history.pushState({}, '', '/quiz?subject=1')`。`react-hot-toast` は今の `api.test.ts` と同じく `jest.mock` で受ける
- 「延長の通信」は `mock.onPost('/api/auth/refresh/')`。送った本文は `mock.history.post` の `JSON.parse(data)` で読む

## テストケース

| TC | 対象 | 入力・手順 | 期待値 | 失敗の注入（FG） |
|---|---|---|---|---|
| TC-01 | `api.refresh.test.ts`（AC1・再発防止） | `GET /api/subjects/` を 1 回目 401・2 回目 200 `[{id:1}]`。延長 `POST /api/auth/refresh/` は 200 `{access:'new-access', refresh:'new-refresh'}`。`client.get('/api/subjects/')` | 戻り値の `status` が 200・`data` が `[{id:1}]`。延長の本文が `{refresh:'old-refresh'}`。2 回目の GET の `Authorization` が `Bearer new-access`。`localStorage.accessToken` が `new-access`。`redirect` が呼ばれない | 直す前のコード（宛先 `/api/auth/token/refresh/`）で落ちる（ステップ 3 で確かめる） |
| TC-02 | 同上（AC2・再発防止） | TC-01 の後、もう一度 GET を 401→200 にして延長の応答を `{access:'newer-access', refresh:'newer-refresh'}` にして呼ぶ | 2 回目の延長の本文が `{refresh:'new-refresh'}`。`localStorage.refreshToken` が `newer-refresh` | 直す前のコード（`refresh` を保存しない）で落ちる |
| TC-03 | 同上（AC3） | 3 つの GET（`/a/`・`/b/`・`/c/`）がそれぞれ 1 回目 401・2 回目 200。延長は 200 `{access:'new-access', refresh:'new-refresh'}`。`Promise.all` で同時に呼ぶ | 3 つとも `status` 200。延長の通信（`mock.history.post` のうち `/api/auth/refresh/`）が 1 件 | `refreshAccessTokenOnce` のまとめを外して毎回 `refreshAccessToken()` を呼ぶ写しで、延長が 3 件になり落ちることを確かめる |
| TC-04 | 同上（AC4・AC8） | GET が 401。延長も 401 | `client.get` が 401 で失敗する。延長の通信が 1 件。`localStorage` の `accessToken`・`refreshToken`・`user` が null。`redirect` が 1 回だけ `'/login?reason=session_expired&next=%2Fquiz%3Fsubject%3D1'` で呼ばれる | 延長の `_retry: true` を外した写しで、延長が 2 件以上になり落ちることを確かめる |
| TC-05 | 同上（AC5） | GET が 1 回目 401・2 回目 200。延長の応答の関数の中で `localStorage.setItem('refreshToken','other-tab-refresh')`・`localStorage.setItem('accessToken','other-tab-access')` をしてから 401 を返す | `client.get` が 200。2 回目の GET の `Authorization` が `Bearer other-tab-access`。`redirect` が呼ばれない。`localStorage.refreshToken` が `other-tab-refresh` のまま | 別タブの確かめ（refresh が変わったか）を外した写しで、`redirect` が呼ばれて落ちることを確かめる |
| TC-06 | 同上（AC7） | `jest.spyOn(console, 'error')`。GET が 401・延長が 401 | `console.error` が `('Token refresh failed:', 401)` で呼ばれる。`console.error` の全部の呼び出しの引数を `String()` でつないだ文字に `old-refresh`・`old-access` が無い | `describeError(error)` を `error` に戻した写しで落ちることを確かめる |
| TC-07 | 同上（AC8 の公開の画面） | `window.history.pushState({}, '', '/login')`。GET が 401・延長が 401 | `redirect` が呼ばれない。`localStorage.accessToken` が null | — （今の振る舞いの保持） |
| TC-08 | `auth.service.test.ts`（AC6・AC7） | `new AuthService(new ApiClient(instance, jest.fn()))`。`localStorage` に `accessToken`・`refreshToken`（`'old-refresh'`）・`user`。`POST /api/auth/logout/` を 400 に。`jest.spyOn(console,'error')`。`await service.logout()` | `logout()` が失敗を投げない（resolve）。`localStorage` の 3 つが null。`console.error` が `('Logout API call failed:', 400)` で呼ばれ、全部の引数の文字に `old-refresh` が無い | 手元を消す処理を `try` の中（成功のときだけ）に移した写しで落ちることを確かめる |
| TC-09 | `utils/__tests__/redirect.test.ts`（AC8・AC9） | `safeNextPath` に `it.each` で値を渡す。`buildSessionExpiredLoginPath('/quiz?subject=1')`・`buildSessionExpiredLoginPath('//evil.example')` | `'/quiz?subject=1'`→`'/quiz?subject=1'`・`'/settings#learning-subjects'`→そのまま。`null`・`''`・`'//evil.example'`・`'https://evil.example'`・`'/\\evil.example'`・`'/\t/evil.example'`・`'javascript:alert(1)'`・`'/.//evil.example'`・`'/./\\evil.example'`・`'/a/..//evil.example'`（`.` の区間を畳むと `//` になる形）・`'quiz'`・`'/login?reason=session_expired'` → どれも `null`。道筋は `'/login?reason=session_expired&next=%2Fquiz%3Fsubject%3D1'` と `'/login?reason=session_expired'` | origin の比べを外した写しで `'/\t/evil.example'` が通って落ちる。畳んだ後の `//` の確かめを外した写しで `/.//evil.example` などが通って落ちる |
| TC-10 | `pages/__tests__/Login.test.tsx`（AC8） | `MemoryRouter` の `initialEntries={['/login?reason=session_expired&next=%2Fquiz%3Fsubject%3D1']}`。`/quiz` のルートは `useLocation()` の `pathname + search` を文字で出す部品。`react-hot-toast` は `jest.mock`。ID・パスワードを入れて「ログイン」を押す（`login` は resolve） | `toast.error` が `('セッションが期限切れです。再度ログインしてください。', { id: 'session-expired', duration: 5000 })` で呼ばれる。押した後に `/quiz?subject=1` の文字が見える | `reason` を見ない写しで `toast.error` が呼ばれず落ちることを確かめる |
| TC-11 | 同上（AC9） | `it.each`: `next` が `%2F%2Fevil.example`・`https%3A%2F%2Fevil.example`・`javascript%3Aalert(1)` の `/login?reason=session_expired&next=…` でログインする | 押した後に「ダッシュボードの画面」の文字が見える | `safeNextPath` を通さずに `next` を使う写しで落ちることを確かめる |
| TC-12 | 同上（AC8 の `state.from`） | `initialEntries={[{ pathname: '/login', state: { from: { pathname: '/quiz', search: '?subject=2' } } }]}` でログインする | 押した後に `/quiz?subject=2` の文字が見える。`toast.error` が呼ばれない | 直す前のコード（`pathname` だけ）で `/quiz` になり落ちる |
| TC-13 | `e2e/tests/auth.spec.ts`（AC1・AC2・再発防止・画面とサーバーの宛先） | 未認証のプロジェクトで `e2e_user_a@example.com` でログイン → `/dashboard`。`localStorage.refreshToken` を控え、`localStorage.accessToken` を `'invalid-access'` にする。`page.waitForResponse('**/api/auth/refresh/')` を待ちながら `/dashboard` を開き直す | 延長の応答の status が 200。URL が `/dashboard` のまま（`/login` に移らない）。`localStorage.refreshToken` が控えと違い、空でない | 直す前のコード（`/api/auth/token/refresh/`）では延長が 404 で `/login` に移って落ちる。ステップ 1（手動 No.0）で同じ操作を直す前の画面で確かめ、手元で E2E が流せれば `TOKEN_REFRESH_URL` を一時的に戻して 1 回流す（計画 §5 ステップ 6） |
| TC-14 | 同上（AC8・読み込み直しの直後） | ログイン → `localStorage` の `accessToken`・`refreshToken` を `'invalid'` にする → `/settings` を開く → 移った後にもう一度ログインする | URL が `/login?reason=session_expired&next=%2Fsettings` に移る。「セッションが期限切れです。再度ログインしてください。」が見える。ログインの後の URL が `/settings` | 直す前のコードでは `/login`（クエリなし）に移って落ちる（ステップ 1 で同じ操作を直す前の画面で確かめる） |
| TC-15 | `auth.service.test.ts`（AC・期限切れでのログアウト・S1） | `client.setAuthToken('expired-access')`・`localStorage` に `accessToken`（`'expired-access'`）・`refreshToken`（`'current-refresh'`）。`POST /api/auth/logout/` を 401 に。`POST /api/auth/refresh/` は 200 `{access:'a2', refresh:'r2'}` を用意する。`await service.logout()` | ログアウトの通信が 1 件で、その本文が `{refresh:'current-refresh'}`・ヘッダーに `Authorization` が無い。延長の通信（`/api/auth/refresh/`）が 0 件。`localStorage` の 3 つが null | ログアウトの `_retry`・`skipAuthHeader` を外した写しで、延長が 1 件になり（またはヘッダーが付き）落ちることを確かめる |
| TC-16 | `api.refresh.test.ts`（AC4・再入の防止） | GET は常に 401。延長は 200 `{access:'new-access', refresh:'new-refresh'}` | `client.get` が 401 で失敗する。延長の通信が 1 件・GET が 2 件（元とやり直し）。`redirect` が呼ばれない | 元の要求の `_retry = true` を外した写しで、延長とやり直しが繰り返されて落ちる |

TC の番号は本イシューの文書の中の番号（`api.test.ts` の I132 の TC とは別）。各テストの名前の頭に `I502 TC-xx:` を付ける。

## 決定論ゲート（自動実走）
なし（守る振る舞いは Jest・E2E が CI で毎回確かめる。`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）

## 実行記録
- 2026-12-04 implement（手元）: `docker compose exec -T -e CI=true frontend npx react-scripts test --watchAll=false --testPathPattern "services/__tests__|utils/__tests__/redirect|pages/__tests__/Login|contexts/__tests__"` → exit 0（7 ファイル・40 件）
- 2026-12-04 review-gate（手元）: `... --testPathPattern "api.refresh|utils/__tests__/redirect"` → exit 0（2 ファイル・21 件。TC-16 と TC-09 の追加の後）
- 2026-12-04 CI（PR #692・b4d6c493）: Jest・E2E（TC-13・TC-14 を含む）すべて成功（code-review.sh の `CI_WAIT: OK`）
- test-gate: このテスト計画に test-gate で流す決定論ゲートは無い（`gate-check.sh I502` は 2026-12-04 17:07 に exit 0）
- 2026-12-04 close（develop の取り込み・手元）: `docker compose exec -T -e CI=true frontend npm test`（Vitest）→ exit 0（36 ファイル・266 件）・`npx tsc --noEmit` → exit 0・`npm run lint` → exit 0
- 2026-12-04 CI（PR #692・27e314a7）: すべて成功（code-review.sh の `CI_WAIT: OK`）
- 2026-12-04 test-gate（取り込みの後）: `gate-check.sh I502` → exit 0（19:38）
