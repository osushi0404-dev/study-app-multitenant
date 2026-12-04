<!--
## 手動テスト品質基準
- 期待結果は「正常に〜できる」ではなく具体的な画面表示・動作で記載すること
- 実施者: docs/runbooks/plan-writing-rules.md「実施者の区別」で決める（原則 Claude。Human の行は備考に「試した手段: …」が必須。scripts/claude/check-manual-test-executor.sh が確かめる）
-->

# I502 手動テスト: 画面のトークン更新を直す

手段はすべて Playwright MCP（`docs/runbooks/frontend-verify.md`）。アカウントは開発の DB の一般の利用者。トークンを壊すのは `browser_evaluate` で `localStorage.setItem(...)`。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 0 | 実装前（develop）: ログイン → `localStorage.accessToken` を `'invalid-access'` にする → 「統計」を開く | 通信の一覧に `POST /api/auth/token/refresh/` の 404 が出て、ログイン画面（`/login`）に移る（不具合の再現） | Claude |  | 実装ステップ 1。再現しなければ計画を見直す |
| 1 | ログイン → `localStorage.refreshToken` を控える → `localStorage.accessToken` を `'invalid-access'` にする → 「統計」を開く | 統計の画面が出たまま（ログイン画面に移らない）。通信の一覧に `POST /api/auth/refresh/` の 200 と、統計の API の 401 → 200 が出る。`localStorage.refreshToken` が控えと違う値 | Claude |  |  |
| 2 | ログイン → `localStorage` の `accessToken`・`refreshToken` を `'invalid'` にする → アドレス欄で `/quiz?subject=<自分の科目の id>` を開く → ログインし直す | URL が `/login?reason=session_expired&next=%2Fquiz%3Fsubject%3D<id>` になり、「セッションが期限切れです。再度ログインしてください。」の通知が 1 つ出る。ログインの後、URL が `/quiz?subject=<id>` でクイズの画面が出る | Claude |  |  |
| 3 | ログイン → `browser_run_code_unsafe` で `page.route('**/api/auth/logout/', r => r.fulfill({ status: 500 }))` を付ける → 画面のログアウトを押す | 「ログアウトしました」の通知が出て、ログイン画面に移る。`localStorage` の `accessToken`・`refreshToken`・`user` が null。コンソールに `Logout API call failed: 500` が出る | Claude |  |  |
| 4 | ログアウトした状態で `/login?reason=session_expired&next=https%3A%2F%2Fexample.com` を開いてログインする | ログインの後、URL がこのサイトの `/dashboard` で、`example.com` に移らない | Claude |  |  |
| 5 | No.1〜No.3 の間のコンソールの記録（`browser_console_messages`）を見る | No.1〜No.3 で使ったトークンの値（`localStorage` から読んだ `accessToken`・`refreshToken`）と、ログインのパスワードの文字が、どの記録にも出ない | Claude |  |  |

## 画面確認
<!-- frontend/src を変えたイシューでは 1 行以上必要（test-gate 段階の check-frontend-evidence.sh が確かめる）。
     画像の列は .evidence/I502/ 直下のファイル名（カンマ区切り）。書き方: docs/runbooks/frontend-verify.md -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

結論: OK / NG
