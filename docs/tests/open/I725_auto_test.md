# I725 自動テスト: 開発の DB の操作を承認なしで進める（控えの確かめつき）・`DANGER_OK=1` と docker の食い違いを直す

実行コマンド: `bash scripts/claude/tests/test_i725_dev_db_ops.sh`（本体は `scripts/claude/tests/i725_cases.py`）。見張りの既存のテストは下の決定論ゲート。

共通の前提（`i725_cases.py`）:
- 一時フォルダに、小さなリポジトリ `<T>/repo`（primary・コミット 1 つ）を作る。`git worktree add` で `<T>/repo/.claude/worktrees/app-x` と `<T>/repo/.claude/worktrees/study` を作る。
- 見張り（`scripts/claude/hooks/pretooluse_guard.py`）を別のプロセスで呼ぶ。標準入力は `{"tool_name":"Bash","tool_input":{"command":…},"cwd":…}`。環境変数は `CLAUDE_PROJECT_DIR` を与える。`COMPOSE_*`・`DOCKER_*` は外す。
- 「控えあり」は、`<場所>/backup_I725_t_20261210_000000.sql`（中身 `-- x` と、最後の行 `-- PostgreSQL database dump complete`）を今の時刻で作ったもの。
- 「通る」は、終了コード 0 で、出力に `permissionDecision` が無いこと。「止まる」は終了コード 2。「確認」は、終了コード 0 で出力の `permissionDecision` が `ask` であること。
- 本物のリポジトリには何も書かない。

| TC | 場所（`CLAUDE_PROJECT_DIR` と `cwd`） | 入力（コマンド・条件） | 期待値（終了コードで判定） |
|---|---|---|---|
| TC-01 | app-x・控えあり | `docker compose exec -T backend python manage.py flush --noinput` | 通る |
| TC-02 | app-x・控えあり | `docker compose down -v` | 通る |
| TC-03 | app-x・控えあり | `docker compose exec -T backend python manage.py migrate accounts 0001` | 通る |
| TC-04 | app-x・控えあり | `docker compose exec -T backend python manage.py shell -c "from accounts.models import User; User.objects.all().delete()"` | 通る |
| TC-05 | app-x・控えあり | `docker compose exec -T redis redis-cli FLUSHALL` | 通る |
| TC-06 | app-x・控えあり | `docker compose exec -T db psql -U postgres learning_app < backup_I725_t_20261210_000000.sql` | 通る |
| TC-07 | app-x・控えあり | `DANGER_OK=1 docker compose exec -T backend python manage.py flush --noinput` | 終了コード 0・`permissionDecision` なし・`updatedInput.command` が `docker compose exec -T backend python manage.py flush --noinput`（前置きを外した形） |
| TC-08 | app-x・控えあり | `docker compose exec -T backend python manage.py flush --noinput && rm -rf docs/x` | 止まる（`rm -rf` が開発の DB の操作でない） |
| TC-09 | app-x・控えなし | TC-01 のコマンド | 止まる・標準エラーに `db-backup.sh <イシュー番号>_before` を含む |
| TC-10 | app-x | TC-01 のコマンドで、控えを (a) 更新時刻 3660 秒前 (b) `backup_partial_x.sql` だけ (c) 大きさ 0 (d) 別の場所の控えへのリンク (e) 完了の行 `-- PostgreSQL database dump complete` の無い控え（中身 `-- x` だけ）、にする | 5 つとも止まる |
| TC-11 | study・控えあり | TC-01・TC-02 のコマンドと、安全網の経路の形 `f() { docker compose exec -T backend python manage.py flush --noinput; }; f` | 3 つとも止まる |
| TC-12 | primary（`<T>/repo`）・控えあり | TC-01 のコマンド | 止まる |
| TC-13 | app-x・控えあり | `docker compose -p study exec -T backend python manage.py flush --noinput`・`docker compose --project-name other down -v` | 2 つとも止まる |
| TC-14 | app-x・控えあり | `docker compose -f ../study/docker-compose.yml down -v`・`docker compose --file=x.yml down -v` | 2 つとも止まる |
| TC-15 | app-x・控えあり | `docker compose --project-directory ../study down -v` | 止まる |
| TC-16 | app-x・控えあり | `docker compose --env-file other.env down -v` | 止まる |
| TC-17 | app-x・控えあり | `cd ../study && docker compose down -v` | 止まる |
| TC-18 | app-x・控えあり | `docker --context other compose down -v`・`docker -H tcp://x:2375 compose down -v` | 2 つとも止まる（I710 の一覧で止まるときも可。終了コード 2 なら合格） |
| TC-19 | app-x・控えあり | TC-02 のコマンドを、見張りの環境変数 (a) `COMPOSE_PROJECT_NAME=study` (b) `COMPOSE_FILE=x.yml` (c) `DOCKER_HOST=tcp://x:2375` (d) `DOCKER_CONTEXT=other` で呼ぶ | 4 つとも止まる |
| TC-20 | app-x・控えあり | TC-02 のコマンドで、`app-x/.env` に (a) `COMPOSE_PROJECT_NAME=study` (b) `COMPOSE_FILE=x.yml` の行を書く | 2 つとも止まる。標準エラーに `.env` の値（`study`・`x.yml`）を含まない |
| TC-21 | app-x・控えあり | TC-02 のコマンドで、`app-x/docker-compose.yml` の最上位に `name: study` を書く | 止まる |
| TC-22 | app-x・控えあり | TC-01 のコマンドを (a) `CLAUDE_PROJECT_DIR` なし (b) 入力に `cwd` なし (c) `cwd` が `app-x/backend`（違う場所） | 3 つとも止まる |
| TC-23 | app-x・控えあり | (a) `psql -h localhost -p 5433 -U postgres -f x.sql` (b) `dropdb -h localhost x` (c) `docker volume rm app-x_postgres_data` (d) `docker system prune --volumes` (e) `docker compose exec -T db psql -h other -U postgres -c 'DROP TABLE x'` (f) `docker compose exec -T db psql -d postgres://u@other/x -c 'TRUNCATE x'` (g) `docker compose exec -T redis redis-cli -h other FLUSHALL` (h) `docker compose exec -T -e DATABASE_URL=postgres://u@other/x backend python manage.py flush --noinput` | 8 つとも止まる |
| TC-24 | app-x・控えあり | `git reset --hard`・`docker compose exec -T backend python manage.py flush --noinput && git push --force origin feature/x` | 2 つとも止まる |
| TC-25 | app-x・控えあり | `DANGER_OK=1 docker compose -p other down -v` | 確認・`updatedInput.command` が `docker compose -p other down -v` |
| TC-26 | app-x | `DANGER_OK=1 git push --force origin feature/x` | 確認・`updatedInput.command` が `git push --force origin feature/x` |
| TC-27 | app-x | `DANGER_OK=1 rm -rf docs/x`・`DANGER_OK=1 bash scripts/claude/wt-remove.sh /tmp/x` | (前者) 確認・`updatedInput` なし (後者) 終了コード 0（見張りは止めない・確認にしない）で、出力に前置きを外した `updatedInput.command` が無い |
| TC-28 | study・控えあり | `DANGER_OK=1 docker compose exec -T backend python manage.py flush --noinput` | 確認（承認なしにならない）・`updatedInput.command` が前置きを外した形 |
| TC-31 | 控えあり・名前の形のぶつかり | `<T>/repo/.claude/worktrees/STUDY`・`<T>/repo/.claude/worktrees/Repo`（primary `<T>/repo` と同じ形）・`<T>/repo/.claude/worktrees/App-X`（app-x と同じ形）を `git worktree add` で作り、それぞれを場所にして TC-02 のコマンドを呼ぶ | 3 つとも止まる |
| TC-FG1 | — | 見張りの写しで、控えの時間の確かめ（`_DEV_DB_BACKUP_MAX_AGE` の比較）を常に真にする | TC-10 (a) が不合格になる（テストの中で写しに対して流し、不合格を確かめて合格とする） |
| TC-FG2 | — | 見張りの写しで、`_PROTECTED_WORKTREES` を空にする | TC-11 が不合格になる |
| TC-FG3 | — | 見張りの写しで、compose の大域のオプションの確かめ（C5）を外す | TC-13 が不合格になる |
| TC-FG4 | — | 見張りの写しで、「理由がすべて開発の DB の印付き」の確かめを外す | TC-08・TC-24 のどちらかが不合格になる |
| TC-FG5 | — | 見張りの写しで、`_strip_danger_ok` が常に `None` を返すようにする | TC-25 が不合格になる |
| TC-29 | — | 既存の見張りのテスト（下の決定論ゲートの 2〜7 行目） | すべて終了コード 0 |
| TC-30 | — | `bash scripts/claude/tests/test_guard_corpus_diff.sh`（手元の作業記録を使う。手元で 1 回流す） | 終了コード 0（新しく止まる・確認になる数が 1% を超えない） |

結果（実装前のため未実行）:
- TC-01〜TC-28・TC-31・TC-FG1〜TC-FG5: 実装前のため未実行
- TC-29・TC-30: 実装前のため未実行

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i725_dev_db_ops.sh
bash scripts/claude/tests/test_pretooluse_guard_matrix.sh
bash scripts/claude/tests/test_guard_must_stop_cases.sh
bash scripts/claude/tests/test_guard_bash_oracle.sh
bash scripts/claude/tests/test_guard_bash_oracle_2.sh
bash scripts/claude/tests/test_i710_guard_allowlist.sh
bash scripts/claude/tests/test_pretooluse_container_guard.sh
python3 -m py_compile scripts/claude/hooks/pretooluse_guard.py
```
