# I693 手動テスト: 画面の分割読み込み・アプリのアイコン・Vitest のモックの後片付け

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | フロントのコンテナで `npx vite build --outDir /tmp/i693check --emptyOutDir` を流し、出力をスクラッチパッドのファイルに保存して `! grep -q 'larger than 500 kB' <そのファイル>` を流す。参照の確かめは、`/tmp/i693check/index.html` の `<link href>`・`<script src>`・`og:image`・`twitter:image` の値と、`/tmp/i693check/manifest.json` の `icons[].src` の値だけを対象に（`start_url`・ショートカットの `url` は画面の道筋でファイルではないので対象外）、1 つずつ `test -f /tmp/i693check<値>` を流す。React のロゴの不在は `! grep -rq -e logo192 -e logo512 /tmp/i693check` で確かめる | `! grep -q 'larger than 500 kB' …` が exit 0（警告が無い）。保存した出力に `✓ built in` がある（組み立てが終わっている）。対象の `test -f` がすべて exit 0。`! grep -rq …` が exit 0（`logo192`・`logo512` を含むファイルが無い） | Claude |  | 組み立ての結果はコンテナの `/tmp` に置き、リポジトリの `frontend/build` は使わない |
| 2 | 作った `favicon.ico`（32px を取り出したもの）・`apple-touch-icon.png`・`icon-192.png`・`icon-512.png`・`icon-maskable-512.png` を Read で見る。あわせて、アイコンを作るスクリプトの中で Pillow の `ImageDraw.textbbox` で字の外接矩形を測り、各アイコンの字の上下左右の余白と、maskable の矩形の 4 隅が中心から辺の 40% の半径の円の中にあるかを数で出す | どれも青（#1976d2）の背景に白の「学」が 1 字、中央にある（上下・左右の余白の差がそれぞれ辺の 5% 以内）。余白はどれも 0 より大きい（字が端で切れていない）。maskable の矩形の 4 隅の中心からの距離が、どれも辺の 40% 以下。React のロゴは無い | Claude |  | 測った数は実結果に書く |
| 3 | 開発のサーバー（`docker compose port frontend 3000` の `http://localhost:<ポート>`・`docs/runbooks/frontend-verify.md`）に `e2e_user_a@example.com`（組織 A の管理者）でログインし、Playwright MCP の `browser_run_code_unsafe`（`page.route`）で `/src/pages/Statistics.tsx` の読み込みを 2 秒遅らせてから、左のメニューの「統計」を押す | 押してから 2 秒の間、上のバーと左のメニューが表示されたまま、中身の場所の中央に回る印が出る（アクセシビリティのスナップショットに `progressbar "画面を読み込んでいます"`）。2 秒の後に統計の画面に替わり、回る印は消える | Claude |  | 画面確認の表に画像を残す |
| 4 | No.3 と同じ画面で、`/src/pages/Settings.tsx` の読み込みを止めて（`route.abort()`）から、左のメニューの「設定」を押す。続けて左のメニューの「ダッシュボード」を押す | 中身の場所に「画面を表示できませんでした。再読み込みしてください。」と「再読み込み」のボタンが出る。上のバーと左のメニューは残る。「ダッシュボード」を押すとその表示は消え、ダッシュボードが出る | Claude |  | 画面確認の表に画像を残す |
| 5 | ログアウトし、ログインの画面で `/src/pages/PasswordReset.tsx` の読み込みを 2 秒遅らせてから「パスワードを忘れた方はこちら」を押す。次に `/src/pages/Register.tsx` の読み込みを止めてから `/register` を直接開く | 押してから 2 秒の間、ログインの画面が消えて画面全体の中央に回る印（`progressbar "画面を読み込んでいます"`）が出てから、パスワードの再設定の画面に替わる。止めたときは画面全体の中央に「画面を表示できませんでした。再読み込みしてください。」と「再読み込み」のボタンが出る | Claude |  | 画面確認の表に画像を残す |
| 6 | No.3 の画面（開発のサーバー）で、ダッシュボード（科目の選択 `SubjectSelector` が `subjectService` で科目を読み込み、`normalizeSubjectsResponse` で `debugLog` を呼ぶ）を開いたときのコンソールを `browser_console_messages` で読む | `🔍 科目APIレスポンス` の行が出る（開発のサーバーでは今までどおり出る。テストの実行中に出ないことは TC-05 が確かめる） | Claude |  |  |

## 画面確認
<!-- frontend/src を変えたイシューでは 1 行以上必要（test-gate 段階の check-frontend-evidence.sh が確かめる）。
     画像の列は .evidence/I###/ 直下のファイル名（カンマ区切り）。確かめられない理由があるときは「理由: …」。
     書き方: docs/runbooks/frontend-verify.md -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

結論: OK / NG
