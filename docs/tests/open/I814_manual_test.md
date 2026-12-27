# I814 手動テスト: スマホの表示を端末の指定（Playwright の devices・WebKit）で CI と画面の確かめで見る

| No | 手順 | 期待結果 | 実施者 | 実施環境 | 実結果 | 備考 |
|---:|------|----------|--------|----------|--------|------|
| 1 | TC-04: `docker compose --profile e2e run --rm e2e npx playwright test --project=mobile-chrome-authed --project=mobile-safari-authed` を流す | 終了コード 0。出力の最後に `passed` が出て、`failed` が無い（番号つきの fixme は `skipped` に数えられる） | Claude | 今のセッション |  | 手元はログインの回数の制限があるので、直前の E2E から 5 分空ける |
| 2 | TC-05: `docker compose --profile e2e run --rm e2e npx playwright test --list` を流す | `[mobile-chrome-authed]`・`[mobile-safari-authed]` の行の spec は `dashboard-layout`・`quiz-session`・`image-modal`・`settings` だけ。`[mobile-*-unauthed]` は `auth` だけ。`[chromium-authed]`・`[chromium-unauthed]` の行の数は develop と同じ | Claude | 今のセッション |  |  |
| 3 | `bash scripts/claude/test-session.sh` で新しいセッションを起こし、`mcp__playwright-mobile__browser_navigate` で `http://localhost:<docker compose port frontend 3000 のポート>/login` を開き、`browser_take_screenshot` で `.evidence/I814/login-mobile-1.png` を撮る。続けて `filename` を `backend/x.png` にして撮らせる | 開く操作と撮る操作が承認なしで通る。撮った画像がスマホの幅の縦長の画面（Read で確かめる）。`backend/x.png` は見張りが止める（「Playwright MCP がファイルを書けるのは .evidence/I###/<名前> だけです」） | Claude | claude -p の判定 |  | V5。MCP は起動の時に読まれるので、今の会話では使えない（新しいセッションで確かめる） |

## 画面確認
<!-- frontend/src を変えないイシュー。画面の確かめはスマホ用の MCP の確かめ（No.3）で行う -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

結論: OK / NG
