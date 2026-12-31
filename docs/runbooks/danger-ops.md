# 危険操作（Danger Ops）ルール

## DB・Redis のデータの操作（承認なし・I725）

DB・Redis のデータの操作は、**場所によらず承認なしで流す**（primary・勉強用の `study`・ほかのワークツリーも同じ。ユーザーの方針 2026-12-09・12-10「GitHub を壊さないことが大前提。そのうえで承認待ちで止まるのを減らす」「例外を作るのではない。基本的に承認なしにする」「全部承認なし」）。どの DB もこの機械の docker の中のデータで、GitHub には届かない。見張りは、コマンドがどの DB に届くかを読まない（届き先を読む判定は抜け道が続いたため・I725 の方式の変更）。

- **対象の操作**: `manage.py flush`・`sqlflush`・`reset_db`・`seed_e2e --flush`・`migrate <app> <移動先>`（巻き戻し）・`loaddata`、`psql`・`dbshell`・`pg_restore`・`dropdb` の破壊的な SQL と流し込み、`redis-cli FLUSHALL`／`FLUSHDB`、Python のコードの ORM の `.delete()`（ストレージ・画像の欄の `.delete()`〔`default_storage.delete()`・`FieldFile.delete()`〕も見分けずに含む。消えるのはこの機械の docker の中だけ・I725 の R6）・一括 `update()`・`bulk_update()`・`call_command('flush')`・`cache.clear()`、`docker compose down -v`・`docker compose rm -v`、独自の管理コマンド。コンテナの中でも、ホストで直接動かしても同じ
- **対象にしない（今までどおり）**: 同じ呼び出しに DB 以外の危険な操作（`rm -rf`・git の取り消せない操作・ファイルの削除のコード〔`shutil.rmtree`・`os.remove` など〕・`docker volume rm|prune`・`docker system prune --volumes`）があれば止める。コンテナの中の確認（`/tmp/` 以外への書き込み・削除・秘密のファイル・外への通信・中身の見えないコードの危ない語・I766）も今までどおり。`docker volume rm|prune` は、この機械のほかの docker のデータまで消すので止める
- **保険の控え**: イシューの初め（`/plan-issue`）に `bash scripts/claude/db-backup.sh I<番号>_before` で今いるワークツリーの DB の控えを取り、close で消す（下の「控え（I597・I725）」）。見張りは控えを確かめない
- **計画書の Danger Ops 欄**: DB・Redis のデータの操作だけなら「無」でよい（流すコマンドを実装の手順に書く）

## 守る側の操作

上の「DB・Redis のデータの操作」に当たらない、下の「例」の操作は、次の 3 つがそろったときだけ実行する。
- **計画書の Danger Ops 欄に書く**（影響範囲・代替案・ロールバック・実行コマンド。形は `docs/plans/templates/plan_template.md`）
- **ユーザーが明示して承認する**（承認の言葉と日付を計画書か `docs/reviews/open/I###_review.md` に残す）
- **実行するコマンドの先頭に `DANGER_OK=1` を付ける**（見張りが承認画面を出す。人は画面で「はい」を押すだけで、コマンドを打たない。下の「`DANGER_OK=1` を付けても人の承認」）

前の 2 つは人の約束で、仕組みが確かめるのは 3 つ目だけ。

## 例
- DB・Redis のデータの操作は I725 から承認なし（上の節）。ここには載せない
- Git: force push / reset --hard / `git clean -f`（`-d`・`-x` の有無を問わない。追跡されていないファイルの削除）/ **未コミット変更があるファイルへの `git checkout/restore <file>`**（コミットから戻す形〔`git checkout HEAD <file>`・`git restore -s`〕はステージ済みの変更も対象・`git rm -f`・`git checkout-index -f`・`git read-tree -u --reset`・`git mv -f` の上書きを含む。そのファイルの未コミットの変更ごと消えるので、一時の変更は Edit ツールで戻す。変更の無いファイルの revert・ブランチの切り替えは普通に行ってよい）/ push の宛先・強制を変える設定（`remote.*.push` を保護ブランチ・`+`・`:` に・`push.default` を `matching`／`upstream`／`tracking` に・`remote.*.mirror true`）/ `clean.requireForce` を偽にする設定 / **秘密情報の検査（pre-commit）を飛ばす `git commit --no-verify`／`-n`・`git push --no-verify`**（I182）
  - rebase は危険操作にしない。rebase の前に commit しておけば `git reflog` から戻せる（push 済みなら GitHub からも）
- Docker: volume rm / prune（`docker volume rm|prune`）・`docker system prune --volumes`（この機械のほかの docker のデータも消す。`down -v`・`compose rm -v` は I725 から承認なし）。ワークツリーの撤去は `scripts/claude/wt-remove.sh` を使い、消す相手を確定できない場合は許可があっても止まる → `docs/runbooks/worktree.md` §4。docker が使えないときにデータを消さずに撤去する合図は `KEEP_DATA=1` で、`DANGER_OK` とは別＝消す操作の許可ではない
- Files: rm -rf（`-f` の無い `rm -r` も同じ。端末につながっていない実行では確認が出ずに全部消える。ホストで一時の場所だけを決まった書き方で消す形〔`/tmp/` の下の 2 段より深いパスか `$TMPDIR/…`。変数・`..`・リンクの先・末尾の `/`・ワイルドカードが無く、呼び出し全体が `rm` 1 つだけの形〕は I774 から承認なし。コンテナの中は承認が要る（前の呼び出しで作ったリンクを見張りが確かめられない）。形の正は `_rm_temp_only`）/ `find -delete`・`find -exec rm`・`xargs rm` / 秘密ファイルの表示・外への送信（下の見張りの 3.）
- ワークツリー（I179）: 別のワークツリーを消す・変更を捨てる操作はしない（決まりの正は `docs/runbooks/worktree.md` §9。撤去は `wt-remove.sh`）

## 控え（I597・I725）

イシューの初め（`/plan-issue`）に、今いるワークツリーの開発の DB の控えを取る（保険。DB の操作を承認なしにしたため・I725）。破壊的なマイグレーション（列の削除など）の前にも取ってよい。Claude は次の入口だけを使う。
- コマンド: `bash scripts/claude/db-backup.sh <イシュー番号>_before`（例: `bash scripts/claude/db-backup.sh I590_before`）。**単体で流す**（前置きの代入・振り向け・`&&` を付けない。理由は下の「外に出すコマンドの書き方」）。名前は英数字・`_`・`-` の 1〜64 文字
- DB のコンテナが動いていないとき（`docker compose ps --status running --services` に `db` の行が無いとき）は、控えを取らずに進めてよい（データが無いか、作り直せる状態）。控えが要るときだけ先に `docker compose up -d --wait db`
- `bash scripts/db_backup.sh` は人の道具（中で同じ入口を呼ぶ）。Claude から流すとサンドボックスの中で `.env` が読めず止まる
- 出力: 今いるワークツリーの直下の `backup_<名前>_<日時>.sql`。`.gitignore` の `backup_*.sql` で git から外れる。`umask 077` で作る（`/mnt/c` の drvfs では権限が付かない）
- 入口の確かめ: `pg_dump` の終了コードが 0・空でない・完了の行 `-- PostgreSQL database dump complete` がある・先頭近くに `\restrict <鍵>` があれば最後の空でない行が同じ鍵の `\unrestrict <鍵>`。どれかが駄目なら、控えのファイル（一時の `backup_partial_*.sql` を含む）を残さず非 0 で止まる
- 控えは Claude が読めない（I805。`.claude/settings.json` の deny `Read(**/backup_*.sql)` がサンドボックスにも入る。中身が文脈と外への送信に入らないように）。中のコマンドからは読めず、中の `rm` でも消せない（`Device or resource busy`）
- 戻すのは、控えを DB のコンテナに運んでから `psql -f`（I725 から承認なし・I805 で替えた。振り向けの `< backup_*.sql` は呼び出し全体がサンドボックスの中で動き、控えを読めない）: `docker compose cp backup_<名前>_<日時>.sql db:/tmp/restore.sql` → `docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres <DB 名> -f /tmp/restore.sql` → `docker compose exec -T db rm /tmp/restore.sql`。コンテナの中で控えを表示しない（`cat` などで中身が文脈に入る）
- 控えは DB の中身の写しなので、close で消す: `bash scripts/claude/db-backup.sh --remove I<番号>`（外で動く入口。消すのは `backup_I<番号>_*.sql` と、強制終了などで残りうる `backup_partial_*.sql` だけ・I805）
- コンテナの中に写しを作る回り道（`pg_dump -f /tmp/…` → `docker compose cp`）はしない

## サンドボックス（第 1 層・I430）

Bash のコマンドは、Claude Code の公式のサンドボックス（`.claude/settings.json` の `sandbox`・https://code.claude.com/docs/en/sandboxing.md ）の中で動き、次の範囲に閉じ込められる。サンドボックスの中のコマンドも自動では許可しない（`autoAllowBashIfSandboxed: false`・I805）: 自動モードでは審査（classifier）に回り、通常モードでは allow に無いコマンドに承認の画面が出る。見張りは、公式と GitHub で止まらない漏れだけを見る（下の「見張りの扱い」）。

- **書き込み**: 作業ディレクトリの下と一時ディレクトリだけ（リンクされたワークツリーでは共有の `.git` も。`hooks/`・`config` は不可）。`.claude/worktrees/` は `denyWrite` で書けない（primary のセッションから他のワークツリーを守る）。設定ファイル（`.claude/` の settings・`.mcp.json`）は Claude Code が書き込みを拒む
- **読み取り**: ほぼ全体。ただし `.claude/settings.json` の Read の deny の場所（`.env` など）と、`sandbox.filesystem.denyRead` の場所（GitHub App の鍵 `~/.config/github-app`・鍵の控え `~/.cache/github-app`）は読めない
- **通信**: どこにもつながらない（`allowedDomains: []`・`strictAllowlist: true`）
- **鍵の環境変数**: `sandbox.credentials.envVars` の名前（`VSCODE_GIT_IPC_AUTH_TOKEN` など）は中のコマンドから見えない（I805）。外に出すコマンド（git・gh・docker）には効かないので、git の資格情報の受け渡しは壊れない
- **外での再実行はしない**（`allowUnsandboxedCommands: false`）。道具（bubblewrap・socat）が無いと Claude Code が起動しない（`failIfUnavailable: true`。入れ方は `docs/runbooks/onboarding.md`）
- **外に出すコマンド**（`excludedCommands`）: `docker`・`docker-compose`・`gh`・`git`・`python3 .claude/hooks/unreviewed.py run *`（スクリプトの起動役・I599）。中では動かないものだけ（docker は両立しない・gh と git は鍵の控えを読み書きする・git は設定ファイルの違うブランチへの切り替えで `.claude/settings.json` を書き換える・起動役が動かすスクリプトはレビュー役の `claude -p` と gh を使う）。外に出したコマンドも、許可の設定・見張り・auto モードの判定役が今までどおり見る
  - **外に出す一覧に一般のインタプリタ・シェル（`bash *`・`sh *`・`python3 *` など）を足さない**（書いたファイルを外で動かせる。`scripts/claude/tests/test_settings_permissions.sh` が止める）
  - **`scripts/claude/` のスクリプトは既定でサンドボックスの中で動く**（I599）。`bash scripts/claude/…` はそのままでは外に出す型に当たらない（新しく書いた・書き換えたスクリプトも、どんな書き方でも中）
    - 外で動く必要のあるスクリプト（gh・`claude -p`・docker を使う入口）だけを、**起動役** `python3 .claude/hooks/unreviewed.py run <名前> <引数…>` が外で動かす。一覧は `.claude/hooks/unreviewed.py` の `OUTSIDE_SCRIPTS`（`code-review.sh`・`issue-source.sh`・`adversarial-review.sh` など 16 本）。起動役は、このブランチが develop から分かれた時点（`git merge-base HEAD refs/remotes/origin/develop`＝BASE）の**写し**（`~/.cache/claude-reviewed-snapshots/<コミット>/`。作り方の正は `.claude/hooks/reviewed-hook.sh` の `reviewed_snapshot`）の入口を、作業フォルダをプロジェクトの最上位にして動かす（I615）。だから `scripts/claude/` を変えたブランチでも入口は外で動き、書き換えた中身は外で動かない。ただし、流す入口・その**部品**（入口が読み込む・呼ぶ `scripts/claude/` の直下のファイル。注釈と表示の行を除いた本文からたどる）・使うレビュー役の定義（`.claude/agents/*.md`）のどれかがブランチで変わっている（BASE との差・追跡していない新規・git が無視するファイル）ときは、動かさずに理由と案内を出して終了コード 75 で終わる。**審査の入口**（`code-review.sh`・`adversarial-review.sh`・`plan-issue-review.sh`・`fix-diagnosis-review.sh`・`issue-review.sh`。一覧は `.claude/hooks/unreviewed.py` の `REVIEW_ENTRIES`）は例外で、写しに `scripts/claude/reviewer-agents-lib.sh` があれば、ブランチで変えていても 75 にせず写しの版で流す（レビュー役の定義とレビューの決まりも写しの版。ブランチの変更はマージの後に効く・I593）。基準を求められない・写しを作れないときも 75。サンドボックスの中で動いたら終了コード 4
    - 見張りは、単体の形の `bash scripts/claude/<一覧の名前> <引数…>`（`$`・バッククォート・かっこ・`;`・`&`・`|`・`<`・`>`・ワイルドカード〔`*`・`?`・`[`〕・改行・前置きの代入なし、プロジェクトの最上位で）を起動役の形に付け替える（承認の画面は出ない）。だから**スクリプトは今までどおり `bash scripts/claude/<名前> …` を単体で流す**。読み切れない形は何もしない（中で動く＝gh などは失敗する）。出力を `$(…)` で受けたい・変数を渡したいときは、単体で流して出力を読み、次のコマンドに値をそのまま書く。スキル・サブエージェントの定義に包んだ形を書くと `test_i599_unreviewed_scripts.sh` の TC-18 が落ちる。引数にワイルドカードの文字がどうしても要るとき（`check-permission-prompt.sh` に渡すコマンドなど）は、人が `!` で流す
    - 起動役を、つなぎ・置き換え・振り向け・前置きつき、またはプロジェクトの最上位でない場所（`cd` の後）で流すと、見張りが止める
    - 起動役・判定は `.claude/hooks/` に置く（サンドボックスから書けず、Edit は承認が要る）。**外で動く必要のある入口を足すときは `OUTSIDE_SCRIPTS` に足す**（足し忘れは中で動いて失敗するので気づける）。一覧を見直すときは `grep -lE '(^|[^a-z_-])(gh|claude|docker|curl)( |$)' scripts/claude/*.sh`
    - **起動役が終了コード 75 で止まり `! bash scripts/claude/<名前> …` を案内したときだけ**、ユーザーにそのコマンドで流してもらい、その結果をその周の正式な結果にする（I615）。入口か部品・レビュー役の定義を変えたブランチでは、その入口だけ周ごとに毎回こうなる（古い版を自動で流さない。2 回流すと敵対的レビューの周の上限を使い切り、2 回目は差分だけを見て何もレビューしないため）。ほかの入口は写しで自動で動く。審査の入口が 75 になるのは、写しにその入口が無い・写しを作れない・写しに新しい仕組みが無い（I593 のマージ前の BASE）ときだけで、`!` で流した作業ツリーの版の審査は記録の高リスク判定が YES になる（I593）
    - **審査の入口の引数・出力の形を変えるときは 2 段で変える**（I593）: 写しの版（変更前）がブランチのスキルから呼ばれるので、新しい引数・出力に頼るスキルの変更は、古い形も受ける入口の変更をマージした後の PR で行う
    - `scripts/claude/test-session.sh` は、引数を見て「外で起こす」か「止めて `!` を案内する」かだけを決める（承認の画面は出ない・I813）。通す引数の表の正は `.claude/hooks/unreviewed.py` の `TS_WITH_VALUE`・`TS_NO_VALUE`・`TS_PERMISSION_MODES`。ブランチの `.claude/settings.json` は `--setting-sources user,project` で読ませる（変えていても止まらない）。`--settings` は、相対の `denyWrite` の基準が設定ファイルのフォルダにずれるので使わない（止まる）
    - `scripts/claude/code-review.sh` は、レビュー前の中身があるとき、自動テスト文書の決定論ゲートの `bash scripts/claude/tests/test_*.sh` を手元で流さない（CI の Harness Tests が流す）
  - **フックは起動役を通す**: `.claude/settings.json` の `hooks` の `command` はすべて `bash "$CLAUDE_PROJECT_DIR"/.claude/hooks/reviewed-hook.sh scripts/claude/hooks/<名前>.py`。フックはいつも分かれた時点の写し（入口の起動役と同じ `~/.cache/claude-reviewed-snapshots/<コミット>/`。I610 までの `~/.cache/claude-reviewed-hooks/` は使わなくなったので消してよい）で動かす。写しは一時フォルダから置き換え、置いてある写しを消さない（I615）。**見張りを直すイシューでは、直した見張りが効くのはマージの後**（確かめは CI の決定論のテスト。`scripts/claude/tests/test_settings_permissions.sh` が起動役を通らないフックを止める）
  - 受け入れた残り（plan_I599.md 8）: Claude Code の版が変わり、見張りの付け替え（`updatedInput`）の後のコマンドで外に出すかが決まらなくなる（中で動く側に崩れるので安全。`docs/runbooks/harness-audit.md` で点検）／git が無視するフォルダ（`.venv`・`__pycache__`）の中の書き換え（わざと避ける形）／基準を求められないときはフックの起動役が作業ツリーのフックを動かす（フック全体を止めると見張りを直せなくなるため）。`origin/develop` の参照の書き換えと、外で動く git・docker が読む設定は I600 で塞いだ（下の「外で動く git・docker・gh の守り」）

### 外で動く git・docker・gh の守り（I600・I710・I712）

git・docker・docker-compose は外で動くので、それが読む設定ファイル・基準の参照を中から書き換えると、人の見ていない中身が外で動く。次で守る（plan_I600.md・plan_I710.md）。
- **人の承認**: `.pre-commit-config.yaml`（git commit のたびに外で動くフックの一覧）と `docker-compose.yml`（コンテナの作り方・ホストのマウント）の Edit は、毎回人の承認が要る（`.claude/settings.json` の `ask`）。Bash からは書けない（`sandbox.filesystem.denyWrite`）。最上位の `.env`（compose の `COMPOSE_` の変数を読む）と、追跡の参照（`.git/refs/remotes`・`.git/packed-refs`。起動役の基準 `refs/remotes/origin/develop`）も `denyWrite`
  - compose に別のファイルを読む書き方（最上位の `include:`・サービスの `extends:` の `file:`）を足したくなったら、そのファイルも `denyWrite` に入れる計画を立てる（今は見張りが止める）
- **基準は完全な名前**: 起動役の基準は `refs/remotes/origin/develop`（短い `origin/develop` は、中から作れるローカルのブランチ `refs/heads/origin/develop` が先に当たる）
- **pre-commit の ESLint**: 入口は起動役（`python3 -I .claude/hooks/unreviewed.py run lint-frontend.sh`）で、ブランチで変えていても develop から分かれた時点の写しの版で流す（`SNAPSHOT_ALWAYS`）。ホストの `frontend/` では流さない（Docker が使えなければ止める）。最上位に compose の別名のファイルがある・`.env` に `COMPOSE_` の行があるときは docker を呼ばずに止まる（I710）
- **起動役の git**: `refs/replace`・`info/grafts`（共有の `.git` の中・中から書ける）を無効にして呼ぶ（`--no-replace-objects`・`GIT_GRAFT_FILE=/dev/null`・I710）
- **見張りは許す形の一覧に照らす**（I710。承認の選択肢を出さず止める。`DANGER_OK=1` でも外さない）: git・docker・docker-compose のコマンドは、外で動くか中で動くかを読み分けず、すべて `scripts/claude/hooks/pretooluse_guard.py` の一覧（git は `_GIT_ALLOW`・起動のオプションは `_GIT_SAFE_GLOBAL`、compose は `_COMPOSE_ALLOW`、compose でない docker は `_DOCKER_ALLOW`）に照らす。一覧の正は見張りで、ここには写さない。一覧はサブコマンドごとに、使ってよいオプション（完全一致。略した書き方は止まる）と位置引数の形（リモートは `origin` だけ・`config`・`remote`・`tag`・`worktree` は読み取りの形だけなど）を並べ、一覧に無い形・読めない形は止める。危険操作・確認の判定が受け持つ形（`push --force`・`reset --hard`・`docker compose down -v`・`docker volume rm` など）は一覧に入っていて、今までどおり `DANGER_OK=1` で承認に進む
  - 読み方: 区切り（`&&`・`;`・`|` など）ごとに見る。先頭のかっこ・`if`・`then` などは外して読む。前置きの代入（`X=1 git …`。先頭の `DANGER_OK=1` だけは可）・包みの語（`time`・`timeout`・`env`・`xargs`・`sudo` など）の後ろの git・docker、`\;` などの区切りの印・引用符で囲んだ区切りと git・docker が同じ呼び出しにある形は止める
  - 変数: `--` より前の位置引数に `$`・バッククォートがあれば止める（値を取るオプションの値〔`-m "$(…)"`・`--format=…`〕は通す）。パスを取る書き込みの命令（`add`・`mv`・`rm`・`checkout`・`restore`・`reset`・`clean`・`stash push`）は `--` の後ろの変数も止める。`add`・`reset` はインデックスだけを書く（作業ツリーのファイルは書かない）ので、守っているパスは止めず、秘密のパス・変数・ワイルドカードだけを確かめる
  - 守っているパス（必須防御条件 D1〜D4・plan_I710.md 4-2b）: 外で動く git・docker はサンドボックスの読み取り禁止・書き込み禁止の外で動くので、`add -f`・`diff`/`grep` の `--no-index`・作業ツリーの外のパスの `diff`・秘密のファイルの `commit -F`・振り向けの元（`< .env`）は止める。最上位の `.pre-commit-config.yaml`・`docker-compose.yml`・`.env`・compose の別名のファイルと `.git`・`.claude` の下を指すパス・書き出す先（`--output`・`archive -o`・`docker compose cp` のホスト側・振り向けの `>`）は止め、書き出す先は作業ツリーの最上位か一時フォルダ（`$TMPDIR`・`/tmp`）の中だけ。`-C` がセッションの作業ツリーでないリポジトリ（primary・ほかのワークツリー）を指すときは読み取りの命令だけ通す
  - docker を直接使う形は読み取り（`ps`・`inspect`・`images`・`logs` など）と危険操作の判定が受け持つ形（`volume rm`・`system prune`）だけ。`docker run`・`exec`・`build`・`cp` は止める（compose を使う）。`docker compose run` に `-v`・`--mount`・`--privileged` などは入れない
  - ファイルの中身を見る判定（I600 から残す・理由に「I600」と出る）: ワークツリーの `.git`・管理フォルダの `commondir`・`gitdir` が primary の `.git` を指していない・git が使うリポジトリ（`-C` の行き先・作業フォルダから、`.git` と bare とワークツリーの管理フォルダの形を探す）が primary かそのワークツリーでない・その場所が今は無い。compose の設定の差し替え（最上位の `compose.yml` などの別名や override のファイル・`--env-file` か最上位の `.env` の `COMPOSE_` の行・作業フォルダが最上位でない・`include`・`extends` の `file`）
  - 止まったときの直し方: 値は変数でなくそのまま書く・パスは `--` の後ろに書く・git・docker は単体で流す（前置きの代入・包みの語を付けない）。ループで git に変数を渡す処理はスクリプト（`scripts/claude/` の下。中で動く）にまとめる（例: close の `scripts/claude/close-move-records.sh`）。一覧に無い操作が要るときは人が `!` で流す
  - 一覧を足す・変えるときは、`scripts/claude/tests/test_i710_guard_allowlist.sh` に止まる形・通る形を足す。外のコマンドを動かす・設定を書く・作業ツリーの外を読み書きするオプションは入れない（`plan_I710.md` 4-2）
- **gh も許す形の一覧に照らす**（I712。理由に「I712」と出る）: gh は外で動き（`excludedCommands` の `gh *`）、設定の別名（`gh alias set --shell`・`!` で始まる別名）・拡張（`gh extension install`）・ブラウザの設定（`gh config set browser` と `--web`・`gh browse`）で外のコマンドを動かせる（plan_I712.md 調査結果 2 で実測。前置きの代入つきの gh は中で動いて鍵を読めない）。一覧は見張りの `_GH_ALLOW`・`_GH_TOP`（正は見張り・ここには写さない）で、サブコマンドごとに使ってよいオプションを並べる
  - 入れないもの: `alias set`・`alias import`・`extension`・`config`・`browse`・`pr checkout`・`repo clone`・`run download` など一覧に無いサブコマンド（別名・拡張の名前を含む）・`--web`・`--editor`・`--delete-branch`（作業ツリーを書き換える）・create の `--template`・`--recover`（別のファイルを読む）・`--hostname`・api の URL（別の行き先への通信）・api の `--verbose`。GitHub の権限で守る操作（`pr merge`・`pr review`・api の書き込み）は入れる
  - 値の確かめ: 読み込むファイル（`--body-file`・`-F`・api の `--input`・`-F key=@…`）は作業ツリーか一時フォルダの中の秘密でないファイルだけ（リンクは行き先で見る）。`-R` は `OWNER/REPO` だけ。`--jq` の式に `env`・`$ENV` は止める（外で動く gh の環境変数に App の鍵がある）。gh は作業フォルダで git を外で動かすので、作業フォルダのリポジトリも git と同じく確かめる
  - 確認の判定（I223）が受け持つ、鍵を表示する auth の形は一覧に入っていて、今までどおり確認になる
  - 一覧を足す・変えるときは、`scripts/claude/tests/test_i712_guard_gh.sh` に止まる形・通る形を足す
- **一時のリポジトリでの git**（テストなど）は、スクリプトの中（`bash <ファイル>`）で流す（中で動くので外の設定を使わない）。どうしても外で要るときは人が `!` で流す
- 受け入れた残り（plan_I600.md 8）: 計画書の 8 の表の「受け入れ」の行（`--volumes-from`・`--network=host` など）

### 外に出すコマンドの書き方（Bash を 1 つずつ流す理由）

外に出るのは、1 回の呼び出しの中のコマンドが**すべて**一覧に当たるときだけ。次のどれかが入ると呼び出し全体がサンドボックスの中で動く（公式 sandboxing）。
- 一覧に無いコマンドとのつなぎ（`&&`・`;`・`|`。例: `git checkout X && npm …`・`gh … | head`）
- 振り向け（`>`・`>>`）・`$(…)`・`cd`
- 前置きの代入（`X=1 bash scripts/claude/…`）
- 起動役に付け替える形（`bash scripts/claude/<名前> …`）で、引数を英数字以外（`-`・`.`・`/` など）で区切った語が、外に出す型 `python3 .claude/hooks/unreviewed.py run *` の語（`python3`・`claude`・`hooks`・`unreviewed`・`py`・`run`）と大文字小文字を問わず一致するとき。例: 指示の文の `run`・`Claude Code`、`--settings .claude/settings.json`、`/tmp/claude-1000/…` の場所、`--dry-run`。公式の文書には無く、I809 で観測した Claude Code 本体の動き（版で変わりうる）。起動役は終了コード 4（中で動いている）で終わる。直し方: 指示の文は言い換える（run → execute など）。ブランチの設定は `--setting-sources user,project` で読ませる。ファイルは語を含まない場所に置く

中で動くと、`gh` は App の鍵が読めず失敗する（「鍵を受け取れません」）。`git` の切り替えは `.claude/settings.json` だけが古く残り（`error: unable to unlink old '.claude/settings.json'`）、作業ツリーの確かめが DIRTY になる。

決まり:
- `gh`・`git`・`docker`・`bash scripts/claude/<名前>`（見張りが起動役に付け替える形）は 1 回の呼び出しで単体で流す。`; echo "exit=$?"` も付けない
- 値は前置きの代入ではなく引数で渡す
- git・docker・gh の引数に変数（`$`）を使わない（`--` の後ろのパスは読み取りの命令なら可）・前置きの代入と `time` などの包みの語を付けない（I710・I712。見張りの許す形の一覧が止める）
- 出力を絞りたいときは、ファイルに書く道具の引数（`--body-file` など）か、後から Read ツールで読む
- git どうしのつなぎ（`git fetch … && git checkout …`）は外で動くのでよい
- **作業ツリーを書き換える git の操作**（`checkout`・`switch`・`merge`・`pull`・`rebase`・`reset`・`restore`・`revert`・`cherry-pick`・`am`・`apply`・`stash`〔`list`・`show` を除く〕）を、中で動く形（git・gh・docker 以外とのつなぎ・`|`・`>`・`<`・`&`・`$(…)`・バッククォート・前置きの代入・`cd`・`timeout` など）で流すと、見張りが止める（I615。中で動くと中から書けない `.claude/hooks/` などで途中で止まり、HEAD が動かないままほかのファイルだけ書き換わる・I586）。`DANGER_OK=1` の前置きはこの判定にかけない。途中で止まったときの戻し（`git reset --hard` など未コミットの変更を捨てる操作）は、今までどおりユーザーに `!` で流してもらう

`.claude/settings.json` だけが古く残ったときの戻し方:
1. `git diff .claude/settings.json` の差分が、切り替える前のブランチの中身だけ（自分の未コミットの変更が無い）ことを確かめる
2. git を単体で `git checkout -- .claude/settings.json` と流す
3. 自分の変更が混ざっていれば、Edit で切り替え先の中身に合わせる

公式・GitHub に任せて、見張りから消した判定（I430）:

| 消した判定 | 代わりに止めるもの |
|---|---|
| Bash での別のワークツリー・primary への書き込み（と「絶対パス宛先のみ検査」の警告） | サンドボックスの書き込みの制限・`denyWrite: [".claude/worktrees"]` |
| develop／main への push・宛先の決まらない push の確認・`git push --repo` | GitHub のブランチ保護（PR 必須・bypass 不可・Restrict who can push。bot は push・マージできない）と `.claude/settings.json` の deny |
| サンドボックスの中で動く呼び出しの外部への送信の確認（メール・celery・OpenAI・API のパス・通信・外部コマンド・I774） | サンドボックスの通信の制限（`allowedDomains: []`・`strictAllowlist: true`）。中のコードから docker のソケットに届かない（I774 の計画の調査結果 10） |
| fork（外部）の PR の取り込み（`gh pr checkout`・`gh co`）・マージ・ready・edit・update-branch・承認 | 取り込みは `.claude/settings.json` の deny（前方一致なので `gh -R x pr checkout` のようにオプションを挟んだ形には当たらない。意図的な回避は対象外）。I712 から `gh pr checkout`・`gh co` は見張りの一覧でも止まる（オプション・別名を挟んだ形も）。マージ・承認は GitHub（Code Owners の承認だけが数えられ、bot はマージできない）。手順は下の「外部（fork）からの PR の扱い」 |

## 防ぎたい被害と守りの層（I774）

守りは 5 つの層（サンドボックス・許可の一覧〔`.claude/settings.json` の allow/ask/deny〕・見張り・危険操作の承認〔`DANGER_OK=1`〕・GitHub）。防ぎたい被害は次の 5 つ（ユーザーの判断・2026-12-15 の #774 の設計確認メモ）。
- ア．GitHub を壊す（保護ブランチ・リモートのブランチ・公開した履歴）
- イ．手元で戻せなくなる（未コミットの作業・ファイル・docker の volume）
- ウ．秘密が漏れる・外へ送る（`.env`・鍵・メール・OpenAI）
- エ．レビューを通らない中身がサンドボックスの外で動く・develop に入る
- オ．開発環境を壊す（別のワークツリー・primary・この機械のほかのデータ）

| 被害 | 操作の例 | サンドボックス | 許可の一覧 | 見張り | 危険操作の承認 | GitHub | 残す理由・穴 |
|---|---|---|---|---|---|---|---|
| ア | develop／main への push・保護ブランチの削除 | ー（git は外で動く） | deny（`git push origin develop` など） | 許す形の一覧（I710） | ー | ブランチ保護（PR 必須・bypass 不可） | GitHub が最後の守り |
| ア | 作業ブランチへの force push・リモートのブランチの削除 | ー | deny（`--force*`） | 危険操作・確認 | 要 | 作業ブランチは守らない | 見張りだけが作業ブランチを守るので残す |
| イ | `rm -r`・`find -delete`・`git reset --hard`・`git clean -f` | 書けるのは作業ツリーと一時の場所だけ（作業ツリーは消せる） | allow に無い（自動モードの審査に回る・I805） | 危険操作（ホストで一時の場所だけを消す形は通す・I774） | 要 | push 済みの分だけ戻せる | 取り消せないので二重の守りとして残す |
| イ | docker の volume の削除 | ー（docker は外で動く） | ー | 危険操作 | 要 | ー | 見張りだけ |
| ウ | 中で動く `.env` の読み出し・メール・OpenAI への送信 | 読み取りの拒否・通信の制限（`allowedDomains: []`・`strictAllowlist: true`）。中から docker のソケットに届かない | deny（`Read(**/.env)` など） | 確認しない（I762・I774） | ー | ー | サンドボックスに任せた（下の「消した判定」の表） |
| ウ | コンテナの中の送信・秘密の表示（`docker compose exec`） | ー（外で動く。コンテナは秘密の環境変数と絞られていない通信を持つ） | ー | 確認 | ー | ー | **穴**: 見張りの確認だけが守る。直す後続: #787 |
| ウ | 秘密のコミット・push | ー | ー | `--no-verify` は危険操作 | 要 | push protection・CI の detect-secrets | 公開は取り消せないので残す |
| エ | レビュー前のスクリプトを外で動かす・ワークフローの書き換え | 中で動く（外の入口は写しで動かす・I615） | ask（`.secrets.baseline`） | 停止（起動役の判定・I813）・確認（`_edit_risky`） | ー | CI・レビュー・ブランチ保護 | 見張りだけが外で動く前に止める |
| オ | 別のワークツリー・primary への書き込み | 書き込みの制限・`denyWrite` | ー | Edit 系だけ停止 | ー | ー | Edit 系はサンドボックスを通らないので残す |
| オ | `rm -rf /`・`mkfs`・`dd`・`shred` | 書けない場所は消せない | deny（先頭の一致だけ） | 常に停止 | 解除不可 | ー | deny は `bash -c '…'`・コンテナの中に当たらないので残す |

**層の分担の決まり（削るほう・I774）**: 見張りに判定を足す決まり（下の「見張りに判定を足すときの決まり」）と対にして、外すときは次で決める。
- 外す条件: ほかの層が同じ形を止めることを流して確かめた、かつ見張りでしか防げなかった事故の例が無い（`docs/issues/closed/`・`docs/reviews/closed/` を探す）
- 残す条件: ほかの層で表せない・ほかの層で止まるか確かめられない・取り消せない被害の二重の守り
- 外したら、下の「公式・GitHub に任せて、見張りから消した判定」の表に行を足す
- 代わりの層の設定を広げる計画（`sandbox.network` の宛先・`excludedCommands` を足す）では、その層に任せて外した判定（I762 の秘密の表示・I774 の外部への送信〔`_SANDBOX_COVERED_RE`〕）を戻すかを計画に書く

## 記事「Rethinking Claude Code best practices」との照合（I805）

I801 の照合（`docs/proposals/I801_bp_article_audit.md`）で記事と違った守りの 11 点の扱い（2026-12-18・設計確認メモはイシュー #805）。方針: BP と開発効率の両方で最善にし、記事の勧めに合わせるべきものは影響が大きくても直す。

| No | 項目 | 扱い | 理由・場所 |
|---|---|---|---|
| 1 | 自動モードの審査を素通りさせる広い allow（`rm`・`git push`・`gh issue`・`psql`・`docker compose exec` など） | 直した | allow に当たるコマンドは審査を通らずに即決する（公式 permission-modes）。状態を変えるものを消し、読むだけ（`ls`・`git status`・`gh pr view` など）を残した。Edit の allow は自動モードでは効き方が変わらないので残した |
| 2 | `autoAllowBashIfSandboxed` | 直した（`false`） | サンドボックスの中で未コミットの作業を消す操作も審査に回す。自動モードで増えるのは待ち時間だけ |
| 3 | `autoMode.classifyAllShell` | 今のまま（入れない） | 記事でも任意。1・2 の後に審査を通らないのは読むだけの allow だけで、入れても守りは増えず待ち時間だけ増える |
| 4 | ホームの鍵の Read の禁止 | 直した | リポジトリの deny（`Read(~/.ssh/**)` など 8 つ）と、利用者の設定に貼る行（下の「利用者の設定に貼る行」） |
| 5 | 鍵の環境変数 | 直した | `sandbox.credentials.envVars` |
| 6 | git が無視する秘密のファイル | 直した（Read だけ） | `Read(**/backup_*.sql)`・`Read(**/e2e/.auth/**)`・`Read(**/backend/logs/**)`。Edit の deny は入れない（設計確認メモの「Edit も」と違う。Edit の deny はサンドボックスの書き込みの拒否にも入り、控えの片付けを止める。漏れを防ぐ目的は Read で満たす）。控えの消し方・戻し方は上の「控え」 |
| 7 | `git stash drop`・`git stash clear` | 直した（deny） | 取り消せない。見張りは変えていない |
| 8 | フックと確かめのスクリプトの編集の禁止 | 今のまま | フックは `.claude/hooks/reviewed-hook.sh` が develop から分かれた時点の写しで動かし、審査の入口も写しの版（`docs/runbooks/review-rules.md`）なので、作業の中で書き換えてもマージまで効かない。deny を足すとハーネスのイシューが進められない |
| 9 | `gh pr merge` | 直した（deny） | 今まではブランチ保護の 1 層だけだった |
| 10 | ブランチ保護の「Require conversation resolution before merging」 | 直した（develop・main で ON・ユーザーが画面で操作） | `docs/runbooks/branch-protection-setup.md` §1 |
| 11 | main に CODEOWNERS が無い | 今のまま | main から作ったブランチには CI が無く、CODEOWNERS だけを入れる PR はマージできない（`branch-protection-setup.md`「main の制約」）。最初の develop → main の PR で解消する。それまでは承認 1 件必須とマージできるのはユーザーだけで守る |

### 利用者の設定に貼る行（I805・ユーザーが行う）

Claude は利用者の設定（`~/.claude/settings.json`）に書けない（Claude Code が保護し、サンドボックスの書き込みの禁止にも当たる）。ほかのリポジトリのセッションでもホームの鍵を Read ツールで読ませないため、ユーザーが貼る。
1. 写しを取る: `! cp ~/.claude/settings.json ~/.claude/settings.json.bak_I805`
2. `permissions.deny` に次を足す（`permissions` が無ければ作る）:
   ```json
   "permissions": {
     "deny": [
       "Read(~/.ssh/**)",
       "Read(~/.aws/**)",
       "Read(~/.config/gcloud/**)",
       "Read(~/.azure/**)",
       "Read(~/.gnupg/**)",
       "Read(~/.config/github-app/**)",
       "Read(~/.cache/github-app/**)",
       "Read(~/.claude/.credentials.json)"
     ]
   }
   ```
3. 戻すときは `! cp ~/.claude/settings.json.bak_I805 ~/.claude/settings.json`

## 見張り（pretooluse_guard.py）の扱い（I174）

**確認を出す基準（I200・ユーザーの方針 2026-10-25・10-29）**: 承認画面（確認）を出すのは、次の 3 種類につながる操作だけ。それ以外の普通の開発・検証の操作は確認なしで通す。
- **(A) GitHub の破壊**: force push・`--all`／`--mirror`・push の宛先や強制を変える設定・リモートのブランチの削除（保護ブランチへの push と fork の PR は I430 から GitHub と deny に任せた＝上の「サンドボックス（第 1 層）」）
- **(B) 復旧できない状態**: 未コミットの変更を消す git の操作・ファイルの削除・docker の volume の削除。危険操作は停止し、`DANGER_OK=1` を付けたときだけ確認。DB・Redis のデータの操作は I725 から承認なしで通す（上の「DB・Redis のデータの操作（承認なし・I725）」）
- **(C) 秘密・個人情報の流出**: 秘密情報の表示（サンドボックスの外で動くもの・I762）・外部への送信（メール・celery・OpenAI・`curl` など）・秘密情報を使うワークフローの書き換え・秘密の検査を弱める書き換え（DB の中身をまとめて出す `pg_dump`・`dumpdata` は I766 から確認にしない。本番の環境は無く、出るのは手元の開発のデータだけ）
- **残すと決めたもの**: `.secrets.baseline` の編集（`.claude/settings.json` の `ask`）・見張り自身が失敗して中身を読めないとき（Edit 系・MCP）
- 「安全と確認できない」（コンテナ内の一覧外の操作・読みきれない書き方・見張りの例外）だけを理由には確認しない。**危ない語**（(A)〜(C) につながる語の粗い文字の一致。語の一覧の正は `pretooluse_guard.py` の `_RISKY_WORDS`。ここには写さない）で確認するのは、見張りが中身を読めないとき（コンテナの中の標準入力・パイプで受け取るコード・psql のシェル〔`\!` など〕・読みきれない書き方・構文として読めない Python、安全網、見張りの失敗）だけ。中身が見える操作は、語ではなく何をするか（書く・消す先、通信、秘密のファイル）で判定する（I766）。名前が入るだけの語（`password`・`token`・`secret`・`.env`・`dumpdata`・`pg_dump` など）は、中身が見える操作では見ない。中身の見えないコードでは、語が名前か秘密を出す操作かを区別できないので見る（I766 F2）。中身が見える操作に数えるのは、Python・psql と、どの書き方でも外部のコマンド・コードを動かさない道具の一覧（`_CTR_PLAIN_HEADS`。`rg --pre`・`sort --compress-program` があるので `rg`・`sort` は入れない）と、コンテナの中の読むだけの git（`status`・`log`・`diff` など。外部のコマンドにつながるオプションの無い形）だけ。一覧の外は確認する側

PreToolUse フック（`scripts/claude/hooks/pretooluse_guard.py`）は、コマンドを読み解いてから（行の継続・`;` `&&` `|`・`$(...)`・ヒアドキュメント・`sh -c`・`eval`・`env` などを展開してから）、次の順に判定する。判定の細かい仕様（場所の決め方・コンテナの中で通す形・書き込み先の見方）の正は `pretooluse_guard.py` の docstring とテスト（`scripts/claude/tests/guard_must_stop_cases.txt`）で、ここには写さない。

1. **常に止める（解除不可）**: `rm -rf /` と `rm -rf /*`・mkfs・dd・shred・Edit／Write／MultiEdit／NotebookEdit での別 worktree への書き込み（Bash の書き込みはサンドボックスが止める・I430）。入れ子では、パスを含む最も内側のワークツリーを所有者として判定し、境界を確定できないときは止める（`DANGER_OK=1` でも解除しない・I179）
2. **危険操作として止める**（exit 2。`DANGER_OK=1` を付けたときだけ確認）: 上の「例」のうち、見張りが判定できるもの（git・Docker の volume・削除の各操作と `git commit --no-verify`／`-n`・`git push --no-verify`〔I182〕）。git は `-C`・`cd` の先・`--git-dir`・`GIT_DIR=` の場所で判定する。場所が 1 つに決まらない・戻す対象が読めない、うえにその場所に変更があるときは、推測で通さず確認にする（いちばんありそうな場所で危険に当たれば停止のまま）。判定のために git を実行するのはこのリポジトリとその worktree の中だけで、判定するコマンドの `-c` 等の設定は使わない。ホスト・`docker exec`・`docker compose exec|run`・`docker-compose` のどれで実行しても同じ
3. **人の確認**: サンドボックスの外で動く形の外部への送信（メール送信・celery タスクの起動・登録 API とパスワード再設定依頼 API・OpenAI。中で動く形は I774 から確認しない）と、サンドボックスの外で動く形の秘密情報の表示（コンテナの中の `.env` 等の読み出し・環境変数をまとめて表示する形〔代表: `printenv`・コマンドを包まない `env`・引数なしの `export`。形の正は `_cmd_external`・I444〕・`docker compose config`・`docker inspect`・gh の鍵を出す形・`manage.py diffsettings`〔ホストでも確認〕）、**リモートブランチの削除**（`git push --delete`・`-d`・`<remote> :<ブランチ>`・`--prune`。I182）
4. **`docker compose exec|run` の中の操作**（I200→I766）: 確認にするのは、(a) コンテナの `/tmp/` 以外への書き込み（形の正は `_write_targets`・I454）、(b) `/tmp/` 以外の削除（`rm`・`rmdir`・`unlink`・`truncate`。相対パスは外とみなす）、(c) 秘密のファイル（`.env` など。git で戻せない）を引数・書き先に取る操作、(d) 外への通信のコマンド（`curl`・`wget`・`nc`・`ssh` など）、(e) DB のコンテナのファイルの読み出し（`pg_read_file`）、(f) 見張りが中身を読めないコードの危ない語（上の「確認を出す基準」の最後の項）だけ。テスト・lint・読み取りの `manage.py`・ローカル宛ての `curl` など（形の正は `_container_safe`・I444）は (d)〜(f) を見ない。Python の `os.environ[…] = …`（代入）は秘密の参照に数えない（I774）。形の正は `_container_risky`。`/tmp/` の中かは `..` を正規化して見る。`docker compose cp` は、取り出しは 3. の確認（コピー元がコンテナの `/tmp/` の下でも確認。`/tmp/` のリンクで外を指せる・I774）、送り込みはコピー先が `/tmp/` 以外のときだけ確認（コピー元の中身の語は見ない。動かすときの判定が見る・I766）。素の `docker exec|run` は 2. と 3. の列挙だけで判定する
5. **安全網（最後の層）**: 上の判定が読み落とした書き方（`function f { … }` の本体・`coproc`・`<( )` の中 など）でも、コマンドの位置ごとに上の判定をかけ直す（1. は止める・2. は止める・3.／4. は確認）。読み取りが代替経路に落ちた形は、危ない語があるときだけ確認（I200）

- **見張りが失敗したとき（I182・I200）**: 判定中の例外とメモリの上限（512MB）超えは、Bash のコマンドなら**危ない語があるときだけ確認**、無ければ通す（停止の操作の代表語〔`rm`・`git`・`down`・`volume`・`drop` など〕も語に入れてある）。Edit 系・MCP・コマンドを取り出せないときは**確認**。**20 秒**を超えた・起動できない・異常終了した（exit 0/2 以外）ときは、`.claude/settings.json` のフック設定（`"timeout": 20`・`"onFailure": "block"`。Claude Code の公式の仕組み）で**停止**する。見張りが起動できない（構文の誤り等）と Edit まで止まり、Claude が見張りを直せない。そのときはユーザーが端末で `! git restore scripts/claude/hooks/pretooluse_guard.py` を実行して戻す（`!` はツールを通らないのでフックが動かない）
- **編集の確認（I200）**: ワークフロー（`.github/workflows/**`）と pre-commit の設定（`.pre-commit-config.yaml`）の Edit／Write／MultiEdit は、見張りが書き換えの前と後の中身を比べ、秘密情報・権限・外部送信に関わる語や、検査を弱める語が**増えた**ときだけ確認にする（語の正は見張り。action の版の書き換え・フックの追加は通る）。`.secrets.baseline` は `.claude/settings.json` の `ask`。Dockerfile・`frontend/nginx.conf`・依存のファイル・マイグレーション・`backend/init-db.sql`・`.github/dependabot.yml`・`docker-compose.yml` は確認なし（git で戻せ、CI の監査・レビューで捕まる）
- **見張りを直したら、コミットの前に 4 種類のテストを流す**: `bash scripts/claude/tests/test_guard_bash_oracle.sh` と `bash scripts/claude/tests/test_guard_bash_oracle_2.sh`（本物の bash との突き合わせ。CI の組に分けるため前半・後半の 2 本にした・I733。両方流す）・`bash scripts/claude/tests/test_pretooluse_guard_matrix.sh`（危険な操作 × 書き方の総当たり）・`bash scripts/claude/tests/test_guard_corpus_diff.sh`（過去の作業コマンドで、新しく確認・停止になったものが記録の 1% を超えないか。手元の作業記録を `~/.cache/claude-guard-corpus/` に抜き出して使い、リポジトリには入れない）・`bash scripts/claude/tests/test_guard_must_stop_cases.sh`（止めるべき形の一覧 `scripts/claude/tests/guard_must_stop_cases.txt` で、変更前より弱い判定が無いか。CI でも流れる・I463）。止める形を足したとき・取りこぼしを直したときは、その形を一覧に足す
- **サンドボックスの中の秘密の表示（I762）**: サンドボックスの中で動くコマンド（先頭の語が git・gh・docker・docker-compose でなく、コンテナの中でも起動役〔`unreviewed.py run`〕でもない単純コマンド。呼び出しの最上位のコマンドに、前置きの代入を除いた先頭の語が外の型〔git・gh・docker・docker-compose〕でも包みの語〔`timeout`・`env`・`xargs` など〕でも起動役でもないものが 1 つでもあれば、呼び出し全体が中で動く〔上の「外に出すコマンドの書き方」〕。`<( )`・`>( )` を含む呼び出しと読みきれない書き方は外とみなす・I766。文字のどこかに git などの語があるだけでは外とみなさない）の秘密の表示（`.env` 等の読み出し・`grep -r`・`<` の流し込み・環境変数の表示と展開・Python のコードの秘密の参照）は確認にしない。秘密のファイルはサンドボックスの読み取りの拒否（下の deny がサンドボックスにも入る）が読ませず、外への通信は許した宛先だけ（`sandbox.network`）。見張りの確認は二重の守りで、流れを止めるだけだった（ユーザーの判断・2026-12-12）。外部への送信の確認も、中で動く形は I774 から確認にしない（通信の制限が止める）。外で動く形の確認は残す
- **鍵の環境変数を置くとき（I805）**: `.claude/settings.json` の `sandbox.credentials.envVars` に `{"name": "<名前>", "mode": "deny"}` を足す（足さないと中のコマンドから見える）
- **git が無視するファイルの秘密を探すとき（I805）**: `git ls-files --others --ignored --exclude-standard --directory` で一覧を出し、秘密・個人の情報を含むもの（DB の控え・ログインの状態・ログなど）に Read の deny を足す。Edit の deny は足さない（サンドボックスの書き込みの拒否にも入り、消す・書き直す流れを止める）
- **新しい秘密を置くとき**: I762 から、サンドボックスの中の読み出しを止めるのは deny だけになった（見張りは確認しない）。名前を足さないと、中のコマンドで承認も拒否もなく読める。`.claude/settings.json` の deny に名前を足す（`Read(**/<名前>)`・`Edit(**/<名前>)`。Read・Edit の deny は Bash の `cat` などの読み出し・振り向けにも効く〔公式 permissions〕）。リポジトリの外に置くときは `sandbox.filesystem.denyRead` にも場所を足す（I430 で GitHub App の鍵が読めたのを確かめた）。deny は実在する秘密ファイルの名前（`.env`・`.env.e2e`・`.env.local`・`.env.*.local`）に絞ってある（`.env.example` 等の編集を妨げないため）。`scripts/claude/tests/test_settings_permissions.sh` の期待値と、見張りの `_SECRET_PATH_RE`（`pretooluse_guard.py`）に当たるかも合わせる
- **`DANGER_OK=1` を付けても人の承認**: 見張りは承認画面を出す。Claude が自分で `DANGER_OK=1` を付けて通すことはできない（ユーザーの明示の承認を技術的に強制する）。`DANGER_OK=1` が効くのはコマンドの先頭に書いたときだけで、`bash -c 'DANGER_OK=1 …'` のように入れ子の中に書いても解除にならず止まる。最初のコマンドが docker・docker-compose・git・gh のときは、見張りが実行するコマンドを `DANGER_OK=1` を外した形に付け替える（`updatedInput`・I725）。外に出す型（`excludedCommands`）に当たり、承認の後にサンドボックスの外で動く（前置きのままだと中で動いて `.env`・鍵を読めず失敗した・I668）。`DANGER_OK` を自分で読むスクリプト（`wt-remove.sh` など）は付け替えない
- **見張りが判定しないもの**: ホストで実行するシェルスクリプトの中身・コードを経由しない大量更新・secrets のうち上の 3. に当たらない操作（ファイルの編集は settings.json の deny で拒否）・ふだんの `migrate`（前進）で未適用の破壊的マイグレーションが走ること（マイグレーションは PR でレビューし、コンテナ起動時にも自動で走る）・素の `docker exec|run` の中の列挙外の操作。これらは計画書と人の承認で管理する。見張りの脅威モデルは「事故」で、意図的な回避は対象外
- **見張りに判定を足すときの決まり（I430）**: 判定を足す計画では、次の 3 つを計画に書く（決まりの正はここ）。
  1. 足す前に、公式の仕組み（`.claude/settings.json` の deny／ask・サンドボックスの設定）や GitHub の守りで表せないかを書く。表せるなら公式・GitHub を使い、見張りに足さない
  2. 足すなら、実際に起きた事故の例（いつ・どの作業で・何が起きたか）を書く。レビューの「この書き方でもすり抜けられる」だけでは足さない
  3. レビューで見張りへの意図的な回避（普通の書き方の事故では起きない形）の指摘が出たら、Low として一覧（`docs/reviews/backlog/`）に回すだけにし、後続のイシューにしない
- **見張りを避ける書き方を使わない**: 変数・`eval "$VAR"`・base64 などで命令を組み立てる形、コンテナの中で作ったファイルを実行する形は、見張りが中身を判定できない（`docker compose cp` で送ったファイルの中身も、I766 から見張りは見ない）。危険操作や外部送信をこうした書き方で行わない（判定できない部分は auto mode の判断が第 2 層になる）
- **確認を残す理由（I766）**: I766 の見直し（2026-11-15〜12-15 の 1 か月の作業のコマンド約 25,000 件）で、次の確認は画面を出した回数が 0 回だったが、外すと「開発環境を壊す」か「秘密が外に出る」につながるので残す。`git_unsure`（未コミットの作業を消しうる git の操作）・`remote_ask`（手元に無いブランチの push 済みの作業を戻せなくする）・`_ask_if_risky` と読みきれない書き方（`an["unsure"]`）・安全網（見張りが中身を読めないときは止める側に倒す）・`_edit_risky`（秘密が外に出うるワークフローの書き換え・秘密の検査を弱める書き換え）。このとき残した `unreviewed_ask`（試しのセッションの引数）は、I813 で停止に変えた。出ていたのは、コンテナの中の語の確認（91 回→I766 で約 10 回）と外部への送信・秘密の表示（64 回→約 28 回）だった
- **重なりがあるが残す判定（I774）**: `rm -rf /`・`mkfs`・`dd`・`shred` の停止（deny は先頭の一致だけで、`bash -c '…'`・コンテナの中の形に当たらない）・`git commit --no-verify`（push protection・CI の detect-secrets と重なるが、秘密の公開は取り消せない）・`git push --force`（deny とブランチ保護は develop／main だけで、作業ブランチを守らない）

## GitHub から復旧できる範囲（I182）

**前提**: develop/main は GitHub 側で保護され（ブランチ保護・CODEOWNERS・承認必須）、bot は PR を出すだけでマージできない。このため Claude がローカルで壊しても GitHub から復旧でき、失いうるのは push していない手元の変更だけである。手元の見張りやレビューの重さは、この前提で決める（`docs/issues/closed/I181.md` の「前提」）。

**例外（GitHub から復旧できない操作）**: 次の操作は、マージしなくても GitHub 側に取り返しのつかない影響が出る。この範囲の変更は「GitHub が最後の守り」の対象外として扱う。

| 操作 | なぜ復旧できないか | 対策 |
|------|-------------------|------|
| 秘密情報を含むコミットの push | リポジトリは公開なので、push した時点で全世界に公開される。消しても複製・キャッシュが残る | GitHub の push protection（push を拒否）・見張りが `git commit --no-verify`／`-n`・`git push --no-verify` を停止・CI の `Backend Lint & Security`（必須チェック）の detect-secrets（push 後の検出）・下の「秘密情報を push してしまったとき」 |
| ワークフロー（`.github/workflows/`）・秘密情報の検査設定（`.pre-commit-config.yaml`・`.secrets.baseline`）の書き換え | PR を出した時点で、PR 側のワークフローが secrets 付きで動く。検査設定を外すと CI の検出も効かない | 上の「編集の確認」・レビュー観点（`docs/runbooks/review-rules.md`）・CI の検査が外されないことの決定論テスト（`scripts/claude/tests/test_i182_secret_gates.sh`） |
| ワークフローが実行するコード（テスト・`package.json` の scripts・`manage.py` のコマンド 等）の変更 | ワークフローを書き換えなくても、PR 側のコードが CI の中で `GITHUB_TOKEN` に触れる | `ci.yml`・`e2e.yml` の最上位の `permissions: contents: read`（読み取りだけ）。CI の E2E のパスワード（`E2E_TEST_PASSWORD`）は e2e.yml がジョブごとに作る使い捨ての値で、secrets を使わずログは伏せ字（I213・対応不要） |
| リモートブランチの削除（`git push --delete`・`-d`・`<remote> :<ブランチ>`・`--prune`） | 手元に無い（別ワークツリー・別セッションの）ブランチの push 済みの作業は戻せない。PR も閉じる | 見張りが確認にする |
| イシュー・PR への書き込み（`gh issue edit --body-file` 等） | 公開されるが、bot 自身が編集・削除できる | 対策しない（書くのは Claude が書いた記録ファイルで、秘密情報を扱わない） |
| リポジトリ設定の変更・リリースの作成・ワークフローの手動実行 | — | 対策不要（bot に管理権限が無い、または allow に無くふだんの確認が出る） |
| マージ・cherry-pick・rebase で作るコミット | pre-commit（detect-secrets）は `git commit` でしか動かない | 対策しない（push protection と CI の detect-secrets で拾う） |

意図的な回避（`SKIP=detect-secrets`・`core.hooksPath` の書き換え・Bash でのワークフローの書き換え）は対象外（見張りの脅威モデルは「事故」）。

## 秘密情報を push してしまったとき（I182）

1. **すぐにユーザーへ報告し、作業を止める**。
2. **その鍵を発行元で無効化・再発行する**（履歴を書き換えても公開は取り消せないので、無効化が先）。
   - OpenAI・SendGrid の API キー: それぞれの管理画面で失効させ、新しいキーを発行する。
   - Django の `SECRET_KEY`・DB のパスワード: 値を変え、`backend/.env` と本番の設定を更新する。
   - そのほかの鍵も、発行元で失効させてから作り直す。
3. **その後でコミットから消す**。push 前のコミットなら `git commit --amend` や作り直しで消す。push 済みのコミットの書き換えは強制 push（危険操作）なので、計画書と承認で行う。
4. **push protection に拒否されたとき**（`push protection`・`Push cannot contain secrets` などの文言が出る）は、拒否を回避しない（GitHub の「bypass」を使わない）。まだ公開されていないので、該当のコミットから秘密情報を消してから push し直す。

## 外部（fork）からの PR の扱い

public リポジトリのため、第三者（自律 AI エージェントを含む）から fork 経由の PR が届くことがある。外部からのコード寄稿は受け付けない（`CONTRIBUTING.md`）。届いた場合は次の手順で処理する。

1. head リポジトリを確かめる: `gh pr view <PR番号> --json isCrossRepository -q .isCrossRepository` → `true` なら外部 PR（close 段階の最初の `scripts/claude/pr-base-sync.sh` も自動で見分ける）
2. **Actions の実行を承認しない**（fork PR には repository secrets が渡らない）
3. **base 追従・CI 対応・レビューをしない**。**手元に checkout しない**（`.claude/` と hook 本体が相手の版に置き換わり、次の操作でそのコードが実行されるため）。中身は `gh pr diff <PR番号>`・`gh pr view <PR番号>` で読む。`gh pr checkout`・`gh co` は deny で止まるが、`git fetch origin pull/<N>/head` → `git checkout`・`gh pr diff <N> | git apply`・オプションを挟んだ `gh -R … pr checkout` などの別経路は止まらないので行わない。`gh pr ready`・`edit`・`update-branch`・`review --approve` も使わない
4. 方針コメントを付けて close する: `gh pr comment <PR番号> --body-file <file>` → `gh pr close <PR番号>`
5. 対象のイシューは OPEN のまま残し、必要なら通常の流れ（/plan-issue 以降）で自前で実装する
