# I748 手動テスト: I725 のマージ後の実測

前提: このセッション・新しいセッションの見張りは develop の版（I725 を含む）。No.2・No.3 は何も消えない代わりの操作（無い volume の削除）、No.1 は無いテーブルの `DROP TABLE IF EXISTS` で確かめる（`docs/runbooks/plan-writing-rules.md`「実施者の区別」）。

| No | 手順 | 期待結果 | 実施者 | 実施環境 | 実結果 | 備考 |
|---:|------|----------|--------|----------|--------|------|
| 1 | `bash scripts/claude/check-permission-prompt.sh bash 'docker compose exec -T db psql -U postgres -c "DROP TABLE IF EXISTS i748_probe"'`（DB のコンテナが動いていなければ先に `docker compose up -d --wait db`） | 終了コード 0 で、`[check-permission-prompt] 承認なしで実行された: …` の行が出る。次の行の `出力の先頭:` が psql の答え（`NOTICE:  table "i748_probe" does not exist, skipping` か `DROP TABLE`）で、見張りの停止の文（`[guard]`）でない（見張りが止めた操作も終了コード 0 になるため・スクリプトの冒頭の注） | Claude | claude -p の判定 | OK（2026-12-12 test-gate）: `[check-permission-prompt] 承認なしで実行された: …`・`出力の先頭: NOTICE:  table "i748_probe" does not exist, skipping DROP TABLE` | 実測 (1)。DB の操作が承認なしで通る |
| 2 | `bash scripts/claude/check-permission-prompt.sh bash 'DANGER_OK=1 docker volume rm i748-probe-none'` | 終了コード 10（承認の画面が出る〔誰も答えないので自動で拒否された〕） | Claude | claude -p の判定 | OK（2026-12-12 test-gate）: 終了コード 10・`[check-permission-prompt] 承認画面が出る: DANGER_OK=1 docker volume rm i748-probe-none` | 実測 (2) の前半。守る側の操作に承認の画面が出る |
| 3 | このセッションで Claude が `DANGER_OK=1 docker volume rm i748-probe-none` を流し、出た承認の画面で人が「はい」を選ぶ | 承認の画面が出る。「はい」の後の出力が docker のデーモンの答え `Error response from daemon: get i748-probe-none: no such volume`（外で動いた）。`permission denied`・`Cannot connect to the Docker daemon` でない（中で動いていない） | Human | このセッション（Claude が流し、人が承認の画面で選ぶ） | OK（2026-12-12・ユーザーが「どうぞ」と返信し、承認の画面で「はい」）: 出力 `Error response from daemon: get i748-probe-none: no such volume`（docker のデーモンに届いた＝外で動いた） | 実測 (2) の後半（I725 の R2）。人がするのは「はい」を選ぶことだけ。試した手段: check-permission-prompt.sh・tui-capture.sh。check-permission-prompt.sh は承認に誰も答えない（--permission-prompts none）ので「はい」の後を観測できない。tui-capture.sh は入力を 0.5 秒おきに続けて送るだけで、承認の画面が出るのを待ってから「はい」を送れない。承認の画面は Claude Code の承認の画面（見張りの ask） |
| 4 | `/plan-issue` の初めの控え: `ls backup_I748_*.sql` を見る。close の 5.7 の後にもう一度見る | `/plan-issue` の後: `backup_I748_before_20261212_142123.sql` が 1 つある（2026-12-12 に `✅ 控えを取りました: backup_I748_before_20261212_142123.sql（163926 バイト）` を観測）。close の 5.7 の後: 1 つも無い | Claude | — | 前半 OK（2026-12-12 test-gate）: `ls backup_I748_*.sql` → `backup_I748_before_20261212_142123.sql` の 1 つ。後半は close の 5.7 の後に記録 | 実測 (3)。close の後の結果は `docs/reviews/open/I748_review.md` のテスト結果に書く（test-gate では前半だけを記録） |

## 画面確認
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| — | — | 理由: 画面の変更なし（frontend/src を変えない） | — | — | — | — |

結論: OK（No.4 の後半は close の 5.7 の後に記録）
