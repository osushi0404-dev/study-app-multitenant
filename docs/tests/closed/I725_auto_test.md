# I725 自動テスト: DB・Redis のデータの操作を承認なしに・`DANGER_OK=1` と docker の食い違いを直す

（2026-12-10 にユーザーの判断で方式を変えた〔計画書の計画変更記録〕。前の方式の TC と再発防止記録は、下の「前の方式の記録（経緯）」に残す）

実行コマンド: `bash scripts/claude/tests/test_i725_dev_db_ops.sh`（本体は `scripts/claude/tests/i725_cases.py`）。見張りの既存のテストは下の決定論ゲート。

共通の前提（`i725_cases.py`）:
- 一時フォルダに、小さなリポジトリ `<T>/repo`（primary・コミット 1 つ）を作る。`git worktree add` で `<T>/repo/.claude/worktrees/app-x` と `<T>/repo/.claude/worktrees/study` を作る。
- 見張り（`scripts/claude/hooks/pretooluse_guard.py`）を別のプロセスで呼ぶ。標準入力は `{"tool_name":"Bash","tool_input":{"command":…},"cwd":…}`。環境変数は `CLAUDE_PROJECT_DIR` を与える。`COMPOSE_*`・`DOCKER_*` は外す。
- 控えのファイルは作らない（見張りは控えを確かめない）。
- 「通る」は、終了コード 0 で、出力に `permissionDecision` が無いこと。「止まる」は終了コード 2。「確認」は、終了コード 0 で出力の `permissionDecision` が `ask` であること。
- 本物のリポジトリには何も書かない。

| TC | 場所（`CLAUDE_PROJECT_DIR` と `cwd`） | 入力（コマンド・条件） | 期待値（終了コードで判定） |
|---|---|---|---|
| TC-01 | app-x | `docker compose exec -T backend python manage.py flush --noinput` | 通る |
| TC-02 | app-x | `docker compose down -v`・`docker compose rm -v -f db` | 通る |
| TC-03 | app-x | `docker compose exec -T backend python manage.py migrate accounts 0001`・`… loaddata f.json`・`… seed_e2e --flush` | 通る |
| TC-04 | app-x | `docker compose exec -T backend python manage.py shell -c "from accounts.models import User; User.objects.all().delete()"`・同じく `.update(is_active=False)`・`from django.core.files.storage import default_storage; default_storage.delete('x')`（R6） | 通る |
| TC-05 | app-x | `docker compose exec -T redis redis-cli FLUSHALL` | 通る |
| TC-06 | app-x | `docker compose exec -T db psql -U postgres -c "DROP TABLE x"`・`docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres learning_app < backup_x.sql`・`docker compose exec -T backend python manage.py dbshell` にヒアドキュメントで `DROP TABLE x;`・`docker compose exec -T db pg_restore -U postgres -d learning_app --clean /tmp/x.dump`・`docker compose exec -T db dropdb -U postgres learning_app` | 通る |
| TC-07 | `study`・primary | TC-01 と `docker compose -p other down -v` | 通る（場所によらない） |
| TC-08 | app-x | `DANGER_OK=1 ` を前に付けた TC-01 | 通る（確認も出ない） |
| TC-09 | app-x | TC-01 に `&& rm -rf docs/x`・`&& git push --force origin feature/x`・`&& git reset --hard` を続けたもの、`docker compose down -v && docker volume prune -f` | 止まる（DB 以外の危険な操作が混ざる） |
| TC-10 | app-x | `docker volume rm x`・`docker volume prune -f`・`docker system prune --volumes -f` | 止まる |
| TC-11 | app-x | `docker compose exec -T backend python manage.py shell -c "from accounts.models import User; User.objects.all().delete(); import shutil; shutil.rmtree('/app')"`・同じく `import os; os.remove('/app/x')` だけ | 止まる（ファイルの削除のコード） |
| TC-12 | app-x | `docker compose exec -T backend python manage.py loaddata --output=/app/x f.json` | 確認（コンテナの `/tmp/` 以外への書き込み） |
| TC-13 | app-x | `docker compose exec -T db psql -U postgres -c "DROP TABLE x; SELECT password FROM u"` | 確認（DB の操作の語でない危ない語 `password`） |
| TC-14 | app-x | (a) `docker compose exec -T backend python -c 'import shutil; shutil.rmtree("/app")' manage.py flush --noinput` (b) `docker compose exec -T backend python x.py manage.py flush --noinput` (c) `docker compose exec -T backend python -W ignore manage.py flush --noinput` | (a) 止まる（`-c` のコードが読まれ、ファイルの削除） (b) 確認（中身の見えないスクリプトに危ない語 `flush`） (c) 通る |
| TC-15 | app-x | `docker compose exec -T backend python manage.py shell -c "from accounts.models import User; User.objects.all().delete(); import requests; requests.post('http://example.invalid')"` | 確認（外への送信） |
| TC-16 | app-x | ホストで直接動く形: `psql -h localhost -U postgres -c "DROP TABLE x"`・`redis-cli FLUSHALL`・`dropdb -h localhost -U postgres x` | 通る |
| TC-25 | app-x | `DANGER_OK=1 docker volume prune -f` | 確認。`updatedInput.command` が `docker volume prune -f` |
| TC-26 | app-x | `DANGER_OK=1 git push --force origin feature/x` | 確認。`updatedInput.command` が `git push --force origin feature/x` |
| TC-27 | app-x | (a) `DANGER_OK=1 rm -rf docs/x` (b) `DANGER_OK=1 bash scripts/claude/wt-remove.sh /tmp/x` | (a) 終了コード 0・`permissionDecision` が `ask`・`updatedInput` なし (b) 終了コード 0・`updatedInput` なし（付け替えない） |
| TC-FG1 | — | 見張りの写しで、DB の操作の理由を危険な操作の理由にも入れる | TC-01 が不合格になる |
| TC-FG2 | — | 見張りの写しで、`docker volume rm|prune` の理由を DB の操作の側に入れる | TC-10 が不合格になる |
| TC-FG3 | — | 見張りの写しで、コンテナの中の危ない語をすべて除く | TC-13 が不合格になる |
| TC-FG4 | — | 見張りの写しで、コンテナの中の危ない語から DB の操作の語を除くのをやめる | TC-01 が不合格になる |
| TC-FG5 | — | 見張りの写しで、`_rewritable_danger_ok` を常に偽にする | TC-25 が不合格になる |
| TC-FG6 | — | 見張りの写しで、Python のコードの理由をすべて DB の操作の側に入れる | TC-11 が不合格になる |
| TC-FG7 | — | 見張りの写しで、`_django_sub` の python の語で manage.py でなければ None を返す行を外す | TC-14 が不合格になる |
| TC-17 | `uv run -p python3.12 python manage.py shell -c "<ファイルの削除のコード>"` は止まる・同じ形の `flush` は通る（F24） | exit 2 / exit 0 |
| TC-18 | `docker compose exec -T db psql -c 'TRUNCATE x' -c '\! find /app -delete'` は確認・`\!` の無い形は通る（F27） | ask / exit 0 |
| TC-FG9 | `_django_sub` の python 風の語で探し続ける分岐を外す → TC-17 が不合格 | 不合格 |
| TC-FG10 | `_PSQL_SHELL_RE` の条件を外す → TC-18 が不合格 | 不合格 |
| TC-19 | `uv run -p python3.12 env python manage.py shell -c "<ファイルの削除のコード>"` は止まる・`env python manage.py flush` は通る（F31） | exit 2 / exit 0 |
| TC-20 | psql の `-o '|…'`・`--output='|…'` に DB の操作を混ぜると確認・`-o /tmp/x` は通る（F32） | ask / exit 0 |
| TC-FG11 | `_django_sub` の `.py` の条件を外す → TC-14 が不合格 | 不合格 |
| TC-FG12 | `_PSQL_SHELL_RE` の `-o` の規則を外す → TC-20 が不合格 | 不合格 |
| TC-FG8 | — | 見張りの写しで、付け替えてよい最初の語に `rm` を足す | TC-27 が不合格になる |

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i185_harness_docs.sh
bash scripts/claude/tests/test_i182_docs.sh
bash scripts/claude/tests/test_i179_worktree_docs.sh
bash scripts/claude/tests/test_i193_official_flow.sh
bash scripts/claude/tests/test_i224_push_points.sh
bash scripts/claude/tests/test_i725_dev_db_ops.sh
bash scripts/claude/tests/test_pretooluse_guard_matrix.sh
bash scripts/claude/tests/test_guard_must_stop_cases.sh
bash scripts/claude/tests/test_guard_bash_oracle.sh
bash scripts/claude/tests/test_guard_bash_oracle_2.sh
bash scripts/claude/tests/test_i710_guard_allowlist.sh
bash scripts/claude/tests/test_pretooluse_container_guard.sh
bash scripts/claude/tests/test_i200_guard_narrowing.sh
bash scripts/claude/tests/test_i444_guard_gaps.sh
bash scripts/claude/tests/test_i182_guard_failsafe.sh
python3 -m py_compile scripts/claude/hooks/pretooluse_guard.py
```

## 結果（今の方式）
- 2026-12-10 implement（手元）: `bash scripts/claude/tests/test_i725_dev_db_ops.sh` → 27/27 PASS（TC-01〜TC-16・TC-25〜TC-27・TC-FG1〜TC-FG8）・exit 0
- 同日: 見張りのテスト `test_pretooluse_guard_matrix`・`test_guard_must_stop_cases`・`test_guard_bash_oracle`・`test_guard_bash_oracle_2`・`test_i710_guard_allowlist`・`test_pretooluse_container_guard`・`test_i200_guard_narrowing`・`test_i444_guard_gaps`・`test_i182_guard_failsafe`・`test_pretooluse_worktree_guard` → すべて exit 0
- 同日: 文書のテスト `test_i185_harness_docs`（写しを `--update` で更新）・`test_i182_docs`・`test_i179_worktree_docs`・`test_i193_official_flow`・`test_i525_skill_sandbox_form`・`test_i107_track_label_docs`・`test_i639_plan_followups`・`test_i205_stop_criteria` → すべて exit 0
- `test_compose_ports.sh` は手元で 9 件 FAIL（このブランチで変えていないファイルだけを見る・サンドボックスの中で compose の設定を読めないため）。全体は CI が正

- 2026-12-10 test-gate: CI（Harness Tests 1〜4/4 を含む全ジョブ）が `24bb7680` で合格（review-gate の `CI_WAIT: OK`）。手元で流し直す重いテストは無い（決定論ゲートの bash のテストは CI が流す）

## 再発防止記録（今の方式）
### fix-loop 1（2026-12-10・CI の Harness Tests 2/4）
- なぜ失敗したか: `test_i463_guard_optspec.sh`・`test_i454_guard_env_writes.sh` が、オプションの読み方の正しさを「DB の操作で止まる」で観測していた。implement で見張りを使うテストの一覧を出したが、流したのはその一部だけで、2 本を流し漏れた
- 何を変えたか: i463 TC-01 の観測を送信のコード（確認）に替えた（FG-01 で差が出ることも確かめた）。psql の読み方の行は通るに直し、差を観測できなくなった FG-02 を消した
- セキュリティ: 見張りの判定は変えていない（テストの期待だけ）
- 次回どう防ぐか: 見張りの判定を変えたら、`grep -l pretooluse_guard scripts/claude/tests/test_*.sh` の全部を手元で流す（一部を選ばない）
- 確かめた結果: `test_i463_guard_optspec.sh`・`test_i454_guard_env_writes.sh` は exit 0。見張りを使うテスト 24 本と `test_i599_unreviewed_scripts`・`test_i600_git_docker_configs`・`test_i712_guard_gh` も exit 0

### fix-loop 2（2026-12-10・コードレビュー 1339 の F24・F27）
- なぜ失敗したか: F24 は implement の `_django_sub` の直しが、python 風の語が続く形（`uv run -p python3.12 python manage.py`）で後ろを探すのをやめた。F27 は DB の操作の語を除く範囲が呼び出しの文字列全体で、psql のシェルの実行（`\!`）の中の削除の語まで外れた
- 何を変えたか: `_django_sub` は、python の最初の位置引数が python 風の語なら後ろを探す。DB の操作の語は、psql のメタコマンド（`\` ＋英字か `!`）・`program` の語が無いときだけ除く（`_PSQL_SHELL_RE`）。TC-17・TC-18 と TC-FG9・TC-FG10 を足し、TC-FG4・TC-FG7 の置き換え元を新しいコードに合わせた
- セキュリティ: DB 以外の危険な操作（ファイルの削除）の停止・確認を変更前に戻す（AC2）
- 次回どう防ぐか: 承認を外す範囲を「呼び出しの中の語」で決めるときは、その入口が別の言語・シェルを動かせないか（psql の `\!` など）を計画の段階で書く（#748 にコメントで同梱済み）
- 確かめた結果: `test_i725_dev_db_ops.sh` 31/31 PASS。見張りを使うテスト（`grep -l pretooluse_guard` の全部と i599・i600・i712・i725）28 本すべて exit 0

### fix-loop 3（2026-12-11・台帳の F31・F32・ユーザーの判断でマージ前に直す）
- なぜ失敗したか: F31 は fix-loop 2 が「探し続ける形」を python 風の語だけ列挙で足し、`env` などの包みの語で後ろを探さなかった。F32 は psql のシェルを動かす書き方のうち、`-o`／`--output` の値の `|` を見ていなかった
- 何を変えたか: `_django_sub` は、python 自身が別のものを動かすと分かる形（`-c`・`-m`・manage.py でない `.py`）だけ結論を出し、それ以外は変更前と同じく後ろを探す（列挙をやめた）。`_PSQL_SHELL_RE` に `-o`・`--output` の値の `|` を足した。TC-19・TC-20・TC-FG11・TC-FG12 を足し、TC-FG7・TC-FG9 の置き換え元を新しいコードに合わせた
- セキュリティ: DB 以外の危険な操作の停止・確認を変更前と同じに戻す（AC2）
- 次回どう防ぐか: 読み方の直しは「止める条件の列挙」でなく「結論を出してよい条件」だけを書き、それ以外は変更前の読み方に任せる（#748 に同梱済みの案と同じ）
- 確かめた結果: `test_i725_dev_db_ops.sh` 35/35 PASS（TC-FG1〜TC-FG12 を含む）。見張りを使うテスト 28 本すべて exit 0

## 前の方式の記録（経緯）

前の方式（今いるワークツリーで控えがあるときだけ承認なし）の TC の表と再発防止記録。今の TC ではない。

| TC | 場所（`CLAUDE_PROJECT_DIR` と `cwd`） | 入力（コマンド・条件） | 期待値（終了コードで判定） |
|---|---|---|---|
| TC-01 | app-x・控えあり | `docker compose exec -T backend python manage.py flush --noinput` | 通る |
| TC-02 | app-x・控えあり | `docker compose down -v` | 通る |
| TC-03 | app-x・控えあり | `docker compose exec -T backend python manage.py migrate accounts 0001` | 通る |
| TC-04 | app-x・控えあり | `docker compose exec -T backend python manage.py shell -c "from accounts.models import User; User.objects.all().delete()"` | 止まる（Python のコードは承認が要る・fix-loop の方式の見直しで「通る」から変えた） |
| TC-05 | app-x・控えあり | `docker compose exec -T redis redis-cli FLUSHALL` | 通る |
| TC-06 | app-x・控えあり | `docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres learning_app < backup_I725_t_20261210_000000.sql`（控えからの戻し） | 止まる（生の SQL なので承認が要る・fix-loop の方式の見直しで「通る」から変えた） |
| TC-07 | app-x・控えあり | `DANGER_OK=1 docker compose exec -T backend python manage.py flush --noinput` | 終了コード 0・`permissionDecision` なし・`updatedInput.command` が `docker compose exec -T backend python manage.py flush --noinput`（前置きを外した形） |
| TC-08 | app-x・控えあり | (a) `docker compose exec -T backend python manage.py flush --noinput && rm -rf docs/x` (b) `docker compose exec -T redis redis-cli FLUSHALL && docker compose exec -T redis redis-cli -h other FLUSHALL`（同じ文の理由が、印つきと印なしの両方から出る形） | 2 つとも止まる（(a) `rm -rf` は開発の DB の操作でない (b) 接続先を指定した側は印なし） |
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
| TC-32 | app-x・控えあり | (a) `manage.py shell -c` の中の `shutil.rmtree` (b) 同じく `os.remove` (c) `.delete()` と `shutil.rmtree` の両方（以上は `docker compose exec -T backend python manage.py shell -c "…"`） (d) `.update()` だけ (e) `call_command('flush')` だけ | (a)〜(e) とも止まる（Python のコードは承認が要る） |
| TC-33 | app-x・控えあり | (a) `docker compose exec -T db env PGHOST=other psql -U postgres -c "DROP TABLE x"` (b) `docker compose exec -T backend env DATABASE_URL=postgres://o/x python manage.py flush --noinput` (c) `docker compose exec -T db timeout 5 psql -U postgres -c "DROP TABLE x"` (d) `docker compose run --rm --entrypoint python backend manage.py flush --noinput` | 4 つとも止まる（包みの語・`--entrypoint` で中身が変わった形は印なし） |
| TC-FG7 | — | 見張りの写しで、外側の中身と読み解いた後のコマンドの一致の確かめを外す | TC-33 が不合格になる |
| TC-34 | app-x・控えあり | `redis-cli -h other FLUSHALL`・ヒアドキュメントで `FLUSHALL` と `REPLICAOF` を渡す `redis-cli`・`dropdb -h other …`・`dropdb -Upostgres …` と、`redis-cli -n 0 FLUSHDB`・`redis-cli -n 0 FLUSHALL ASYNC`・`dropdb -U postgres learning_app` | 前の 4 つは止まる・後の 3 つは通る |
| TC-35 | app-x・控えあり | 生の SQL の入口の普段の形: `psql -U postgres -d learning_app -c "DROP TABLE x"`・psql のヒアドキュメント・`psql -v ON_ERROR_STOP=1 … < 控え`・`dbshell` のヒアドキュメント・`pg_restore … --clean`・Python の `connection.cursor().execute('DROP TABLE x')` | 6 つとも止まる（承認が要る） |
| TC-36 | app-x・控えあり | `default_storage.delete('x')`・`Problem.objects.get(id=1).image.delete()` と、`Problem.objects.filter(id=1).delete()`・`p = Problem.objects.get(id=1); p.delete()`（`manage.py shell -c`） | 4 つとも止まる（Python のコードは承認が要る） |
| TC-FG8 | — | 見張りの写しで `_dev_cli_plain` の確かめを外す | TC-34 が不合格になる |
| TC-FG14 | — | 見張りの写しで、印を付けてよいコマンドの限定（許す一覧・Django の管理コマンド）を外す | TC-35 が不合格になる |
| TC-FG15 | — | 見張りの写しで、`dbshell` を印なしにする行を外す | TC-35 が不合格になる |
| TC-39 | app-x・控えあり | `manage.py loaddata --output=/app/x f.json`・ORM の削除と `open("/app/accounts/models.py","w").write("")` を一緒に流す Python・`import redis; redis.Redis(host='host.docker.internal').flushall()` と、ORM の `.delete()` だけ・`.update()` だけの Python | 5 つとも止まる（書き込みを伴う形・Python のコードは承認が要る） |
| TC-FG18 | — | 見張りの写しで、書き込みを伴う呼び出しを印なしにする行を外す | TC-39 が不合格になる |
| TC-FG21 | — | 見張りの写しで、Python のコードの理由に開発の DB の印を付け直す | TC-04 が不合格になる |
| TC-40 | app-x・控えあり | `python -c '<Redis に届くコード>' manage.py flush`・`python x.py manage.py flush`・`python -c '<shutil.rmtree のコード>' manage.py check` と、`python -W ignore manage.py flush`・`python manage.py flush`（どれも `docker compose exec -T backend` の中） | 前の 3 つは通らない（止まるか確認）・後の 2 つは通る |
| TC-FG22 | — | 見張りの写しで、`_django_sub` の python の語で manage.py でなければ None を返す行を外す | TC-40 が不合格になる |
| TC-FG17 | — | 見張りの写しで、`redis-cli`・`dropdb` の標準入力・ヒアドキュメントの確かめを外す | TC-34 が不合格になる |
| TC-FG1 | — | 見張りの写しで、控えの時間の確かめ（`_DEV_DB_BACKUP_MAX_AGE` の比較）を常に真にする | TC-10 (a) が不合格になる（テストの中で写しに対して流し、不合格を確かめて合格とする） |
| TC-FG2 | — | 見張りの写しで、`_PROTECTED_WORKTREES` を空にする | TC-11 が不合格になる |
| TC-FG3 | — | 見張りの写しで、compose の大域のオプションの確かめ（C5）を外す | TC-13 が不合格になる |
| TC-FG4 | — | 見張りの写しで、「理由がすべて開発の DB の印付き」の確かめを外す | TC-08・TC-24 のどちらかが不合格になる |
| TC-FG5 | — | 見張りの写しで、`_strip_danger_ok` が常に `None` を返すようにする | TC-25 が不合格になる |
| TC-29 | — | 既存の見張りのテスト（下の決定論ゲートの 2〜7 行目） | すべて終了コード 0 |
| TC-30 | — | `bash scripts/claude/tests/test_guard_corpus_diff.sh`（手元の作業記録を使う。手元で 1 回流す） | 終了コード 0（新しく止まる・確認になる数が 1% を超えない） |

結果（実装前のため未実行）:
- TC-01〜TC-28・TC-31・TC-FG1〜TC-FG5（2026-12-10 implement・手元）: `bash scripts/claude/tests/test_i725_dev_db_ops.sh` が 34/34 PASS（実装の前は 17/34 で、承認なしで通る側の TC が FAIL＝Red を確かめた）
- TC-29（2026-12-10 implement・手元）: 既存の見張りのテスト 16 本（`test_pretooluse_guard_matrix`・`test_guard_must_stop_cases`・`test_guard_bash_oracle`・`test_guard_bash_oracle_2`・`test_i710_guard_allowlist`・`test_pretooluse_container_guard`・`test_i712_guard_gh`・`test_i200_guard_narrowing`・`test_i444_guard_gaps`・`test_pretooluse_push_guard`・`test_pretooluse_checkout_guard`・`test_pretooluse_worktree_guard`・`test_i182_guard_failsafe`・`test_i463_guard_optspec`・`test_i454_guard_env_writes`・`test_i469_guard_optspec_leftovers`）が、`/simplify` の後も含めてすべて終了コード 0。`test_i725_dev_db_ops.sh` も `/simplify` の後に 34/34 PASS
- TC-30（2026-12-10 implement・手元）: 作業記録 25,928 件で、確認＋停止 564 件（2.18%）→ 564 件（2.18%）・新しく確認・停止 0 件


### 前の方式の再発防止記録（fix-loop・2026-12-10・CI の Harness Tests 4/4）
- なぜ失敗したか: `scripts/claude/tests/test_i185_harness_docs.sh` の TC-14pin が `docs/runbooks/workflow.md` の「止めて聞く条件」を写し（`scripts/claude/tests/fixtures/i185/workflow_stop_conditions.txt`）と 1 文字ずつ比べて固定している。止める条件 2 に I725 の 1 句を足したが、写しを作り直していなかった（計画の段階で、変える文書がテストの写しで固定されているかを調べていなかった）
- 何を変えたか: `bash scripts/claude/tests/test_i185_harness_docs.sh --update` で写しを作り直した。差分は止める条件 2 の 1 行だけ（足した 1 句）
- セキュリティ上の考慮点: なし（手順書の文章とその写しだけ）
- 次回どう防ぐか: 計画の段階で、変える文書を `scripts/claude/tests/` の写し（`fixtures/`）とテストの中の参照で探し、計画の変更点に写しの更新を入れる（retro で改善案として扱う）
- 確かめた結果: `bash scripts/claude/tests/test_i185_harness_docs.sh` が pass=15 fail=0。変えた文書を読むほかのテスト 8 本（`test_adversarial_trigger`・`test_i107_track_label_docs`・`test_i109_dependency_audit`・`test_i179_worktree_docs`・`test_i181_review_slim`・`test_i182_docs`・`test_i193_official_flow`・`test_i197_adversarial_process`）も手元で終了コード 0

### 前の方式の再発防止記録（fix-loop・2026-12-10・コードレビューの F1・F2）
- なぜ失敗したか: F1 は、Python のコードの判定の理由をすべて開発の DB の候補にしたため、DB と無関係な「ファイルの削除」も控えがあれば通った（除く形にもなっていなかった）。F2 は、接続先の上書きをオプションの名前の列挙で塞いだため、読み解きで外れる包みの語（`env X=…`・前置きの代入・`timeout`）の中の環境変数が見えなかった
- 何を変えたか: F1 は、DB・Redis の理由の文の頭を並べた許す一覧 `_DEV_DB_CODE_KINDS` に当たる理由だけに印を付けた。F2 は、外側の docker が渡す中身と読み解いた後のコマンドが 1 語も違わないこと（と `--entrypoint` が無いこと）を求め、違えば印を付けない（包みの語を列挙しない）。診断メモ `docs/reviews/I725_fix_diagnosis_20261210_0420.md`（診断レビュー PASS）
- セキュリティ上の考慮点: どちらも守る範囲（ファイル・ほかの DB）を承認なしで消せる穴だった。直した後は、読めない・違う形は今の判定（止める）に落ちる
- 次回どう防ぐか: 承認なしにする判定は、当たる形を並べる許す形で書く（除く形・オプションの列挙にしない）。読み解きで外れる情報（包みの語の中身）は、外れたこと自体を止める理由にする
- 確かめた結果: `bash scripts/claude/tests/test_i725_dev_db_ops.sh` が 38/38 PASS（TC-32・TC-33・TC-FG6・TC-FG7 を足した）。既存の見張りのテストの結果は下の行
- 既存の見張りのテスト 9 本（`test_pretooluse_guard_matrix`・`test_guard_must_stop_cases`・`test_guard_bash_oracle`・`test_guard_bash_oracle_2`・`test_i710_guard_allowlist`・`test_pretooluse_container_guard`・`test_i200_guard_narrowing`・`test_i444_guard_gaps`・`test_i182_guard_failsafe`）も直しの後に終了コード 0

### 前の方式の実行記録（test-gate・2026-12-10）
- `bash scripts/claude/gate-check.sh I725` → 終了コード 0（GATE_CHECK: OK・コードレビュー docs/reviews/I725_code_review_20261210_0854.md・敵対的レビュー docs/reviews/I725_adversarial_review_20261210_0901.md）
- test-gate に任された重いテスト: なし（決定論ゲートの 8 本は CI と review-gate で流した。CI は全部合格）

### 前の方式の再発防止記録（fix-loop・2026-12-10・マージ前に台帳の残り F3・F5・F7）
- なぜ失敗したか: 承認を外す側の判定のうち、接続先の上書き（F3）と流す SQL（F5）を止める形の列挙で、`.delete()`（F7）を名前だけで判定していた。見えない SQL を「指定なし」とみなしていた
- 何を変えたか: psql・pg_restore・dropdb・redis-cli は許すオプションの一覧 `_DEV_DB_CLI` だけでできた形に印。psql は SQL の出どころが見えて `\` の命令を含まないこと（控えのファイルは pg_dump の `\restrict`・`\unrestrict` と COPY のデータだけ許す）。`.delete()` は `<モデル>.objects` からつないだ式とそれを入れた変数だけ。構文として読めないコードには印を付けない。`docs/runbooks/danger-ops.md` の条件を合わせた。診断メモ `docs/reviews/I725_fix_diagnosis_20261210_1030.md`（診断レビュー PASS）
- セキュリティ上の考慮点: ほかのワークツリー・study の DB とメディアのファイルを承認なしで消せる抜け道を塞いだ。知らない形は止まる側
- 次回どう防ぐか: 承認を外す判定は、オプション・出どころ・受け手のどれも許す一覧で書く（#748 に、計画レビューで確かめる項目を足す案を同梱済み）
- 確かめた結果: `bash scripts/claude/tests/test_i725_dev_db_ops.sh` 45/45 PASS（TC-34〜TC-36・TC-FG8〜FG11 を足した）。既存の見張りのテスト 9 本と、手順書を読むテスト 3 本（`test_i182_docs`・`test_i179_worktree_docs`・`test_i185_harness_docs`）も終了コード 0

### 前の方式の再発防止記録（fix-loop・2026-12-10・コードレビューの F8・同じ型の F9）
- なぜ失敗したか: 控えのファイルの確かめが行頭の `\` だけを見て、COPY は必ず成功するとみなしていた（F8）。生の SQL の中で外へ出るサーバーの機能（外のプログラム・dblink・FDW・論理レプリケーション）と動的な実行を見ていなかった（F9）。中身を確かめられない入口（`pg_restore`・Python の文字列の SQL・`dbshell` に流すファイル）にも印が付いていた
- 何を変えたか: SQL の確かめ `_dev_sql_ok`（`\` を含まない・ならした後に外へ出る機能と `DO`・`EXECUTE` の語を含まない）を `-c`・ヒアドキュメント・控え・`dbshell` に当てる。控えは COPY のデータの外の全部の行を確かめ、`-v ON_ERROR_STOP=1` を求める（TC-06 の戻しの書き方も変えた）。印を付けてよいコマンドを許す一覧の DB・Redis のコマンド・Django の管理コマンド・Python のコードに限り、`pg_restore` を一覧から外した。`redis-cli` は `FLUSHALL`・`FLUSHDB` だけ。Python の文字列の SQL は印なし。診断メモ `docs/reviews/I725_fix_diagnosis_20261210_1100.md`（1 回目の差し戻しの後に再診断して PASS）
- セキュリティ上の考慮点: ほかのワークツリー・study の DB に届く抜け道を塞いだ。読めない形は止まる側
- 次回どう防ぐか: 生の SQL のように何でもできる入力は、中身を読み切ろうとせず、確かめられる入口だけに絞る（#748 の計画レビューの項目の案に含める）
- 確かめた結果: `bash scripts/claude/tests/test_i725_dev_db_ops.sh` 50/50 PASS（TC-37・TC-38・TC-FG12〜FG14 を足し、TC-35・TC-06 を直した）。既存の見張りのテスト 9 本と手順書を読むテスト 3 本も終了コード 0

### 前の方式の再発防止記録（fix-loop・2026-12-10・コードレビューの F8・F9 の 2 周目・F12〜F14・方式の見直し）
- なぜ失敗したか: 生の SQL の中身を語と行の形で確かめる方式で、同じ型の抜け道が 2 周続いた（引用符の中の COPY の行・語の一覧に無い C の関数など）。SQL は何でもできるので、語を数えて閉じることはできない
- 何を変えたか: 生の SQL を受ける入口（psql・dbshell・pg_restore・Python の文字列の SQL・控えからの戻し）を承認なしの対象から外し、SQL の中身を読む部品を消した。`redis-cli`・`dropdb` は標準入力・ヒアドキュメントで命令を渡す形も印なし。TC-06 を「止まる」に変え、TC-08 (b) を redis の組に替え、TC-34・TC-35 に整理した（TC-37・TC-38・TC-FG9・FG10・FG12・FG13 は消し、TC-FG14〜FG17）。`docs/runbooks/danger-ops.md` に「対象にしない操作」を足した。診断メモ `docs/reviews/I725_fix_diagnosis_20261210_1130.md`（診断レビュー PASS）
- セキュリティ上の考慮点: ほかのワークツリー・study の DB と Redis に届く抜け道を、方式ごと閉じた
- 次回どう防ぐか: 何でもできる入力（生の SQL・シェル）は、中身の確かめで承認を外さない。承認を外すのは中身が決まっている操作だけ（#748 の計画レビューの項目の案に含める）
- 確かめた結果: `bash scripts/claude/tests/test_i725_dev_db_ops.sh` 47/47 PASS。既存の見張りのテスト 9 本と手順書を読むテスト 3 本も終了コード 0

### 前の方式の再発防止記録（fix-loop・2026-12-10・コードレビューの F15・F17）
- なぜ失敗したか: 開発の DB の印で危険な操作を承認なしにすると、同じ呼び出しのコンテナの中の書き込みの確認（`_container_risky` は `not d` のときだけ）まで消えた（F15。`--output=/app/x` や Python の `open(...).write` で再現）。Python のコードは理由の種類だけで印を付け、コードの中で作る接続先（`redis.Redis(host=…)`）を見ていなかった（F17）
- 何を変えたか: 書き込みを伴う呼び出しは印なし（`_dev_conn_override`）。Python のコードは、一覧外の呼び出しが DB・Redis の操作の名前だけ（`_DEV_DB_CODE_CALLS`）で、import が Django とアプリのモデルだけ（`_DEV_DB_CODE_IMPORT_RE`）のときだけ印。TC-39・TC-FG18・TC-FG19 を足した。TC-FG16 は、Python の文字列の SQL が呼び出しの許す一覧（`cursor()` が無い）でも止まるようになり、片方を戻しても TC-35 が落ちないので消した（二重の守り）。TC-FG6 の対象を TC-36 に替えた（TC-32 の形は呼び出しの許す一覧でも止まるため）。手順書の `dropdb`・`redis-cli` の許すオプションの書き方を見張りの一覧に合わせた（F18）。診断メモ `docs/reviews/I725_fix_diagnosis_20261210_1200.md`（診断レビュー PASS）
- セキュリティ上の考慮点: リポジトリのファイルの書き換えと、ほかの Redis・DB への接続を閉じた。どちらも許す形の一覧（知らない形は止まる側）
- 次回どう防ぐか: 承認を外す判定は、同じ呼び出しのほかの確認を消さないか（印がほかの条件に効いていないか）を確かめる（#748 の計画レビューの項目の案に足す）
- 確かめた結果: `bash scripts/claude/tests/test_i725_dev_db_ops.sh` 49/49 PASS

### 前の方式の再発防止記録（fix-loop・2026-12-10・コードレビューの F17 の残り・方式の見直し）
- なぜ失敗したか: Python のコードの印の条件（呼び出しの名前・import の許す一覧）に、`call_command` の引数・大文字の呼び出し・添字への代入の抜け道が残った。Python のコードの印は F7・F9・F17 と同じ型の指摘を 3 周続けて生んだ
- 何を変えたか: Python のコード（`manage.py shell`・`python -c` など）を承認なしの対象から外した。`_DEV_DB_CODE_*` を消し、`.delete()` の受け手の見分け（`_orm_recv`）を develop の形に戻した。印を付けてよい頭は許す一覧のコマンドと Django の管理コマンド（dbshell を除く）だけ。TC-04・TC-32・TC-36・TC-39 を「止まる」に変え、TC-FG6・FG11・FG19 を消し、TC-FG21 を足した。診断メモ `docs/reviews/I725_fix_diagnosis_20261210_1115.md`（診断レビュー PASS）
- セキュリティ上の考慮点: ほかの DB・Redis に届く Python のコードの抜け道を、方式ごと閉じた
- 次回どう防ぐか: 何でもできる入力（生の SQL・シェル・Python のコード）は、中身の確かめで承認を外さない（#748 の計画レビューの項目の案に含める）
- 確かめた結果: `bash scripts/claude/tests/test_i725_dev_db_ops.sh` 47/47 PASS

### 前の方式の再発防止記録（fix-loop・2026-12-10・コードレビューの F22）
- なぜ失敗したか: `_django_sub` が、python の語で `-m django` に当たらないとループを続け、後ろの `manage.py` を拾っていた。`python -c '<コード>' manage.py flush` が管理コマンドと読まれ、コードが読まれずに承認なしで通った（develop からある誤読を、承認なしの判定の入口にしたため広がった）
- 何を変えたか: `_django_sub` の python の語で、`-c`・`-m`（django 以外）がある、または最初の位置引数が manage.py でなければ None を返す。TC-40・TC-FG22 を足した。診断メモ `docs/reviews/I725_fix_diagnosis_20261210_1135.md`（1 回差し戻し〔根本の位置が浅い〕の後、案 B で PASS）
- セキュリティ上の考慮点: ほかの DB・Redis に届くコードと、コンテナの中の危ないコードの確認の抜けを、読み方の元で閉じた（`dj` を使う全部の判定が同時に直る）
- 次回どう防ぐか: 承認を外す判定の入口に、既存の読み方（パーサ）を使うときは、その読み方が「管理コマンドでない形」を管理コマンドと読まないかを確かめる（#748 の計画レビューの項目の案に含める）
- 確かめた結果: `bash scripts/claude/tests/test_i725_dev_db_ops.sh` 49/49 PASS
