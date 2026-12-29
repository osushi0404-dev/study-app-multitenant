# I814 自動テスト: スマホの表示を端末の指定（Playwright の devices・WebKit）で CI と画面の確かめで見る

実行コマンド（例）: `docker compose --profile e2e run --rm e2e npx playwright test --project=mobile-chrome-authed --project=mobile-safari-authed`

結果:
- backend: 対象外
- frontend: 対象外（E2E は CI が正）

## テストケース
| TC | 何を確かめるか | 期待値 | いつ・どこで | 結果 |
|---|---|---|---|---|
| TC-01 | CI の必須ジョブ「E2E Tests (Playwright)」が、パソコンの 2 つ・スマホの 4 つの project を流して緑 | ジョブの conclusion が success。ログに `mobile-chrome-authed`・`mobile-safari-authed` などの project 名が出る | review-gate の CI 待ち | 12-29 CI（PR #837）: E2E Tests (Playwright) が success（パソコンの 2 つ・スマホの 4 つの project）|
| TC-02 | `.mcp.json` のスマホ用のサーバー・許可の 20 個・許可しない 5 個・matcher（`test_i187_frontend_verify_config.sh`） | exit 0（`fail=0`） | 決定論ゲート・CI のハーネスのテスト | 12-29 実行: exit 0（pass=16 fail=0）。FG: 写しに `mcp__playwright-mobile__browser_run_code_unsafe` を足す→④a・④b で exit 1／`mcp__playwright-mobile` を足す→④b で exit 1／`browser_snapshot` を抜く→③ で exit 1／matcher を古い形に戻す→⑦b で exit 1／`.mcp.json` のスマホ用に引数を 1 つ足す→①c で exit 1（どれも `SETTINGS_JSON`・`MCP_JSON` で写しに当てた） |
| TC-03 | スマホ用の MCP の保存先が `.evidence/I###/` に限られる（`test_i187_mcp_filename_guard.sh`。スマホ用の分岐を外した複製で backend/.env が素通しになる FG つき） | exit 0（`fail=0`） | 決定論ゲート・CI のハーネスのテスト | 12-29 実行: exit 0（pass=19 fail=0）。変える前の見張りでは M2・M3 が got=0 で exit 1。G4（スマホ用の名前を外した複製で素通し 0）・G5（そのときもパソコン用は 2）で当て先を確かめている |
| TC-04 | e2e コンテナでスマホの project が流れて通る | `npx playwright test --project=mobile-chrome-authed --project=mobile-safari-authed` が exit 0（手元のログインの回数の制限を避けるため、unauthed の project は CI で見る） | test-gate（手動テスト No.1） | 12-29 一部実行: 認証ありの 2 つの project は 28 passed・4 skipped（TC-22・TC-23）・EXIT=0（workers: 1）。認証なし（auth）は手元のログインの回数の制限で落ちる（パソコンでも同じ・CI は RATELIMIT_ENABLE=false）ので test-gate の No.1 と CI（TC-01）で見る |
| TC-05 | スマホの project に 5 つの spec だけが入り、パソコンの project の数が変わらない | `npx playwright test --list` の出力で、`mobile-*` の行の spec が 5 つの名前だけ・`chromium-authed`・`chromium-unauthed` の行の数が変える前と同じ（基準の数は実装手順 0 で `--list` を流してここに書く: chromium-authed = 24・chromium-unauthed = 5。手元の npm の取得が止められていたので、事前の試し〔develop と同じ spec・同じ testIgnore／testMatch の desktop-authed／desktop-unauthed〕の JSON の結果から数えた） | test-gate（手動テスト No.2） | 12-29 実行（e2e コンテナ）: exit 0。chromium-authed=24・chromium-unauthed=5（基準と同じ）・mobile-chrome-authed=16・mobile-safari-authed=16（dashboard-layout・image-modal・quiz-session・settings だけ）・mobile-*-unauthed=5（auth だけ） |
| TC-06 | スマホの project だけで落ちるテストを一時的に入れると、終了コードが 0 でない（ジョブが落ちることの代わり。CI は `npm test` の終了コードでジョブを決める） | 一時的に `expect(isMobile).toBe(false)` を足した spec を `--project=mobile-safari-authed` で流して exit 1。戻した後は exit 0 | implement（1 回だけ・一時的な変更はコミットしない） | 12-29 実行（e2e コンテナ）: 一時のテストを settings.spec.ts に足して `--project=mobile-safari-authed -g TC-06` → `1 failed`・EXIT=1。戻した後（ファイルは元と同じを確かめた）、スマホの認証ありの 2 つの project を `--workers=1` で流して 28 passed・4 skipped・EXIT=0 |

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i187_frontend_verify_config.sh
bash scripts/claude/tests/test_i187_mcp_filename_guard.sh
python3 -m json.tool .mcp.json
python3 -m json.tool .claude/settings.json
```

## 実行記録
- 2026-12-29 13:31 `docker compose --profile e2e run --rm e2e npx playwright test --project=mobile-chrome-authed --project=mobile-safari-authed` → exit 0（28 passed・4 skipped）
- 2026-12-29 13:33 `docker compose --profile e2e run --rm e2e npx playwright test --list` → exit 0（数は TC-05 のとおり）
- 2026-12-29 CI（PR #837・HEAD dccc5f7f）: E2E Tests (Playwright)・Harness Tests を含む全ジョブ success（TC-01・TC-02・TC-03 の CI 実行）
