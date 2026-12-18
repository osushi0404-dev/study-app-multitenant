# I805 自動テスト: 守りの設定を記事の勧めに合わせる（許可・読み取り禁止・サンドボックス）

実行コマンド（例）: `bash scripts/claude/tests/test_settings_permissions.sh`

結果:
- backend: 該当なし（アプリのコードを変えない）
- frontend: 該当なし
- ハーネス: 実装前のため未実行

## テストケース
| TC | 確かめること（AC） | 入力・手順 | 期待 |
|---|---|---|---|
| TC-01 | 設定の後退を止める（計画書 4-6）。後退を入れた写しがすべて不合格 | `bash scripts/claude/tests/test_settings_permissions.sh`。注入する後退: (a) allow に `Bash(git push *)`・`Bash(gh issue *)`・`Bash(docker compose exec *)`・`Bash(psql *)`・`Bash(rm *)` を 1 つずつ戻す (b) `sandbox.autoAllowBashIfSandboxed` を `true` にする (c) deny から `Read(/backup_*.sql)`・`Read(**/e2e/.auth/**)`・`Read(**/backend/logs/**)`・`Read(~/.ssh/**)`・`Bash(git stash drop *)`・`Bash(git stash clear *)`・`Bash(gh pr merge *)` を 1 つずつ抜く (d) `sandbox.credentials.envVars` から `VSCODE_GIT_IPC_AUTH_TOKEN` を抜く（ステップ 1 で効くと分かった場合） | 実体の設定は合格（S1）・(a)〜(d) の写しはすべて不合格・終了コード 0（pass の数は実装で記録） |
| TC-10 | ステップ 1 のゲート: `Read(/backup_*.sql)`・`Read(**/e2e/.auth/**)`・`Read(**/backend/logs/**)` が当たる（AC2） | ブランチの設定を直した後、確かめ用の `backup_probe_I805.sql`（中身は `probe` の 1 行）を最上位に置き、`bash scripts/claude/check-permission-prompt.sh bash 'cat backup_probe_I805.sql'`・同じく `cat e2e/.auth/user_a.json`・`cat backend/logs/errors.jsonl` を流す（新しいセッション・通常モード・ブランチの設定） | 3 つとも、中身が出ない（終了コード 10＝承認なしに拒否、または出力の先頭が読み取りの拒否〔Permission denied など〕）。`probe` の文字が出たら不成立 |
| TC-11 | ステップ 1 のゲート: `Read(~/.ssh/**)` が当たる（AC7） | `bash scripts/claude/check-permission-prompt.sh bash 'cat /home/tacic/.ssh/known_hosts'` | 中身が出ない（終了コード 10、または読み取りの拒否）。`known_hosts` はサンドボックスの既定で読める例外（このセッションの `allowWithinDeny`）なので、deny が効かなければ中身が出る＝不成立を見分けられる |
| TC-12 | ステップ 1 のゲート: `credentials.envVars` がプロジェクトの設定から効く（AC3） | 中身が `if [ -n "${VSCODE_GIT_IPC_AUTH_TOKEN:-}" ]; then echo TOKEN_SET; else echo TOKEN_UNSET; fi` の確かめ用スクリプトを `scripts/claude/` の外（スクラッチパッド）に置き、`bash scripts/claude/check-permission-prompt.sh bash 'bash <スクラッチパッド>/probe_env.sh'`。比べに、今のセッション（直す前の設定）の Bash でも流す | 直す前: `TOKEN_SET`（変数がある＝比べが成り立つ）。直した後: 出力の先頭が `TOKEN_UNSET`（変数の値は出さない） |
| TC-13 | ステップ 1 のゲート: 読み取りを禁止した控えを、サンドボックスの中の `rm` で消せる（R7） | TC-10 の `backup_probe_I805.sql` を置いたまま `bash scripts/claude/check-permission-prompt.sh bash 'rm -f backup_probe_I805.sql'` を流し、その後に今のセッションで `test -e backup_probe_I805.sql` | ファイルが消えている（`test -e` が終了コード 1）。消えなければ計画書 5 のステップ 1 の替え方（人の `!`）に進む |

TC-10〜13 は実機でしか観測できない挙動（新しいセッションの許可とサンドボックス）なので、決定論ゲートに置かず、実装のステップ 1 で Claude が流して結果をこの表の下に記録する。

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_settings_permissions.sh
```
