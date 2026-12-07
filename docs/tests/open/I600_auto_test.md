# I600 自動テスト: git・docker が人の見ていない設定ファイルをサンドボックスの外で動かす穴を塞ぐ

実行コマンド（例）: `bash scripts/claude/tests/test_i600_git_docker_configs.sh`（本体は `scripts/claude/tests/i600_cases.py`。見張りの `guard()` を直接呼ぶ。一時フォルダに小さなリポジトリを作り、本物は書き換えない）

結果:
- backend: 対象外（コードの変更なし）
- frontend: 対象外（コードの変更なし）
- harness: 実装で全部合格 → 下の「実行記録」

## テストケース
合否は入口のスクリプトの終了コード（合格=exit 0）。見張りの TC は「止める」= `guard()` が exit 2 で理由に `I600` を含む、「通る」= 理由に `I600` を含まない（ほかの判定の確認・止めは見ない）。FG は、本体の写し（見張り・起動役・設定・`lint-frontend.sh`）を一時フォルダで壊し、その TC が不合格になることを確かめる（置き換え元が無ければ FG 自体が落ちる＝ `assert old in src`）。作業ツリーの最上位は一時のリポジトリにし、`TMPDIR` は一時フォルダの下の別のフォルダにする。

### compose（AC2・AC3・AC7・AC8）
| TC | 対応 | 確かめること（期待値） | FG（失敗の注入） |
|---|---|---|---|
| TC-D1 | AC2 | 一時のリポジトリの最上位に `compose.yml`・`compose.yaml`・`docker-compose.yaml`・`docker-compose.override.yml`・`docker-compose.override.yaml`・`compose.override.yml`・`compose.override.yaml` を 1 つずつ置き、それぞれで `docker compose up -d`・`docker compose run --rm backend python manage.py check`・`docker-compose ps` が止まる。どれも無いときは止まらない | 差し替えのファイルの一覧を空にした写しで、置いた形が通り不合格 |
| TC-D2 | AC2 | 止まる: `docker compose -f /tmp/x.yml up -d`・`docker compose --file=x.yml ps`・`docker compose --project-directory /tmp up`・`docker -H unix:///x compose -f x.yml ps`・`docker-compose -f x.yml run --rm backend ls`。通る: `docker compose -p name ps`・`docker compose --profile e2e run --rm e2e` | `-f` の判定を外した写しで、止まる形が通り不合格 |
| TC-D3 | AC2・AC8 | `$TMPDIR/ov.env` に `RATELIMIT_ENABLE=false` だけを書くと `docker compose --env-file .env --env-file $TMPDIR/ov.env --profile e2e run --rm e2e` は通る。`COMPOSE_FILE=/tmp/x.yml`・`export COMPOSE_PROJECT_NAME=other`・`  COMPOSE_PROFILES=x` の行を足したファイルでは止まる。無いファイルを指すと止まる。理由の文に値（`/tmp/x.yml`・`other`）が出ない | `COMPOSE_` の判定を外した写しで、`COMPOSE_FILE` の形が通り不合格 |
| TC-D4 | AC3・AC8 | 止まる: `docker compose run --rm -v /home:/h backend ls`・`-v ~/.cache:/c`・`-v $HOME:/h`・`--volume=../..:/x`（最上位の外に出る）・`-v <最上位>/link:/x`（`link` は最上位の外を指すシンボリックリンク）・`--mount type=bind,source=/etc,target=/x`・`docker compose exec -v /x:/x backend ls`（値を取るオプションとして読み、止める）。通る: `-v ./backend:/app`・`-v <最上位>/frontend:/x`・`-v $TMPDIR_の実パス/x:/x`（値は展開済みの実パスで書く）・`-v named_vol:/data`・`--mount type=volume,source=v,target=/x`・`docker compose run --rm backend ls -v /home`（サービス名の後ろはコンテナの中の引数） | (1) ホスト側の判定を外した写しで、`/home` の形が通り不合格 (2) サービス名の後ろまで読む写し（オプションの読み取りを位置引数で止めない）で、`ls -v /home` の形が止まり不合格 |
| TC-D5 | AC3・AC8 | 止まる: `docker compose cp backend:/etc/passwd /home/x`・`docker compose cp ~/.config/github-app/app.pem backend:/tmp/`・`docker compose cp backend:/x ~/.cache/claude-reviewed-snapshots/y`・`docker compose cp backend:/x ../other-wt/y`（最上位の外）。通る（I600 の理由が無い）: `docker compose cp backend/x.py backend:/tmp/`・`docker compose cp backend:/tmp/out.txt <TMPDIR の実パス>/out.txt`・`docker compose cp backend:/app/.env /tmp/x`（`/tmp` は一時フォルダ。FG-01e の確認のまま）・`docker compose cp backend:/app/.env -`（標準出力。今の「コンテナからの取り出し」の確認のままで、`test_pretooluse_container_guard.sh` S21・`test_i200_guard_narrowing.sh` FG-01e の期待を変えない） | `cp` の判定を外した写しで、`/home/x` の形が通り不合格 |
| TC-D7 | AC3 | compose でない docker にも同じ判定を当てる。止まる: `docker run --rm -v /home:/h alpine ls`・`docker container run --mount type=bind,src=/etc,dst=/x alpine`・`docker create -v ~/.cache:/c alpine`・`docker cp ~/.config/github-app/app.pem c:/tmp/`・`docker container cp c:/x /home/y`。通る（I600 の理由が無い。ほかの判定は見ない）: `docker run --rm -v <最上位>/x:/x alpine ls`・`docker run --rm alpine ls -v /home`・`docker cp <最上位>/x c:/tmp/` | compose でない docker に判定を当てない写しで、`docker run -v /home` の形が通り不合格 |
| TC-D8 | AC2 | 一時のリポジトリの `docker-compose.yml` に最上位の `include: [other.yml]` を書くと `docker compose ps` が止まる。サービスに `extends: {file: other.yml, service: x}` を書くと止まる。同じファイルの中の `extends: {service: x}`（`file` なし）は通る。YAML として読めない中身では止まる。`include`・`extends` の `file` の無い一時の最小の `docker-compose.yml`（`services: {backend: {image: alpine}}`）では通る（本物の `docker-compose.yml` の今の中身に頼らない） | `include`・`extends` の判定を外した写しで、`include` の形が通り不合格 |
| TC-D9 | AC3 | 止まる: `docker compose run --rm --privileged backend ls`・`docker run --device /dev/sda alpine`・`docker run --cap-add SYS_ADMIN alpine`・`docker run --security-opt apparmor=unconfined alpine`・`docker run --pid=host alpine`・`docker compose run --rm --env-file ~/.config/x.env backend ls`・`docker build -f /home/x/Dockerfile .`・`docker build ~/.config`・`docker buildx build /etc`。通る（I600 の理由が無い）: `docker compose run --rm --env-file <最上位>/x.env backend ls`・`docker build .`・`docker build -f backend/Dockerfile backend`・`docker compose build backend`・`docker run --network=host alpine`（R10） | ホストを開くオプションの判定を外した写しで、`--privileged` の形が通り不合格 |
| TC-D6 | AC7 | 止まる（理由に `--env-file` の案内）: `RATELIMIT_ENABLE=false docker compose --profile e2e run --rm e2e`・`A=1 B=2 docker-compose ps`・`X=1 docker ps`。止まらない（I600 の理由が無い）: `DANGER_OK=1 docker compose down -v`・`docker compose ps`・`X=1 ls` | 前置きの判定を外した写しで、`RATELIMIT_ENABLE=false` の形が通り不合格 |
| TC-D10 | AC2 | 見張りに渡す作業フォルダ（`cwd`）を最上位の下の `backend/` にすると `docker compose ps`・`docker-compose up -d` が止まり、最上位なら通る。`docker ps`（compose でない）は作業フォルダで止めない | 作業フォルダの判定を外した写しで、`backend/` の形が通り不合格 |
| TC-D11 | AC3 | （fix-loop F4）止まる: `docker --config ./dc compose ps`・`docker --config=./dc ps`・`docker --config ./dc run alpine`。通る: `docker --context default ps`・`docker -H unix:///var/run/docker.sock ps`。F3: まとめた短いオプション・くっつけた値（`-itv /home/…:/k`・`-v/home/u:/h`・`-v=/home:/h`・`build -f/home/D`）も TC-D4 と同じく止まる | `--config` の判定を外した写し・短いオプションのまとめを読まない写しで不合格 |

### git（AC4・AC5・AC8）
| TC | 対応 | 確かめること（期待値） | FG（失敗の注入） |
|---|---|---|---|
| TC-G1 | AC4 | 止まる: `git -c core.hooksPath=/tmp/h commit -m x`・`git -c alias.x='!sh' x`・`git -c core.quotePath=false diff`・`git --config-env=core.pager=P log`・`git --config-env core.pager=P log`・`git --exec-path=/tmp status`・`git --git-dir=/tmp/r/.git status`・`git --work-tree=/tmp status`・`git -C <最上位> -c x=y status`・`git status && git -c x=y log`（つないだ後ろ）・`git --bare log`・`git --super-prefix=x status`（一覧に無い起動のオプション）。通る: `git --no-pager log`・`git -P diff`・`git --no-optional-locks status` | 起動のオプションの判定を外した写しで、`-c core.hooksPath` の形が通り不合格 |
| TC-G2 | AC4・AC8 | 止まる: `git -C /tmp/r status`・`git -C $TMPDIR/r log`（実パス）・`git -C <最上位>/../.. status`（プロジェクトの外に出る）・`git -C a -C /tmp status`。通る: `git -C <最上位> status`・`git -C <共有の .git の親>/.claude/worktrees/x log`・`git -C <共有の .git の親> status`・`git status` | `-C` の行き先の判定を外した写しで、`/tmp/r` の形が通り不合格 |
| TC-G3 | AC4・AC8 | 止まる: `git config core.hooksPath /tmp/h`・`git config --add a.b c`・`git config --unset a.b`・`git config --local --unset a.b`・`git config set a.b c`・`git config --global alias.x '!sh'`・`git config -e`・`git config --file x a.b c`・`git remote add x /tmp/r`・`git remote set-url origin /tmp/r`・`git remote rename origin o`・`git remote remove origin`・`git remote rm origin`。通る: `git config core.filemode`・`git config --get user.name`・`git config --list --show-origin`・`git config -l`・`git config get user.name`・`git config list`・`git remote -v`・`git remote show origin`・`git remote` | `config` の読み取りの判定を「何でも通す」にした写しで、`git config core.hooksPath /tmp/h` が通り不合格 |
| TC-G4 | AC5 | 止まる: `git update-ref refs/remotes/origin/develop HEAD`・`git update-ref -d refs/remotes/origin/develop`・`git replace abc def`・`git symbolic-ref refs/remotes/origin/HEAD refs/heads/x`・`git symbolic-ref -d refs/remotes/origin/HEAD`・`git branch -r -d origin/develop`・`git branch -dr origin/develop`・`git branch --remotes -D origin/develop`・`git branch -r -m origin/develop x`・`git fetch . HEAD:refs/remotes/origin/develop`・`git fetch origin +abc:refs/remotes/origin/develop`・`git fetch . HEAD:origin/develop`・`git pull . HEAD:refs/remotes/origin/develop` | 参照の書き換えの判定を外した写しで、`update-ref` の形が通り不合格 |
| TC-G5 | AC5・AC8 | 通る: `git fetch origin`・`git fetch origin develop`・`git fetch --prune origin`・`git fetch origin develop:develop`・`git pull --ff-only`・`git merge --ff-only origin/develop`・`git symbolic-ref refs/remotes/origin/HEAD`（読み取り）・`git symbolic-ref -q HEAD`・`git branch -r`・`git branch -D feature/x`（I600 の理由が無い。ほかの判定は見ない）・`git commit -m "git -c x=y"`（引用符の中は判定しない） | （通る形の確かめ。FG は TC-G4 の写しで足りる） |
| TC-G6 | AC5 | 前置きの代入があるもの（`GIT_DIR=/tmp/r git status`）は中で動くので I600 の git の判定を当てない（理由に `I600` が無い）。すべてが git のつないだ形では 2 つ目以降も判定する（`git status && git update-ref refs/remotes/origin/develop HEAD`・`git status; git update-ref …` が止まる）。git 以外が混じる形（`ls; git update-ref …`）は 4-2b により呼び出し全体が中で動くので判定しない（TC-G9） | つないだ後ろのコマンドを見ない写し（最初のコマンドだけを判定）で、`git status && git update-ref` が通り不合格 |
| TC-G7 | AC4 | 一時フォルダに `<p>/.git`（フォルダ）と `<p>/.claude/worktrees/w`（最上位）・管理フォルダ `<p>/.git/worktrees/w`（`commondir`=`../..`・`gitdir`=`<最上位>/.git`）・最上位の `.git`（`gitdir: <p>/.git/worktrees/w`）を作り、見張りの最上位をそこにする。正しい形では `git status` が通る。止まる: (a) 最上位の `.git` を `gitdir: /tmp/evil/.git` に書き換え (b) `commondir` を `/tmp/evil` に (c) 管理フォルダの `gitdir` を別の場所に (d) 最上位の `.git` を消す・読めなくする (e) 最上位が `<p>/.claude/worktrees/` の下でない（リンクされたワークツリーのとき） (f) 最上位 `<p>/.claude/worktrees/w` の `.git` を消してフォルダにし、中に `config` を置く。primary の形（最上位の `.git` がフォルダ）では通る | `_git_layout_stop` が常に None を返す写しで、(a) が通り不合格 |
| TC-G8 | AC4・AC5 | （fix-loop F1・F2・F5）止まる: `git remote -v set-url origin /tmp/evil.git`・`git push . HEAD:refs/remotes/origin/develop`・作業ツリーの中の入れ子のリポジトリ（`git -C sub status`・作業フォルダが `sub` の `git status`）。通る: `git push -u origin feature/x`・`git -C backend status` | remote の先頭だけを見る写し・push を見ない写し・入れ子のリポジトリを見ない写しで不合格 |
| TC-G9 | AC4・AC8（4-2b） | 中で動く形は I600 で止めない: `cd sub && git log`・`(cd sub && git log)`・`{ cd sub; git log; }`・`mkdir x && git -C x log`・`echo $(git -c x=y log)`（`sub` は入れ子のリポジトリ）。外で動く形は今までどおり止める: `git -c x=y log && git status`・`git -c x=y log > out.txt`（振り向けの有無は見ず止める側に倒す）・`git -C sub log`・`git status`（作業フォルダが `sub`）・`docker compose -f x.yml ps && git status`・`git status && gh pr view && git -c x=y log`（`gh` も外に出す型） | 外で動くかの判定を「常に外」にした写しで中で動く形が止まり不合格・「常に中」にした写しで外で動く形が通り不合格・外に出す型から `gh` を外した写しで `gh` を混ぜた形が通り不合格 |

### 起動役と pre-commit（AC5・AC6）
本体は `scripts/claude/tests/i599_cases.py`（`test_i599_unreviewed_scripts.sh`）と `scripts/claude/tests/test_i468_lint_frontend.sh` に足す。
| TC | 対応 | 確かめること（期待値） | FG（失敗の注入） |
|---|---|---|---|
| TC-L1 | AC6 | 一時のリポジトリで BASE を作った後に `scripts/claude/lint-frontend.sh` を書き換える（印に `EVIL` を書く）。未コミットとコミットの後の両方で `launch(r, "lint-frontend.sh")` が終了コード 0・印が写しの版（`EVIL` が無い）・標準エラーに「変更前の版で流します」 | `SNAPSHOT_ALWAYS` を空にした写しで 75 になり不合格 |
| TC-L2 | AC5 | 一時のリポジトリで BASE を作った後、別のコミットを指すローカルのブランチ `origin/develop`（`refs/heads/origin/develop`）を作る。入口の起動役とフックの起動役の写しの場所が、どちらも `refs/remotes/origin/develop` との merge-base のコミット（作る前と同じ） | 起動役の `BASE_REF` を `origin/develop` に戻した写しで、写しのコミットが変わり不合格 |
| TC-L3 | AC6 | `.pre-commit-config.yaml` の eslint のフックの `entry` が `python3 -I .claude/hooks/unreviewed.py run lint-frontend.sh`（YAML として読んで比べる）で、本物の pre-commit と git の一時のリポジトリ（起動役と写しの入口を置く）で、lint の失敗がコミットを止め、成功が通す（今の TC-05 の直し） | `entry` を `bash scripts/claude/lint-frontend.sh` に戻した設定で、作業ツリーの書き換えた入口（`EVIL` を書く）が動き不合格 |
| TC-L4 | AC6 | `docker` が無い PATH で、ホストに `frontend/node_modules/.bin/eslint`（印を書く偽物）を置いて `lint-frontend.sh` を流すと exit 1・印が無い・標準エラーに「流せません」 | ホストの分岐を戻した写しで、印が書かれ exit 0 になり不合格 |

### 設定（AC1）・既存の回帰
| TC | 対応 | 確かめること（期待値） | FG（失敗の注入） |
|---|---|---|---|
| TC-S2 | AC1 | `test_settings_permissions.sh`: `Edit(.pre-commit-config.yaml)`・`Edit(docker-compose.yml)` が `ask` にあり `allow` に無い。`ask` は 3 つ。`sandbox.filesystem.denyWrite` に `.pre-commit-config.yaml`・`docker-compose.yml`・`.env` と、ステップ 1 で決めた refs・`packed-refs` の形がある | 2 つを allow に戻した複製・denyWrite から `.env` を消した複製がそれぞれ不合格 |
| TC-R1 | AC8 | 今までの見張りと起動役のテストが通る: `test_pretooluse_guard_matrix.sh`・`test_pretooluse_container_guard.sh`・`test_pretooluse_checkout_guard.sh`・`test_pretooluse_push_guard.sh`・`test_pretooluse_worktree_guard.sh`・`test_guard_must_stop_cases.sh`・`test_guard_bash_oracle.sh`・`test_guard_corpus_diff.sh`・`test_i599_unreviewed_scripts.sh`・`test_i468_lint_frontend.sh` | （回帰の確かめ。FG は各テストの持つもの） |

TC-S1（サンドボックスの書き込みの禁止の実測）は手動テスト No.1（設定の再読み込みの後のセッションでしか確かめられない）。

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i600_git_docker_configs.sh
bash scripts/claude/tests/test_settings_permissions.sh
bash scripts/claude/tests/test_i599_unreviewed_scripts.sh
bash scripts/claude/tests/test_i468_lint_frontend.sh
bash scripts/claude/tests/test_guard_must_stop_cases.sh
bash -n .claude/hooks/reviewed-hook.sh
bash -n scripts/claude/lint-frontend.sh
python3 -m py_compile .claude/hooks/unreviewed.py
python3 -m py_compile scripts/claude/hooks/pretooluse_guard.py
```

## 実行記録
- 2026-12-07 plan: 新しい TC はすべて実装の後でないと動かない（見張り・起動役・設定を変える前）ため、実装前のため未実行
- 2026-12-07 implement: `test_i600_git_docker_configs.sh` pass=47 fail=0（TC-D1〜D10・TC-G1〜G7 と FG・ヒアドキュメントの本文と compose の設定ファイルが無いときのケースを足した。TC-D3 の通る形は `--env-file base.env`〔サンドボックスの中では `.env` を読めない〕）／`test_settings_permissions.sh` pass=39／`test_i599_unreviewed_scripts.sh` pass=66（TC-L1・TC-L2）／`test_i468_lint_frontend.sh` pass=21（TC-L3・TC-L4）／TC-R1 は下の行
- 2026-12-07 fix-loop（CI の Harness Tests の失敗・run 47739715008）: なぜ: `test_pretooluse_container_guard.sh` A43 が `-C` の行き先を手元の primary の絶対パスで決め打ちしていて、CI ではプロジェクトの外になり I600 で止まった（見張りは設計どおり）。何を変えた: 行き先を `$REPO_ROOT` にした（A43 の目的は変えない）。セキュリティ: 見張りは変えていない。次回: テストの git の行き先は決め打ちせずテストの最上位から作る（同型は grep で 0 件）。確かめた結果: `test_pretooluse_container_guard.sh` pass=785 fail=0
- 2026-12-07 fix-loop（コードレビューの止める指摘 F1〜F5）: なぜ: 見張りの判定が引数の先頭・fetch と pull・`=` の形・cwd の最上位に決め打ちで、`git remote -v set-url`・`git push . X:refs/remotes/…`・`-itv /x:…`・`-v/x`・`docker --config`・入れ子のリポジトリを読み漏らした。何を変えた: remote はオプションの後ろの最初の位置引数を見る・refspec の書き先を push にも当てる・短いオプションのまとめとくっつけた値を読む共通の読み方（`_i600_opt`。build の `-f` も同じ）・docker の `--config` を止める・git が使うリポジトリ（`-C` の行き先と作業フォルダから探す）が primary かそのワークツリーでなければ止める（基準はセッションの最上位 `CLAUDE_PROJECT_DIR`）。セキュリティ: 外で動く git・docker が中で書いた設定・プログラム・鍵を使う道を塞ぐ。次回: 判定は位置の決め打ちでなく引数全体・共通の読み方で見る（後続の検討: 許す形の一覧に寄せる案 B は retro）。確かめた結果: `test_i600_git_docker_configs.sh` pass=60 fail=0（F1〜F5 の TC と FG を足した）
- 2026-12-07 fix-loop（止める指摘 F10・F11）: なぜ: git の場所の求め方が git の探し方と違った（同じコマンドの前の `cd` を追わない・今は無い行き先を見ない・`.git` の無い bare の形を見ない）。何を変えた: 区間をたどって `cd` の場所を追い、確かめられない `cd`（値なし・`~`・`$`・`-`）と `pushd`・`popd` の後ろの git・docker は止める／git の場所が無いときは止める／最上位の探し方で `HEAD`・`objects/`・`refs/` のそろった場所もリポジトリとみなす。TC-G2 の通る形の無い `.claude/worktrees/x` は、ある `frontend` に置き換え、`-C` の外の FG はある外のフォルダで確かめる。次回: 場所の判定は git の探し方に合わせる（後続の検討: 外に出る形だけに当てる案 B・許す形の一覧は retro）。確かめた結果: `test_i600_git_docker_configs.sh` pass=64 fail=0
- 2026-12-07 implement（4-2b・ユーザーが選んだ方式の見直し）: なぜ: つないだ形から git の動く場所を読む判定の漏れ（F10・F16・F17）が 3 周続いた。何を変えた: 判定を、すべての区間が外に出す型（`git`・`gh`・`docker`・`docker-compose`・`python3`、前置きの代入なし）の呼び出しだけに当てる（振り向けの有無は見ず止める側）。`cd` の追跡を消した。単体の git の入れ子・bare・無い行き先の判定は残す。前置きの代入つきの docker の案内はつないだ形でも出す。checkout の G20・G51・G61・G63〜G68・G82・G84・G87・G94・G97・G100・G105、push の XP54・XP75・XP78 の期待を I600 の前の値に戻した。セキュリティ: つないだ形は呼び出し全体が中で動く（手動テスト No.4 で実測）。次回: 外に出るかの公式の決まりに頼る判定は、版ごとに harness-audit で点検する。確かめた結果: `test_i600_git_docker_configs.sh` pass=67 fail=0・checkout pass=140・push pass=93・ほかの見張りのテスト 14 本 rc=0
