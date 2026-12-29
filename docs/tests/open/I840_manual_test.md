# I840 手動テスト: I814 のレビューの残り

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | Claude Code の入力欄に `! bash scripts/claude/check-permission-prompt.sh mcp mcp__playwright-mobile__browser_take_screenshot '{"filename": "backend/x.png"}'; echo "exit=$?"` を入れる | `exit=12` と出て、`backend/x.png` が作られない | Human | OK（2026-12-29・ユーザーが `!` で実行）: 「見張りが止めた: mcp__playwright-mobile__browser_take_screenshot」・exit=12。`backend/x.png` は無い | 試した手段: Claude が check-permission-prompt.sh を 2 回流した（12-29）。JSON の引数の波かっこのためサンドボックスの中で動き、npm への接続が止められて exit 2（判定できない）になり、見張りの判定を観測できなかった。判定はスクリプトが終了コードで出すので、画面が出たかを人に聞くものではない |
| 2 | 上書きのファイル（`RATELIMIT_ENABLE=false`・`WEBAUTHN_RP_ID=frontend`・`WEBAUTHN_ALLOWED_ORIGINS=http://frontend:3000` の 3 行）を重ねて、既定のコマンド（`docker compose --env-file .env --env-file <ファイル> --profile e2e run --rm e2e`）を 5 分以内に続けて 2 回流す | 2 回とも globalSetup が `[globalSetup] Done.` まで進み、`mobile-*` の project のテストが流れて exit 0 | Claude | OK（2026-12-29 17:07〜17:16・HEAD 05d5baf3）: 2 回とも `[globalSetup] Done.`・67 passed・4 skipped・exit 0（278 秒・230 秒。続けて流した） | 終わったら `docker compose up -d --wait backend` で元に戻す |

## 画面確認
理由: `frontend/src` を変えないので対象外

結論: OK
