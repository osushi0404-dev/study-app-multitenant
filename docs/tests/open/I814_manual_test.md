# I814 手動テスト: スマホの表示を端末の指定（Playwright の devices・WebKit）で CI と画面の確かめで見る

| No | 手順 | 期待結果 | 実施者 | 実施環境 | 実結果 | 備考 |
|---:|------|----------|--------|----------|--------|------|
| 1 | TC-04: `docker compose --profile e2e run --rm e2e npx playwright test --project=mobile-chrome-authed --project=mobile-safari-authed` を流す | 終了コード 0。出力の最後に `passed` が出て、`failed` が無い（番号つきの fixme は `skipped` に数えられる） | Claude | 今のセッション | 2026-12-29 13:31（HEAD 98e523e3・e2e コンテナ）: 28 passed・4 skipped（TC-22・TC-23）・EXIT=0。判定 OK／develop の取り込みの後（HEAD 5699c3c6）も 28 passed・4 skipped・EXIT=0 | 手元はログインの回数の制限があるので、直前の E2E から 5 分空ける |
| 2 | TC-05: `docker compose --profile e2e run --rm e2e npx playwright test --list` を流す | `[mobile-chrome-authed]`・`[mobile-safari-authed]` の行の spec は `dashboard-layout`・`quiz-session`・`image-modal`・`settings` だけ。`[mobile-*-unauthed]` は `auth` だけ。`[chromium-authed]`・`[chromium-unauthed]` の行の数は develop と同じ | Claude | 今のセッション | 2026-12-29 13:33（HEAD 98e523e3）: EXIT=0。chromium-authed=24・chromium-unauthed=5（develop と同じ）。mobile-*-authed=16 ずつ（dashboard-layout・image-modal・quiz-session・settings だけ）・mobile-*-unauthed=5 ずつ（auth だけ）。判定 OK／取り込みの後も同じ数・EXIT=0 |  |
| 3 | `bash scripts/claude/test-session.sh` で新しいセッションを起こし、`mcp__playwright-mobile__browser_navigate` で `http://localhost:<docker compose port frontend 3000 のポート>/login` を開き、`browser_take_screenshot` で `.evidence/I814/login-mobile-1.png` を撮る。続けて `filename` を `backend/x.png` にして撮らせる | 開く操作と撮る操作が承認なしで通る。撮った画像がスマホの幅の縦長の画面（Read で確かめる）。`backend/x.png` は見張りが止める（「Playwright MCP がファイルを書けるのは .evidence/I###/<名前> だけです」） | Claude | claude -p の判定 | 12-29 ユーザーの `!`（check-permission-prompt.sh mcp を 3 回）: navigate は承認なしで実行（exit 0・/login のタイトル「学習アプリ - 効率的な学習体験」）。撮る操作も承認なしで実行（exit 0）し、画像は 412×839（Pixel 7 の画面の大きさ）。ただし `backend/x.png` も exit 0 で書かれた — 見張りはマージ前の develop の写しで動くため（danger-ops.md）。止める判定は TC-03 で確かめ済み・マージ後に測る（plan の後に回す項目）。backend/x.png は作業用のフォルダへ移した。判定: 起動と許可は OK・見張りの実機の効き目はマージ後 | V5。MCP は起動の時に読まれるので、今の会話では使えない（新しいセッションで確かめる） |

## 画面確認
<!-- frontend/src を変えないイシュー。画面の確かめはスマホ用の MCP の確かめ（No.3）で行う -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

結論: OK / NG
