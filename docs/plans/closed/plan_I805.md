# I805 計画書: 守りの設定を記事の勧めに合わせる（許可・読み取り禁止・サンドボックス）

## 基本情報
- **計画書ID**: plan_I805
- **関連イシュー**: #805
- **Draft PR**: #807
- **作成根拠資料**: docs/issues/open/I805.md（起点イシュー）
- **実装後評価**: docs/reviews/open/I805_review.md
- **作成日**: 2026-12-18

## 1. 背景/目的
- I801 で記事「Rethinking Claude Code best practices」（2026-12-16）とハーネスを照らし合わせ、守りの設定に記事と違う点が 11 点見つかった（本文の 6 点・コメントで同梱した 5 点）。設計確認メモ（2026-12-18）で、直す 8 点・今のまま（理由つき）3 点を決めた。直すものを直し、全 11 点の記録を残す

### 調査結果
**原因の概要**: 守りの設定は、自動モードの審査（classifier）ができる前に「承認の画面を減らす」ために作ったため、広い許可とサンドボックスの自動の許可が残っている。秘密の読み取りの禁止は `.env` の類だけで、後から増えたファイル（DB の控え・ログインの状態）に追いついていない。

**詳細**:
1. 広い許可（`.claude/settings.json:14`〜`:75`）: allow に当たるコマンドは自動モードの審査を通らずに即決する（公式 permission-modes「Actions matching your allow, ask, or deny rules resolve immediately」）。`Bash(git push *)`・`Bash(gh issue *)`・`Bash(rm *)`・`Bash(psql *)`・`Bash(docker compose exec *)` などが該当。自動モードは `Bash(*)`・ワイルドカード付きのインタプリタ（`Bash(python3 scripts/*)`・`Bash(bash scripts/claude/*)` の類）を入るときに自動で外す（同）。今の決定論テスト `scripts/claude/tests/test_settings_permissions.sh` の `to_allow`（I182・I200 の設計）は、逆にこれらが allow にあることを求めている
2. `autoAllowBashIfSandboxed: true`（`.claude/settings.json:202`）: 公式（sandbox-setup・permission-modes）では、v2.1.345 以降は自動モードではこの設定で承認しない（審査に回る）。通常モード（`--permission-mode manual`・`check-permission-prompt.sh`・`tui-capture.sh`）では、サンドボックスの中の Bash を確認なしで通す。今の版は 2.1.352（`claude --version`）。公式はこの設定を利用者の設定・管理の設定・`--settings` で効くものとして挙げており、共有のプロジェクトの設定から効くかは文書に明記が無い（効かない場合でも false は安全側で、`--settings .claude/settings.json` を渡す `check-permission-prompt.sh` では効く）
3. `classifyAllShell`: 利用者の設定か `--settings` だけで効く（公式 settings）。記事でも任意
4. ホームの鍵: Bash にはサンドボックスの資格情報の隠し（v2.1.341 以降の既定）が効くが、Read ツールには効かない（公式 sandbox-setup「To block Claude's Read tool too, add a Read deny rule」）。利用者の設定（`~/.claude/settings.json`）に permissions が無い
5. 環境変数の鍵: 今の環境に `VSCODE_GIT_IPC_AUTH_TOKEN`・`CLOUDSDK_PROXY_PASSWORD`・`CLAUDE_CODE_MESSAGING_TOKEN` がある（名前だけを確かめた・値は見ていない）。形は `sandbox.credentials.envVars: [{"name": "...", "mode": "deny"}]`（公式 sandbox-setup）。サンドボックスの外に出す git・gh・docker には効かない（外は制限なしで動く）ので、git の資格情報の受け渡しは壊れない
6. 無視された秘密のファイル（`git ls-files --others --ignored --exclude-standard --directory`）: 最上位の `backup_*.sql`（`scripts/claude/db-backup.sh:31`。DB の中身）・`e2e/.auth/`（`user_a.json` などログインの状態）・`backend/logs/`（古いログ。今のログは名前付きの保存領域 `backend_logs` の中・`docs/runbooks/common-commands.md:27`）。Read の deny はサンドボックスの読み取りの拒否にも入る（このセッションのサンドボックスの `denyOnly` に `**/.env` などが入っているのを確かめた）。消費する側: `db-backup.sh` は起動役で外で動くので影響なし。E2E はコンテナの中で読むので影響なし。**控えから戻す手順**（`docs/runbooks/danger-ops.md:37` の `psql … < backup_*.sql`）は、振り向けで呼び出し全体がサンドボックスの中で動く（`danger-ops.md:89`）ので読めなくなる → 戻す手順を `docker compose cp`（外で動く）＋ `psql -f` に替える
7. `git stash drop`・`git stash clear`: 手順書・スキル・スクリプトに使う所は無い（`grep -rn "stash drop\|stash clear" docs/runbooks .claude/skills scripts/claude CLAUDE.md` が 0 件）
8. `gh pr merge`: 手順書で使う所は無い（`branch-protection-setup.md:198` の確認 6 は `gh api` でマージ API を直接呼ぶ）。今はブランチ保護（Restrict who can push）だけが止める
9. フックの編集: フックは `.claude/hooks/reviewed-hook.sh` が develop から分かれた時点の写しで動かす（同ファイル 4〜8 行）。審査の入口も写しの版（`docs/runbooks/review-rules.md:88`）。`.claude/hooks/`・`.claude/settings.json` はサンドボックスから書けない
10. スパイク（計画の前に新しいセッションで確かめる）: `bash scripts/claude/test-session.sh` にレビュー前の設定ファイル（`--settings <下書き>`）と `--tools` を渡す形は、起動役の判定（`.claude/hooks/unreviewed.py` の `_test_session_ask`）で承認の対象になり、このセッション（自動モード）では外で起動されずサンドボックスの中で動いて「Not logged in」で終わった（4 回）。引数を許可の表のものだけにした `test-session.sh --model haiku …` と `check-permission-prompt.sh` は外で動いた。→ deny の書き方（`Read(**/backup_*.sql)`・`Read(~/.ssh/**)`）と `credentials.envVars` の効き方は**未実証**。実装ステップ 1 で、ブランチの `.claude/settings.json` を直した後に `check-permission-prompt.sh`（ブランチの設定を `--settings` で読み、通常モードで起こす。このセッションから外で起動できることを確かめた）で確かめ、後のステップを止めるゲートにする
11. 確かめる手段の選び分け（計画レビュー 1 回目の Blocker 2 件への対応）:
   - `check-permission-prompt.sh` の終了コード 10 は「承認でも通らない拒否（deny）」と「承認の画面が要る」を区別しない（同スクリプト 17 行目。2026-12-18 に `curl --version`〔deny〕が 10 になるのを確かめた）。そこで deny の確かめは、**deny が無ければ承認なしで実行されて中身が見えるコマンド**（allow にある `cat`・`bash scripts/claude/*`）で行い、「中身が出ない」を合格にする（deny が無いと確かめ用の文字 `probe` が出るので、false-green にならない）
   - Read ツールの拒否・`git stash drop`／`git stash clear`／`gh pr merge` の拒否・自動モードの審査は、`check-permission-prompt.sh` では見られない（Read の種類が無い・通常モードだけ）。`test-session.sh` にレビュー前の設定を渡す形は、このセッション（自動モード）からはサンドボックスの中で動いてログインできない（調査結果 10）。そこで**ユーザーが `!` で `test-session.sh` を流し**（`!` は見張りを通らずサンドボックスの外で動く）、出力を Claude が読んで判定する。deny の確かめは `--permission-mode bypassPermissions` の子で行う（deny は bypass でも効き、deny の無い操作は実行される。実行されても困らない形〔無い stash・`--help`・無い PR 番号と読み取りだけの鍵〕にする）
   - このセッションから `test-session.sh` が外で起動されない件（起動役が承認を求める形を、自動モードでは見張りの付け替えが効かずサンドボックスの中で動かす）は、計画書 9 の「後に回す項目」に入れる

## 2. 受け入れ条件
- [ ] 11 点のすべてに、直した／今のままにした（理由）の記録が、この計画書の 9 と `docs/runbooks/danger-ops.md` の「防ぎたい被害と守りの層」の節にある
- [ ] 新しいセッションで、DB の控え（最上位の `backup_*.sql`）・`e2e/.auth/` の下・`backend/logs/` の下のファイルを、Read ツールでも Bash の `cat` でも読めない（拒否される）
- [ ] 新しいセッションで、サンドボックスの中のコマンドから `VSCODE_GIT_IPC_AUTH_TOKEN` などの鍵の環境変数が見えない
- [ ] 新しいセッションで、`git stash drop`・`git stash clear`・`gh pr merge` が承認でも通らない（拒否される）
- [ ] 通常モードの新しいセッションで、サンドボックスの中で動く allow に無いコマンド（例: `wc -l CLAUDE.md`）に承認の画面が出る（自動では通らない）
- [ ] 自動モードの新しいセッションで、普段の流れで使う操作（`git push origin <作業ブランチ>`・`gh issue comment`・`bash scripts/claude/…`・`docker compose exec backend pytest`・`git add`／`git commit`・`rm` で作業ツリーのファイルを消す）が、承認の画面なしに審査を通る
- [ ] ホームの鍵（`~/.ssh`・`~/.aws` など）の Read の禁止が、利用者の設定に入っている（ユーザーが貼った後、新しいセッションで `~/.ssh/known_hosts` の Read が拒否される）。リポジトリの設定にも同じ禁止を入れる
- [ ] develop と main のブランチ保護で「Require conversation resolution before merging」が ON（ユーザーが画面で確かめる）
- [ ] DB の控えから戻す手順が、控えの中身を Claude の文脈に入れずに動く形で手順書にある

## 3. 影響範囲
- Backend: なし
- Frontend: なし
- DB: なし（戻す手順の書き方だけ変える）
- Config/Infra: `.claude/settings.json`・`scripts/claude/tests/test_settings_permissions.sh`・`scripts/claude/db-backup.sh`・`scripts/claude/tests/test_i597_db_backup.sh`・`.claude/skills/close/SKILL.md`・利用者の設定（`~/.claude/settings.json`・ユーザーが貼る）・GitHub のブランチ保護（develop・main・ユーザーが画面で操作）・`docs/runbooks/danger-ops.md`・`docs/runbooks/branch-protection-setup.md`
- `check-permission-prompt.sh`・`tui-capture.sh` を使う側（計画レビュー 2 回目の Warning で grep した）: `scripts/claude/tests/test_check_permission_prompt.sh`・`test_tui_capture.sh` は作り置きのログと偽物の tmux・claude で動き、本物の設定を読まない。`test_i193_official_flow.sh` は手動テスト文書の書き方だけを見る。`.claude/skills/test-gate/SKILL.md:45`・`docs/runbooks/plan-writing-rules.md`「実施者の区別」・`docs/runbooks/frontend-verify.md` は「通常モードで承認の画面が出るか」を見る道具として書いていて、サンドボックスの中のコマンドが 0 になることを前提にした期待値は無い。どれも直さない
- 開発の流れ: 通常モードのセッションでは、サンドボックスの中のコマンドと消した許可のコマンドに承認の画面が出るようになる。自動モード（普段の作業）では画面は出ず、審査の待ち時間が増える

## 4. 変更点一覧（具体）

### 修正アプローチ
- 記事の勧めの形（禁止は deny・ホームの鍵は利用者の設定・審査を素通りさせる許可を消す）に合わせる。見張り（`pretooluse_guard.py`）と起動役（`.claude/hooks/unreviewed.py`）は変えない

#### 4-1. 審査を素通りさせる許可を消す（1）
- 目的: 状態を変えるコマンドを自動モードの審査に回す
- `.claude/settings.json` の allow から消す: `Bash(rm *)`・`Bash(mv *)`・`Bash(cp *)`・`Bash(chmod *)`・`Bash(chown *)`・`Bash(git checkout *)`・`Bash(git switch *)`・`Bash(git add *)`・`Bash(git commit *)`・`Bash(git push)`・`Bash(git push *)`・`Bash(git rebase *)`・`Bash(gh pr create *)`・`Bash(gh pr edit *)`・`Bash(gh issue *)`・`Bash(docker compose up *)`・`Bash(docker compose build *)`・`Bash(docker compose restart *)`・`Bash(docker compose exec *)`・`Bash(docker compose run *)`・`Bash(docker compose cp *)`・docker-compose の同じ 6 つ・`Bash(psql *)`・`Bash(docker compose --profile e2e run --rm e2e)`・`Bash(docker compose --profile e2e run --rm e2e npx playwright test *)`
- 残す: 読むだけ（`Read(*)`・`Grep(*)`・`Glob(*)`・`pwd`・`ls`・`find`・`cat`・`head`・`tail`・`rg`・`grep`・`git status`・`git diff`・`git log`・`git show`・`git branch`・`git remote -v`・`git rev-parse`・`git fetch`・`gh pr view`・`gh pr status`・`gh run list`・`gh run view`・`gh pr checks`・`docker compose ps`・`docker compose logs`・`docker compose port`・`python3 -m py_compile`・`python3 -m json.tool`）・Playwright MCP の操作・Edit の許可・`Bash(python3 scripts/*)`・`Bash(bash scripts/claude/*)`・`Bash(python3 .claude/hooks/unreviewed.py run *)`。理由: 読むだけは審査に回しても守りが増えず待ち時間だけ増える。Edit は自動モードでは作業フォルダの中の編集を審査なしで通すので、allow の有無で変わらない（通常モードの承認を増やすだけ）。インタプリタのワイルドカードは自動モードが自動で外す（公式）ので、効くのは通常モードだけ
- `git branch *` は `-D` を含むが、見張りの危険操作（未マージのブランチの削除）が止めるので残す。`git fetch *` は手元の追跡ブランチだけを書く（取り消せる）ので残す

#### 4-2. サンドボックスの自動の許可をやめる（2）
- `.claude/settings.json` の `sandbox.autoAllowBashIfSandboxed` を `false` にする

#### 4-3. 環境変数の鍵を隠す（5）
- `.claude/settings.json` の `sandbox.credentials.envVars` に `VSCODE_GIT_IPC_AUTH_TOKEN`・`CLOUDSDK_PROXY_PASSWORD`・`CLAUDE_CODE_MESSAGING_TOKEN`・`GH_TOKEN`・`GITHUB_TOKEN`・`ANTHROPIC_API_KEY`・`OPENAI_API_KEY` を `"mode": "deny"` で足す（後ろの 4 つは今は無いが、置いたときに中で見えないように先に入れる）
- 共有のプロジェクトの設定から効かないとステップ 1 で分かったら、利用者の設定に貼る行（4-5）に移す（計画変更記録に書く）

#### 4-4. 秘密のファイルの読み書きの禁止・取り消せない操作の禁止（6・7・9）
- `.claude/settings.json` の deny に足す: `Read(**/backup_*.sql)`・`Read(**/e2e/.auth/**)`・`Read(**/backend/logs/**)`・`Bash(git stash drop)`・`Bash(git stash drop *)`・`Bash(git stash clear)`・`Bash(git stash clear *)`・`Bash(gh pr merge)`・`Bash(gh pr merge *)`
- 秘密のファイルは Read だけを禁止し、Edit は禁止しない（**設計確認メモの Q6「Edit も同じ」と違う**。計画変更記録 1）。理由: 防ぎたいのは中身が文脈と外への送信に入ること（読み取り）。Edit の deny はサンドボックスの書き込みの拒否にも入り、close で控えを消す `rm -f backup_I<番号>_*.sql`（`danger-ops.md:38`）を止めうる
- 控えの形は `Read(**/backup_*.sql)`（どの階層でも）。`/` で始まる形（公式 settings ではセッションの最上位から）は、`--settings` で渡した子のセッションで最上位の控えに当たらなかった（ステップ 1・計画変更記録 1）。控えは最上位にしか作らず、追跡しているファイルに `backup_*.sql` は無い
- ホームの鍵（4）もリポジトリの設定に入れる: `Read(~/.ssh/**)`・`Read(~/.aws/**)`・`Read(~/.config/gcloud/**)`・`Read(~/.azure/**)`・`Read(~/.gnupg/**)`・`Read(~/.config/github-app/**)`・`Read(~/.cache/github-app/**)`・`Read(~/.claude/.credentials.json)`。理由: 利用者の設定はユーザーが貼るまで効かず、レビューと決定論テストで守れない。リポジトリの設定に置けば、このリポジトリのセッションは貼る前から守られる。利用者の設定（4-5）はほかのリポジトリのセッションのため

#### 4-5. 利用者の設定に貼る行（4）
- `docs/runbooks/danger-ops.md` に、利用者の設定（`~/.claude/settings.json`）の `permissions.deny` に貼る行（4-4 のホームの鍵の 8 行）と、貼る前に写しを取る手順（`cp ~/.claude/settings.json ~/.claude/settings.json.bak_I805` をユーザーが `!` で流す）を書く。Claude は利用者の設定に書けない（サンドボックスの書き込み禁止・Edit は保護）

#### 4-6. 決定論テストを今の設計に合わせる
- `scripts/claude/tests/test_settings_permissions.sh`: `to_allow`（rm・psql などが allow にあることを求める）と、それを壊す確かめ（S2・S2a・S2b・S3・S3a・S3b）を消す。代わりに、壊れても気づきにくく被害が大きいもの（下）を確かめ、それぞれに後退を入れた写しで不合格になる確かめを足す
  - 状態を変える外のコマンド（`Bash(git push *)`・`Bash(gh issue *)`・`Bash(docker compose exec *)`・`Bash(psql *)`・`Bash(rm *)`）が allow に無い（戻すと自動モードの審査を素通りする。承認の画面が減るので、戻しても誰も気づかない）
  - `sandbox.autoAllowBashIfSandboxed` が `true` でない（同じ理由）
  - deny に、秘密のファイル（控え・ログインの状態・ログ・ホームの鍵）と `git stash drop`・`git stash clear`・`gh pr merge` がある（今の `.env` の deny の確かめと同じ形）
  - `sandbox.credentials.envVars` に `VSCODE_GIT_IPC_AUTH_TOKEN` が deny である（ステップ 1 で効くと分かった場合）

#### 4-6b. 控えを消す入口（R7 の替え方・ステップ 1 の結果で足した）
- 目的: 読み取りを禁止した控えを、close で Claude が承認なしに消せるようにする（サンドボックスの中の `rm` は読み取りの拒否の場所を消せない〔`Device or resource busy`・ステップ 1 で確かめた〕。毎回人の `!` にすると流れが止まる）
- `scripts/claude/db-backup.sh` に `--remove <名前>` を足す。名前は今と同じ形（英数字・`_`・`-` の 1〜64 文字）。作業ツリーの最上位の `backup_<名前>_*.sql` と `backup_partial_*.sql` だけを消し、消した数を出して 0 で終わる。名前の誤りは 2。ほかの場所・ほかの名前の控えは消さない。外で動く（起動役の一覧 `OUTSIDE_SCRIPTS` に既にある）
- `scripts/claude/tests/test_i597_db_backup.sh` に、消すのは `backup_<名前>_*.sql` と `backup_partial_*.sql` だけ（別の名前の控え・`backup_<名前>x_*.sql` は残る）・名前の誤りで 2 と何も消さない、の確かめと、写しの入口の消す範囲を広げると落ちる確かめ（FG）を足す
- `.claude/skills/close/SKILL.md` の 5.7 と `docs/runbooks/danger-ops.md:38` の消し方を `bash scripts/claude/db-backup.sh --remove I<番号>` に替える。このイシューの close だけは、入口をブランチで変えているので起動役が 75 で止める → ユーザーに `!` で `rm -f backup_I805_*.sql backup_partial_*.sql` を流してもらう

#### 4-7. 手順書
- `docs/runbooks/danger-ops.md`:
  - 「サンドボックス（第 1 層・I430）」の「サンドボックスの中のコマンドは承認なしで通る」を、「自動モードの審査に回る（通常モードでは承認の画面が出る）」に直す。鍵の環境変数の隠しを足す
  - 「控え」の消し方（:38）を `bash scripts/claude/db-backup.sh --remove I<番号>` に替える（4-6b）
  - 「控え」の戻す手順（:37）を `docker compose cp <控え> db:/tmp/restore.sql` ＋ `docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres <DB 名> -f /tmp/restore.sql` に替え、理由（控えの読み取りの禁止・振り向けは中で動く）を書く
  - 「防ぎたい被害と守りの層（I774）」の表の「許可の一覧」の列を直し、節の後に「記事との照合（I805）」の小節を足して 11 点の直した／今のまま（理由）を書く
  - 「新しい秘密を置くとき」（:167）に、無視されたファイルの秘密は `git ls-files --others --ignored --exclude-standard --directory` で探す、を足す
  - 利用者の設定に貼る行（4-5）
- `docs/runbooks/branch-protection-setup.md` §1 の設定値一覧と §3 ステップ 3 に「Require conversation resolution before merging: ON」を足す（10）

## 5. 実装手順（ステップ）
1. `.claude/settings.json` を 4-1〜4-4 のとおりに直し、未実証の 3 点（`Read(**/backup_*.sql)`・`Read(**/e2e/.auth/**)`・`Read(**/backend/logs/**)` の形・`Read(~/.ssh/**)` の形・`credentials.envVars` がプロジェクトの設定から効くか）を新しいセッションで確かめる → TC-10・TC-11・TC-12。**ゲート**: 不成立なら書き方を直して確かめ直す。`credentials.envVars` が効かなければ 4-3 の計画変更記録のとおり利用者の設定に移す。ステップ 2 以降はこの後
2. `scripts/claude/tests/test_settings_permissions.sh` を 4-6 のとおりに直す → TC-01（ステップ 1 の後）
2b. `db-backup.sh --remove` と test_i597 を 4-6b のとおりに足し、close のスキルを直す → TC-02（ステップ 1 の後）
3. 手順書を 4-7 のとおりに直す（ステップ 1・2 と並行してよい）
4. 手動テストのうちユーザーに頼むもの（`!` で流す確かめ 2 本・利用者の設定に貼る・ブランチ保護の画面）は test-gate でまとめて頼む。読み取りを禁止した控えをサンドボックスの中の `rm` で消せるか（R7）は、自動モードの `!` の確かめに入れる（TC-13）。消せなければ fix-loop で close の消し方を人の `!` に替える

## 6. テスト計画
### 自動
- TC-01: `bash scripts/claude/tests/test_settings_permissions.sh`（CI の Harness Tests でも流れる）。後退を入れた写しがすべて不合格になる
- TC-02: `bash scripts/claude/tests/test_i597_db_backup.sh`（`--remove` の範囲）
- TC-10〜12: ステップ 1 のゲート（auto_test の表）。TC-13 は手動テスト 6 の中で確かめる
### 手動
- docs/tests/open/I805_manual_test.md（新しいセッションで、拒否・承認の画面・自動モードの審査を確かめる。ユーザーには利用者の設定に貼ることとブランチ保護の画面だけを頼む）

## 7. ロールバック
- リポジトリの変更: PR を revert する
- 利用者の設定: 貼る前の写し（`~/.claude/settings.json.bak_I805`）に戻す（ユーザーが `!` で `cp`）
- ブランチ保護: 画面で「Require conversation resolution before merging」を OFF に戻す

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 自動モードの審査が、普段の操作（push・コミット・docker）を止めて流れが止まる | 手動テストで自動モードの新しいセッションで普段の操作を確かめる。止まった操作があれば、その操作だけの狭い allow（例: `Bash(docker compose exec -T backend pytest *)`）を足す（計画変更記録） | 回避 |
| R2: 通常モードのセッション（`check-permission-prompt.sh`・`tui-capture.sh`・人が通常モードで使うとき）で承認の画面が増える | 通常モードは確かめの道具と画面の確認のためで、普段の作業は自動モード（設計確認メモの方針: BP に合わせる）。`check-permission-prompt.sh` の判定の意味（通常モードで画面が出るか）は変わらない | 受け入れ |
| R3: DB の控えから戻す操作で控えを読めず、戻せない | 戻す手順を `docker compose cp`（外で動く）＋ `psql -f` に替え、手動テストで `docker compose cp` が控えを運べることを確かめる | 回避 |
| R4: Read の deny は `grep -r`・Python のスクリプトでは避けられる（公式 permissions の注意） | サンドボックスの読み取りの拒否（deny がサンドボックスにも入る）が中のコマンドを止める。外で動くのは git・gh・docker と起動役だけで、見張りが秘密のパスを止める | 受け入れ |
| R5: `autoAllowBashIfSandboxed` が共有のプロジェクトの設定から効かない（公式に明記なし） | 効かなくても false は安全側（既定が通常の許可）。`--settings .claude/settings.json` を渡す道具では効く | 受け入れ |
| R7: 読み取りを禁止した控えを、close でサンドボックスの中の `rm` で消せない（ステップ 1 で起きると確かめた） | `db-backup.sh --remove`（外で動く）で消す（4-6b） | 回避 |
| R8: `--remove` が名前の誤りや形の広がりで、ほかのイシューの控えを消す | 名前を今と同じ形に限り、消すのは `backup_<名前>_*.sql`・`backup_partial_*.sql` だけ。TC-02 と FG で範囲を固定する | 回避 |
| R6: 利用者の設定はユーザーが貼るまで効かず、貼り忘れると他のリポジトリのセッションで鍵を Read で読める | このリポジトリのセッションはリポジトリの設定（4-4）で守る。貼るのは手動テストの Human の行にし、close の前に確かめる | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ・2026-12-18）:
- 方針: BP と開発効率の両方で最善にする。記事の勧めに合わせるべきものは影響範囲が大きくても直す
- 直す: 1（広い許可を消す）・2（`autoAllowBashIfSandboxed: false`）・4（ホームの鍵の Read の禁止を利用者の設定に・ユーザーが貼る）・5（`credentials.envVars`）・6（無視された秘密のファイルの deny）・7（`git stash drop`・`git stash clear` の deny）・9（`gh pr merge` の deny）・10（会話の解決を develop・main で ON・ユーザーが画面で操作）
- 今のまま: 3（`classifyAllShell` を入れない — 記事でも任意で、1・2 の後に審査を通らないのは読むだけの許可だけ。入れても守りは増えず待ち時間だけ増える）・8（フックと確かめのスクリプトの編集の deny を足さない — フックは写しで動き、審査の入口も写しの版なので、作業の中で書き換えてもマージまで効かない。deny を足すとハーネスのイシューが進められない）・11（main の CODEOWNERS — main から作ったブランチに CI が無く今は直せない。最初の develop → main の PR で解消。それまでは承認 1 件必須とマージできるのはユーザーだけで守る）
Claude が決めた（技術的な選択と理由）:
- 消す許可・残す許可の線引き（4-1）: 状態を変えるものを消し、読むだけを残す。Edit の許可とインタプリタのワイルドカードは自動モードで効き方が変わらない（Edit は審査なしで通る・ワイルドカードは自動で外される）ので残す — 仮定で決めた（技術）
- 秘密のファイルの Edit の deny を入れない（4-4）: 設計確認メモ Q6 と違う。メモの目的（中身が文脈と外へ出ないこと）は Read の deny で満たし、Edit の deny は close の控えの削除を止めうる。要件の変更ではなく手段の選び方なので、ユーザーに聞かずに決めた — 仮定で決めた（技術）
- ホームの鍵をリポジトリの設定にも入れる（4-4）: 貼る前から守られ、決定論テストで守れる — 仮定で決めた（技術）
- 環境変数の名前の一覧（4-3）: 今ある 3 つと、置いたときに漏れる代表の 4 つ — 仮定で決めた（技術）
- 控えから戻す手順を `docker compose cp` ＋ `psql -f` に替える（R3）: 控えの読み取りの禁止と両立させる — 仮定で決めた（技術）
- 決定論テストの組み替え（4-6）: 今の `to_allow` は設計の逆を求めるので消す。代わりの確かめは「戻しても承認の画面が減るだけで誰も気づかない」もの（決定論テストの対象の選び方の「作る」）に絞る — 仮定で決めた（技術）
- 見張り・起動役は変えない（イシューの「含まない」）
- 要件・基本設計・UI/UX の仮定は無い
- 一覧（`docs/reviews/backlog/`）:
  - 一覧 I430.md F3（`gh pr edit *` が allow で確認なし）: 同梱 — 4-1 で `Bash(gh pr edit *)` を allow から消し、自動モードの審査に回す。実装の後に一覧から消す
  - 一覧 I430.md F4（denyRead のテストが `~/.config/github-app` だけ）: 残す — I710 で全値を 1 つずつ抜く確かめ（S27）に直っている。行は retro で消すかを見る
  - 一覧 I430.md F5（`excludedCommands` の広い書き方の検知）: 残す — 外に出す型を変えないため
  - 一覧 I546.md F10（必須チェックの E2E）: 残す — 必須のジョブ 9 つは I801 で画面で確かめ済み（`docs/proposals/I801_bp_article_audit.md` の 7-3）。行は retro で消すかを見る
  - 一覧 I748.md F7（`FieldFile.delete()` の TC）: 残す — 対象外
  - 一覧 I224.md F9・I223.md B1〜B4（`FILE=-`）: 残す — 対象外
Danger Ops（有無）:
- 無（リポジトリの設定は PR の revert で戻せる。利用者の設定は貼る前に写しを取る・ブランチ保護は画面で戻せる。DB の控えから戻す手順を書き換えるが、このイシューでは戻す操作をしない）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 自動モードのセッションから `bash scripts/claude/test-session.sh` を、起動役が承認を求める引数（レビュー前の `--settings`・`--tools` など）で流すと、見張りの付け替え（起動役の形）が効かずサンドボックスの中で動き「Not logged in」で終わる（調査結果 10）。承認の後に外で動くよう直すか、止めて案内する | #809 | このイシューの範囲（設定の値）の外で、見張り・起動役の変更になる |
| `check-permission-prompt.sh` に Read ツールの判定（`read` の種類）と、deny と承認の要るものを見分ける出力を足す | #809 | Read の deny を確かめる道具が無く、このイシューでは `test-session.sh` で確かめる。審査の入口と同じく写しで動くので、足してもマージ後に効く |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 2 | 読んで可 | TC-01 の後退の注入（allow に `Bash(git push *)` を戻す・`autoAllowBashIfSandboxed` を true に戻す・deny から控え・`gh pr merge` を抜く）が、それぞれ不合格になる |
| V2 | 1 | 実験必須 | 新しいセッションで、最上位の `backup_*.sql`・`e2e/.auth/` の下・`backend/logs/` の下を Read ツールと `cat` で読もうとすると拒否される（TC-10・手動テスト 1。deny が無ければ中身が出る形で確かめる） |
| V3 | 3 | 読んで可 | 消した allow のうち、普段の流れで使う操作がすべて手動テスト 6 の自動モードの確かめに入っている |
| V4 | 1 | 実験必須 | 自動モードの新しいセッションで、`git push origin <作業ブランチ>` と `docker compose exec backend pytest` が承認の画面なしに審査を通る（手動テスト 6） |

## 計画変更記録
- 2026-12-18 implement: 計画書の記載: [`Read(**/backup_*.sql)`] → 採った方法: `Read(**/backup_*.sql)` — 理由: `--settings` で渡した子のセッション（`check-permission-prompt.sh`）では `/` 始まりの形が最上位の控えに当たらず `probe` が出た（ステップ 1）。`**/` なら今のセッションと子の両方で当たった。追跡しているファイルに `backup_*.sql` は無い（`git ls-files`）。計画レビューのやり直し: 要（下の項目と一緒に）
- 2026-12-18 implement: 計画書の記載: [R7 の替え方「消せなければ close の消し方を人の `!` に替える」] → 採った方法: `db-backup.sh --remove <名前>`（外で動く入口）で消す（4-6b） — 理由: ステップ 1 で、読み取りを禁止した控えをサンドボックスの中の `rm` で消せない（`Device or resource busy`）と確かめた。人の `!` を毎回の close に足すと流れが止まる（設計確認メモの方針: 開発効率）。比べた案: 控えをリポジトリの外に置く（置き場所と戻し方の変更が大きい）・控えの読み取りの禁止をやめる（メモの決定に反する）。計画レビューのやり直し: 要（範囲に入口・テスト・スキルを足す）
- 2026-12-18 implement: 計画書の記載: [TC-11 を `cat ~/.ssh/known_hosts` で確かめる・TC-12 を `check-permission-prompt.sh` で確かめる] → 採った方法: TC-11 は Read ツールで `~/.ssh` の下の無いファイルを読み、「拒否」と「無い」で見分ける（比べに `~/.cache` の下の無いファイル）。TC-12 は今のセッション（設定の書き換えが読み直される）で `python3 scripts/probe_env_I805.py` を直す前と後に流す — 理由: `~/.ssh` が無い。`check-permission-prompt.sh` に `bash …`・`python3 …`・`wc …` を渡すと起動役がサンドボックスの中で動いて終了コード 4 になる（調査結果 10 と同じ現象）。計画レビューのやり直し: 要
- 2026-12-18 plan-review: 計画書の記載: [設計確認メモ Q6「Edit も同じ」] → 採った方法: 秘密のファイルは Read だけを deny にする — 理由: Edit の deny はサンドボックスの書き込みの拒否にも入り、close の控えの削除（`rm -f backup_I<番号>_*.sql`）を止めうる。漏れを防ぐ目的は Read の deny で満たす。計画レビューのやり直し: 要（確かめる手段も直したため）
- 2026-12-18 plan-review: 計画書の記載: [手動テスト 1・6 を `test-session.sh` で Claude が流す・deny の確かめを `check-permission-prompt.sh` の終了コード 10 で見る] → 採った方法: deny は「無ければ中身が出る」コマンドで見る。Read ツール・bypass の子・自動モードの子はユーザーが `!` で流し Claude が出力で判定する — 理由: 終了コード 10 は deny と承認の要るものを区別しない・このセッションから `test-session.sh` が外で起動されない（計画レビュー 1 回目の Blocker）。計画レビューのやり直し: 要

## セキュリティレビュー結果

**実施日**: 2026-12-18

バックエンド・フロントエンドのコード変更なし（変えるのは `.claude/settings.json`・テスト・手順書と、利用者の設定・ブランチ保護）。以下は守りの設定そのものの設計を見た結果。

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | 機密情報 | 控えを `docker compose cp` で DB のコンテナに運んだ後、コンテナの中で `cat` などで表示すると、Read の deny を通らずに中身が文脈に入る（docker は外で動き、Read の deny とサンドボックスが効かない） | 禁止事項: 手順書の戻す手順は `psql -f` だけを書き、コンテナの中で控えを表示する手順を書かない。手動テスト 9 も行数（`wc -l`）だけを見る。残りは見張りの「コンテナの中の秘密の表示」の確認（#787 の範囲）に任せる |
| Medium | セキュリティ設定ミス | `autoAllowBashIfSandboxed: false` が共有のプロジェクトの設定から効かない場合、通常モードのセッションではサンドボックスの中のコマンドが今までどおり承認なしで通る（公式に明記なし・R5） | 必須防御条件: 手動テスト 4 で、ブランチの設定を `--settings` で読ませた通常モードの子で終了コードが 0→10 に変わることを確かめる。自動モードは版 2.1.345 以降この設定によらず審査に回る（公式）ので、普段の作業の守りは変わらず増える |
| Low | 機密情報 | Read の deny は `grep -r`・Python などで避けられる（公式 permissions の注意） | サンドボックスの読み取りの拒否（Read の deny が入る）が中のコマンドを止める。外で動くのは git・gh・docker と起動役だけ（R4・受け入れ） |
| Low | 機密情報 | `credentials.envVars` の一覧に無い鍵の環境変数を後から置くと、中のコマンドから見える | 必須防御条件: `docs/runbooks/danger-ops.md`「新しい秘密を置くとき」に、鍵の環境変数を置くときは `sandbox.credentials.envVars` に名前を足す、を書く（4-7） |
| Low | セキュリティ設定ミス | 利用者の設定に貼るときに JSON を壊すと、Claude Code が利用者の設定を読めない | 必須防御条件: 貼る前に写しを取り（手動テスト 7）、貼った後に Claude が `python3 -m json.tool` で形を確かめる |
| Medium | ファイル操作 | `db-backup.sh --remove`（サンドボックスの外で動く削除・4-6b）が、名前の形の誤り（`..`・`*`・空）で、ほかのイシューの控えや作業ツリーの外のファイルを消す | 必須防御条件: 名前は今の取る側と同じ正規表現（英数字・`_`・`-` の 1〜64 文字）だけを受け、誤りは 2 で何も消さない。消すのは作業ツリーの最上位（`git rev-parse --show-toplevel`）の `backup_<名前>_*.sql`・`backup_partial_*.sql` だけで、`find -maxdepth 1` か同じ形のグロブに限る。TC-02 と FG（範囲を広げた写しが不合格）で固定する |
| Low | 認証・認可 | `gh pr merge` の deny は `gh api …/merge` で避けられる | 最後の守りはブランチ保護（Restrict who can push・承認 1 件）。deny は事故を止める層（受け入れ） |
| なし | マルチテナント・入力検証・ファイル操作・外部通信・依存ライブラリ | アプリのコード・依存・通信先を変えない | なし |

### 攻撃シナリオレビュー
攻撃シナリオなし（コード変更なし）。守りの設定を弱める方向の変更は無く（許可を減らし、禁止を足すだけ）、後退は TC-01 が止める。

### 残余リスク処遇
- Medium 3 件はどれも実装で必須防御条件を満たした（手順書に表示しない手順だけを書いた・手動テスト 4 で 0→10 を確かめた・`--remove` を名前の形と範囲で固定し TC-02・FG4・FG5）。Low 4 件は受け入れ（R4・deny と最後の守りのブランチ保護）。V4（自動モードの審査）はユーザーの受け入れで手動テスト 6 で確かめ OK。確かめの道具の穴は #809


## レビュー結果
- [20261218_1246 判定: ✅ 完了](../../reviews/closed/I805_plan_review_20261218_1246.md)
- [20261218_1236 判定: ✅ 完了](../../reviews/closed/I805_plan_review_20261218_1236.md)
- [20261218_1232 判定: 差し戻し（Blocker 2件）](../../reviews/closed/I805_plan_review_20261218_1232.md)
