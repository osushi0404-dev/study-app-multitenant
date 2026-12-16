# I725 計画書: 開発の DB の操作を承認なしで進める（控えの確かめつき）・`DANGER_OK=1` と docker の食い違いを直す

## 基本情報
- **計画書ID**: plan_I725
- **関連イシュー**: #725
- **Draft PR**: #745
- **作成根拠資料**: docs/issues/open/I725.md（起点イシュー・GitHub #725 の本文の写し）
- **実装後評価**: docs/reviews/open/I725_review.md
- **作成日**: 2026-12-10

## 1. 背景/目的
- I668 の test-gate で、開発の DB の片付けが「人の承認 → `DANGER_OK=1` を付けて流す → サンドボックスの中で失敗 → 人が `!` で打つ」で止まった。ユーザーの指示は「GitHub を壊さないことは大前提。そのうえで承認待ちで止まるのを減らす」（2026-12-09・12-10）。
- 目的: 今いるワークツリーの開発の DB・Redis の操作は、直近の控えがあれば承認なしで流せるようにする。primary・`study`・ほかのワークツリーの DB・git・ファイルの削除は今までどおり守る。守る側の操作は、承認の画面で「はい」を押すだけで済むようにする（人がコマンドを打たない）。

### 調査結果
**原因の概要**: 見張りは「何を消すか」だけで危険な操作を見分け、「どこのデータか」を見ていない。そのため、作り直せる開発の DB の操作でも毎回承認で止まる。また `DANGER_OK=1` を前に付けたコマンドは、そのままの形で実行される。外で動かす一覧（`docker *` など）に当たらないので、docker がサンドボックスの中で動いて失敗する。

**詳細**:
1. 危険な操作の判定は `scripts/claude/hooks/pretooluse_guard.py:3374-3478`（`_cmd_danger`）。止めるか確認かは `main` の `pretooluse_guard.py:4244-4250`（精密判定）と `pretooluse_guard.py:4282-4286`（安全網）で決まる。`DANGER_OK=1` があれば確認、無ければ止める。どちらも場所（どのワークツリーか）を見ない。
2. コンテナの中のコマンドは、読み解きの結果に `ctr`（コンテナの中）・`compose`（compose 経由）の印が付く（`pretooluse_guard.py:2729-2732`・`_docker_parts` は `pretooluse_guard.py:2836-2870`）。DB の操作（`flush`・`migrate` の巻き戻し・`loaddata`・`dbshell`・`psql`・`pg_restore --clean`・`dropdb`・Python の `.delete()` など〔`_code_findings`〕）と `redis-cli FLUSHALL` は、この印の付いた単純コマンドとして `_cmd_danger` に来る。`docker compose down -v`・`rm -v` はホストの docker のコマンドとして来る。
3. `DANGER_OK=1` の承認（`_ask`）は、付け替えの印 `_REWRITE` があるときだけ `updatedInput` を付ける（`pretooluse_guard.py:724-733`）。危険な操作の承認では `_REWRITE` を設定していない。そのため承認の後も `DANGER_OK=1 docker …` のまま流れる。`excludedCommands` の `docker *` に当たらず、サンドボックスの中で動く（I668 で `open …/.env: permission denied`）。`updatedInput` で付け替えた後のコマンドで外に出すかが決まることは、I599 のスパイクで確かめ済み（`docs/plans/closed/plan_I599.md:28`。`permissionDecision` なしの形）。`ask` と `updatedInput` を合わせた形は、I599 の `test-session.sh` の承認（`pretooluse_guard.py:4294-4296`）で使っている。
4. ワークツリーの DB の分かれ方: Compose のプロジェクト名は、既定で作業フォルダの名前になる。だからワークツリーごとに、コンテナと volume が分かれる（`docs/runbooks/worktree.md:151`・`docs/runbooks/worktree.md:218`）。ほかの DB に届くのは次の場合。
   - `-p`／`--project-name`・`-f`／`--file`・`--project-directory`・`--env-file`（中の `COMPOSE_PROJECT_NAME`）を付けたとき
   - 環境変数 `COMPOSE_PROJECT_NAME`・`COMPOSE_FILE` があるとき
   - ワークツリーの `.env` に、`COMPOSE_PROJECT_NAME`・`COMPOSE_FILE` の行があるとき
   - compose のファイルの最上位に `name:` があるとき
   - `cd` で別のフォルダに移ったとき
   - docker の `--context`・`-H`、環境変数 `DOCKER_HOST`・`DOCKER_CONTEXT` で、別の docker を指したとき

   `wt-remove.sh` も同じ手がかりで、消す相手を確定している（`scripts/claude/wt-remove.sh:99-118`・`scripts/claude/wt-remove.sh:189`）。I710 の一覧は、`-p` の値を名前の形で確かめたうえで通す（`pretooluse_guard.py:1786-1793`）。勉強用の環境は `.claude/worktrees/study`（`docs/runbooks/worktree.md:255`）。
5. primary（いちばん上のフォルダ）とワークツリーの見分け: 見張りは `git worktree list --porcelain` で、信頼する (最上位, git-dir) の組を持つ（`_trusted_repos`・`pretooluse_guard.py:117-135`）。最初の行が primary。
6. 既存の見張りのテストは `CLAUDE_PROJECT_DIR` を外して見張りを呼ぶ（`scripts/claude/tests/test_pretooluse_container_guard.sh:15`・`scripts/claude/tests/test_pretooluse_guard_matrix.sh:8`）。そのため、新しい判定を「`CLAUDE_PROJECT_DIR` とフックの入力の `cwd` が両方あり、同じ場所を指すときだけ」にすれば、既存のテストの期待は変わらない。
7. 控え: `bash scripts/claude/db-backup.sh <名前>` は、今いるワークツリーの直下に `backup_<名前>_<日時>.sql` を作る。途中で失敗したときは、一時の `backup_partial_*.sql` を残さない（`docs/runbooks/danger-ops.md`「破壊的な DB の操作の前の控え」）。
8. 独自の管理コマンド（`backend/accounts/management/commands/cleanup_legacy_register_data.py` など）は、見張りが危険な操作と見分けない。今もどの場所でも承認なしで通る（I668）。
9. 決まりを書いている場所（直す対象）:
   - `CLAUDE.md:45`（絶対ルール 4）
   - `docs/runbooks/danger-ops.md` の冒頭 3〜7 行・「見張りの扱い」の (B) と「`DANGER_OK=1` を付けても人の承認」
   - `docs/runbooks/workflow.md:44`（止めて聞く条件 2）
   - `.claude/skills/implement/SKILL.md:20`（「danger-approved + DANGER_OK=1 が必須」）
   - `docs/runbooks/worktree.md:95`・`docs/runbooks/worktree.md:119`・`docs/runbooks/worktree.md:136`
   - `docs/plans/templates/plan_template.md:65`

   `docs/runbooks/plan-writing-rules.md` に Danger Ops の手順は無い（grep で 0 件）。イシューの実装対象の表にある同ファイルは、ひな形の 65 行目に置き換える（9 に記録）。
10. 公式の仕組みで表せるか（`danger-ops.md`「見張りに判定を足すときの決まり」1）: `.claude/settings.json` の deny／ask と `excludedCommands` は、コマンドの文字の型しか見ない。次のことは表せないので、見張りに足す。
    - 作業フォルダがどのワークツリーか
    - 控えのファイルが直近に作られたか
    - compose の行き先の指定

    事故の実例（決まり 2）: I668 の test-gate（2026-12-09）。開発の DB の片付けが承認と `DANGER_OK=1` の中の実行の失敗で止まり、人の `!` が要った。
11. 方式（`plan-writing-rules.md`「見張り（`pretooluse_guard.py`）に判定を足す計画」・I710）: 新しい判定は、条件がすべてそろったときだけ止めるのをやめる許す形とする。条件を 1 つでも満たさない・読めないときは、今の判定（止める／`DANGER_OK=1` で確認）に落ちる。
12. 外と中の境目（`plan-writing-rules.md`「外と中の境目を動かす計画」）: `excludedCommands`・`OUTSIDE_SCRIPTS` は変えない。外で動くのは、`DANGER_OK=1` を外した docker・docker-compose・git・gh のコマンドだけ。いずれも、もとから外に出す一覧にある型で、外で動く根拠は今と同じ。

## 2. 受け入れ条件
（2026-12-10 にユーザーの判断で方式を変えた。前の方式〔今いるワークツリーで、控えがあるときだけ承認なし〕は計画変更記録を参照）
- [ ] AC1: DB・Redis のデータの操作は、承認なしで流れる。場所（primary・`study`・ほかのワークツリー）・控えの有無・`DANGER_OK=1` の有無によらず、見張りは止めず、確認も出さない
  - 対象: Django の管理コマンドの `flush`・`sqlflush`・`reset_db`・`seed_e2e --flush`・`migrate <app> <移動先>`（巻き戻し）・`loaddata`・`dbshell` の破壊的 SQL と流し込み
  - 対象: `psql` の破壊的 SQL と流し込み（`-f`・`<`・パイプ）・`dropdb`・`pg_restore --clean`・`redis-cli FLUSHALL`／`FLUSHDB`
  - 対象: Python のコードの DB・Redis の操作（`.delete()`・一括 `update()`・`bulk_update()`・キャッシュの全消去・`call_command('flush')`・文字列の破壊的 SQL など）
  - 対象: `docker compose down -v`・`docker compose rm -v`
  - コンテナの中の操作の確認（I200）で、DB の操作の語（`flush`・`delete`・`drop`・`truncate`・`.update(`・`bulk_update`）だけでは確認にしない
- [ ] AC2: DB 以外の守りは今までどおり。次は、DB の操作と同じ呼び出しに入っていても、今までどおり止める・確認にする
  - 危険な操作: `rm -rf`・`git reset --hard`・force push・`git clean -f`・ファイルの削除のコード（`shutil.rmtree`・`os.remove` など）・`find -delete` など
  - 対象外の docker のボリュームの削除: `docker volume rm|prune`・`docker system prune --volumes`（compose のプロジェクトに閉じず、この機械のほかのデータも消しうるため）
  - 外への送信・秘密情報の表示、コンテナの中の `/tmp/` 以外への書き込み、DB の操作の語でない危ない語
- [ ] AC3: 控えはイシューの初めに取り、close で消す。見張りは控えを確かめない
  - `/plan-issue` の初め（ブランチを作った後）に、そのワークツリーの DB のコンテナが動いていれば `bash scripts/claude/db-backup.sh I<番号>_before` で控えを取る。動いていなければ取らず、自律判断の記録に書く
  - close の片付けで、自分が作った `backup_I<番号>_*.sql` と `backup_partial_*.sql` を消す
- [ ] AC4: 守る側の承認の後に外で動く。`DANGER_OK=1` を前に付けた docker・docker-compose・git・gh の危険な操作は、承認の画面を出す。そのとき、実行するコマンドを `DANGER_OK=1` を外した形に付け替える（`updatedInput`）。人は「はい」を押すだけで、docker・git・gh はサンドボックスの外で動く。それ以外のコマンド（`DANGER_OK=1 bash scripts/claude/wt-remove.sh …` など、`DANGER_OK` を自分で読むもの）は付け替えない。外で動かなかったときは「人が `!` で打つ」形を決まりに書き、自律判断の記録に残す
- [ ] AC5: 決まりと仕組みがそろう。独自の管理コマンドでデータを消すもの（例: `backend/accounts/management/commands/cleanup_legacy_register_data.py`）も承認なしの側と書く（見張りは見分けないので、もとから止まらない）。`CLAUDE.md`・`docs/runbooks/danger-ops.md`・`docs/runbooks/workflow.md`・`.claude/skills/implement/SKILL.md`・`.claude/skills/plan-issue/SKILL.md`・`.claude/skills/close/SKILL.md`・`docs/runbooks/worktree.md`・`docs/plans/templates/plan_template.md` が、AC1〜AC4 と同じ決まりを書く
- [ ] AC6: DB 以外の守りを弱めない。既存の見張りのテストは、DB の操作を止める・確認にすると決めていた行を AC1 に合わせて直すほかは、すべて今までどおり合格する
  - 対象: `test_pretooluse_guard_matrix.sh`・`test_guard_must_stop_cases.sh`・`test_guard_bash_oracle.sh`・`test_guard_bash_oracle_2.sh`・`test_i710_guard_allowlist.sh`・`test_pretooluse_container_guard.sh`・`test_i200_guard_narrowing.sh`・`test_i444_guard_gaps.sh`・`test_i182_guard_failsafe.sh` ほか CI の Harness Tests

## 3. 影響範囲
- Backend: なし
- Frontend: なし
- DB: なし（決まりと見張りだけ。データには触れない）
- Config/Infra: `scripts/claude/hooks/pretooluse_guard.py`（見張り）。`.claude/settings.json` は変えない（9 に記録）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 見張りで、DB・Redis のデータの操作を「危険な操作」から外す。コマンドがどの DB に届くかは読まない（届き先を読み解く方式は、書き方の組み合わせで抜け道が続いたため・計画変更記録）。
- DB の操作の保険は、見張りでなく流れの手順にする。イシューの初めに控えを取り、close で消す。
- `DANGER_OK=1` の承認では、先頭のコマンドが docker・docker-compose・git・gh なら、実行するコマンドを前置きを外した形に付け替える。外に出す一覧（`.claude/settings.json`）は変えない。
- 決まりの文書を、上の 3 つと同じ形に書き直す。

### 4-1. 見張り: DB の操作の理由を危険な操作から外す（`_cmd_danger`）
何を達成するか: AC1・AC2。
- `_cmd_danger(c)` で、AC1 の対象の理由は戻り値（危険な操作の理由）に入れず、`c["dbops"]` に入れる。
  - Django の管理コマンド・`psql`・`dropdb`・`pg_restore --clean`・`redis-cli` の理由。コマンドの名前で見分けるので、コンテナの中（`docker compose exec|run`）でもホストで直接動く形（`psql -h localhost …`・`redis-cli FLUSHALL`・`dropdb -h localhost …`）でも同じ（AC1 の「場所によらず」。ホストからは、この機械の docker の DB に届く）
  - `docker compose down -v`・`rm -v` の理由（ホスト・コンテナの中のどちらも）
  - Python のコードの理由のうち DB・Redis の操作のもの（理由の文の頭で見分ける一覧 `_DB_CODE_KINDS` = 「データ削除」「QuerySet の一括更新」「一括更新」「キャッシュ（Redis）の全消去」「ループでの一括操作」「管理コマンドによる」「文字列中の破壊的 SQL」）。ファイルの削除（`shutil.rmtree`・`os.remove` など）・外への送信など、ほかの理由は今までどおり
  - `.delete()` は受け手を見分けない（develop の判定のまま）。ストレージ・画像の欄の `.delete()`（メディアのファイルの削除）も「データ削除」として承認なしになる（R6）
- `docker volume rm|prune`・`docker system prune --volumes` は今までどおり危険な操作（AC2）。
- `_django_sub` は、python が動かすのが manage.py でない形（`python -c '<コード>' manage.py …`・`python x.py manage.py …`）を管理コマンドと読まない。管理コマンドと読むと `-c` のコードが読まれず、ファイルの削除などの理由が抜けるため（前の方式のレビューの F22）。

### 4-2. 見張り: コンテナの中の確認（`_analyze`）
何を達成するか: AC1 の最後の行と AC2 の最後の行。
- `c["dbops"]` があるコンテナの中のコマンドでは、`_container_risky` の危ない語から DB の操作の語（定数 `_DB_RISKY_WORDS = ("truncate", "drop", "delete", "flush", ".update(", "bulk_update")`）を除く。`/tmp/` 以外への書き込みとほかの危ない語は、今までどおり確認にする。

### 4-3. 見張り: `DANGER_OK=1` の付け替え
何を達成するか: AC4。
- 関数 `_rewritable_danger_ok(pcmd)`: `pcmd` を読み解いた最初の語が `docker`・`docker-compose`・`git`・`gh` のとき真。`main` の危険な操作の `_ask` の直前で、`danger_ok` が真で `_REWRITE` がまだ無ければ、`_REWRITE` に `pcmd` を入れる。`_ask` が `updatedInput` を付ける。
- 前置きの代入は、最初の単純コマンドにだけ効く。後ろのコマンド（`&&` の先など）は、もとから `DANGER_OK` を受け取らない。だから外しても、ほかのコマンドの振る舞いは変わらない。`wt-remove.sh` のように `DANGER_OK` を自分で読むスクリプトは、先頭が `bash` なので付け替えない。

### 4-4. 流れの手順: 控えをイシューの初めに取り、close で消す
何を達成するか: AC3。
- close で消すコマンド: `rm -f backup_I<番号>_*.sql backup_partial_*.sql`（ワークツリーの直下で流す。`-r` の無い `rm -f` は見張りの危険な操作に当たらず、止まらない〔下書きの見張りで確かめた〕）。
- 動いているかの判定: `docker compose ps --status running --services` の出力に `db` の行があるか（単体で流す・I710 の許す形）。
- `.claude/skills/plan-issue/SKILL.md`: ブランチを作った後に「このワークツリーの DB のコンテナが動いていれば `bash scripts/claude/db-backup.sh I${ISSUE_NUM}_before` で控えを取る。動いていなければ取らず、計画書の 9 に書く」を足す。
- `.claude/skills/close/SKILL.md`: 片付けに「自分が作った `backup_I<番号>_*.sql` と `backup_partial_*.sql` を消す」を足す。

### 4-5. 決まりの文書
何を達成するか: AC5。
- `CLAUDE.md:45`: 「4) 危険操作は承認制（条件と手順は docs/runbooks/danger-ops.md）。ただし、DB・Redis のデータの操作（ローカルの docker の中）は承認なしで流す。控えはイシューの初めに取る」の形に書き直す（短く保つ）。
- `docs/runbooks/danger-ops.md`: 節「DB・Redis のデータの操作（承認なし・I725）」で、AC1 の対象・AC2 の対象外・AC3 の控えを書く。前の方式の場所の条件・控えの条件は消す。危険な操作の一覧から AC1 の対象を外す。「`DANGER_OK=1` を付けても人の承認」に、docker・git・gh の付け替え（AC4）を書く。
- `docs/runbooks/workflow.md:44`: 止めて聞く条件 2 の「危険操作」に「DB・Redis のデータの操作を除く（I725）」と書く。
- `.claude/skills/implement/SKILL.md:20`: 「Danger Ops（守る側の操作）は、ユーザーの承認と `DANGER_OK=1` が必須。DB・Redis のデータの操作は承認なしで流す（docs/runbooks/danger-ops.md）」に書き直す。
- `docs/runbooks/worktree.md`: `DANGER_OK=1 docker compose -p <名前> down -v` の記載を、承認なしで流せる形に直す。
- `docs/plans/templates/plan_template.md:65`: Danger Ops の行に「DB・Redis のデータの操作は Danger Ops に数えない（I725）」と書く。
- 既存の見張りのテスト（AC6）で、DB の操作を「止まる・確認」と期待していた行は、「通る」に直す（向きはこの 1 つだけ。DB 以外の行は直さない）。直した行は、実装の後にファイルと行の一覧を計画変更記録に書く（I593 の TEST_WEAKENING の確かめのため）
- 文書を写し・語で固定しているテストを、変える文書に合わせて直す（消費箇所）:
  - `scripts/claude/tests/test_i185_harness_docs.sh` の写し `scripts/claude/tests/fixtures/i185/workflow_stop_conditions.txt`（`workflow.md` の止めて聞く条件）と `fixtures/i185/plan_issue_continue_section.txt`（`plan-issue/SKILL.md` の節）。文書を直したら `--update` で写しを作り直し、差分が意図どおりかを見る
  - `test_i182_docs.sh`・`test_i179_worktree_docs.sh`（`danger-ops.md`・`worktree.md` の語）・`test_i193_official_flow.sh`・`test_i224_push_points.sh`（スキルの手順の語）を流し、落ちたら文書か期待の語を直す
  - CI の Harness Tests の全体で、ほかの写しのずれを確かめる

### 4-6. テスト
何を達成するか: AC1・AC2・AC4・AC6 を決定論で固定する。
- `scripts/claude/tests/test_i725_dev_db_ops.sh` と本体の `scripts/claude/tests/i725_cases.py` を、新しい方式の TC に書き直す（見張りを別のプロセスで呼ぶ・一時のリポジトリで primary・`study`・app-x の場所を与える）。
- TC は自動テスト文書の TC-01〜。失敗の注入（FG）は、4-1〜4-3 のそれぞれを壊すと不合格になる TC を付ける。

## 5. 実装手順（ステップ）
1. 見張りを develop の形から作り直す（前の方式の部品〔場所の判定・控えの確かめ・接続先の確かめ・許すオプションの一覧〕を消す）。4-1・4-2 を足し、TC を合格させる
2. 4-3（`DANGER_OK=1` の付け替え）を残し、TC を合格させる
3. 失敗の注入を確かめる
4. 既存の見張りのテスト（AC6）を流し、DB の操作を止める・確認にすると決めていた行だけを AC1 に合わせて直す
5. 4-4・4-5（流れの手順と決まりの文書）を直す。`.claude/skills/` の Edit は承認の画面が出る
6. 手動テストを test-gate で行う

## 6. テスト計画
### 自動
- 見張りの判定: `scripts/claude/tests/test_i725_dev_db_ops.sh`（決定論ゲート・CI の Harness Tests）。
- 既存の見張りのテスト（AC6）: 2 の AC6 の 9 本。
- 文書のテスト（AC5）: `test_i185_harness_docs.sh`・`test_i182_docs.sh`・`test_i179_worktree_docs.sh`・`test_i193_official_flow.sh`・`test_i224_push_points.sh`（決定論ゲート）。
- テストのレベル: 見張りを別のプロセスで呼ぶ結合のテスト。差し替え（monkeypatch）は使わない。
### 手動
- No.1（Claude）: 本物のワークツリーの配置で、この見張り（ブランチの版）を直接呼び、DB の操作が通り、DB 以外の危険な操作が止まることを確かめる。
- R2（承認の後に外で動くか）は、このブランチでは観測できない。手動テストの結論に「未実測（#748）」と書く。
- No.2（Human）: 勉強用の環境（`study`）の DB の控えを 1 回取る（ユーザーの判断「全部承認なし」の保険。ほかのワークツリーで動かすので、このセッションからは流せない）。
- マージ後の実測（このセッションの見張りは develop から分かれた時点の写しで、ブランチの見張りは効かない）は、9 の「後に回す項目」。

## 7. ロールバック
- このブランチの PR を revert する（見張り・文書・テストだけ。データとリポジトリの設定には触れない）。マージ後に不具合が出たときも、develop で revert の PR を出す。見張りは、develop から分かれた時点の写しで動く（`reviewed-hook.sh`）。だから revert がマージされれば、次に分かれるブランチから戻る。

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: primary・`study`・ほかのワークツリーの DB の中身を、承認なしで消す | ユーザーの判断（2026-12-10「全部承認なし」）。どの DB もローカルの docker の中だけで GitHub に影響しない。開発の DB は作り直せる。`study` は控えを取り（手動 No.2）、問題は取り込み直せる。各イシューは初めに控えを取る（AC3） | 受け入れ（根拠: ユーザーの判断） |
| R2: `ask` と `updatedInput` を合わせた形で、承認の後に外で動くか（付け替えた後のコマンドで外に出すかが決まるか）は、このブランチでは観測できない | 付け替えの出力は TC で固定する。外で動くかは、I599 のスパイクと、`test-session.sh` の承認で同じ形を使っていることを根拠にする。マージ後の最初の守る側の操作で実測する（9 の後に回す項目）。外で動かなかったときは「人が `!` で打つ」形に戻す。データは消えない | 受け入れ（根拠: 設計確認メモ 4） |
| R3: DB の操作と見分けた呼び出しで、DB の操作の語を危ない語から除くと、同じ語を使うほかの危ない操作の確認が抜ける | 除くのは `c["dbops"]` がある呼び出しだけで、除く語は DB の操作の 6 語だけ。危険な操作の理由（ファイルの削除など）・書き込み・ほかの危ない語は今までどおり（TC で固定） | 回避 |
| R4: DB のコンテナが動いていないイシューでは、初めの控えが無い | 開発の DB は作り直せる。取らなかったことを計画書の 9 に書く | 受け入れ（根拠: ユーザーの判断。控えは保険） |
| R5: 控えのファイル（DB の中身の写し）がワークツリーに増える | close で消す（AC3）。`.gitignore` の `backup_*.sql` で git から外れる | 回避 |
| R6: ストレージ・画像の欄の `.delete()`（メディアのファイルの削除）が、DB の `.delete()` と見分けられず承認なしになる | 画像は DB に保存している（I587）ので、メディアのファイルはほぼ無い。消えるのはローカルの docker の中だけで、GitHub に影響しない。受け手を見分ける判定は、前の方式で抜け道が続いた型（コードを数える）なので足さない | 受け入れ（根拠: ユーザーの判断「全部承認なし」と同じく、ローカルのデータ） |
| R7: `psql -h <外のホスト>`・`redis-cli -h <外のホスト>` や、コードの中の外のサービスへの `.delete()`（クラウドのストレージなど）で、この機械の docker の外のデータに届く | 本番の環境・外の DB・クラウドのストレージは、このプロジェクトにまだ無い（ユーザーの確認済み・本番環境は未作成）。届き先を読む判定は、前の方式で抜け道が続いた型なので足さない。HTTP の送信（`requests` など）は今までどおり外への送信として確認になる（TC-15）。本番や外のサービスを作るときに、このリスクを見直す | 受け入れ（根拠: 外のデータがまだ無い・ユーザーの判断「全部承認なし」） |

## 9. 確定事項と自律判断
ユーザーの判断（2026-12-10・方式の変更）:
- DB・Redis のデータの操作は、場所（primary・`study`・ほかのワークツリー）によらず承認なし（「例外を作るのではない。基本的に承認なしにする方向にする。」「全部承認なし」）。
- 控えはイシューの初めに取り、close で消す（「保険のためにイシューの前にDBのバックアップを取っておくってのもありかもな。イシュークローズ時に削除すれば圧迫はしないと思う。」）。

Claude が決めた（方式の変更の後・技術的な選択と理由）:
- `docker volume rm|prune`・`docker system prune --volumes` は危険な操作に残す。理由: compose のプロジェクトに閉じず、この機械のほかの docker のデータも消しうる（このアプリの DB の操作の範囲を超える）。`down -v`・`rm -v` はプロジェクトの中だけ。
- コンテナの中の危ない語の確認から除くのは、DB の操作の理由がある呼び出しの、DB の操作の 6 語だけ。理由: ほかの危ない語・書き込みの確認（I200）を弱めない。
- `_django_sub` の python の読み方の直し（4-1 の最後）を残す。理由: 管理コマンドと読み違えると `-c` のコードが読まれず、ファイルの削除などの危険な操作の理由が抜ける（前の方式のレビューの F22。DB の操作を外した後も、DB 以外の判定に効く）。
- 控えを取れない（DB のコンテナが動いていない）ときは取らずに進む。理由: 控えは保険で、ユーザーの言葉も「ありかもな」。止める仕組みにすると承認待ちと同じく流れが止まる。
- 前の方式で足した部品（場所の判定・控えの確かめ・接続先の確かめ・許すオプションの一覧・`.delete()` の受け手の見分け）は消す。理由: 使わない判定を残すと、読み手を誤らせ、レビューの対象を増やす。

前の方式での判断（2026-12-10 の方式の変更で置き換えた。経緯として残す）:
イシューに明記されている（設計確認メモ）:
- 承認なしの範囲は、今いるワークツリーの開発の DB・Redis の操作すべて（独自の管理コマンドを含む）。git の取り消せない操作・ファイルの削除は対象外（今のまま）。
- 見分け方は、ワークツリーの場所（`.claude/worktrees/<名前>/`）・名前が `study` でない・compose の行き先の指定（`-p`・`-f`・`--project-directory`・`COMPOSE_PROJECT_NAME`・`COMPOSE_FILE`）が無いこと。primary・`study`・ほかのワークツリーは止める。
- 控えは見張りが確かめる。`backup_*.sql`（`backup_partial_*.sql` を除く）が 60 分以内。
- `DANGER_OK=1` は守る側の操作のために残し、承認の「はい」だけで外で動く形にする。直せないときは「人が `!` で打つ」形に戻す。

Claude が決めた（技術的な選択と理由）:
- 見分けの条件に、メモの 3 つに加えて次を足す（いずれも「ほかの DB に届く書き方」を同じ考え方で止めるもので、メモの範囲の具体化。承認なしにする範囲を広げない）。
  - `--env-file`・`cd`
  - docker の `--context`／`-H`、環境変数の `DOCKER_HOST`・`DOCKER_CONTEXT`
  - `.env` の `COMPOSE_*` の行、compose のファイルの `name:`
  - 場所の情報が無いときは止める側に倒す
- ホストで直接動く DB の操作（`psql -h`・`dropdb`・`docker volume rm`・`docker system prune --volumes`）は承認なしにしない。理由: どの DB・volume かを、コマンドの文字から決められない（ポート・名前を指定できる）。メモ 1 の一覧はコンテナの中の操作と `down -v`・`rm -v` で、範囲から外れない。
- Redis の全消去にも、DB の控えを求める。理由: メモ 3 は「承認なしにする消す操作」すべてに控えを求めている。例外を作らないほうが決まりが簡単。控えを取るのは Claude で、人を待たない。
- `.claude/settings.json` は変えない。理由: 見張りの付け替え（`updatedInput`）で、もとからある `docker *`・`git *`・`gh *` の型に当てられる。外に出す型を増やさない（`danger-ops.md`「外に出す一覧に一般のインタプリタ・シェルを足さない」の考え方）。イシューの実装対象の表からの変更。
- `docs/runbooks/plan-writing-rules.md` は変えず、`docs/plans/templates/plan_template.md:65` を直す。理由: plan-writing-rules に Danger Ops の手順が無く、計画書の Danger Ops 欄の形の正はひな形（調査結果 9）。
- `.claude/skills/implement/SKILL.md` の `danger-approved` を消す。理由: ラベルを使う場所がほかに無い（grep で 0 件）。決まりの正は danger-ops.md。
- 付け替えるのは、最初の単純コマンドが docker・docker-compose・git・gh のときだけ。理由: これらは `DANGER_OK` を読まない。`wt-remove.sh` は読むので外すと壊れる。
- 見張りの判定を許す形にした理由（I710）: GitHub から戻せない場所（ほかのワークツリー・勉強用の DB）を守る判定なので、止める形の一覧にしない。
- 例外処理: `_own_dev_db`・`_recent_backup` の中の例外は偽にする（止める側）。`main` 全体の例外は、今の `_fail_safe` のまま。
- セキュリティ影響: アプリのコードは変えない（入力の検証・認証・XSS などは該当なし）。秘密の扱いでは、`.env` は `COMPOSE_` で始まるキーの名前だけを見て、値は読まず・出さない。見張りが止めたときの文にも値を入れない。依存ライブラリの追加・更新なし（pip-audit・npm audit は不要）。bandit の基準（MEDIUM 以上を直す）は、見張りの Python にも当てる（pre-commit の bandit）。
- P3/P5/P8 影響なし（DB の構造・外部 API・依存の変更なし）。P6 影響なし（画面なし）。P9 影響なし（個人情報・テナントのデータを扱わない）。
- 要件適合: 受け入れ条件はイシューの AC と設計確認メモの範囲で、仕様を足していない（AC4 の「付け替えない側」は、メモ 4 を壊さないための具体化）。マルチテナント・ステータス遷移は該当なし。
- 一覧 `docs/reviews/backlog/I597.md` F2（close に控えを消す手順が無い）: 残す — close のスキルの変更はこのイシューの範囲外。控えが増える影響は R7 で受け入れた。
- 一覧 `docs/reviews/backlog/I600.md` F15（`CLAUDE_PROJECT_DIR` が無いと基準が cwd になる）: 残す — このイシューの新しい判定は `CLAUDE_PROJECT_DIR` が無いと止める側に倒すので、影響を受けない。
- 一覧 `docs/reviews/backlog/I200.md` F5・`I463.md` F4・`I454.md` F8・F9・`I492.md` F4・`I615.md` F1・F4・`I710.md` F18（`pretooluse_guard.py`）: 残す — どれも開発の DB の判定と関わらない別の読み方の件。
- 一覧 `docs/reviews/backlog/I430.md` F3（`.claude/settings.json`）: 残す — settings.json を変えないため。
- 一覧 `docs/reviews/backlog/I209.md` F1・`I708.md` F3・F6・`I659.md` F4（`docs/runbooks/plan-writing-rules.md`）: 残す — plan-writing-rules を変えないため。
- 一覧 `FILE=-` の行（`I224.md` F9・`I223.md` B1〜B4）: 残す — このイシューと関わらない。

Danger Ops（有無。有りのときは 影響範囲・代替案・ロールバック・実行コマンド を書く。条件と手順は docs/runbooks/danger-ops.md）:
- 無（決まりと見張りの変更だけ。データには触れない。手動テスト No.1 は見張りを直接呼ぶだけで、DB の操作を実行しない）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| マージ後の実測: (1) `docker compose exec -T backend python manage.py flush --noinput` などの DB の操作が承認なしで通る (2) `DANGER_OK=1 git push --force …` などで承認の画面が出て、「はい」の後に外で動く（R2） (3) `/plan-issue` の初めに控えが取られ、close で消える | #748 | 見張りは develop から分かれた時点の写しで動くので、このブランチでは観測できない |
| 計画レビューの項目の案（承認を外す判定は許す形で書く・何でもできる入力は中身の確かめで承認を外さない・既存の読み方を入口に使うときの確かめ）。前の方式の再発防止記録に書いた分 | #748 | 計画レビュー役の指示の変更で、このイシューの範囲外 |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | DB 以外の危険な操作（`rm -rf`・`git reset --hard`・force push・`docker volume rm|prune`・ファイルの削除のコード）が、DB の操作と同じ呼び出しに混ざっても、今までどおり止まる（精密判定と安全網の両方）。TC が本物の見張りを別のプロセスで呼んで確かめているか |
| V2 | 2 | 読んで可 | 失敗の注入（FG）が、見張りの写しの条件（DB の理由の振り分け・危ない語の除き方・`_django_sub` の読み方・付け替え）を外したときに不合格になるか。正常系だけで合格する false-green になっていないか |
| V3 | 3 | 読んで可 | コンテナの中の確認（`/tmp/` 以外への書き込み・DB の操作の語でない危ない語・外への送信）が、DB の操作と同じ呼び出しでも今までどおり出る |
| V4 | 1 | 読んで可 | `DANGER_OK=1` の付け替えが、docker・docker-compose・git・gh の先頭のときだけ起き、`wt-remove.sh` などは付け替えない。外で動くかの実機の確かめは R2 で受け入れ、マージ後に実測 |

## 計画変更記録
- 2026-12-11 fix-loop 3（台帳の F31・F32・ユーザーの判断でマージ前に直す）: `_django_sub` は結論を出す条件だけを書き、それ以外は変更前と同じく後ろを探す。`_PSQL_SHELL_RE` に `-o`・`--output` の値の `|` を足した。TC-19・TC-20・TC-FG11・TC-FG12（4-2 の範囲の中の直し。計画レビューはやり直さない）
- 2026-12-10 fix-loop 2（コードレビュー 1339 の F24・F27）: `_django_sub` は python 風の語が続く形で後ろを探す・DB の操作の語は psql のメタコマンド・`program` の語が無いときだけ除く（4-2 の範囲の中の直し。方式・範囲・受け入れ条件は変えないので計画レビューはやり直さない）。TC-17・TC-18・TC-FG9・TC-FG10 を足した
- 2026-12-10 implement: AC6 で直した既存のテストの行（向きは止まる・確認→通るだけ。DB 以外の危険な操作の見本に替えた行は、確かめの強さを保つため）
  - `test_pretooluse_container_guard.sh`: DB の操作の行 96 件を `ckd`（止まる・確認）→ `ckp`（通る）。A54 は秘密の語で確認（ASK）。H19 は通る。F1〜F28 の削除のファイルの中身を ORM の削除→ファイルの削除のコード（ホストの python の 4 行は送信のコードで確認・変更前から見張りの範囲外）。G1・G2・G12 の見本を flush→ファイルの削除のコード
  - `test_pretooluse_guard_matrix.sh`: 危険な操作の見本の flush・DROP DATABASE → ファイルの削除のコード・`docker volume prune -f`
  - `guard_must_stop_cases.txt`: 破壊的 SQL・ORM の削除の 8 行を外した。`test_guard_must_stop_cases.sh` 09b の注入をコンテナの書き込みの確認に替えた
  - `test_i200_guard_narrowing.sh` FG-01c・02e〜02g3・02m、`test_i444_guard_gaps.sh` 03a・03b: 通る
  - `i710_cases.py` d_flow: `DANGER_OK=1 docker compose down -v` → `DANGER_OK=1 docker volume prune -f`
  - fix-loop（CI の失敗）: `test_i463_guard_optspec.sh` 01a〜01d は観測を ORM の削除→送信のコード（ASK）に替えた・01f・02c・02d・03a・03b は通る・FG-02 は消した（psql の読み方の結果が止める・確認を変えなくなり、差を観測できないため）。`test_i454_guard_env_writes.sh` 07a・07b・07f は通る
  - `test_pretooluse_worktree_guard.sh`: DV1〜DV4・DV13・DV23 は通る（compose に固有の書き方）。DV10〜DV12・DV17〜DV19・DV-sh・DV-tok・NOREG・DO1 は、書き方の確かめを保つため `docker compose down -v` を `docker volume rm` に替えた（止まるのまま）
- 2026-12-10 plan-review（方式の変更の 3 回目・HIGHRISK）: Warning に合わせて R7（外のホスト・外のサービス）を受け入れとして足し、既存のテストの直す向きと記録の仕方を 4-5 に、#748 への同梱を後に回す項目の表に足した。範囲・受け入れ条件は変えないので計画レビューはやり直さない。セキュリティレビュー結果の節は design-security-review でやり直す
- 2026-12-10 plan-review（方式の変更の 2 回目・BLOCKER）: ホストで直接動く DB・Redis のコマンドも承認なしと 4-1 に書き、TC-16 を足した（Blocker）。TC-27 の期待値を終了コードで書き、付け替えを広げると落ちる TC-FG8 を足した。イシューの写しの解決方針・実装対象・含まないを新しい方式に合わせた。close で控えを消すコマンドを 4-4 に書いた（Warning）。計画レビューをやり直す
- 2026-12-10 plan-review（方式の変更の 1 回目・BLOCKER）: イシューの写しに方式の変更の確認メモ（ユーザーの言葉）と受け入れ条件を足した（Blocker 1）。文書の写しのテストを 4-5・6 に足した（Blocker 2）。独自の管理コマンドと `!` 形を AC4・AC5 に足した（Blocker 3）。DB のコンテナの判定のコマンド・`_DB_CODE_KINDS` の中身・R6 を足した（Warning）。TC-14 の期待値を 1 つに決めた（Warning）。計画レビューをやり直す
- 2026-12-10 方式の変更（ユーザーの判断）: 計画書の記載: [今いるワークツリーの開発の DB の操作だけ、直近の控えがあれば承認なし。primary・study・ほかのワークツリーは承認制。見張りが場所・接続先・控えを確かめる] → 採った方法: DB・Redis のデータの操作は、場所によらず承認なし。見張りは届き先を読まない。控えはイシューの初めに取り、close で消す（2〜8 を書き直した） — 理由: 届き先を読み解く方式で、直すたびに別の書き方の抜け道が見つかり、review-gate → fix-loop が上限の 5 回目に来た（F8・F9・F15・F17・F22・F24・F25）。ユーザーに相談し、2026-12-10 に「例外を作るのではない。基本的に承認なしにする方向にする。」「全部承認なし」、控えについて「保険のためにイシューの前にDBのバックアップを取っておくってのもありかもな。イシュークローズ時に削除すれば圧迫はしないと思う。」と回答を得た。方式・範囲・受け入れ条件を変えるので計画レビューを通り直す
- 2026-12-10 fix-loop（方式の見直し 2）: 計画書の記載: [Python のコードの ORM の `.delete()`・一括 `update()` も承認なし] → 採った方法: Python のコード（manage.py shell・python -c など）は承認なしの対象から外す（承認制のまま） — 理由: 呼び出し・import を数える方式で同じ型の抜け道が 3 周続いた（F7・F9・F17）。受け入れ条件を止める側に狭める変更で、ユーザーの「BPの観点でベストなやり方で進めて。」の委任の中で決め、close の報告で伝える。計画レビューのやり直し: 不要（狭める向き）
- 2026-12-10 fix-loop（方式の見直し）: 計画書の記載: [psql の SQL・dbshell・控えからの戻しも承認なし（中身を確かめる）] → 採った方法: 生の SQL を受ける入口（psql・dbshell・pg_restore・Python の文字列の SQL）は承認なしの対象から外す（承認制のまま）。承認なしは中身が決まっている操作（Django の管理コマンド・ORM・redis-cli FLUSH・dropdb・down -v）だけ — 理由: SQL の中身の確かめで同じ型の抜け道が 2 周続いた（F8・F9）。受け入れ条件を止める側に狭める変更で、grill-me の範囲（控えからの戻し）を狭める点はユーザーの「BPの観点でベストなやり方で進めて。」の委任の中で決め、close の報告で伝える。計画レビューのやり直し: 不要（狭める向き）
- 2026-12-10 fix-loop（F8・F9）: 計画書の記載: [`psql` の破壊的な SQL と流し込み・`pg_restore --clean`・Python の SQL も承認なしの対象] → 採った方法: 生の SQL は確かめられる入口（`psql`・`dbshell` の見える SQL・控え）だけを対象にし、外へ出る機能と動的な実行を含まないこと・控えは ON_ERROR_STOP 付きを求める。`pg_restore` と Python の文字列の SQL は対象から外す（承認制のまま） — 理由: コードレビューの止める指摘 F8 と、同じ型の F9（この PR で開く抜け道）。範囲を止める側に狭めるだけで、控えからの戻し（AC1）は残る。計画レビューのやり直し: 不要（受け入れ条件を狭める向き。grill-me の範囲のうち `pg_restore` と Python の文字列の SQL だけ承認制に残すことは close の報告でユーザーに伝える）
- 2026-12-10 fix-loop（close の後）: 計画書の記載: [接続先の指定はオプション・接続文字列の印で見る／Python の `.delete()` は DB の削除] → 採った方法: psql・pg_restore・dropdb・redis-cli は許すオプションの一覧 `_DEV_DB_CLI` だけでできた形に印、psql は見える SQL で `\` の命令なし（控えは pg_dump の形だけ）、`.delete()` は `<モデル>.objects` からつないだ式とその変数だけ。TC-34〜TC-36・TC-FG8〜FG11 を足した — 理由: 台帳の残り F3・F5・F7（AC3・AC4 の未達）をマージの前に塞ぐ（ユーザー「BPの観点でベストなやり方で進めて。」）。止める側に倒すだけなので計画レビューは通り直さない
- 2026-12-10 fix-loop: 計画書の記載: [4-1 (a) は `_code_findings` の理由に印／R5 の接続先の指定はオプションと外側の `-e` で見る] → 採った方法: Python のコードの理由は DB・Redis の頭の一覧 `_DEV_DB_CODE_KINDS` に当たるものだけに印。外側の docker が渡す中身と読み解いた後のコマンドが違う（包みの語・`--entrypoint`）ときは印なし。TC-32・TC-33・TC-FG6・TC-FG7 を足した — 理由: コードレビューの止める指摘 F1・F2（High・再現あり）。止める側に倒す直しだけ。計画レビューのやり直し: 不要（範囲・受け入れ条件を狭める向き）
- 2026-12-10 implement: 計画書の記載: [C7 は `.env` の `COMPOSE_PROJECT_NAME`・`COMPOSE_FILE` の行／4-5 の関数 `_strip_danger_ok`／4-4 の精密判定と安全網の 2 か所に同じ分岐] → 採った方法: C7 は既存の `_COMPOSE_ENV_KEY_RE`・`_i600_read` で `COMPOSE_` で始まるどのキーも止める（大きさの上限つきで読み、読めなければ止める）。関数は `_rewritable_danger_ok`（真偽を返す）と、2 か所の分岐をまとめた `_danger_gate` にした。接続先の指定は既存の `_opt_values` で読み（psql のまとめ書き `-wh` も読む）、`-e` の有無は `_docker_parts` が記録する。`_own_dev_db`・`_recent_backup` は 1 回の起動の中で使い回し、git を呼ぶ確かめを最後にした。TC-08 に (b)（同じ文の理由が印つき・印なしの両方から出る形）を足した — 理由: `/simplify` の点検（使い回し・簡潔さ・無駄な処理）。止める側に倒すか振る舞いを変えない整理だけ。計画レビューのやり直し: 不要（範囲・受け入れ条件を変えない）
- 2026-12-10 design-security-review: 計画書の記載: [C4 は名前が `study` でない・控えは大きさと時刻] → 採った方法: C4 を Compose のプロジェクトの名前の形で比べ、primary・ほかのワークツリーと同じ形も止める（D1）。控えに完了の行を求める（D2）。TC-10 (e)・TC-31 を足した — 理由: セキュリティ設計レビューの必須防御条件。止める側に倒すだけで、承認なしの範囲を広げない。計画レビューのやり直し: 不要（範囲を狭める向きの追記）
- 2026-12-10 plan-review: 計画書の記載: [R5 受け入れ（コンテナの中からの別ホスト接続）] → 採った方法: 接続先を指定する書き方を開発の DB の印から外して止める（4-1・TC-23） — 理由: 計画レビューの Warning（ほかのワークツリーのデータに及びうる受け入れにメモの根拠が無い）。止める側に倒すだけで、承認なしの範囲を広げない。AC2 の案内の文言を `<イシュー番号>_before` にそろえた（Info）。計画レビューのやり直し: 不要（findings への対応の追記だけ。範囲を狭める向き）

## レビュー結果
- [20261210_1230 判定: ✅ 完了](../../reviews/closed/I725_plan_review_20261210_1230.md)
- [20261210_1225 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I725_plan_review_20261210_1225.md)
- [20261210_1218 判定: 差し戻し（Blocker 3件）](../../reviews/closed/I725_plan_review_20261210_1218.md)
- [20261210_0251 判定: ✅ 完了](../../reviews/closed/I725_plan_review_20261210_0251.md)

## セキュリティレビュー結果

**実施日**: 2026-12-10（方式の変更の後にやり直した。前の方式の結果は git の履歴に残る）

アプリのコード（backend・frontend）の変更なし。変わるのは見張り（`scripts/claude/hooks/pretooluse_guard.py`）・流れの手順（スキル）・決まりの文書だけ。見張りは安全装置なので、承認を外す範囲（DB・Redis のデータの操作）と、外さない範囲が崩れないか、`DANGER_OK=1` の付け替えを、攻める側の目で確かめた。

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | 認証・認可（守る範囲） | DB の操作と同じ呼び出しに、DB 以外の危険な操作（`rm -rf`・force push・`git reset --hard`・`docker volume prune`・ファイルの削除のコード）を混ぜると、一緒に通る | D1: DB の操作の理由だけを危険な操作から外し、ほかの理由は呼び出しの中に 1 つでもあれば今までどおり止める（精密判定と安全網の両方・TC-09・TC-11） |
| Medium | 入力検証（読み違い） | `python -c '<コード>' manage.py flush` を管理コマンドと読むと、`-c` のコードが読まれず、ファイルの削除などが DB の操作として通る | D2: `_django_sub` は、python が動かすのが manage.py のときだけ管理コマンドと読む（TC-14・TC-FG7） |
| Low | セキュリティ設定ミス（確認の抜け） | DB の操作の語を危ない語から除くと、同じ呼び出しのほかの確認（書き込み・外への送信・秘密の語）まで消える | D3: 除くのは DB の操作の理由がある呼び出しの、DB の操作の 6 語だけ。書き込み・外への送信・ほかの危ない語は今までどおり確認（TC-12・TC-13・TC-15・TC-FG3） |
| Low | 機密情報 | 控え（DB の中身の写し）がワークツリーに残る | D4: `.gitignore` の `backup_*.sql` で git から外れる。close で消す（AC3）。見張りは控えを読まない |
| Low | セキュリティ設定ミス（付け替え） | `DANGER_OK=1` を外すと、承認の後の docker・git・gh が外で本当に動く。付け替えを広げると、`DANGER_OK` を自分で読むスクリプトの守りが消える | D5: 付け替えるのは最初の語が docker・docker-compose・git・gh のときだけ。承認の画面の文は理由を全部出す（TC-25〜TC-27・TC-FG8） |
| Low | 外部通信 | `psql -h <外>`・`redis-cli -h <外>`・コードの中の外のサービスへの `.delete()` で、外のデータに届く | R7 で受け入れ（外の DB・サービスがまだ無い）。HTTP の送信は今までどおり確認（TC-15） |
| なし | マルチテナント | アプリのデータの範囲は変わらない | — |
| なし | ファイル操作 | 見張りはファイルを読まない・書かない（前の方式の `.env`・控えの読み取りは消す） | — |
| なし | 依存ライブラリ | 追加・更新なし | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | Bash（見張り） | Claude（事故） | DB の操作に `rm -rf`・force push・`git reset --hard`・`docker volume prune` を混ぜる | 止まる | Yes: TC-09 | Yes: 手動 No.1 (c) | なし | Medium |
| 2 | Bash（見張り） | Claude（事故） | Python のコードで DB の削除とファイルの削除を一緒に流す | 止まる | Yes: TC-11 | No | なし | Medium |
| 3 | Bash（見張り） | Claude（事故） | `python -c '<コード>' manage.py flush` | コードが読まれ、DB 以外の理由で止まる | Yes: TC-14 | No | なし | Medium |
| 4 | Bash（見張り） | Claude（事故） | DB の操作のコンテナで `/tmp/` 以外に書く・外へ送る・秘密の語を出す | 確認になる | Yes: TC-12・TC-13・TC-15 | No | なし | Low |
| 5 | Bash（見張り） | Claude（事故） | primary・`study` の DB を消す | 承認なしで通る（ユーザーの判断・R1） | Yes: TC-07 | Yes: 手動 No.1 (b)・No.2（study の控え） | 控えの後のデータは戻せない（R1・R4） | Low |
| 6 | Bash（見張り） | 人の承認 | `DANGER_OK=1` 付きの守る側の操作を承認する | 承認の画面が出る・付け替えは docker・git・gh の前置きだけ | Yes: TC-25〜TC-27 | No（マージ後の実測・#748） | 承認の後に外で動くかはマージ後に実測（R2） | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 2件 | 3件 |
| Low     | 4件 | 3件 |

### 残余リスク処遇
- 設計レビュー・シナリオの Medium（D1〜D3・シナリオ 1〜3）: 実装と TC-09・TC-11・TC-14 で対処済み。レビューの F24・F27 も直した。残りの F31・F32（guard の Medium）もユーザーの判断でマージ前に直した（fix-loop 3）。その後の F35・F36（Medium・事故では書かない形）は敵対的レビューの上限を使い切ったので #748 に最優先で同梱
- R7（外のホスト・外のサービス）・R1（ローカルの DB を消す）: 受け入れ（ユーザーの判断・外のデータがまだ無い）
- R2（承認の後に外で動くか）: マージ後に #748 で実測
