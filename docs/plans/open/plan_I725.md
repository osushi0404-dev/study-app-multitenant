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
- [ ] AC1: 承認なしで流せる場合。今いるワークツリー（`<primary>/.claude/worktrees/<名前>/`・`<名前>` は `study` でない）の作業フォルダで流す、そのワークツリーの開発の DB・Redis を消す・書き換える操作が対象（`docker compose exec|run` の中の `flush`・`sqlflush`・`reset_db`・`seed_e2e --flush`・`migrate <app> <移動先>`・`loaddata`・`dbshell`／`psql` の破壊的 SQL と流し込み・`pg_restore --clean`・`dropdb`・Python の `.delete()`／一括 `update()`／`bulk_update()`・`redis-cli FLUSHALL`／`FLUSHDB`、と `docker compose down -v`・`docker compose rm -v`）。ワークツリーの直下に直近 60 分以内の控え（`backup_*.sql`・`backup_partial_*.sql` を除く・空でない普通のファイル）があれば、見張りは止めず、承認も求めない
- [ ] AC2: 控えが無いとき。AC1 の操作で、控えが無い・60 分より古い・`backup_partial_*.sql` しか無いときは、見張りが止める。止めたときの文に「`bash scripts/claude/db-backup.sh <イシュー番号>_before`」を出す（人の承認ではない）
- [ ] AC3: 承認なしにならない場合（今までどおり止める／`DANGER_OK=1` で確認）。次のどれか 1 つでもあれば、承認なしにしない
  - 場所の情報（`CLAUDE_PROJECT_DIR`・フックの入力の `cwd`）が無い・2 つが違う
  - primary の作業フォルダで流す
  - `study` の作業フォルダで流す
  - ほかの DB に届く形で流す。`-p`／`--project-name`・`-f`／`--file`・`--project-directory`・`--env-file`・`cd`・docker の `--context`／`-c`／`-H`／`--host`。環境変数の `COMPOSE_PROJECT_NAME`・`COMPOSE_FILE`・`DOCKER_HOST`・`DOCKER_CONTEXT`。`.env` の `COMPOSE_PROJECT_NAME`・`COMPOSE_FILE` の行。compose のファイルの最上位の `name:`
  - ホストで直接動く DB の操作（`psql -h …`・`dropdb`・`docker volume rm` など）
  - 開発の DB の操作でない危険な操作が、同じ呼び出しに入っている（`rm -rf`・`git reset --hard`・force push など）
- [ ] AC4: 守る側の承認の後に外で動く。`DANGER_OK=1` を前に付けた docker・docker-compose・git・gh の危険な操作は、承認の画面を出す。そのとき、実行するコマンドを `DANGER_OK=1` を外した形に付け替える（`updatedInput`）。人は「はい」を押すだけで、docker・git・gh はサンドボックスの外で動く。それ以外のコマンド（`DANGER_OK=1 bash scripts/claude/wt-remove.sh …` など、`DANGER_OK` を自分で読むもの）は付け替えない
- [ ] AC5: 決まりと仕組みがそろう。`CLAUDE.md`・`docs/runbooks/danger-ops.md`・`docs/runbooks/workflow.md`・`.claude/skills/implement/SKILL.md`・`docs/runbooks/worktree.md`・`docs/plans/templates/plan_template.md` が、AC1〜AC4 と同じ決まりを書く
  - 独自の管理コマンドの扱いも書く。今いるワークツリーの開発の DB では承認なしの側とする。見張りは見分けないので、控えは決まりとして先に取る
- [ ] AC6: 今の守りを弱めない。既存の見張りのテストは、すべて今までどおり合格する
  - 対象: `test_pretooluse_guard_matrix.sh`・`test_guard_must_stop_cases.sh`・`test_guard_bash_oracle.sh`・`test_guard_bash_oracle_2.sh`・`test_i710_guard_allowlist.sh`・`test_pretooluse_container_guard.sh` ほか CI の Harness Tests
  - `study`・primary の DB の操作の扱いは変わらない

## 3. 影響範囲
- Backend: なし
- Frontend: なし
- DB: なし（決まりと見張りだけ。データには触れない）
- Config/Infra: `scripts/claude/hooks/pretooluse_guard.py`（見張り）。`.claude/settings.json` は変えない（9 に記録）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 見張りの危険な操作の判定に「開発の DB の操作」の印を足す。呼び出しの中の危険な操作がすべてこの印付きで、場所の条件がすべてそろったときだけ、通す。控えがあれば通し、無ければ控えを案内して止める。条件を読めないときは、今の判定に落ちる（止める側）。
- `DANGER_OK=1` の承認では、先頭のコマンドが docker・docker-compose・git・gh なら、実行するコマンドを前置きを外した形に付け替える。外に出す一覧（`.claude/settings.json`）は変えない。
- 決まりの文書を、上の 2 つと同じ形に書き直す。

### 4-1. 見張り: 開発の DB の操作の印（`_cmd_danger`）
何を達成するか: どの危険な操作が「そのワークツリーの開発の DB・Redis だけに効く」ものかを見分ける。
- `_cmd_danger(c)` の中で、次の理由に、開発の DB の印を付ける（`c["devdata"]` に理由を足し、`_analyze` が `res["devdata"]` に集める）。
  - (a) コンテナの中の操作（`c["ctr"]` かつ `c["compose"]`）から出た DB の理由（`_django_sub` の `flush`・`sqlflush`・`reset_db`・`loaddata`・`migrate` の巻き戻し・`seed_e2e --flush`・`dbshell`、`psql`・`dropdb`・`pg_restore --clean`）、Redis の理由（`redis-cli` の `FLUSHALL`／`FLUSHDB`）、`_code_findings` の理由
  - (a) から除くもの（R5）: 接続先を指定する書き方。`psql`・`dbshell`・`pg_restore`・`dropdb` の `-h`／`--host`／`-p`／`--port`、`--dbname`／`-d` の値が接続文字列（`postgres://`・`host=` を含む）、`redis-cli` の `-h`／`-p`／`-u`、外側の `docker compose exec|run` の `-e`／`--env`／`--env-file`。これらは印を付けず、今までどおり止める
  - (b) ホストの `docker compose down -v`・`docker compose rm -v`（`dp["compose"]` が真のもの。`docker volume rm`・`docker system prune --volumes` は付けない）
- 安全網（`_safety_net`）は `_analyze` を呼び直すので、同じ印が付く。`_NET_KEYS` に `devdata` を足し、安全網の結果にも集める。

### 4-2. 見張り: 今いるワークツリーの開発の DB かの判定（新しい関数 `_own_dev_db(pcmd)`）
何を達成するか: 承認なしにしてよい場所かを、AC3 の条件で決める。読めない・例外は偽（止める側）。
- 返す値: 真偽（真のときだけ承認なしの候補）。理由は返さない。
- 条件（すべて真で真）:
  - C1: 環境変数 `CLAUDE_PROJECT_DIR` があり、その実体のパスを `P` とする
  - C2: フックの入力の `cwd` があり、実体のパスが `P` と同じ
  - C3: `_trusted_repos()` の最初の組の最上位を primary とする。`P` が primary でなく、`<primary>/.claude/worktrees/<名前>` に等しく、`P` が `_trusted_repos()` のどれかの最上位
  - C4: `<名前>` が `study` でない（定数 `_PROTECTED_WORKTREES = ("study",)`）。比べるのは Compose がプロジェクトの名前にする形（小文字にし、`[a-z0-9_-]` 以外を消したもの・関数 `_compose_name`）。さらに、この形が primary の名前の形・ほかのワークツリー（`_trusted_repos()` のすべての最上位の名前）の形のどれとも同じでないこと（同じ名前の形は、同じ Compose のプロジェクト＝同じ DB を指すため・セキュリティレビュー D1）
  - C5: 呼び出しの中の docker・docker-compose のコマンドが、すべて compose の形。docker 自体の大域のオプション（`--context`・`-c`・`-H`・`--host`・`--config`）が無い。compose の大域のオプションの `-p`・`--project-name`・`-f`・`--file`・`--project-directory`・`--env-file` も無い。どの単純コマンドにも `cd` の先（`c["cd"]`）が無い
  - C6: 見張りの環境変数に、`COMPOSE_PROJECT_NAME`・`COMPOSE_FILE`・`DOCKER_HOST`・`DOCKER_CONTEXT` が無い
  - C7: `P/.env` に、`COMPOSE_PROJECT_NAME`・`COMPOSE_FILE` で始まる行が無い。キーの名前だけを見て、値は読まない・出さない。`.env` が無いのは可
  - C8: `P` の compose のファイル（`compose.yaml`・`compose.yml`・`docker-compose.yaml`・`docker-compose.yml` と、それぞれの `.override` の形）の最上位に、`name:` の行が無い
- 定数はファイルの先頭近くにまとめる（`_DEV_DB_BACKUP_MAX_AGE = 3600`・`_PROTECTED_WORKTREES`・環境変数と compose のファイルの名前の一覧）。

### 4-3. 見張り: 控えの確かめ（新しい関数 `_recent_backup(P)`）
何を達成するか: 消す前に戻せる控えがあることを、仕組みで確かめる（設計確認メモ 3）。
- `P` の直下だけを見る。`backup_*.sql` に当たり、`backup_partial_` で始まらず、リンクでない普通のファイルで、大きさが 0 でなく、更新時刻が今から 3600 秒以内で、末尾の 4096 バイトに `db-backup.sh` が確かめる完了の行 `-- PostgreSQL database dump complete` があるものが 1 つでもあれば真。読めないときは偽（セキュリティレビュー D2）。

### 4-4. 見張り: `main` の流れ
何を達成するか: 4-1〜4-3 を、今の止める／確認の前に差し込む。
- 精密判定: `reasons = _danger_reasons(pcmd)` が空でないとき、次の 2 つがそろえば承認なしの候補にする。
  - `reasons` の理由がすべて `an["devdata"]` に入っている（`_danger_reasons` の文字の判定〔force push・未コミットの変更の取り消し〕から来た理由は、印が無いので候補から外れる）
  - `_own_dev_db(pcmd)` が真

  候補のとき、`_recent_backup(P)` が真なら危険な操作の止めを飛ばし、下の判定（外への送信・コンテナの中の確認・安全網など）へ進む。偽なら止める。文は「開発の DB の操作です。先に `bash scripts/claude/db-backup.sh <イシュー番号>_before` で控えを取ってから流し直してください（直近 60 分以内の控えが要ります・I725）」。候補でなければ、今までどおり（`DANGER_OK=1` なら確認・無ければ止める）。
- 安全網: `net["danger"]` も同じ扱いにする。理由がすべて `net["devdata"]` に入り、`_own_dev_db` が真で、控えがあれば飛ばす。
- 候補で通すときに、もとのコマンドに `DANGER_OK=1` が付いていた場合は、4-5 と同じく前置きを外した形に付け替える（外で動かすため）。

### 4-5. 見張り: `DANGER_OK=1` の付け替え
何を達成するか: 守る側の操作を、承認の画面の「はい」だけで外で動かす（設計確認メモ 4）。
- 新しい関数 `_strip_danger_ok(raw, pcmd)`: `danger_ok` が真で、`_REWRITE` がまだ無く、`pcmd` を読み解いた最初の単純コマンドの先頭が `docker`・`docker-compose`・`git`・`gh` のとき、`pcmd` を返す（それ以外は `None`）。`main` の危険な操作の `_ask`（`pretooluse_guard.py:4249`・`pretooluse_guard.py:4285` の 2 か所）の直前で `_REWRITE` に入れる。`_ask` が `updatedInput` を付ける（`pretooluse_guard.py:731-732`）。
- 前置きの代入は、最初の単純コマンドにだけ効く。後ろのコマンド（`&&` の先など）は、もとから `DANGER_OK` を受け取らない。だから外しても、ほかのコマンドの振る舞いは変わらない。`wt-remove.sh` のように `DANGER_OK` を自分で読むスクリプトは、先頭が `bash` なので付け替えない。

### 4-6. 決まりの文書
何を達成するか: AC5。決まりと仕組みを同じにする。
- `CLAUDE.md:45`: 「4) 危険操作は承認制。ただし、今いるワークツリーの開発の DB・Redis の操作は、直近の控えがあれば承認なし（見張りが確かめる）。primary・勉強用の環境・ほかのワークツリーの DB・git・ファイルの削除は承認制（条件と手順は docs/runbooks/danger-ops.md）」の形に書き直す（短く保つ）。
- `docs/runbooks/danger-ops.md`:
  - 冒頭の「3 つがそろったときだけ」の前に、新しい節「開発の DB の操作（承認なし・I725）」を置く。対象の操作（AC1）・場所の条件（AC3）・控えの条件（AC2）・独自の管理コマンドの扱い（AC5）・計画書の Danger Ops 欄の書き方（控えのファイル名と流すコマンドを書き、承認の手順は書かない）を書く
  - 冒頭の 3 条件は「守る側の操作」に当てはめると書き直す
  - 「見張りの扱い」の (B) に「今いるワークツリーの開発の DB の操作は、控えがあれば通す（I725）」を足す
  - 「`DANGER_OK=1` を付けても人の承認」に、docker・git・gh の付け替え（AC4）を足す
- `docs/runbooks/workflow.md:44`: 止めて聞く条件 2 の「危険操作」に「今いるワークツリーの開発の DB の操作を除く（I725）」を足す。
- `.claude/skills/implement/SKILL.md:20`: 「Danger Ops（守る側の操作）は、ユーザーの承認と `DANGER_OK=1` が必須。今いるワークツリーの開発の DB の操作は、控えを取ってから承認なしで流す（docs/runbooks/danger-ops.md）」に書き直す。`danger-approved` のラベルは、ほかに使っている場所が無いので消す。
- `docs/runbooks/worktree.md:95`・`docs/runbooks/worktree.md:119`・`docs/runbooks/worktree.md:136`: `DANGER_OK=1 docker compose -p <名前> down -v` は、承認の画面で人が「はい」を押すと外で動く、と書き足す（人が `!` で打たない）。
- `docs/plans/templates/plan_template.md:65`: Danger Ops の行に「今いるワークツリーの開発の DB の操作は、控えのファイル名と流すコマンドだけを書く（承認なし・I725）」を足す。

### 4-7. テスト
何を達成するか: AC1〜AC4 と AC6 を決定論で固定する。
- 新しい `scripts/claude/tests/test_i725_dev_db_ops.sh` と、本体の `scripts/claude/tests/i725_cases.py`（`i710_cases.py` と同じ形）。
  - 一時フォルダに、小さなリポジトリ（primary）を作る。`git worktree add` で `<primary>/.claude/worktrees/app-x` と `<primary>/.claude/worktrees/study` を作る
  - 見張りを、`CLAUDE_PROJECT_DIR` とフックの入力の `cwd` を変えて別のプロセスで呼ぶ。本物のリポジトリには何も書かない
  - 控えは一時のファイルで作る。更新時刻は `os.utime` で変える
- TC は自動テスト文書の TC-01〜TC-31（失敗の注入 FG1〜FG5 を含む）。

## 5. 実装手順（ステップ）
1. 4-1〜4-4（開発の DB の印・場所の判定・控えの確かめ・`main` の流れ）を足し、4-7 の TC-01〜TC-24・TC-31 を書いて合格させる → TC-01〜TC-24・TC-31
2. 4-5（`DANGER_OK=1` の付け替え）を足し、TC-25〜TC-28 を合格させる（ステップ 1 の後。`main` の同じ箇所を触るため）→ TC-25〜TC-28
3. 失敗の注入（FG1〜FG5）をテストに入れ、見張りの写しを壊すと不合格になることを確かめる（ステップ 1・2 の後）→ TC-FG1〜TC-FG5
4. 既存の見張りのテスト（AC6）を流す（ステップ 1〜3 の後）→ TC-29・TC-30
5. 4-6（決まりの文書）を直す（ステップ 1〜4 と並行してよい）。`.claude/skills/implement/SKILL.md` の Edit は承認の画面が出る（サンドボックスの書き込み禁止の場所で、Edit ツールは承認が要る）→ レビューで照合
6. 手動テスト No.1・No.2（本物のワークツリーの配置での判定）を test-gate で行う（ステップ 1〜4 の後）

## 6. テスト計画
### 自動
- 見張りの判定: `scripts/claude/tests/test_i725_dev_db_ops.sh`（新規・TC-01〜TC-28・FG1〜FG5）。決定論ゲートに置き、CI の Harness Tests でも流れる。
- 既存の見張りのテスト（AC6）: `danger-ops.md`「見張りを直したら、コミットの前に 4 種類のテストを流す」の 5 本（`test_guard_bash_oracle.sh`・`test_guard_bash_oracle_2.sh`・`test_pretooluse_guard_matrix.sh`・`test_guard_corpus_diff.sh`・`test_guard_must_stop_cases.sh`）と `test_i710_guard_allowlist.sh`・`test_pretooluse_container_guard.sh`。
  - `test_guard_corpus_diff.sh` は手元の作業記録を使う。手元で流す（このイシューは止める・確認を減らす向きなので、新しく止まる・確認になる数は増えない見込み）
  - ほかは決定論ゲートにも置く
- テストのレベル: 見張りを別のプロセスで呼ぶ結合のテスト。差し替え（monkeypatch）は使わない。場所は、環境変数とフックの入力・一時のリポジトリで与える。本番の設計（フックの入力の `cwd`・`CLAUDE_PROJECT_DIR`）をそのまま使う。
### 手動
- No.1（Claude）: 本物のワークツリーの配置（`/mnt/c/...` の drvfs・実体のパス）で、この見張り（ブランチの版）を直接呼ぶ。控えの無い／有る場合の判定を確かめる。
- No.2（Claude）: 同じ呼び方で、場所を本物の `study` にしたときに止まることを確かめる。
- マージ後の実測（このセッションの見張りは develop から分かれた時点の写しで、ブランチの見張りは効かない）は、9 の「後に回す項目」。

## 7. ロールバック
- このブランチの PR を revert する（見張り・文書・テストだけ。データとリポジトリの設定には触れない）。マージ後に不具合が出たときも、develop で revert の PR を出す。見張りは、develop から分かれた時点の写しで動く（`reviewed-hook.sh`）。だから revert がマージされれば、次に分かれるブランチから戻る。

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 場所の条件の読み違いで、`study`・primary・ほかのワークツリーの DB を承認なしで消す | 許す形にする（条件がすべてそろったときだけ通す。読めない・例外は偽）。C1〜C8 の 1 つずつに止まる TC（TC-11〜TC-22）と、条件を外すと不合格になる FG を付ける | 回避 |
| R2: `ask` と `updatedInput` を合わせた形で、承認の後に外で動くか（付け替えた後のコマンドで外に出すかが決まるか）は、このブランチでは観測できない（見張りは分かれた時点の写しで動く） | 付け替えの出力は TC-25〜TC-28 で固定する。外で動くかは、I599 のスパイク（`plan_I599.md:28`）と、`test-session.sh` の承認で同じ形を使っていることを根拠にする。マージ後の最初の守る側の操作で実測する（9 の後に回す項目）。外で動かなかったときは、設計確認メモ 4 のとおり「人が `!` で打つ」形に戻す。中で動く側に崩れるだけで、データは消えない | 受け入れ（根拠: 設計確認メモ 4） |
| R3: 独自の管理コマンド（見張りが見分けない）では、控えを仕組みで確かめられない | 決まりに「先に控えを取る」と書く（AC5）。対象は今いるワークツリーの開発の DB だけで、作り直せる | 受け入れ（根拠: 設計確認メモ 1。データは作り直せる開発の DB） |
| R4: 控えが 60 分以内でも、その後に入ったデータは戻せない | 開発の DB は作り直せるデータで、ユーザーが 60 分を確定済み | 受け入れ（根拠: 設計確認メモ 3） |
| R5: `docker compose run`・`exec` の中の操作で、別のホストの DB に接続する（`psql -h other-host`・`-e DATABASE_URL=…` などで接続先を上書き）と、そのワークツリーの DB 以外に効く | 4-1 で、接続先を指定する書き方を開発の DB の印から外す（`psql`・`dbshell`・`pg_restore`・`dropdb`・`redis-cli` の `-h`／`--host`／`-p`／`--port`／`-U` 以外の接続先の指定〔`--dbname` に接続文字列〕・`-u` の URL、`docker compose exec|run` の `-e`／`--env`／`--env-file`）。印が無いので今までどおり止まる（TC-23 に足す）。Python のコードの中で接続先を作る書き方は、普通の作業で使わない意図的な回避なので一覧に回す（`danger-ops.md`「見張りに判定を足すときの決まり」3） | 回避 |
| R6: 既存のテストが、手元の控えのファイルで結果が変わる | 新しい判定は `CLAUDE_PROJECT_DIR` と `cwd` の両方が要る。既存のテストは `CLAUDE_PROJECT_DIR` を外すので、変わらない（調査結果 6）。TC-29 で確かめる | 回避 |
| R7: 控えのファイル（DB の中身の写し）がワークツリーに増える | 今の決まり（マージの後に消す・`.gitignore` の `backup_*.sql`）のまま。close に消す手順が無い件は一覧 `docs/reviews/backlog/I597.md` F2 にある（9 で残すと決めた） | 受け入れ（根拠: 設計確認メモ 3。git から外れ、作業ツリーの外に出ない） |

## 9. 確定事項と自律判断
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
| マージ後の実測: (1) 今いるワークツリーで控えを取った後、`docker compose exec -T backend python manage.py flush --noinput` 相当の開発の DB の操作が承認なしで通る (2) 控えが無いと止まる (3) `DANGER_OK=1 docker compose -p <名前> …` で承認の画面が出て、「はい」の後に外で動く（R2） | #748 | 見張りは develop から分かれた時点の写しで動くので、このブランチでは観測できない |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | primary・`study`・ほかのワークツリーの DB に届く書き方（`-p`・`-f`・`--project-directory`・`--env-file`・`cd`・`--context`・`-H`・環境変数・`.env`・`name:`・場所の情報の欠け）が、控えがあっても承認なしで通らない。TC-11〜TC-22 が本物の見張りを別のプロセスで呼んで確かめているか |
| V2 | 2 | 読んで可 | TC-FG1〜TC-FG5 が、見張りの写しの条件（控えの時間・`study` の除外・`-p` の確かめ・開発の DB の印・付け替え）を外したときに不合格になるか。正常系だけで合格する false-green になっていないか |
| V3 | 3 | 読んで可 | 開発の DB の操作と、ほかの危険な操作（`rm -rf`・`git reset --hard`・force push・`docker volume rm`・ホストの `psql`）が同じ呼び出しに混ざったとき、承認なしにならない（TC-08・TC-23・TC-24）。安全網の経路でも同じか |
| V4 | 1 | 読んで可 | `DANGER_OK=1` の付け替えが、docker・docker-compose・git・gh の先頭のときだけ起き、`wt-remove.sh` などは付け替えない（TC-25〜TC-28）。外で動くかの実機の確かめは R2 で受け入れ、マージ後に実測 |

## 計画変更記録
- 2026-12-10 fix-loop（方式の見直し 2）: 計画書の記載: [Python のコードの ORM の `.delete()`・一括 `update()` も承認なし] → 採った方法: Python のコード（manage.py shell・python -c など）は承認なしの対象から外す（承認制のまま） — 理由: 呼び出し・import を数える方式で同じ型の抜け道が 3 周続いた（F7・F9・F17）。受け入れ条件を止める側に狭める変更で、ユーザーの「BPの観点でベストなやり方で進めて。」の委任の中で決め、close の報告で伝える。計画レビューのやり直し: 不要（狭める向き）
- 2026-12-10 fix-loop（方式の見直し）: 計画書の記載: [psql の SQL・dbshell・控えからの戻しも承認なし（中身を確かめる）] → 採った方法: 生の SQL を受ける入口（psql・dbshell・pg_restore・Python の文字列の SQL）は承認なしの対象から外す（承認制のまま）。承認なしは中身が決まっている操作（Django の管理コマンド・ORM・redis-cli FLUSH・dropdb・down -v）だけ — 理由: SQL の中身の確かめで同じ型の抜け道が 2 周続いた（F8・F9）。受け入れ条件を止める側に狭める変更で、grill-me の範囲（控えからの戻し）を狭める点はユーザーの「BPの観点でベストなやり方で進めて。」の委任の中で決め、close の報告で伝える。計画レビューのやり直し: 不要（狭める向き）
- 2026-12-10 fix-loop（F8・F9）: 計画書の記載: [`psql` の破壊的な SQL と流し込み・`pg_restore --clean`・Python の SQL も承認なしの対象] → 採った方法: 生の SQL は確かめられる入口（`psql`・`dbshell` の見える SQL・控え）だけを対象にし、外へ出る機能と動的な実行を含まないこと・控えは ON_ERROR_STOP 付きを求める。`pg_restore` と Python の文字列の SQL は対象から外す（承認制のまま） — 理由: コードレビューの止める指摘 F8 と、同じ型の F9（この PR で開く抜け道）。範囲を止める側に狭めるだけで、控えからの戻し（AC1）は残る。計画レビューのやり直し: 不要（受け入れ条件を狭める向き。grill-me の範囲のうち `pg_restore` と Python の文字列の SQL だけ承認制に残すことは close の報告でユーザーに伝える）
- 2026-12-10 fix-loop（close の後）: 計画書の記載: [接続先の指定はオプション・接続文字列の印で見る／Python の `.delete()` は DB の削除] → 採った方法: psql・pg_restore・dropdb・redis-cli は許すオプションの一覧 `_DEV_DB_CLI` だけでできた形に印、psql は見える SQL で `\` の命令なし（控えは pg_dump の形だけ）、`.delete()` は `<モデル>.objects` からつないだ式とその変数だけ。TC-34〜TC-36・TC-FG8〜FG11 を足した — 理由: 台帳の残り F3・F5・F7（AC3・AC4 の未達）をマージの前に塞ぐ（ユーザー「BPの観点でベストなやり方で進めて。」）。止める側に倒すだけなので計画レビューは通り直さない
- 2026-12-10 fix-loop: 計画書の記載: [4-1 (a) は `_code_findings` の理由に印／R5 の接続先の指定はオプションと外側の `-e` で見る] → 採った方法: Python のコードの理由は DB・Redis の頭の一覧 `_DEV_DB_CODE_KINDS` に当たるものだけに印。外側の docker が渡す中身と読み解いた後のコマンドが違う（包みの語・`--entrypoint`）ときは印なし。TC-32・TC-33・TC-FG6・TC-FG7 を足した — 理由: コードレビューの止める指摘 F1・F2（High・再現あり）。止める側に倒す直しだけ。計画レビューのやり直し: 不要（範囲・受け入れ条件を狭める向き）
- 2026-12-10 implement: 計画書の記載: [C7 は `.env` の `COMPOSE_PROJECT_NAME`・`COMPOSE_FILE` の行／4-5 の関数 `_strip_danger_ok`／4-4 の精密判定と安全網の 2 か所に同じ分岐] → 採った方法: C7 は既存の `_COMPOSE_ENV_KEY_RE`・`_i600_read` で `COMPOSE_` で始まるどのキーも止める（大きさの上限つきで読み、読めなければ止める）。関数は `_rewritable_danger_ok`（真偽を返す）と、2 か所の分岐をまとめた `_danger_gate` にした。接続先の指定は既存の `_opt_values` で読み（psql のまとめ書き `-wh` も読む）、`-e` の有無は `_docker_parts` が記録する。`_own_dev_db`・`_recent_backup` は 1 回の起動の中で使い回し、git を呼ぶ確かめを最後にした。TC-08 に (b)（同じ文の理由が印つき・印なしの両方から出る形）を足した — 理由: `/simplify` の点検（使い回し・簡潔さ・無駄な処理）。止める側に倒すか振る舞いを変えない整理だけ。計画レビューのやり直し: 不要（範囲・受け入れ条件を変えない）
- 2026-12-10 design-security-review: 計画書の記載: [C4 は名前が `study` でない・控えは大きさと時刻] → 採った方法: C4 を Compose のプロジェクトの名前の形で比べ、primary・ほかのワークツリーと同じ形も止める（D1）。控えに完了の行を求める（D2）。TC-10 (e)・TC-31 を足した — 理由: セキュリティ設計レビューの必須防御条件。止める側に倒すだけで、承認なしの範囲を広げない。計画レビューのやり直し: 不要（範囲を狭める向きの追記）
- 2026-12-10 plan-review: 計画書の記載: [R5 受け入れ（コンテナの中からの別ホスト接続）] → 採った方法: 接続先を指定する書き方を開発の DB の印から外して止める（4-1・TC-23） — 理由: 計画レビューの Warning（ほかのワークツリーのデータに及びうる受け入れにメモの根拠が無い）。止める側に倒すだけで、承認なしの範囲を広げない。AC2 の案内の文言を `<イシュー番号>_before` にそろえた（Info）。計画レビューのやり直し: 不要（findings への対応の追記だけ。範囲を狭める向き）

## レビュー結果
- [20261210_0251 判定: ✅ 完了](../../reviews/I725_plan_review_20261210_0251.md)

## セキュリティレビュー結果

**実施日**: 2026-12-10

アプリのコード（backend・frontend）の変更なし。変わるのは見張り（`scripts/claude/hooks/pretooluse_guard.py`）と決まりの文書だけ。見張りは安全装置なので、新しい判定（承認なしにする条件）と `DANGER_OK=1` の付け替えを、攻める側の目で確かめた。

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | 認証・認可（守る範囲の見分け） | Compose は、フォルダの名前を小文字にし、使えない文字を消してプロジェクトの名前にする。`.claude/worktrees/Study`・`study.` のような名前のワークツリーは `study` と同じプロジェクト（同じ volume＝勉強の記録）を指す。primary の名前の形と同じ名前のワークツリーは、primary の DB を指す。`/mnt/c` は大文字と小文字を区別しない | D1: C4 は Compose の名前の形（`_compose_name`）で比べる。`study`・primary の名前の形・ほかのワークツリーの名前の形と同じなら、承認なしにしない（TC-31） |
| Low | 入力検証（控えの確かめ） | 中身の無いダミーのファイル（`touch backup_x.sql` など）でも「控えあり」になり、戻せる控えが無いまま消す | D2: 控えの末尾に `-- PostgreSQL database dump complete`（`db-backup.sh` が確かめる完了の行）を求める（TC-10 (e)）。見張りの文は `db-backup.sh` を案内し、手で作る形を案内しない |
| Low | 機密情報 | 見張りがワークツリーの `.env` を読む（フックはサンドボックスの外で動く） | D3: `COMPOSE_PROJECT_NAME`・`COMPOSE_FILE` で始まる行があるかだけを見る。値は変数に残さず、止めたときの文・例外の文に出さない（TC-20 で値が出ないことを確かめる）。例外は型名だけ（今の `_fail_safe` のまま） |
| Low | セキュリティ設定ミス（付け替え） | `DANGER_OK=1` を外すと、承認の後の docker・git・gh が外で本当に動く（今は中で失敗していた）。承認の画面の文が分かりにくいと、人が中身を見ずに「はい」を押す | D4: 承認の画面の文は、今の「DANGER_OK=1 付きの危険操作です。内容を確認して承認してください: <理由>」のまま、理由を全部出す。付け替えるのは前置きだけで、ほかの文字は変えない（TC-25・TC-26 で一致を確かめる） |
| Low | OWASP（読み違いによる回避） | 開発の DB の操作の中に、ほかの危険な操作を入れる（`docker compose exec backend sh -c "rm -rf /app; python manage.py flush"`・コンテナの中の `git push --force`） | D5: 開発の DB の印は、DB・Redis の理由と `down -v`・`rm -v` にだけ付ける。コンテナの中でも `rm -rf`・git の理由には付けない。呼び出しの理由が 1 つでも印なしなら、今までどおり（TC-08・TC-24） |
| なし | マルチテナント | アプリのデータの範囲は変わらない | — |
| なし | ファイル操作 | 見張りが読むのはワークツリーの直下の `backup_*.sql` の大きさ・時刻・末尾と、`.env`・compose のファイルだけ。書かない | — |
| なし | 外部通信 | 見張りは通信しない | — |
| なし | 依存ライブラリ | 追加・更新なし | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | Bash（見張り） | Claude（事故） | `study` の作業フォルダで `docker compose down -v` を流す | 承認なしにならない | Yes: TC-11 | Yes: 手動 No.2（本物の `study` の場所） | なし | Medium |
| 2 | Bash（見張り） | Claude（事故） | 名前の形が `study`・primary と同じワークツリーで消す | 承認なしにならない | Yes: TC-31 | No | なし | Medium |
| 3 | Bash（見張り） | Claude（事故） | `-p`・`-f`・`--project-directory`・`--env-file`・`cd`・`--context`・環境変数・`.env`・`name:` でほかの DB を指す | 承認なしにならない | Yes: TC-13〜TC-21 | No | `include:`・`extends:` の別ファイルは今の見張り（I600）が止める | Medium |
| 4 | Bash（見張り） | Claude（事故） | コンテナの中から接続先を指定してほかの DB を消す（`psql -h`・接続文字列・`-e DATABASE_URL`） | 承認なしにならない | Yes: TC-23 (e)〜(h) | No | Python のコードの中で接続先を作る形は意図的な回避（一覧へ） | Low |
| 5 | Bash（見張り） | Claude（事故） | 控えを取らずに・ダミーの控えで消す | 止めて `db-backup.sh` を案内する | Yes: TC-09・TC-10 | Yes: 手動 No.1 | 60 分以内の控えの後のデータは戻せない（R4） | Low |
| 6 | Bash（見張り） | Claude（事故） | 開発の DB の操作に、ほかの危険な操作を混ぜる | 承認なしにならない | Yes: TC-08・TC-24 | No | なし | Low |
| 7 | Bash（見張り） | 人の承認 | `DANGER_OK=1` 付きの守る側の操作を承認する | 承認の画面が出る・付け替えは前置きだけ | Yes: TC-25〜TC-28 | No（マージ後の実測・9 の後に回す項目） | 承認の後に外で動くかはマージ後に実測（R2） | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 1件 | 3件 |
| Low     | 4件 | 4件 |

### 残余リスク処遇
（retro 段階で決定する）
