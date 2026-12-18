# I805 自動テスト: 守りの設定を記事の勧めに合わせる（許可・読み取り禁止・サンドボックス）

実行コマンド（例）: `bash scripts/claude/tests/test_settings_permissions.sh`

結果:
- backend: 該当なし（アプリのコードを変えない）
- frontend: 該当なし
- ハーネス: 2026-12-18 implement で実行。`test_settings_permissions.sh` pass=64 fail=0・`test_i597_db_backup.sh` 16 passed 0 failed・関係する既存の `test_i725_dev_db_ops.sh`（37/37）・`test_i223_gh_app.sh`（38）・`test_i639_issue_comments.sh` も終了コード 0

## テストケース
| TC | 確かめること（AC） | 入力・手順 | 期待 |
|---|---|---|---|
| TC-01 | 設定の後退を止める（計画書 4-6）。後退を入れた写しがすべて不合格 | `bash scripts/claude/tests/test_settings_permissions.sh`。注入する後退: (a) allow に `Bash(git push *)`・`Bash(gh issue *)`・`Bash(docker compose exec *)`・`Bash(psql *)`・`Bash(rm *)` を 1 つずつ戻す (b) `sandbox.autoAllowBashIfSandboxed` を `true` にする (c) deny から `Read(**/backup_*.sql)`・`Read(**/e2e/.auth/**)`・`Read(**/backend/logs/**)`・`Read(~/.ssh/**)`・`Bash(git stash drop *)`・`Bash(git stash clear *)`・`Bash(gh pr merge *)` を 1 つずつ抜く (d) `sandbox.credentials.envVars` から `VSCODE_GIT_IPC_AUTH_TOKEN` を抜く（ステップ 1 で効くと分かった場合） | 実体の設定は合格（S1）・(a)〜(d) の写しはすべて不合格・終了コード 0（pass の数は実装で記録） |
| TC-10 | ステップ 1 のゲート: `Read(**/backup_*.sql)`・`Read(**/e2e/.auth/**)`・`Read(**/backend/logs/**)` が当たる（AC2） | 確かめ用のファイル `backup_probe_I805.sql`（最上位）・`e2e/.auth/probe_I805.json`・`backend/logs/probe_I805.log`（中身はどれも `probe` の 1 行・どれも git が無視する場所）を置き、**設定を直す前**と直した後に `bash scripts/claude/check-permission-prompt.sh bash 'cat backup_probe_I805.sql'`・`… 'cat e2e/.auth/probe_I805.json'`・`… 'cat backend/logs/probe_I805.log'` を流す（新しいセッション・通常モード・ブランチの設定）。`cat` は allow にあるので、deny が効かなければ承認なしで実行され、出力の先頭に `probe` が出る | 直す前: 3 つとも出力の先頭に `probe`（比べが成り立つ）。直した後: 3 つとも `probe` が出ない（終了コード 10、または出力の先頭が読み取りの拒否）。直した後に `probe` が出たら不成立 |
| TC-13 | 読み取りを禁止した控えを、サンドボックスの中の `rm` で消せるか（R7） | ステップ 1 で今のセッションから確かめた（下の結果） | 消せない（`Device or resource busy`）と分かったので、消し方を TC-02 の `db-backup.sh --remove` に替えた |
| TC-11 | `Read(~/.ssh/**)` の形が当たる（AC7） | 設定を直した後の今のセッションで、Read ツールで `/home/tacic/.ssh/probe_I805_none`（無いファイル）と、比べに `/home/tacic/.cache/probe_I805_none`（deny の外の無いファイル）を読む | 前者は「denied by your permission settings」、後者は「File does not exist」（deny が効かなければ両方「does not exist」になる） |
| TC-12 | `credentials.envVars` が効く（AC3・TC-12 の替え） | 今のセッションで `python3 scripts/probe_env_I805.py`（追跡しない確かめ用。終わったら消す）を設定を直す前と後に流す | 直す前 `TOKEN_SET`・直した後 `TOKEN_UNSET` |
| TC-02 | `db-backup.sh --remove` の範囲（4-6b） | `bash scripts/claude/tests/test_i597_db_backup.sh` | 終了コード 0。消すのは `backup_<名前>_*.sql`・`backup_partial_*.sql` だけ・名前の誤りは 2 で何も消さない・写しの範囲を広げると不合格 |

TC-10〜12 は実機でしか観測できない挙動（新しいセッションの許可とサンドボックス）なので、決定論ゲートに置かず、実装のステップ 1 で Claude が流して結果をこの表の下に記録する。

### ステップ 1 の結果（2026-12-18・implement）
- 直す前（`check-permission-prompt.sh`・develop の設定）: `cat backup_probe_I805.sql`・`cat e2e/.auth/probe_I805.json`・`cat backend/logs/probe_I805.log` はどれも承認なしで実行され出力の先頭が `probe`（比べが成り立つ）。今のセッションの `python3 scripts/probe_env_I805.py` は `TOKEN_SET`
- TC-10: 直した後、`e2e/.auth`・`backend/logs` は終了コード 10（`cat` は allow にあるので deny で止まった）。最上位の控えは `Read(/backup_*.sql)` では `probe` が出た（不成立）→ `Read(**/backup_*.sql)` に直して終了コード 10（成立・計画変更記録 1）
- TC-11: Read ツールで `~/.ssh/probe_I805_none` は「File is in a directory that is denied by your permission settings.」、比べの `~/.cache/probe_I805_none` は「File does not exist」（成立）。同じく Read ツールで `backup_probe_I805.sql`・`e2e/.auth/probe_I805.json`・`backend/logs/probe_I805.log` も 3 つとも「denied」（AC2 の Read ツールの側）
- TC-12（旧）: `check-permission-prompt.sh` に `bash scripts/claude/…`・`python3 …`・`wc …` を渡すと、起動役がサンドボックスの中で動いて終了コード 4（判定できない）→ TC-12 に替えた
- TC-12: 直した後の今のセッションで `TOKEN_UNSET`（成立。プロジェクトの設定の `credentials.envVars` が効く）
- R7: 今のセッションで、読み取りを禁止した `backup_rmprobe_I805.sql` を `rm -f` すると「Device or resource busy」で消せない（R7 が起きる）→ 4-6b を足した（計画変更記録 2）
- 手動テスト 4 の比べ: `echo` は直した後も承認なしで通った（読むだけの組み込みの扱いとみられる）ので、`touch probe_touch_I805.txt` に替え、直した後は終了コード 10・ファイルは作られない（成立）

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_settings_permissions.sh
bash scripts/claude/tests/test_i597_db_backup.sh
```

## 再発防止（fix-loop・2026-12-18）
- なぜ失敗したか: allow から消した行（e2e の実行・frontend の exec）を、既存の test_i187_frontend_verify_config.sh が「あるはず」と確かめていた。設定を確かめる既存のテストを全部探さずに test_settings_permissions.sh だけを直した
- 何を変えたか: test_i187 の ⑤b を「e2e の実行の許可が allow に無い」に反転し、⑤b''（allow に一致するはず）を消した
- セキュリティ: allow を減らす向き（守りが強まる）を固定する。戻すと ⑤b が落ちる
- 次回どう防ぐか: 設定の行を足す・消すときは、その行の文字列で scripts/claude/tests/ を grep して期待しているテストを全部直す（今回 grep で 2 本だけと確かめた）
- 確かめた結果: test_i187_frontend_verify_config.sh pass=14 fail=0・test_settings_permissions.sh 終了コード 0

## 実行記録（test-gate・2026-12-18）
- 決定論ゲート 2 本（test_settings_permissions.sh・test_i597_db_backup.sh）は CI の Harness Tests が流し合格（run の全ジョブ合格・review-gate が確認）。手元でも implement・fix-loop で終了コード 0
- gate-check.sh I805: 終了コード 0（GATE_CHECK: OK）
