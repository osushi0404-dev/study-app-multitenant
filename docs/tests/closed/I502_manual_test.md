<!--
## 手動テスト品質基準
- 期待結果は「正常に〜できる」ではなく具体的な画面表示・動作で記載すること
- 実施者: docs/runbooks/plan-writing-rules.md「実施者の区別」で決める（原則 Claude。Human の行は備考に「試した手段: …」が必須。scripts/claude/check-manual-test-executor.sh が確かめる）
-->

# I502 手動テスト: 画面のトークン更新を直す

手段はすべて Playwright MCP（`docs/runbooks/frontend-verify.md`）。アカウントは開発の DB の一般の利用者。トークンを壊すのは `browser_evaluate` で `localStorage.setItem(...)`。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 0 | 実装前（develop）: ログイン → `localStorage.accessToken` を `'invalid-access'` にする → 「統計」を開く | 通信の一覧に `POST /api/auth/token/refresh/` の 404 が出て、ログイン画面（`/login`）に移る（不具合の再現） | Claude | 通信の一覧に `POST /api/auth/token/refresh/` の 404 が出て、`/login` に移った（`GET /api/auth/me/` 401 → 延長 404 → ログイン画面） | 実装ステップ 1。再現しなければ計画を見直す OK（不具合を再現）。2026-12-04 13:10 直す前の作業ツリー（3871c367） |
| 1 | ログイン → `localStorage.refreshToken` を控える → `localStorage.accessToken` を `'invalid-access'` にする → 「統計」を開く | 統計の画面が出たまま（ログイン画面に移らない）。通信の一覧に `POST /api/auth/refresh/` の 200 と、統計の API の 401 → 200 が出る。`localStorage.refreshToken` が控えと違う値 | Claude | 統計の画面のまま。`GET /api/auth/me/` 401 が 2 件（開発の StrictMode）に対して `POST /api/auth/refresh/` 200 が 1 件、続く `/api/auth/me/` は通った。`localStorage.refreshToken` が控えと違う値になった | OK |
| 2 | ログイン → `localStorage` の `accessToken`・`refreshToken` を `'invalid'` にする → アドレス欄で `/quiz?subject=<自分の科目の id>` を開く → ログインし直す | URL が `/login?reason=session_expired&next=%2Fquiz%3Fsubject%3D<id>` になり、「セッションが期限切れです。再度ログインしてください。」の通知が 1 つ出る。ログインの後、URL が `/quiz?subject=<id>` でクイズの画面が出る | Claude | `/login?reason=session_expired&next=%2Fquiz%3Fsubject%3D1` に移り、知らせが 1 つ（`role=status` が 1 件）出た。ログインの後は `/quiz?subject=1` に移ってクイズを始めた（`POST /api/quiz/` 201）が、科目 1 に問題が 0 問なのでクイズ画面がダッシュボードへ戻した。`/settings?i502=1` で同じ操作をすると `/login?reason=session_expired&next=%2Fsettings%3Fi502%3D1` → ログインの後 `/settings?i502=1` | OK（クイズ画面の戻りは今のクイズの決まり・自律判断の記録） |
| 3 | ログイン → `browser_run_code_unsafe` で `page.route('**/api/auth/logout/', r => r.fulfill({ status: 500 }))` を付ける → 画面のログアウトを押す | 「ログアウトしました」の通知が出て、ログイン画面に移る。`localStorage` の `accessToken`・`refreshToken`・`user` が null。コンソールに `Logout API call failed: 500` が出る | Claude | 「ログアウトしました」が出て `/login` に移った。`localStorage` の 3 つが null。コンソールに `Logout API call failed: 500` | OK |
| 4 | ログアウトした状態で `/login?reason=session_expired&next=https%3A%2F%2Fexample.com` を開いてログインする | ログインの後、URL がこのサイトの `/dashboard` で、`example.com` に移らない | Claude | ログインの後 `http://localhost:3020/dashboard`。example.com に移らない | OK |
| 5 | No.1〜No.3 の間のコンソールの記録（`browser_console_messages`）を見る | No.1〜No.3 で使ったトークンの値（`localStorage` から読んだ `accessToken`・`refreshToken`）と、ログインのパスワードの文字が、どの記録にも出ない | Claude | コンソールの全部の記録（33 行・引数の中身まで文字にした）に、延長の前後のトークン 4 つの値が無い。認証の通信の開発の記録 12 行はすべて `(認証の通信は中身を出さない)`（ログインの通信も同じ・パスワードはこれで出ないことを確かめた） | OK |

## 画面確認
<!-- frontend/src を変えたイシューでは 1 行以上必要（test-gate 段階の check-frontend-evidence.sh が確かめる）。
     画像の列は .evidence/I502/ 直下のファイル名（カンマ区切り）。書き方: docs/runbooks/frontend-verify.md -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| 2026-12-04 13:10 | 3871c367（直す前） | ログイン → `accessToken` を壊して `/statistics` | e2e_user_c | 延長が 404 で `/login` に移る（不具合の再現） | `/api/auth/token/refresh/` 404 → `/login` | 理由: 直す前の再現で画像は撮っていない（通信の一覧で確かめた） |
| 2026-12-04 13:20 | eb8a3193 の直前の作業ツリー | ログイン → `accessToken` を壊して `/statistics` | e2e_user_c | 統計の画面のまま・延長 200・refresh が入れ替わる | 期待どおり | statistics-c-1.png |
| 2026-12-04 13:21 | eb8a3193 の直前の作業ツリー | 両方のトークンを壊して `/quiz?subject=1`・`/settings?i502=1` → ログインし直す | e2e_user_c | 期限切れの知らせ・元の画面へ戻る | 知らせ 1 つ・`/settings?i502=1` へ戻った | login-session-expired-c-1.png,settings-after-relogin-c-1.png |
| 2026-12-04 13:21 | eb8a3193 の直前の作業ツリー | ログアウトの API を 500 にしてログアウト | e2e_user_c | 「ログアウトしました」・手元が消える・記録は status だけ | 期待どおり | 理由: 通知と localStorage・コンソールを文字で確かめた |
| 2026-12-04 16:29 | eb8a3193 の直前の作業ツリー | `/login?reason=session_expired&next=https%3A%2F%2Fexample.com` でログイン・コンソールの記録の確かめ | e2e_user_c | `/dashboard`・記録にトークン・パスワードが無い | 期待どおり | 理由: URL と記録を文字で確かめた |

| 2026-12-04 17:08 | 387b8220 | `/login?reason=session_expired&next=%2F.%2F%2Fevil.example` でログイン（No.4 に敵対的レビューの形を足した） | e2e_user_c | `/dashboard`・よそへ移らない | `/dashboard` | 理由: URL を文字で確かめた |
| 2026-12-04 17:08 | 387b8220 | ログイン → `accessToken` を壊して `/statistics`（No.1） | e2e_user_c | 統計の画面のまま・延長 200・refresh が入れ替わる | `/statistics` のまま・`/api/auth/me/` 401×2 → `POST /api/auth/refresh/` 200×1 → `/api/auth/me/` 200・refresh が入れ替わった | statistics-c-2.png |
| 2026-12-04 17:08 | 387b8220 | 両方のトークンを壊して `/settings?i502=2` → ログインし直す（No.2） | e2e_user_c | 期限切れの知らせ 1 つ・元の画面へ戻る | `/login?reason=session_expired&next=%2Fsettings%3Fi502%3D2`・知らせ 1 つ → ログインの後 `/settings?i502=2` | login-session-expired-c-2.png,settings-after-relogin-c-2.png |
| 2026-12-04 17:09 | 387b8220 | ログアウトの API を 500 にしてログアウト（No.3） | e2e_user_c | 「ログアウトしました」・手元が消える・記録は status だけ | 知らせ 1 つ・`/login`・3 つとも null・`Logout API call failed: 500` | 理由: 通知と localStorage・コンソールを文字で確かめた |
| 2026-12-04 17:09 | 387b8220 | No.1〜No.3 のコンソールの記録（No.5） | e2e_user_c | トークン・パスワードが記録に無い | トークン 4 つの値は 0 件・認証の通信の記録 16 行はすべて中身を隠した・記録ファイルに `password` の文字が 0 件 | 理由: 記録を文字で確かめた |
| 2026-12-04 19:39 | 741bb78c（develop の Vite・Vitest の取り込みの後） | ログイン → `accessToken` を壊して `/statistics`（No.1） | e2e_user_c | 統計の画面のまま・延長 200・refresh が入れ替わる | `/statistics` のまま・`/api/auth/me/`・`/api/settings/` 401 → `POST /api/auth/refresh/` 200×1 → 200・refresh が入れ替わった | statistics-c-3.png |
| 2026-12-04 19:39 | 741bb78c | 両方のトークンを壊して `/settings?i502=3` → ログインし直す（No.2） | e2e_user_c | 期限切れの知らせ 1 つ・元の画面へ戻る | `/login?reason=session_expired&next=%2Fsettings%3Fi502%3D3`・知らせ 1 つ・3 つとも null → ログインの後 `/settings?i502=3` | login-session-expired-c-3.png,settings-after-relogin-c-3.png |
| 2026-12-04 19:40 | 741bb78c | ログアウトの API を 500 にしてログアウト（No.3） | e2e_user_c | 「ログアウトしました」・手元が消える・記録は status だけ | 「ログアウトしました」・`/login`・3 つとも null・`Logout API call failed: 500` | 理由: 通知と localStorage・コンソールを文字で確かめた |
| 2026-12-04 19:40 | 741bb78c | `/login?reason=session_expired&next=%2F.%2F%2Fevil.example` でログイン（No.4） | e2e_user_c | `/dashboard`・よそへ移らない | `/dashboard` | 理由: URL を文字で確かめた |
| 2026-12-04 19:40 | 741bb78c | No.1〜No.4 のコンソールの記録（No.5） | e2e_user_c | トークン・パスワードが記録に無い | 記録 203 行にトークンの形（`eyJ`）0 件・`password` 0 件・認証の通信の記録 26 行はすべて中身を隠した | 理由: 記録を文字で確かめた |

eb8a3193 の直前の作業ツリーとは、/simplify の整理（定数 `REFRESH_TOKEN_REQUEST`・`LOGIN_PATH`・`getRefreshToken` の削除）とテストの ESLint の直しの前。どれも振る舞いを変えないので、test-gate で最新の版を確かめ直す。

結論: OK（implement の画面の確認と、test-gate でレビュー済みの 387b8220 で確かめ直した結果。develop〔PR #690・Vite・Vitest〕の取り込みの後、741bb78c の Vite の開発サーバーで No.1〜No.5 を確かめ直した）
