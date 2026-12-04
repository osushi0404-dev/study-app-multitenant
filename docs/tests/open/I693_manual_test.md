# I693 手動テスト: 画面の分割読み込み・アプリのアイコン・Vitest のモックの後片付け

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | フロントのコンテナで `npx vite build --outDir /tmp/i693check --emptyOutDir` を流し、出力と、`/tmp/i693check/index.html`・`/tmp/i693check/manifest.json` が参照する `/` で始まるファイル（`/assets/…` を含む）が `/tmp/i693check/` にあるかを `test -f` で 1 つずつ確かめる。`grep -rl logo192 /tmp/i693check` も流す | 出力に `Some chunks are larger than 500 kB` が無い。参照するファイルはすべて有る（無いものが 0 件）。`logo192`・`logo512` を含むファイルが 0 件で、`logo192.png`・`logo512.png` が組み立ての結果に無い | Claude |  | 組み立ての結果はコンテナの `/tmp` に置き、リポジトリの `frontend/build` は使わない |
| 2 | 作った `favicon.ico`（32px を取り出したもの）・`apple-touch-icon.png`・`icon-192.png`・`icon-512.png`・`icon-maskable-512.png` を Read で見る | どれも青（#1976d2）の背景に白の「学」が 1 字、中央にある。字が端で切れていない。maskable の字は、中心から辺の 40% の半径の円の中に収まる（ほかより小さい）。React のロゴは無い | Claude |  |  |
| 3 | 開発のサーバー（`docker compose port frontend 3000` の `http://localhost:<ポート>`・`docs/runbooks/frontend-verify.md`）に `e2e_user_a@example.com`（組織 A の管理者）でログインし、Playwright MCP の `browser_run_code_unsafe`（`page.route`）で `/src/pages/Statistics.tsx` の読み込みを 2 秒遅らせてから、左のメニューの「統計」を押す | 押してから 2 秒の間、上のバーと左のメニューが表示されたまま、中身の場所の中央に回る印が出る（アクセシビリティのスナップショットに `progressbar "画面を読み込んでいます"`）。2 秒の後に統計の画面に替わり、回る印は消える | Claude |  | 画面確認の表に画像を残す |
| 4 | No.3 と同じ画面で、`/src/pages/Settings.tsx` の読み込みを止めて（`route.abort()`）から、左のメニューの「設定」を押す。続けて左のメニューの「ダッシュボード」を押す | 中身の場所に「画面を読み込めませんでした。通信の状態を確かめてから、再読み込みしてください。」と「再読み込み」のボタンが出る。上のバーと左のメニューは残る。「ダッシュボード」を押すとその表示は消え、ダッシュボードが出る | Claude |  | 画面確認の表に画像を残す |
| 5 | ログアウトし、`/src/pages/PasswordReset.tsx` の読み込みを 2 秒遅らせてから `/password-reset` を開く。次に読み込みを止めてから開き直す | 遅らせたときは画面全体の中央に回る印（`progressbar "画面を読み込んでいます"`）が出てから、パスワードの再設定の画面に替わる。止めたときは画面全体の中央に No.4 と同じ文と「再読み込み」のボタンが出る | Claude |  | 画面確認の表に画像を残す |
| 6 | フロントのコンテナで `CI=true npx vitest run --reporter=verbose` を流し、出力に `🔍` を含む行が無いかを `grep -c` で数える | 全部のテストが通る。`🔍` を含む行が 0 | Claude |  | 開発のサーバーで `debugLog` が出ることは、No.3 の画面で科目を読み込むときのコンソール（`browser_console_messages`）に `🔍 科目APIレスポンス` が出ることで見る |

## 画面確認
<!-- frontend/src を変えたイシューでは 1 行以上必要（test-gate 段階の check-frontend-evidence.sh が確かめる）。
     画像の列は .evidence/I###/ 直下のファイル名（カンマ区切り）。確かめられない理由があるときは「理由: …」。
     書き方: docs/runbooks/frontend-verify.md -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

結論: OK / NG
