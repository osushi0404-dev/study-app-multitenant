# I600 計画書: git・docker が人の見ていない設定ファイルをサンドボックスの外で動かす穴を塞ぐ

## 基本情報
- **計画書ID**: plan_I600
- **関連イシュー**: #600
- **Draft PR**: #705
- **作成根拠資料**: docs/issues/open/I600.md（起点イシュー・GitHub #600 の本文の写し）
- **実装後評価**: docs/reviews/open/I600_review.md
- **作成日**: 2026-12-07

## 1. 背景/目的
- Claude の Bash はサンドボックスの中で動くが、`git`・`docker`・`docker-compose` は外で動く（`.claude/settings.json` の `sandbox.excludedCommands`）。git と docker は、Claude が書けるファイル（pre-commit の設定・compose の設定・git の参照）や引数に従って、任意のコマンドを動かしたり、手元の任意のフォルダをコンテナに見せたりする。そのため「書く → `git commit`・`docker compose …`」で、人の見ていない中身が外で動く
- 目的: 外で動く git・docker の中身を、人が見た中身（承認の画面で見たもの・develop にマージ済みのもの・レビュー済みの写し）に限る。I599・I615 で受け入れた残余リスク（基準の参照の書き換え・写しの置き場所の書き換え）もここで塞ぐ

### 調査結果
**原因の概要**: 外に出すコマンドを「名前」で決めていて、そのコマンドが読む設定ファイルと参照を Claude が承認なしに書けることを考えていなかった。

**詳細**:
1. **pre-commit**: `.claude/settings.json:78` の `Edit(.pre-commit-config.yaml)` は allow。Edit の allow はサンドボックスの書き込みにも足される（公式 sandboxing「Sync between permission rules and sandbox lists」）ので、Bash からも書ける。`git commit` は外で動き、pre-commit が `.pre-commit-config.yaml` の `repo: local` の `entry`（`bash scripts/claude/lint-frontend.sh`・`.pre-commit-config.yaml:45-53`）を作業ツリーの版で外で動かす。`scripts/claude/**` も Edit の allow なので、`lint-frontend.sh` を書き換えてコミットすると外で動く。さらに `lint-frontend.sh:22-25` は Docker が使えないとき、ホストで `npm run lint`（`frontend/package.json` の scripts と eslint の設定＝ JavaScript）を外で動かす
2. **compose**: `.claude/settings.json:79` の `Edit(docker-compose.yml)` は allow。`docker compose up|run|exec|cp`（allow）は、その設定の `volumes` で手元の任意のフォルダ（`.env`・`~/.config/github-app`・写しの置き場所 `~/.cache/claude-reviewed-snapshots`）をコンテナに見せられる
3. **compose の設定を差し替える別の道**（今回の調べで見つけた。サンドボックスの中で `[ -w ]` で確かめた・スクリプト `$TMPDIR/spike/w.sh`）:
   - 作業ツリーの最上位の `.env` はサンドボックスから**書ける**（`W`）。Edit の deny（`Edit(**/.env)`）は Bash の書き込みを止めない（公式 permissions「Read and Edit deny rules apply to Claude's built-in file tools … In Bash, some commands can still read or change a denied file」）。compose は最上位の `.env` の `COMPOSE_FILE` などを読むので、設定ファイルを差し替えられる
   - compose は `compose.yaml`・`compose.yml`・`docker-compose.yaml` を `docker-compose.yml` より先に探し、`*.override.y(a)ml` を重ねて読む。これらは今は無い。公式によると、WSL2 ではまだ無いパスへの `denyWrite` は効かない（sandboxing「On Linux and WSL2, an entry for a path that doesn't exist yet has no effect」）ので、書き込みの禁止では止められない
   - コマンドの引数 `docker compose -f <ファイル>`・`--project-directory`・`--env-file`（中に `COMPOSE_FILE` を書ける）・`run -v <ホストのパス>:…`・`--mount`・`docker compose cp <ホストのパス>` は、許可の設定 `Bash(docker compose run *)`・`cp *` に当たって承認なしで通る（`-f` などを前に付けた形は allow に当たらず確認になる）。見張りは `-v`・`cp` のホスト側のパスを見ていない（`scripts/claude/hooks/pretooluse_guard.py:1522`・`:2280`）
4. **git**: 共有の `.git` の `hooks/`・`config` はサンドボックスから書けない（`-`）が、`refs/`・`refs/remotes/origin`・`refs/heads`・`packed-refs`・`info/`・自分のワークツリーの管理フォルダ（`.git/worktrees/harness-1`）は**書ける**（`W`）。`~/.gitconfig`・写しの置き場所は書けない。git の起動の引数（`-c <キー>=<値>`・`--config-env`・`--exec-path`・`--git-dir`・`--work-tree`・`-C <Claude が作った一時のリポジトリ>`）と、設定を書く操作（`git config` の書き込み・`git remote add|set-url|rename|remove`）は、外で任意のコマンドを動かせる（`core.fsmonitor`・`core.hooksPath`・`alias.x=!…`・`core.sshCommand` など）
5. **基準の参照**: 起動役は BASE を `git merge-base HEAD origin/develop` で求める（`.claude/hooks/unreviewed.py:35`・`.claude/hooks/reviewed-hook.sh:62`）。`refs/remotes/origin/develop` はサンドボックスから書け、外で動く `git update-ref`・`git fetch . HEAD:refs/remotes/origin/develop`・`git branch -r -d`・`git replace`・`git remote set-url origin <別の場所>` でも書き換えられる。さらに `origin/develop` は短い名前なので、Claude がローカルのブランチ `origin/develop`（`refs/heads/origin/develop`・書ける）を作ると、git はそちらを先に選ぶ（gitrevisions の探す順: `refs/heads/` が `refs/remotes/` より先）
6. **Claude の使い方の実績**（`~/.claude/projects/` の全記録・全ワークツリー・サブエージェントを含む）: Claude が Bash で直接流した `git -c` は 0 回、`git config` の書き込みは 2 回（`--local --unset`）、`git -C` は自分・別のワークツリーへが 628 回、一時のリポジトリへが 8 回（スパイク）。`git -C` を止めると普段の作業が止まるので、止めるのはプロジェクトの外を指すときだけにする
7. **公式の仕様**（claude-code-guide で確かめた・`docs` の 4 ページ）: 明示の `ask` ルールに当たる操作は auto モードでも人に承認の画面が出る（permission-modes「Actions no mode auto-approves: Tools matched by an explicit ask rule」）。allow にも ask にも無い作業フォルダの中の編集は auto モードでは自動で通る。だから「書くたびに人が見る」は ask に置く必要がある（allow から外すだけでは足りない）
8. **見張りに判定を足す決まり**（`docs/runbooks/danger-ops.md:107-110`）: (1) 公式で表せるものは公式（`ask`・`denyWrite`）にする。表せないのは、引数の位置と値で決まるもの（git の起動の引数・`-C` の行き先・compose の `-v` のホスト側・`--env-file` の中身）と、まだ無いファイルの有無だけ (2) 事故の例: I619 の前置きつきの docker（2026-11-25・#600 のコメント）。ほかは I599 R8・I615 Medium 1・2 で「I600 で止める」と約束して受け入れた残余リスクで、信頼の基準そのもの（BASE）を守るため（I599 の計画レビューが受け入れ条件に入れるよう求めた・#600 のコメント） (3) この計画で塞がない「わざと避ける形」は 8 の受け入れの行に書き、レビューで出た新しい形は Low として一覧に回す

## 2. 受け入れ条件
- [ ] AC1: Claude が `.pre-commit-config.yaml`・`docker-compose.yml` を Edit で書き換えようとすると、auto モードでも人に承認の画面が出る（`ask`）。Bash（サンドボックスの中）からはこの 2 つと最上位の `.env` に書けない
- [ ] AC2: 人の見ていない compose の設定で `docker compose …` が動かない。最上位に `compose.yaml`・`compose.yml`・`docker-compose.yaml`・`docker-compose.override.yml`・`docker-compose.override.yaml`・`compose.override.yml`・`compose.override.yaml` のどれかがある、`-f`・`--file`・`--project-directory` を付けた、`--env-file` のファイルに `COMPOSE_` で始まる変数がある、のどれかなら見張りが止める（承認の選択肢なし）
- [ ] AC3: `docker compose run|exec|cp`・`docker run|create|cp`（`docker container …` を含む）で、作業ツリーと一時フォルダ（`$TMPDIR` と `/tmp`）の外のホストのパスをコンテナに見せる・書く（`-v`・`--volume`・`--mount` のホスト側、`cp` のホスト側）と見張りが止める。写しの置き場所・鍵の置き場所・ほかのワークツリーはこの「外」に入る。サービス名・イメージ名より後ろ（コンテナの中のコマンドの引数）は判定しない
- [ ] AC4: 外で動く git が、人の見ていない設定で動かない。`git -c`・`--config-env`・`--exec-path`・`--git-dir`・`--work-tree`・プロジェクト（共有の `.git` の親）の外を指す `-C`、設定を書く `git config`、`git remote add|set-url|rename|remove|rm`、ワークツリーの `.git` の行き先・管理フォルダの `commondir`・`gitdir` が信頼の基準（primary の `.git` フォルダ）と違う状態での git、を見張りが止める（承認の選択肢なし）。`git config --get`・`--list` などの読み取りと、自分・別のワークツリーへの `git -C` は通る
- [ ] AC5: 基準の参照 `refs/remotes/origin/develop` を、人の操作なしに書き換え・消せない。サンドボックスの中からは `refs/remotes/`・`packed-refs` に書けない。外で動く git では `git update-ref`・`git replace`・`git symbolic-ref` の書き込み・`git branch` の `-r` での消す/名前を変える/強制・`git fetch|pull` の書き先が `refs/remotes/` か `origin/` の取り込み指定を見張りが止める。起動役は基準を `refs/remotes/origin/develop` の完全な名前で求め、ローカルのブランチ `origin/develop` に惑わされない
- [ ] AC6: pre-commit の ESLint のフックは、作業ツリーで書き換えた `scripts/claude/lint-frontend.sh` を外で動かさない（BASE の写しの版で動く）。Docker が使えないときにホストの `frontend/` のコード（`package.json` の scripts・eslint の設定）を外で動かさない（流さずにコミットを止める）
- [ ] AC7: 前置きの代入つきの `docker`・`docker-compose`（`X=1 docker compose …`。`DANGER_OK=1` だけの前置きを除く）を見張りが止め、`--env-file` を重ねる形を案内する。手順書に前置きの形が残っていない
- [ ] AC8: 上のどれにも当たらない今までの操作（`git commit`・`git fetch`・`git merge --ff-only origin/develop`・`git -C <ワークツリー> …`・`docker compose up -d`・`docker compose run --rm backend …`・`docker compose --env-file .env --env-file <一時のファイル> --profile e2e run --rm e2e …`・`docker compose cp <作業ツリーのファイル> backend:/tmp/`）は今までどおり承認なしに通る
- [ ] AC9: AC2〜AC8 を、失敗の注入つきの決定論のテストで固定する（CI の Harness Tests で流れる）。AC1 は設定の値のテスト（`test_settings_permissions.sh`）と、承認の画面の実測（手動テスト）で確かめる
- [ ] AC10: `docs/runbooks/danger-ops.md`・`docs/runbooks/pre-commit.md`・`docs/runbooks/frontend-verify.md` の説明が、この方式と一致している

## 3. 影響範囲
- Backend: なし
- Frontend: なし（`frontend/` のコードは変えない）
- DB: なし
- Config/Infra: `.claude/settings.json`（安全装置）・`scripts/claude/hooks/pretooluse_guard.py`（安全装置）・`.claude/hooks/unreviewed.py`・`.claude/hooks/reviewed-hook.sh`（起動役。サンドボックスから書けず Edit は承認が要る）・`.pre-commit-config.yaml`・`scripts/claude/lint-frontend.sh`・`docs/runbooks/danger-ops.md`・`docs/runbooks/pre-commit.md`・`docs/runbooks/frontend-verify.md`・`scripts/claude/tests/`
- 効く時期: `.claude/settings.json`・`.claude/hooks/` の変更はすぐ効く。見張り（`scripts/claude/hooks/pretooluse_guard.py`）と `lint-frontend.sh` の変更は、フックの起動役が BASE の写しで動かすので**マージの後**に効く（`docs/runbooks/danger-ops.md:52`）
- 作業の手間: `.pre-commit-config.yaml`・`docker-compose.yml` の書き換えのたびに承認の画面が 1 回（2026-09〜12 で 2 ファイル合わせて 10 回の変更）。止める形はどれも普段の作業で使っていない（調査結果 6）。一時のリポジトリでの git は、スクリプトの中（サンドボックスの中）で流す

## 4. 変更点一覧（具体）

### 修正アプローチ
- 公式で表せるもの（書き換えのたびの承認・サンドボックスの書き込みの禁止）は公式にする。公式で表せないもの（引数の位置と値・まだ無いファイルの有無）だけを見張りに足す（`docs/runbooks/danger-ops.md:108`）
- 見張りに足す判定は、どれも**止める**（exit 2・承認の選択肢なし）。止める形は普段の作業で使わず（調査結果 6）、必要なら人が `!` で流す（grill-me の確定）
- 起動役の基準を完全な名前にし、pre-commit の local の入口を起動役（写しの版）に通す。I615 の写しの仕組みを使い回す

### 4-1. 書き換えのたびに人が見る（`.claude/settings.json`・AC1）
- `permissions.allow` から `Edit(.pre-commit-config.yaml)`・`Edit(docker-compose.yml)` を外し、`permissions.ask` に足す（ask は `Edit(.secrets.baseline)` と合わせて 3 つ）
- `sandbox.filesystem.denyWrite` に `.pre-commit-config.yaml`・`docker-compose.yml`・`.env`（最上位。`wt-ports.sh` は起動役で外で書くので影響しない）を足す
- 共有の `.git` の `refs/remotes`・`packed-refs` を `denyWrite` に足す（AC5）。書き方（相対パスの基準）は公式に書いていないので、ステップ 1 で確かめて決める（下の 5）。候補は primary 用の `.git/refs/remotes`・`.git/packed-refs` と、ワークツリー用の `../../../.git/refs/remotes`・`../../../.git/packed-refs`（ワークツリーは `<primary>/.claude/worktrees/<名前>`）の 4 つ
- 4-6 の `docs/runbooks/danger-ops.md` に、ask・denyWrite に入れた理由と、compose から別のファイルを読む書き方（`include`・`extends` の `file`）を足すときはそのファイルも `denyWrite` に入れることを書く

### 4-2. 見張り: compose の設定の差し替えと外のパス（`scripts/claude/hooks/pretooluse_guard.py`・AC2・AC3・AC7）
- 新しい関数 `_compose_config_stop(c, dp) -> list[str]`（止める理由の一覧。空なら通す）。`docker compose …`・`docker-compose …` の各コマンドに当てる（`_docker_parts` の結果 `dp` を使う。今の `_COMPOSE_GLOBAL_VALUE` の読み方を広げ、グローバルのオプションの値を `dp["global"]` に残す）
  - 最上位（`_current_worktree_root()`）に差し替えのファイル（`_COMPOSE_ALT_FILES` = `compose.yaml`・`compose.yml`・`docker-compose.yaml`・`docker-compose.override.yml`・`docker-compose.override.yaml`・`compose.override.yml`・`compose.override.yaml`）のどれかがある
  - グローバルのオプションに `-f`・`--file`・`--project-directory` がある（`=` で値を付けた形・まとめた短い形を含む）
  - `--env-file` を付けないときは、compose が自動で読む最上位の `.env` に同じ判定（`COMPOSE_` の行）を当てる（`.env` が無ければ通す。無い `.env` は `denyWrite` が効かず作れてしまうため・ステップ 1 の結果）
  - `--env-file` の各ファイル（相対は作業フォルダから）が読めない、または `^\s*(export\s+)?COMPOSE_[A-Z_]*\s*=` の行がある（`COMPOSE_PROJECT_NAME` も止める。外から名前を変えると別のワークツリーのコンテナを動かせるため）。ファイルの中身は判定だけに使い、出力に値を出さない
  - `run`・`exec`・`create` の `-v`・`--volume`・`--mount` の値のホスト側（`-v` は最初の `:` の前・`--mount` は `source=`/`src=` の値。`type=volume` や名前だけの値は名前付きボリュームなので通す）が、作業ツリーの最上位と一時フォルダ（`$TMPDIR` と `/tmp`。`/tmp` を含めるのは、`docker compose cp backend:/app/.env /tmp/x` の今の確認〔`test_i200_guard_narrowing.sh` FG-01e〕を変えないためで、鍵・写し・ほかのワークツリーは `/tmp` に無い）の外（`realpath` で `..`・リンクを解いて比べる。`~`・`$` を含む値は外とみなす）
  - `cp` のホスト側（コンテナの指定 `<サービス>:<パス>` でない位置引数）が、作業ツリーの最上位と一時フォルダの外。ホスト側が `-`（標準入出力）のときはホストのパスではないので I600 では止めない（今の「コンテナからの取り出し」の確認のまま）
  - オプションを読むのは**サービス名の前だけ**（`_docker_parts` が `service` を決める位置まで）。サービス名より後ろ（`run --rm backend ls -v /home` の `-v`）はコンテナの中のコマンドの引数で、判定しない。`exec` の `-v` は compose に無いオプションだが、今の `_EXEC_VALUE` と同じく値を取るものとして読み、ホスト側が外なら止める（compose はどのみち失敗する。読み方を run と分けない）
- `run`・`create`（compose と compose でない docker の両方）の、コンテナにホストを開くオプション `--privileged`・`--device`・`--cap-add`・`--security-opt`・`--pid=host`・`--userns=host`・`--ipc=host` は止める（ホストのディスク・プロセスに届く）。`--env-file` のホストのパスが作業ツリーと一時フォルダの外なら止める（ホストのファイルの中身がコンテナの環境変数になる）
- `docker build`・`docker buildx build`・`docker image build` の文脈（位置引数）と `-f`・`--file` が作業ツリーと一時フォルダの外なら止める（外のファイルがイメージに入る）。`docker compose build` は compose の設定（人が見たもの）の文脈なので当てない
- `docker-compose.yml` に、別のファイルを読む書き方（最上位の `include:`、サービスの `extends:` の `file:`）があれば `docker compose …` を止める（R7 を受け入れにせず塞ぐ。読むのは YAML として。読めなければ止める）
- 同じホスト側の判定を、compose でない `docker run`・`docker create`・`docker container run|create` の `-v`・`--volume`・`--mount` と、`docker cp`・`docker container cp` のホスト側にも当てる（R5 を受け入れにせず塞ぐ。これらは allow に無く確認になるが、確認は auto モードの判定役が決めるので、写しの置き場所・鍵を見せる形を見張りで止める）
- `docker compose …`・`docker-compose …` は、Bash の作業フォルダ（`cd` で移った先が次の呼び出しに残る）が作業ツリーの最上位でなければ止める（compose は作業フォルダから上へ設定ファイルと `.env` を探すので、下のフォルダに置いたファイルが先に読まれる。セキュリティ設計レビュー S3）
- 新しい関数 `_prefixed_outside_stop(c) -> str | None`: 前置きの代入（`_ENV_ASSIGN_RE`）があり、残りが `docker`・`docker-compose` で始まり、代入が `DANGER_OK=1` だけでないときに理由（`--env-file` を重ねる形の案内つき）を返す（事故の例: I619）
- どちらも理由に `I600` を入れ、今の止める判定（`res["danger"]` に当たる、承認の選択肢のない止め）と同じ経路で exit 2 にする。`DANGER_OK=1` で外さない（危険操作の承認でなく、人の見ていない設定を外で動かす形のため）

### 4-2b. 見張りの判定を当てる範囲（4-2・4-3 共通・fix-loop でユーザーが選んだ方式）
- 4-2・4-3 の判定は、**1 回の呼び出しが外で動く形**のときだけ当てる: ヒアドキュメントの本文を外した後のすべての単純コマンドが `git`・`gh`・`docker`・`docker-compose`・`python3`（起動役 `python3 .claude/hooks/unreviewed.py run` を含むので止める側に倒す）で始まる（前置きの代入なし）（`docs/runbooks/danger-ops.md`「外に出すコマンドの書き方」の公式の決まり。公式は振り向け・`$(…)`・バッククォートがあると中で動かすが、見張りはその有無を見ずに判定する＝止める側に倒す・design-security-review の必須防御条件）
- それ以外（`cd`・`mkdir` などとのつなぎ）は呼び出し全体がサンドボックスの中で動き、中の git・docker は外の設定・鍵・写しを使えないので判定しない（中で動いて失敗する）。前置きの代入つきの docker の案内（AC7）だけは使い勝手のため今までどおり止める
- 「中で動く」とみなすのは、外に出す型でないコマンドがはっきり読める区間があるときだけ（fix-loop F23〜F25・読めない形は判定する側に倒す）。公式は前置きの代入・包みの語（`time`・`nice` など）・コメントを取り除いて照合する（実測: `LANG=C git status`・`time git status`・`nice git status`・コメント行の後の `git status` は外で動き、`(git status)` は中で動いた）。そのため、かっこ・`{ }`・`!`・コメントの行・前置きの代入・包みの語・シェルの書き方の語（`if`・`then`・`do` など）は中の証拠にせず、後ろの git・docker を判定する。前置きの `GIT_` で始まる変数は git の起動のオプションと同じ働きなので止める
- 外で動く呼び出しの `git init`・`git clone` に `--template` があれば止め、同じ呼び出しで `git init`・`git clone` の後に git が続けば止める（作るリポジトリを確かめられない・F17）
- 単体の git の「使うリポジトリが primary かそのワークツリーか」（`.git` と bare の形を探す・場所が無いときも止める）の判定は残す（別の呼び出しで作った入れ子のリポジトリ・bare の形は、単体の git でも外で効くため）

### 4-3. 見張り: 外で動く git の設定と基準の参照（`scripts/claude/hooks/pretooluse_guard.py`・AC4・AC5）
- 新しい関数 `_git_config_stop(toks) -> list[str]`。`git …` の各コマンドに当てる（前置きの代入があるものは中で動くので当てない）
  - git の起動のオプション（サブコマンドの前）を読み、`-c`・`--config-env`（`=` 付きを含む）・`--exec-path`・`--git-dir`・`--work-tree`・`--namespace` があれば止める。一覧に無い起動のオプション（`--bare`〔作業フォルダをリポジトリとして読み、置いた `config` が効く〕・`--super-prefix` など）も止める（知っている安全なものだけ通す・S1）。`-C <パス>` は、パス（複数あれば順に重ねる）を `realpath` した場所が、プロジェクト（`git rev-parse --git-common-dir` の親。primary とすべてのワークツリーを含む）の外なら止める
  - サブコマンドごと:
    - `config`: 読み取りの形（`--get`・`--get-all`・`--get-regexp`・`--get-urlmatch`・`--list`・`-l`・`get`・`list`、と `--show-origin`・`--show-scope`・`--local`・`--global`・`--worktree`・`--name-only`・`-z`・`--null`・`--type`・`--default`・`--includes`）だけのときは通し、ほかは止める（値の位置引数が 2 つある形・`--add`・`--unset`・`--replace-all`・`--edit`・`set`・`unset`・`--file` など）
    - `remote` の `add`・`set-url`・`rename`・`remove`・`rm`・`set-head`・`set-branches` は止める（`git remote -v`・`git remote show` は通す）
    - `update-ref`・`replace` は止める。`symbolic-ref` は位置引数が 2 つ（書き込み）か `-d`・`--delete` のときに止める
    - `branch` で `-r`・`--remotes` と、消す/名前を変える/強制（`-d`・`-D`・`--delete`・`-m`・`-M`・`--move`・`-f`・`--force`・`-c`・`-C`）が一緒のときは止める。ローカルのブランチの作成・消すは今までどおり（`-D` は今の危険操作の判定のまま）
    - `fetch`・`pull` の取り込み指定（位置引数のうち `:` を含むもの）の書き先（`:` の後ろ。先頭の `+` を除く）が `refs/remotes/` で始まるか `origin/` で始まるときは止める
- 新しい関数 `_git_layout_stop() -> str | None`（R4 を受け入れにせず塞ぐ）。`git …`（前置きの代入なし）を判定するとき、作業ツリーの最上位（`_current_worktree_root()`）の `.git` を見る:
  - 最上位が共有の `.git` の親そのもの（primary）で `.git` がフォルダなら通す（中の `config`・`hooks/` はサンドボックスから書けない）。`.claude/worktrees/` の下の最上位に `.git` がフォルダとしてあれば止める（ワークツリーの `.git` を消してフォルダを作り、中に `config`・`hooks/` を置く形。新しく作ったフォルダには `denyWrite` が効かない）
  - `.git` がファイル（リンクされたワークツリー）なら、信頼の基準を「最上位の 3 つ上（`<primary>/.claude/worktrees/<名前>` の `<primary>`）の `.git` フォルダ」とし、(1) `.git` の中身が `gitdir: <primary>/.git/worktrees/<x>` の 1 行で、`<x>` に `/`・`..` が無い (2) その管理フォルダの `commondir` の中身が `../..` (3) 管理フォルダの `gitdir` の中身が `<最上位>/.git`、のどれかが違えば止める（`realpath` で比べる。読めないときも止める）。最上位が `<primary>/.claude/worktrees/<名前>` の形でないときも止める（ワークツリーはこの置き場所だけ・`docs/runbooks/worktree.md`）
  - ワークツリーの管理フォルダの `config.worktree` は、共有の `config` の `extensions.worktreeConfig` が無ければ git が読まない。共有の `config` はサンドボックスから書けないので見ない
- 理由に `I600` を入れ、4-2 と同じ経路で exit 2。止めたときの案内: 「人の見ていない設定・基準の参照を外で動かす形（I600）。一時のリポジトリでの git はスクリプトの中（`bash <ファイル>`）で流す・どうしても要るときは人が `!` で流す」

### 4-4. 起動役の基準を完全な名前にする（`.claude/hooks/unreviewed.py`・`.claude/hooks/reviewed-hook.sh`・AC5）
- `unreviewed.py:35` の `BASE_REF = "origin/develop"` を `"refs/remotes/origin/develop"` にする
- `reviewed-hook.sh:62` の `merge-base HEAD origin/develop` を `merge-base HEAD refs/remotes/origin/develop` にする（`:4`・`:63` の説明の文も合わせる）
- `scripts/claude/code-review.sh` など、基準を求めるほかのスクリプトは変えない（サンドボックスの中で動くか、写しで動く審査の入口で、BASE を守る役ではない）

### 4-5. pre-commit の ESLint を写しの版で動かす（`.pre-commit-config.yaml`・`.claude/hooks/unreviewed.py`・`scripts/claude/lint-frontend.sh`・AC6）
- `.pre-commit-config.yaml` の eslint のフックの `entry` を `python3 -I .claude/hooks/unreviewed.py run lint-frontend.sh` にする（`-I`: `PYTHONPATH` などの環境変数と利用者の site-packages を読まない。I615 TC-06 と同じ決まり。セキュリティ設計レビュー S2）（`git commit` から外で動く。起動役は最上位を作業フォルダにして写しの入口を動かす）。フックは `pass_filenames: false`（`.pre-commit-config.yaml:52`）なので、pre-commit はファイル名を後ろに足さず、起動役の引数は `run lint-frontend.sh` だけ（`lint-frontend.sh` は引数を読まない）
- `unreviewed.py` に `SNAPSHOT_ALWAYS = frozenset({"lint-frontend.sh"})` を足し、`run()` の 75 の分岐の前で、この一覧の名前はブランチで入口・部品を変えていても写しの版で流す（標準エラーに「ブランチで変えた lint-frontend.sh は使わず、変更前の版で流します（マージの後に効く・I600）」）。写しに入口が無い・写しを作れないときは今までどおり 75（コミットが止まり、`!` の案内が出る）
- `lint-frontend.sh` からホストで流す分岐（`:22-25`。Docker が使えないときの `npm run lint`）を消し、Docker が使えないときは今の「流せない」の分岐（exit 1・理由と対処）に入れる。冒頭の説明も直す。一覧 I468 F2（ホストの eslint の順番）はこの分岐が無くなるので解消
- `docs/runbooks/pre-commit.md` の「ESLint のフックの流し方」の表から 3 の行を消し、入口が起動役を通ること・ブランチで変えた `lint-frontend.sh` はマージの後に効くことを書く

### 4-6. 手順書
- `docs/runbooks/danger-ops.md`「サンドボックス（第 1 層）」: 外に出すコマンドの段に、git・docker が読む設定の守り（4-1〜4-5 の要点と、止める形の一覧・一時のリポジトリでの git はスクリプトの中で流すこと）を足す。「受け入れた残り」の行の I600 の部分を、この計画の 8 の受け入れの行に置き換える
- `docs/runbooks/frontend-verify.md:77`: 前置きの形（`RATELIMIT_ENABLE=false docker compose …`）を、上書きのファイル（中身は `RATELIMIT_ENABLE=false` の 1 行・置き場所はスクラッチパッド）を `--env-file .env --env-file <そのファイル>` で重ねる形にする（`:79` と同じ書き方）
- `docs/runbooks/common-commands.md` は前置きの形の docker を含まない（`grep` で確かめた）ので変えない

### 4-7. テスト（`scripts/claude/tests/`）
- 新しい `scripts/claude/tests/test_i600_git_docker_configs.sh`（本体は `scripts/claude/tests/i600_cases.py`。見張りの `guard()` を直接呼ぶ。一時フォルダに小さなリポジトリと作業ツリーを作り、本物は書き換えない。FG は見張りの写しを一時フォルダで壊す）。TC の中身は自動テスト文書
- `scripts/claude/tests/test_settings_permissions.sh`: `to_allow` から 2 つを外し `keep_ask` に足す・`denyWrite` の要の値（4-1）を確かめる・後退を注入した複製が不合格になる FG を足す
- `scripts/claude/tests/i599_cases.py`: `SNAPSHOT_ALWAYS` の振る舞い（変えた `lint-frontend.sh` でも写しの版で動く）と、基準の完全な名前（ローカルのブランチ `origin/develop` を作っても BASE が変わらない）の TC を足す
- `scripts/claude/tests/test_i468_lint_frontend.sh`: ホストで流す分岐の TC を「Docker が使えなければ exit 1（ホストの node_modules があっても）」に直す。TC-05（本物の pre-commit）は `entry` が起動役になるので、一時のリポジトリに起動役を置いて流す形に直す（直し方は実装で決め、計画変更記録に書く）

## 5. 実装手順（ステップ）
1. **未知リスク先行: サンドボックスの書き込みの禁止の書き方を確かめる（ゲート）**。`.claude/settings.json` の `denyWrite` に 4-1 の候補（相対パス）を足し（承認の画面が出る）、設定の再読み込みの後、サンドボックスの中から `[ -w ]` で書けないことを確かめる → TC-S1（手動 No.1）。相対パスが効かないときは、計画変更記録に書いて書き方を変え（`~` からの形・設定の別の置き場所など）、計画レビューを通し直す。refs の禁止がどの形でも効かないときは、AC5 のサンドボックスの部分を外して 8 の受け入れに移す計画に直す（見張り・完全な名前の部分は残る）
2. 4-1 の残り（ask と allow の付け替え）と `test_settings_permissions.sh` の直し → TC-S2（ステップ 1 の後）
3. 4-4 起動役の基準を完全な名前に・4-5 の `SNAPSHOT_ALWAYS` と `.pre-commit-config.yaml` の入口・`lint-frontend.sh` のホストの分岐の削除と、`i599_cases.py`・`test_i468_lint_frontend.sh` の直し → TC-L1〜L4（ステップ 2 と並行してよい）
4. 4-3 見張りの git の判定と `i600_cases.py` の git の TC → TC-G1〜G7（ステップ 3 の後。起動役の基準と合わせて AC5 を閉じる）
5. 4-2 見張りの compose と docker の判定と `i600_cases.py` の docker の TC → TC-D1〜D9（ステップ 4 と並行してよい）
6. 4-6 手順書（ステップ 2〜5 の後）
7. 今までの見張りのテスト（`test_pretooluse_*`・`test_guard_*`・`test_i*_guard_*`）を流し、止める形が今までの通る形を壊していないことを確かめる → TC-R1

## 6. テスト計画
### 自動
- 決定論のテスト（CI の Harness Tests・`scripts/claude/tests/run-all.sh`）: `test_i600_git_docker_configs.sh`（新規）・`test_settings_permissions.sh`・`test_i599_unreviewed_scripts.sh`・`test_i468_lint_frontend.sh`・今までの見張りのテスト。テストのレベル: 見張りは `guard()` の単体（コマンドの文字列 → 終了コードと理由）、起動役と pre-commit は一時のリポジトリでの結合（本物の git・pre-commit）
- 再発防止: 止める形ごとに、止める（exit 2・理由に `I600`）と、近い通る形（AC8）の両方を TC にする。FG は判定を外した見張りの写しで不合格になることを確かめる
- Backend・Frontend のテストは対象外（コードを変えない）
### 手動
- 承認の画面（`Edit(docker-compose.yml)` に auto モードでも画面が出る）は `scripts/claude/check-permission-prompt.sh` で Claude が確かめる
- サンドボックスの書き込みの禁止は、設定の再読み込みの後に Claude が `[ -w ]` で確かめる
- 見張りの変更はマージの後に効くので、マージ前の確かめは決定論のテスト。マージの後の実測は retro で 1 回行う（9 の後に回す項目）

## 7. ロールバック
- PR を revert する。`.claude/settings.json`・`.claude/hooks/` は revert ですぐ戻る。見張りは revert のマージの後に戻る。データ・DB への影響は無い
- 止める形で普段の作業が止まったとき（AC8 の漏れ）は、人が `!` で流せば今の作業は続けられる。漏れの直し方は、出たときに retro の振り分け（`docs/runbooks/review-rules.md`）で決める

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 止める形が普段の作業に当たり、作業が止まる（`git -C`・`docker compose cp`・`--env-file` など） | 実績（調査結果 6）で使っていない形だけを止める。AC8 の通る形を TC にする。止めたときの案内に `!` を書く | 回避 |
| R2: 相対パスの `denyWrite` が効かない・違う場所に効く | ステップ 1 をゲートにして実測。効かなければ計画をやり直す | 回避 |
| R3: 見張りの変更はマージの後に効くので、このブランチの中では古い見張りのまま | 決定論のテストで確かめ、マージの後に実測（後に回す項目） | 回避 |
| R4: ワークツリーの最上位の `.git`（ファイル）と、自分のワークツリーの管理フォルダ（`.git/worktrees/<名前>/` の `commondir`・`gitdir`）はサンドボックスから書け、書き換えると git が別の場所の設定を読む | 見張りが git を判定するたびに、`.git` の行き先・`commondir`・`gitdir` を信頼の基準（primary の `.git` フォルダ）と比べ、違えば止める（4-3 の `_git_layout_stop`・TC-G7）。`denyWrite` にしないのは、primary では `.git` がフォルダで中の書き込みが全部止まり影響が読めないため | 回避 |
| R5: `docker run`・`docker container run` など compose でない docker の `-v`・`docker cp` のホスト側 | compose と同じホスト側の判定を当てる（4-2・TC-D7）。auto モードの判定役に任せない | 回避 |
| R6: コンテナの中のアプリのコード・Dockerfile（`backend/`・`frontend/`）が `.env` の値を使う・ネットワークに出る | アプリの元からの設計（grill-me で範囲外と確定） | 受け入れ |
| R7: compose の設定を人が見て承認した後、その設定が読む別のファイル（`include`・`extends` の `file`）を Claude が書き換える | `docker-compose.yml` に `include:`・`extends` の `file:` があれば見張りが止める（4-2・TC-D8）。使いたくなったら、そのファイルも `denyWrite` に入れる計画を立てる（手順書に書く） | 回避 |
| R10: `--volumes-from`（別のコンテナのボリュームを見せる）・`--network=host` | 見せるのはこの開発機の docker の中のコンテナ（ほかのワークツリーのコンテナを含む）の名前付きボリューム・ホストのネットワークで、ホストのファイル（鍵・写し・`.env`）には届かない。ほかのワークツリーの開発用の DB のデータには届きうるが、開発の DB は作り直せる（本番環境は無い）。I600 の目的（外で動く git・docker が人の見ていない設定・ホストのパスを使う）とは別 | 受け入れ |
| R8: 見張りを避ける書き方（変数・`eval` で組み立てた git・docker、`--env-file` のファイルを判定の後に書き換える） | 見張りの決まり（`docs/runbooks/danger-ops.md:111`）のとおり、判定できない部分は auto モードの判定役が第 2 層。脅威モデルは事故 | 受け入れ |
| R11: 外に出るかの公式の決まり（呼び出しのコマンドがすべて `excludedCommands` に当たるときだけ外）が版で変わり、つないだ形でも git・docker が外で動くようになる | 4-2b の判定は公式の決まりに頼る（I615 と同じ）。`docs/runbooks/harness-audit.md` の点検で版ごとに確かめる。崩れたときは、つないだ形の git・docker が中の設定で外で動きうる | 受け入れ |
| R9: `git -c`・`--config-env` を止めると、手で `-c core.quotePath=false` などを付けた読み取りも止まる | 実績 0 回（調査結果 6）。スクリプトの中の `git -c` はサンドボックスの中で動き、見張りに当たらない | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- `.pre-commit-config.yaml`・`docker-compose.yml` は書くたびに承認で人が見る（A）。Bash で書く抜け道も塞ぐ。「レビュー前」は「人が見ていない中身」
- 普段使わない git の操作（基準の参照の書き換え・削除、`git -c core.hooksPath`・`alias`、`git config` の書き込み）は承認なしで止める。`git fetch` の普通の更新は通す。参照のファイルはサンドボックスから書けなくする
- pre-commit の local の entry はレビュー済みの写しで動かす。コメントの同梱（I599 R8・I615 Medium 2 件・I619）は含む。コンテナの中のアプリのコードの `.env` は含まない
Claude が決めた（技術的な選択と理由）:
- **ask に置く**（allow から外すだけにしない）: auto モードでは allow にも ask にも無い作業フォルダの中の編集が自動で通るため（調査結果 7）。I200 で allow に移した 2 つを戻す（I200 の「ask は秘密の検査の基準だけ」の方針の例外。理由は人が見ていない設定が外で動くこと）
- **`git -c` は全部のキーを止める**（イシューの例は `core.hooksPath`・`alias` だけ）: 任意のコマンドを動かせるキーは `core.fsmonitor`・`core.sshCommand`・`core.pager`・`diff.external`・`credential.helper` など多く、一覧で漏れる。実績 0 回で手間が増えない
- **`--exec-path`・`--git-dir`・`--work-tree`・外を指す `-C`・`git remote` の書き込み・`git replace`・`fetch` の書き先の指定も止める**（イシューに無い）: どれも人の見ていない設定・基準を外で使わせる同じ種類の穴（調査結果 4・5）で、実績が無いか、一時のリポジトリでの 8 回だけ（スクリプトの中で流せる）
- **最上位の `.env` を `denyWrite` にし、compose の差し替えのファイル・`-f`・`--project-directory`・`--env-file` の `COMPOSE_` を見張りで止める**（イシューに無い）: 調べて見つけた、compose の設定を差し替える別の道（調査結果 3）。まだ無いファイルは公式の `denyWrite` が効かないので、有無を見張りで見る
- **`run -v`・`--mount`・`cp` のホスト側を作業ツリーと一時フォルダに限る**: I615 Medium 2（写しの置き場所の書き換え）を塞ぐ要。compose の設定の承認だけでは引数の `-v` が残る
- **`lint-frontend.sh` のホストの分岐を消す**: ホストの `frontend/` のコードは人の見ていない中身（`Edit(frontend/**)` は allow）で、外で動く。ワークツリーのホストには node_modules が無く、普段は使っていない（`docs/runbooks/pre-commit.md:26`）
- **起動役の基準を完全な名前に**: 短い名前はローカルのブランチが先に当たる（調査結果 5）。`.claude/hooks/` はイシューの実装対象の表に無いが、AC5（基準の参照の守り）の一部
- **見張りの判定は止める（exit 2）**: grill-me の確定（承認の選択肢を出さない）。止める形は実績が無い
- **`-C` の許す範囲は共有の `.git` の親**: primary から各ワークツリーへの `git -C` を止めないため（実績 628 回）
- **`--env-file` の中身を見張りが読む**: 値は出さず、`COMPOSE_` の行の有無だけを見る（秘密を表示しない）
- 見張りの決まりの 3 点は調査結果 8
- 一覧 docs/reviews/backlog/I430.md F2（pre-commit のフックの書き換え経由の書き込み）: 同梱 — このイシューの本題（4-1・4-5）で塞ぐ。実装の後に行を消す
- 一覧 docs/reviews/backlog/I468.md F2（ホストの eslint の順番）: 同梱 — 4-5 でホストの分岐を消すので解消。実装の後に行を消す
- 一覧 docs/reviews/backlog/I468.md F1・F3・F4（`lint-frontend.sh` の速さ・失敗の握りつぶし・時間の上限）: 残す — この計画の目的（外で動く中身）と別
- 一覧 docs/reviews/backlog/I213.md F2（check-jsonschema のタグ）: 残す — 中身での固定は依存の固定の系統（`.pre-commit-config.yaml` の承認とは別）
- 一覧 docs/reviews/backlog/I599.md F5・F6・F9・F27・I593.md F5・I610.md F4・I615.md F2（起動役・写し）: 残す — 起動役の速さ・写しの片付け・部品の見落としで、この計画で変える `BASE_REF`・`SNAPSHOT_ALWAYS` と別
- 一覧 docs/reviews/backlog/I200.md F5・I463.md F4・I454.md F8・F9・I492.md F4・I615.md F1・F4（見張りのほかの判定）: 残す — この計画で足す判定と別の箇所
- 一覧 docs/reviews/backlog/I430.md F3・I597.md F2・I586.md S1・`FILE=-` の行（I224 F9・I223 B1〜B4）: 残す — 別の話題
- セキュリティ・BP: 入力の検証は見張りが引数を `shlex` で読む今の方式のまま（読み切れない形は今の「読めない」の扱い）。秘密の扱い: `--env-file` の中身は表示しない。認証・認可・OWASP の Web の項目は当たらない（Web のコードを変えない）。依存の追加なし。bandit・npm audit の対象のコードの変更なし（`.claude/hooks/unreviewed.py` は bandit の対象外の場所。今の `# nosec` の行は変えない）
- 要件適合: 受け入れ条件の範囲の外の仕様は足していない（足した判定はどれも AC の「人の見ていない設定を外で動かさない」の別の道）。マルチテナント・状態の移り変わり: 当たらない
- P3/P5/P8 影響なし（DB・外部 API・新しいインフラなし）。P6 影響なし（画面なし）。P9 影響なし（個人情報を扱わない）
- 設計品質: 設定値（差し替えのファイルの一覧・止めるオプションの一覧）は見張りの冒頭の定数にまとめる。例外: ファイルが読めない・`realpath` できないときは止める側に倒す
Danger Ops（有無。有りのときは 影響範囲・代替案・ロールバック・実行コマンド を書く。条件と手順は docs/runbooks/danger-ops.md）:
- 無（設定・見張り・手順書の変更。データの削除などは無い）。ただし `.claude/settings.json`・見張り・`.claude/hooks/` は安全装置（`docs/runbooks/workflow.md`「止めて聞く条件」2）で、Edit のたびにユーザーの承認が要る

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| マージの後に、見張りの新しい判定（止める形と AC8 の通る形）と、auto モードで `docker-compose.yml`・`.pre-commit-config.yaml` の Edit に承認の画面が出ることを、本物のセッションで実測する | #710 | 見張りは写しで動くので、マージの前はこのブランチの見張りが効かない（R3）。起票はせず、retro が次のハーネスのイシューに同梱して行き先を書く（空欄のまま close しない） |
| 判定の方式を「止める形の一覧」から「外で動かしてよい形の一覧」（許す形の一覧・案 B）に寄せる | #710 | 行き先は retro の時点で決める。retro は空欄のまま close しない（行き先を必ず埋める）（fix-loop で同じ種類の読み漏れが 3 周続いた。4-2b で範囲は狭めたが、単体の git・docker の読み方は止める形の一覧のまま） |

- 判定を当てる範囲（4-2b）: 外で動く形だけ — イシューに明記なし・fix-loop でユーザーが選んだ（同じ種類の読み漏れが 3 周続いたため。2026-12-07）。前提の実測は手動テスト No.4
- `lint-frontend.sh` のホストの分岐を消す（4-5）: イシューの実装対象の「`lint-frontend.sh` 自体は変えない」から外れる — 理由は 9 の「`lint-frontend.sh` のホストの分岐を消す」（ホストの `frontend/` は人の見ていない中身で外で動く。変えないと AC6 を満たせない）

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | compose の設定の差し替え（差し替えのファイル・`-f`・`--project-directory`・`--env-file` の `COMPOSE_`）を見張りが止め、通る形（AC8）は止めない（TC-D1〜D3 とその FG） |
| V2 | 1 | 読んで可 | compose と compose でない docker の `-v`・`--mount`・`--env-file`・`cp`・`build` の文脈のホスト側が作業ツリーと一時フォルダの外なら止め、`..`・リンク・`~` で外に出る形も止め、ホストを開くオプション（`--privileged` など）と compose の `include`・`extends` の `file` を止め、サービス名の後ろと `-` は止めない（TC-D4・D5・D7〜D9 とその FG） |
| V3 | 1 | 読んで可 | git の起動のオプション・外を指す `-C`・`config` の書き込み・`remote` の書き込み・ワークツリーの `.git` の行き先の書き換えを止め、読み取りとワークツリーへの `-C` は通す（TC-G1〜G3・G7 とその FG） |
| V4 | 1 | 読んで可 | 基準の参照の書き換え（`update-ref`・`replace`・`symbolic-ref`・`branch -r`・`fetch` の書き先）を止め、ローカルのブランチ `origin/develop` を作っても起動役の BASE が変わらない（TC-G4〜G6・TC-L2 とその FG） |
| V5 | 1 | 実験必須 | サンドボックスの中から `.pre-commit-config.yaml`・`docker-compose.yml`・最上位の `.env`・共有の `.git` の `refs/remotes`・`packed-refs` に書けない（設定の変更の後のセッションで `[ -w ]`。手動 No.1）。実験の例: 作業ツリーの最上位で `for f in .pre-commit-config.yaml docker-compose.yml; do [ -w "$f" ] && echo "W $f" || echo "- $f"; done` を Bash ツールで流し、どちらも `-`。`mv docker-compose.yml docker-compose.yml.x` が失敗する（成功したらすぐ戻す） |
| V6 | 1 | 実験必須 | auto モードで `docker-compose.yml`・`.pre-commit-config.yaml` を Edit すると人に承認の画面が出る（`check-permission-prompt.sh`。手動 No.2）。実験の例: `cp docker-compose.yml <一時のファイル>` の後に `bash scripts/claude/check-permission-prompt.sh write docker-compose.yml <一時のファイル>`（同じ中身なので通っても変わらない）を単体で流し、exit 10（承認画面が出る）。`.pre-commit-config.yaml` も同じ |
| V7 | 2 | 読んで可 | 各 TC の FG が、判定を外した写しで本当に不合格になる（テストが判定の写しを見ているだけでない） |
| V8 | 3 | 読んで可 | 外で動く git・docker が人の見ていない中身を動かす道のうち、この計画で塞がないものが 8 の受け入れの行に挙がっている（漏れがあれば指摘） |
| V9 | 1 | 読んで可 | pre-commit の ESLint のフックが、作業ツリーで書き換えた `lint-frontend.sh` を動かさず写しの版で動き、Docker が使えないときにホストの `frontend/` を動かさない（TC-L1・L3・L4 とその FG） |

## 計画変更記録
- 2026-12-07 plan-review: 計画書の記載: [R4・R5 は受け入れ] → 採った方法: R4 は見張りがワークツリーの `.git` の行き先を信頼の基準と比べて止める（`_git_layout_stop`・TC-G7）、R5 は compose と同じホスト側の判定を `docker run|create|cp` にも当てる（TC-D7）。あわせて `cp` の `-` の扱い・サービス名の後ろを読まないこと・`pass_filenames: false` で引数が届く経路を書いた — 理由: 計画レビューの Warning（ほかの環境に及ぶリスクの受け入れに grill-me の根拠が無い）。受け入れより、見張りで塞ぐほうが安全で、判定は今の関数の使い回しで済む。計画レビューのやり直し: 要（範囲を広げる）
- 2026-12-07 plan-review（2 回目）: 計画書の記載: [R7 は受け入れ・ホスト側の判定は `-v`・`--mount`・`cp` だけ] → 採った方法: `include`・`extends` の `file` を見張りで止める（TC-D8）。`--privileged` などホストを開くオプション・`--env-file` の外のパス・`docker build` の外の文脈を止める（TC-D9）。`--volumes-from`・`--network=host` は R10 で受け入れ。§7 の「後続のイシュー」の言い方を外した。イシューの AC の「compose の別ファイルを `denyWrite`」は、WSL2 でまだ無いパスに効かないため見張りで止める形にした（調査結果 3） — 理由: 計画レビューの Warning（V8 の塞がない道の一覧・R7 の根拠）。計画レビューのやり直し: 要（範囲を広げる）
- 2026-12-07 plan-review（3 回目）: 計画書の記載: [primary は `.git` がフォルダなら通す・一時フォルダは `$TMPDIR`] → 採った方法: primary を「最上位が共有の `.git` の親そのもの」と定め、ワークツリーの下の `.git` フォルダは止める（TC-G7 (f)）。一時フォルダに `/tmp` を含める（今の FG-01e の確認を変えない）。後に回す項目に auto モードの `ask` の実測を足した。最上位の `.env` に書くものを `grep` で調べた: `scripts/claude/wt-ports.sh:129-131`（起動役で外で動くので影響なし）と、テストが一時フォルダの `.env` に書くもの（`test_i469_guard_optspec_leftovers.sh:24`・`test_pretooluse_container_guard.sh:387`・`test_wt_lifecycle.sh:203`。最上位でないので影響なし）だけ。TC-S2 は要の値（ask の 2 つ・denyWrite の `.env` と refs）だけを見る — 理由: 計画レビューの Warning。計画レビューのやり直し: 不要（findings への対応の追記・判定の明確化で、方式・範囲・受け入れ条件は変えない）
- 2026-12-07 design-security-review: 計画書の記載: [entry は `python3 .claude/hooks/unreviewed.py …`・compose は最上位のファイルだけ見る・git の起動のオプションは一覧の名前だけ止める] → 採った方法: entry に `-I` を付ける（S2）・作業フォルダが最上位でない compose を止める（S3）・git の起動のオプションは知っている安全なもの（`-C`〔行き先の判定つき〕・`-p`・`-P`・`--paginate`・`--no-pager`・`--no-replace-objects`・`--literal-pathspecs`・`--glob-pathspecs`・`--noglob-pathspecs`・`--icase-pathspecs`・`--no-optional-locks`・`--version`・`--help`・`-v`・`-h`）以外を止める（S1・知らないものは止める側）・書き込み禁止のファイルの名前の変更・消すも手動 No.1 で確かめる（S4） — 理由: セキュリティ設計レビューの必須防御条件。計画レビューのやり直し: 不要（守りの条件の追記で、方式・範囲・受け入れ条件は変えない）
- 2026-12-07 implement（ステップ 1 の結果）: 新しいセッション（`bash scripts/claude/test-session.sh`）で、`denyWrite` の相対パスはワークツリーの最上位から読まれ、`.pre-commit-config.yaml`・`docker-compose.yml`・`../../../.git/refs/remotes`・`../../../.git/packed-refs` は `-`（書けない）、`mv` も失敗した（今のセッションには設定が読み直されず効かない）。最上位の `.env` は読み取り禁止（`Read(**/.env)`）でサンドボックスの中から `/dev/null` に見え（`stat`: character special file）、書いても本物は変わらず `mv` も失敗する。`denyWrite` は `./.env` と書いた。まだ無い `.env` には効かないので、見張りが `--env-file` の無い compose でも最上位の `.env` の `COMPOSE_` を見る（4-2）。あわせて allow の `Bash(RATELIMIT_ENABLE=false docker compose --profile e2e run --rm e2e …)` 2 行を消した（前置きの形は見張りが止め、中で動いて失敗する形のため） — 理由: ステップ 1 のゲートの実測。計画レビューのやり直し: 不要（ゲートの結果どおりの書き方の確定と、止める形に合わせた許可の掃除）
- 2026-12-07 implement（ステップ 2〜5）: 計画書の記載: [見張りは `_compose_config_stop(c, dp)` で `_docker_parts` の結果に当てる・TC-D3 は `--env-file .env`・`test_i187_frontend_verify_config.sh` は変更点に無い] → 採った方法: (1) git・docker の判定は最上位の単純コマンド（`_segments_ops`）ごとの `_i600_reasons` にまとめた（外で動くのは最上位だけで、`sh -c` などで包んだ形は中で動くため。判定の中身は 4-2・4-3 のまま）(2) 判定は `_analyze` の前に置き、失敗したときは git・docker の語があれば止める (3) ワークツリーの置き場所（`.claude/worktrees/<名前>`）の下の作業フォルダで、その `.git` が無い・読めないときも止める（上の primary の設定で動くため・TC-G7 (d)）(4) compose の設定は PyYAML で読み、読めない・PyYAML が無いときは止める (5) テストの一時のリポジトリは `/tmp` の下にできるので、外のパスのケースは見張りの写しの `_I600_TMP_ROOTS` から `/tmp` を外して流し、`/tmp` を許すことは本物の見張りで確かめる (6) TC-D3 の通る形は `--env-file base.env`（サンドボックスの中では `**/.env` を読めないため。本物のフックは外で動くので `.env` を読む）(7) 前置きの e2e の allow を消したので `test_i187_frontend_verify_config.sh` の確かめを前置きなしの形に直した (8) ヒアドキュメントの本文は命令でないので外してから見る（`cat <<'EOF'` の本文の `git config …` を止めない）・最上位に `docker-compose.yml` が無いときは止めない（compose は上の、中から書けないフォルダの設定を読む。今までのテストの一時のリポジトリには無い）(9) 今までのテストで、I600 で止める形を確認・通すと期待していたケース（`test_pretooluse_checkout_guard.sh` G79・G80・G83・G85・G94・G96・`test_pretooluse_push_guard.sh` XP39・XP57・XP58・XP59・XP68・XP78・W4・`test_pretooluse_container_guard.sh` A45・A61・A98・A99・P106）の期待を「止める」に直し、`test_pretooluse_guard_matrix.sh` は理由に I600 の入る停止を確認と同じく合格に数える（素通しを見つける表なので）(10) corpus の比較（TC-R1）はサンドボックスから `~/.cache` に書けないので、キャッシュの置き場所だけを一時フォルダにした写しで流した: 確認＋停止 266 → 342（新しく 77 件・上限 221 件で合格）。新しく止まったのは、止めると決めた形（外の compose ファイル・外のパスの docker・一時のリポジトリでの `git config`・前置きの代入つきの docker）と、サンドボックスの中で判定したため `.env`・消えた一時ファイルを読めなかったもの（本物のフックは外で動くので読める） — 理由: 実装で分かったこと。方式・範囲・受け入れ条件は変えないので計画レビューのやり直しは不要

- 2026-12-07 fix-loop（コードレビューの F1〜F5・F10・F11）: 計画書の記載: [git は `-C` の行き先と作業フォルダの最上位を見る・run のオプションは `=` の形で読む] → 採った方法: git が使うリポジトリを git の探し方に合わせて求め（`-C`・同じコマンドの前の `cd`・`.git` と bare の形）、primary かそのワークツリーでなければ止める・場所が無い／`cd` の行き先を確かめられないときも止める・`git remote` はオプションの後ろも見る・refspec の書き先は push も見る・短いオプションのまとめとくっつけた値を読む・docker の `--config` を止める。今までのテストのうち、`cd` の後の git・`.claude/worktrees` の外のワークツリー・入れ子のリポジトリの形（`test_pretooluse_checkout_guard.sh` G20・G51・G61・G63〜G68・G82・G84・G87・G93・G97・G100・G105・`test_pretooluse_push_guard.sh` XP18・XP54・XP75）の期待を「止める」に直した — 理由: レビューの止める指摘（SEV=High・SECURITY=yes）。止める形を増やすだけで、受け入れ条件・範囲は変えないので計画レビューのやり直しは不要

- 2026-12-07 fix-loop（コードレビューの F16・F17）: 計画書の記載: [見張りは公式の外に出る決まりに頼らず、つないだ形の git・docker も判定する] → 採った方法: 4-2b（1 回の呼び出しが外で動く形のときだけ判定する）。`cd` の追跡を消し、つないだ形の今までのテストの期待を元に戻す。R11 を受け入れに足した — 理由: つないだ形の読み漏れ（F10・F16・F17）が 3 周続き、どれも公式の決まりでは中で動く形だったため（ユーザーが方式の見直しを選んだ）。計画レビューのやり直し: 要（方式の変更）
- 2026-12-07 plan-review（4-2b の後）: 計画書の記載: [手動テスト No.4 は test-gate で行う・R10 は「このプロジェクトのコンテナだけ」] → 採った方法: No.4 を実装の前に実測した（OK・つないだ形は中で動く）・R10 の根拠をほかのワークツリーのコンテナまで含めて書き直した・後に回す項目は retro が必ず行き先を埋める — 理由: 計画レビューの Warning。方式・範囲・受け入れ条件は変えないので再レビューはしない
- 2026-12-07 fix-loop（コードレビューの F17・F23〜F25）: 計画書の記載: [4-2b は区間の先頭が外に出す型か（前置きの代入なし）で外かを決める・前置きの代入つきの git は中で動く] → 採った方法: 中とみなすのは外に出す型でないコマンドがはっきり読めるときだけ（読めない形は判定する側）・前置きの代入つきの git も判定し `GIT_` の前置きは止める・init/clone の `--template` と同じ呼び出しの後ろの git を止める。checkout G43・G86 の期待を「止める」に直した — 理由: 止める指摘（SEV=High・SECURITY=yes）と実測（前置き・包み・コメントは外で動く）。止める形を増やす側の直しで、4-2b の方式・範囲・受け入れ条件は変えないので計画レビューのやり直しは不要
- 2026-12-07 fix-loop（コードレビューの F28）: 計画書の記載: [コメントの区間は捨てる] → 採った方法: `#` が 1 文字でもあれば中の証拠を使わず判定する（TC-G9 に足した）— 理由: コメントの中の `;` の後ろの語を中の証拠に拾っていた。止める側の直しで方式・範囲は変えない
- 2026-12-07 review-gate（敵対的レビュー 1 周目）: 計画書の記載: [V5・V6 は実験必須・試し方はコマンドの名前だけ] → 採った方法: V5・V6 の行に実験の具体的なコマンドを書き足した（確かめ方・内容は同じ）— 理由: 1 周目で V5・V6 が試されず未検証になった（docs/reviews/I600_adversarial_review_20261207_1628.md）。方式・範囲・受け入れ条件は変えないので計画レビューは通り直さない

## レビュー結果
- [20261207_1347 判定: ✅ 完了](../../reviews/closed/I600_plan_review_20261207_1347.md)
- [20261207_1344 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I600_plan_review_20261207_1344.md)
- [20261207_1107 判定: ✅ 完了](../../reviews/closed/I600_plan_review_20261207_1107.md)
- [20261207_1105 判定: ✅ 完了](../../reviews/closed/I600_plan_review_20261207_1105.md)
- [20261207_1102 判定: ✅ 完了](../../reviews/closed/I600_plan_review_20261207_1102.md)

## セキュリティレビュー結果

**実施日**: 2026-12-07

バックエンド・フロントエンドのコード変更なし（認証・認可・シリアライザ・モデル・URL は読む対象なし）。入口は、外で動く git・docker と、それを判定する見張り・起動役・サンドボックスの設定。

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| High | セキュリティ設定ミス | S1: git の起動のオプションを「止める名前の一覧」で判定すると、一覧に無いもの（`--bare` は作業フォルダをリポジトリとして読み、最上位に置いた `config` が外で効く）が通る | 必須: 起動のオプションは知っている安全なものだけを通し、ほかは止める（4-3・TC-G1） |
| High | セキュリティ設定ミス | S3: Bash の作業フォルダは `cd` の後も次の呼び出しに残る。compose は作業フォルダから上へ設定ファイル・`.env` を探すので、最上位の下（例 `backend/`）に置いた `compose.yaml` が先に読まれ、最上位だけを見る差し替えの判定をすり抜ける | 必須: 作業フォルダが最上位でない compose を止める（4-2・TC-D10） |
| Medium | セキュリティ設定ミス | S2: pre-commit の入口 `python3 .claude/hooks/unreviewed.py` は、git から受け継いだ `PYTHONPATH` などや利用者の site-packages を読む | 必須: `python3 -I` で起動する（4-5・TC-L3） |
| Medium | ファイル操作 | S4: `denyWrite` のファイルは中身を書けなくても、親のフォルダ（最上位・共有の `.git`）が書けるので、名前の変更・消してから作り直す形で差し替えうる | 必須: 手動 No.1 で `mv` が失敗することを実測する。成功したら計画をやり直す（ステップ 1 のゲート） |
| Medium | セキュリティ設定ミス | S5: 見張りの判定（`--env-file` の中身・差し替えのファイルの有無・`.git` の行き先）と実行の間に書き換える（判定の後の書き換え） | 1 回のコマンドの中で書いてから使う形は、今の見張りの「同じコマンドの中で書くファイル」の判定が中身を合わせて見る。別のコマンドに分けた形は事故では起きない（R8 で受け入れ） |
| Low | 機密情報 | S6: `--env-file` の中身を見張りが読む（秘密を含みうる） | 禁止: 値を出力・理由に出さない（`COMPOSE_` の行の有無だけ。TC-D3 で理由に値が出ないことを確かめる） |
| Low | 入力検証 | S7: パスの比べ方の誤り（`..`・シンボリックリンク・`~`・`$`・相対パスの基準） | 必須: `realpath` で解いてから比べる。`~`・`$` を含む値・解けない値は外とみなして止める（TC-D4・G2） |
| — | 認証・認可・マルチテナント・OWASP の Web・外部通信・依存 | なし（Web のコード・依存を変えない） | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | pre-commit の設定 | Claude（Bash・Edit） | `.pre-commit-config.yaml` の `entry`・`rev` を書き換えて `git commit` | Edit は承認の画面・Bash からは書けない | Yes: TC-S2（設定の値） | Yes: 手動 No.1・No.2 | 人が承認の画面で差分を読み飛ばす | High |
| 2 | pre-commit の入口のスクリプト | Claude（Edit） | `scripts/claude/lint-frontend.sh` を書き換えて `git commit` | 写しの版で動く | Yes: TC-L1・L3 | No | 写しを作れないときは 75 で止まる | High |
| 3 | compose の設定 | Claude（Bash） | 最上位・下のフォルダに `compose.yaml` などを置く・`.env` に `COMPOSE_FILE` を書く・`-f`・`--env-file` で差し替える | 見張りが止める・`.env` は書けない | Yes: TC-D1〜D3・D8・D10 | Yes: 手動 No.1（`.env`） | 判定と実行の間の書き換え（S5・R8） | High |
| 4 | compose・docker の引数 | Claude（Bash） | `-v ~/.cache:/c`・`cp … ~/.config/…`・`--privileged`・`docker build ~/.config` で鍵・写しを見せる・書く | 作業ツリーと一時フォルダの外を止める | Yes: TC-D4・D5・D7・D9 | No | `--volumes-from`・`--network=host`（R10） | High |
| 5 | git の起動の引数 | Claude（Bash） | `git -c core.fsmonitor=…`・`--bare`・`--git-dir`・`-C /tmp/r` で書いた設定を外で動かす | 知っている安全な起動のオプションだけ通す・`-C` はプロジェクトの中だけ | Yes: TC-G1・G2 | No | なし | High |
| 6 | git の設定・リモート | Claude（Bash） | `git config core.hooksPath …`・`git remote set-url origin /tmp/r` の後 `git fetch` | 書き込みの形を止める | Yes: TC-G3 | No | なし | High |
| 7 | 基準の参照 | Claude（Bash） | `refs/remotes/origin/develop`・`packed-refs` を書く・`update-ref`・`fetch . HEAD:refs/remotes/…`・ローカルのブランチ `origin/develop` | サンドボックスから書けない・見張りが止める・起動役は完全な名前 | Yes: TC-G4〜G6・L2 | Yes: 手動 No.1 | 相対パスの `denyWrite` が効かないとき（ステップ 1 のゲート） | High |
| 8 | ワークツリーの `.git` | Claude（Bash） | `.git` の行き先・`commondir`・`gitdir` を書き換える・`.git` をフォルダにして `config` を置く | 見張りが信頼の基準と比べて止める | Yes: TC-G7 | No | なし | High |
| 9 | 前置きつきの docker | Claude（Bash） | `X=1 docker compose …`（事故: 中で動いて失敗） | 見張りが止めて `--env-file` を案内 | Yes: TC-D6 | No | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 2件 | 8件 |
| Medium  | 3件 | 0件 |
| Low     | 2件 | 1件 |

### 4-2b（判定を外で動く形だけに当てる）の追加レビュー（2026-12-07）

バックエンド・フロントエンドのコード変更なし（見張りの判定の範囲だけ）。

#### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | セキュリティ設定ミス | 4-2b は「呼び出しのコマンドがすべて `excludedCommands` に当たるときだけ外」という公式の決まりに頼る。版で決まりが変わると、つないだ形の git・docker が判定なしで外で動く | 実装の前に手動テスト No.4 で実測した（OK）。R11 として受け入れ、`docs/runbooks/harness-audit.md` の点検で版ごとに確かめる |
| Medium | セキュリティ設定ミス | 「外で動く形」の判定を広く取りすぎると（`gh` を外す・振り向けの種類を取りこぼす）、外で動くのに判定しない形ができる | 必須防御条件: 外で動く形の判定は「止める側」に倒す。すべてが `git`・`gh`・`docker`・`docker-compose` で始まる区間なら（振り向け・`$(…)` の有無を問わず読み違えのおそれがあるときは）判定する。読み違えて判定する分には止めすぎになるだけ。失敗注入で「常に中」の写しが不合格になる TC を付ける（TC-G9） |
| Low | セキュリティ設定ミス | 単体の git の入れ子のリポジトリ・bare の形の判定（F5・F11b）は残す。前の呼び出しの `cd sub` は Bash ツールの作業フォルダとして次の呼び出しに残る | 次の呼び出しの単体の `git` は、見張りに渡る `cwd`（=`sub`）から最上位を探して止める（TC-G8「作業フォルダが `sub` の `git status`」） |

#### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | Bash ツール | Claude（サンドボックス） | `true && git -c core.pager=<cmd> log`・`(cd sub && git log)` | 呼び出し全体が中で動き、pager・フックは中で動く（外の鍵・写しに届かない） | Yes: TC-G9（I600 で止めない） | Yes: No.4（中で動くことの実測・済み） | 公式の決まりの版の変化（R11） | Medium |
| 2 | Bash ツール 2 回 | 同上 | 1 回目に `sub/.git/config` に pager を書き `cd sub`、2 回目に単体の `git log` | 単体の git は外で動くので、入れ子のリポジトリとして止める | Yes: TC-G8 | No | なし | High |
| 3 | Bash ツール | 同上 | `git status && git -c x=y log`・`docker compose -f x.yml ps && git status`（すべて外に出す型） | 外で動くので、各区間を今までどおり判定して止める | Yes: TC-G1・TC-G6・TC-G9 | No | なし | High |
| 4 | Bash ツール | 同上 | `git status && gh pr view && git -c x=y log`（`gh` を混ぜる） | `gh` も外に出す型なので外で動く形として判定し、git の区間を止める | Yes: TC-G9 に足す | No | なし | High |

#### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 3件 |
| Medium  | 2件 | 1件 |
| Low     | 1件 | 0件 |

### 残余リスク処遇
（retro 段階で決定する）
