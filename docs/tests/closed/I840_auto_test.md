# I840 自動テスト: I814 のレビューの残り

実行コマンド（例）: `docker compose --env-file .env --env-file <RATELIMIT_ENABLE=false などを書いたファイル> --profile e2e run --rm e2e`

結果:
- backend: 対象外
- frontend: 対象外（E2E は CI が正）

## テストケース
| TC | 何を確かめるか | 期待値 | いつ・どこで | 結果 |
|---|---|---|---|---|
| TC-01 | CI の必須ジョブ「E2E Tests (Playwright)」が、6 つの project を流して緑 | ジョブの conclusion が success | review-gate の CI 待ち | 12-29 CI（PR #843・HEAD b2937fdf）: 全ジョブ success |
| TC-02 | ログアウトのテストの後も、共有の user_a の refresh トークンが使える | 一時のテスト（下）の行が、直す前は `✘` で応答の状態コードが 401、直した後は `✓`（200）。全体の終了コードにはほかのテストの結果も混ざるので、この行と状態コードで決める | implement（直す前後に 1 回ずつ。一時のテストはコミットしない） | 12-29 実行: 直す前 `✘`（Expected 200・Received 401。ほかは 67 passed）、直した後 `✓`（全体 68 passed・exit 0）。一時のテストは消した |
| TC-03 | `test_i187_frontend_verify_config.sh` が本物の設定で通り、G0〜G4 の写しで期待どおりの印だけが落ちる | exit 0（`fail=0`）。FG: 判定の ④b の行を外した一時の写しのスクリプトを流すと G2・G3 が合わず exit 1 | 決定論ゲート・CI のハーネスのテスト | 12-29 実行: exit 0（pass=16 fail=0・G0〜G4 PASS）。FG: ④b の行を外した写しで G2・G3 が FAIL・exit 1 |
| TC-04 | `frontend-verify.md` 8 節の説明が、実測した動きと合う | 版のずれの行のコマンド・エラーの文言・避け方が、計画書の調査結果 4 の実測と同じ | review-gate（レビューで見る。文言のゲートは作らない） | 12-29 に 8 節を直した。照合は review-gate |

TC-02 の一時のテスト: `auth.spec.ts` の最後に足し、最後に流れる `mobile-safari-unauthed` だけで動かす（`test.skip(testInfo.project.name !== 'mobile-safari-unauthed')`。延長で共有のトークンが入れ替わるため）。storageState に `user_a.json` を使い、`page.addInitScript` でアクセストークンを無効な値にしてから `/dashboard` を開き、`/api/auth/refresh/` の応答が 200 であることを見る。再試行は入れ替わった後のトークンで動いて結果が変わるので、一時のテストの describe に `test.describe.configure({ retries: 0 })` を付ける。直した後は `import * as path` が消えているので、一時のテストの側で足す。

TC-02 の実行コマンド: `docker compose --env-file .env --env-file <上書きのファイル> --profile e2e run --rm e2e`（既定のコマンド。版がずれている間は project の指定で落ちるため。上書きのファイルは `RATELIMIT_ENABLE=false`・`WEBAUTHN_RP_ID=frontend`・`WEBAUTHN_ALLOWED_ORIGINS=http://frontend:3000` の 3 行）

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i187_frontend_verify_config.sh
bash scripts/claude/tests/test_i187_mcp_filename_guard.sh
```

## 実行記録
- 2026-12-29（計画の前の確かめ・develop b9608e81）`docker compose … run --rm e2e npx playwright test tests/settings.spec.ts --project=chromium-authed --retries=0` → exit 1（`Executable doesn't exist`。イメージ 1.66.1 と @playwright/test 1.65.2 のずれ）
- 2026-12-29（同上）`docker compose … run --rm e2e`（既定のコマンド・制限なし）→ exit 0（66 passed・4 skipped・1 flaky）
- 2026-12-29 TC-02（直す前・直した後）と TC-03・その FG → 上の表のとおり
- 2026-12-29 CI（PR #843・HEAD b2937fdf）→ 全ジョブ success（TC-01・TC-03 の CI 実行）
- 2026-12-29 17:16 `docker compose … run --rm e2e` を続けて 2 回 → どちらも exit 0（67 passed・4 skipped）
