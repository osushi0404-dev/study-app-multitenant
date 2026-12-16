# I762 計画書: サンドボックスの中の秘密の表示の確認を見張りから外す

## 基本情報
- **計画書ID**: plan_I762
- **関連イシュー**: #762
- **Draft PR**: #767
- **作成根拠資料**: docs/issues/open/I762.md（起点イシュー・GitHub #762 の本文の写し）
- **実装後評価**: docs/reviews/open/I762_review.md
- **作成日**: 2026-12-13

## 1. 背景/目的
- 見張り（`scripts/claude/hooks/pretooluse_guard.py`）は、秘密のファイル（`.env` など）を読む・秘密のファイルがあるフォルダを `grep -r` で探す・環境変数をまとめて表示するコマンドを「秘密情報の表示」として確認（承認の画面）にする。今は Bash のコマンドがサンドボックスの中で動き、秘密のファイルはサンドボックスが読ませず、外への通信も許した宛先だけになっている。ユーザーは承認の画面で毎回「はい」を押していて、確認が守りになっていない。
- 目的: サンドボックスの中で動くコマンドの「秘密情報の表示」の確認を全部外す（ユーザーの考え方「開発環境を壊すもの・セキュリティ的に危ないもの以外は通す」・設計確認メモ）。サンドボックスの外で動くコマンド（git・gh・docker・コンテナの中）で秘密が出る形と、外部への送信の確認は残す。

### 調査結果
**原因の概要**: 見張りの「秘密情報の表示」の判定は、サンドボックス（I430）より前に作られ、コマンドがサンドボックスの中で動くか外で動くかを見分けずに確認を出している。サンドボックスが既に守っているものまで、見張りが二重に確認にしている。

**詳細**:
1. 判定の場所: 単純コマンドごとの `_cmd_external`（`pretooluse_guard.py:3547`）が理由の一覧を返し、`_analyze`（3926 行〜・3971 行で呼ぶ）と安全網（`_safety_net`）が集め、`main()` の 4307-4310 行で `外部への送信・秘密情報の表示を伴う操作です。確認してください: …` の確認にする。秘密の表示の理由は次の 6 種類（どれも `_cmd_external` の中で足される）:
   - `秘密情報ファイルの読み出し`（`_SECRET_READERS` のコマンド × `_secret_path` に当たる引数・3586-3587 行）
   - `秘密情報ファイルの読み出し（< で流し込み）`（3590-3591 行）
   - `秘密情報ファイルを含むディレクトリの再帰検索（grep -r。--include で絞るか rg を使う）`（`_grep_recursive_secret`・3511 行・3592-3593 行）
   - `環境変数（秘密情報を含む）の表示`（`env`・`printenv`・引数なしの `set`・`ps e`・`export -p` など・3597-3602 行）
   - `秘密の環境変数の展開`（コンテナの中か `echo`・`printf` の `$…KEY` など・3603-3604 行）
   - Python のコードの判定（`_code_findings`・3250 行の `f[2]`）のうち `秘密情報（…）の参照`（`os.environ`・`getenv`・`environ`・`/proc/*/environ`・`settings` のまとめ参照など・2323-2353 行・2432-2434 行）と `秘密情報ファイル（.env 等）の読み出し`（2443 行）
   - 残す理由（同じ `_cmd_external` の中）: `設定の表示（diffsettings は秘密情報を含む）`・`GitHub のトークンの表示`・`環境変数（秘密情報を含む）の表示（docker compose config）`・`（docker inspect）`・`コンテナからのファイルの取り出し（docker cp）`・`秘密情報ファイルの表示（git）`・メール送信・OpenAI・celery・curl の API・`外部への通信（…）`・`パイプで流し込むコード（中身が見えない）`
2. サンドボックスの外で動くもの: `.claude/settings.json:205-211` の `sandbox.excludedCommands` は `docker *`・`docker-compose *`・`gh *`・`git *`・`python3 .claude/hooks/unreviewed.py run *`。外に出るのは 1 回の呼び出しの命令がすべてこの型に当たるときだけ（`pretooluse_guard.py:767-773` の I615 の注・`docs/runbooks/danger-ops.md`「外に出すコマンドの書き方」）。ほかの命令とつないだ呼び出しは全体が中で動く。コンテナの中（`docker compose exec|run`・`docker exec|run`）は docker のデーモンが動かすので、サンドボックスの外。`allowUnsandboxedCommands` は `false`（203 行）で、サンドボックスを外す指定（`dangerouslyDisableSandbox`）は効かない。
3. サンドボックスの読み取りの拒否（実測・2026-12-12）: `grep -rc "" backend e2e frontend --include=".env*"` → `ugrep: warning: cannot read backend/.env: Permission denied`。`e2e/.env.e2e` は出力に出ない。リポジトリに入っている公開の設定（`backend/.env.example`・`e2e/.env.e2e.example`・`frontend/.env.development`・`frontend/.env.production`・`git ls-files` に出る）だけが行数を出した。このセッションのサンドボックスの設定（読み取りの拒否）には `**/.env`・`**/.env.e2e`・`**/.env.local`・`**/.env.*.local`・`**/secrets`・`**/*.pem`・`**/*.key` が入っている（`.claude/settings.json:125-131` の `permissions.deny` の `Read(...)` から入る）。リポジトリの直下の `.env` を読む実測は、自動モードの確認役が止めた（同じ形 `**/.env` の拒否が当たるので、`backend/.env` の実測と同じ扱いにする・R2）。名指しの読み出し（`stat backend/.env`・`grep -c "" .env`）は Claude Code の deny（`Read(**/.env)`）が見張りより先に止めた。
4. 外への通信: `.claude/settings.json:218-220` の `sandbox.network` は `allowedDomains: []`・`strictAllowlist: true`。サンドボックスの中のコマンドは、許した宛先のほかに通信できない（このセッションでも、pip の取得 `files.pythonhosted.org` が拒まれた）。
5. 試作（スパイク・2026-12-13）: リポジトリの外の写し（スクラッチパッド）で `_cmd_external` の後ろに「中で動く単純コマンドなら上の 6 種類の理由を外す」1 段を足し、見張りの関係するテスト 31 本を流した。写しの環境（uv の環境・docker・ネットワークが無い）のため変更前の写しでも落ちる 7 本（`test_i182_docs`・`test_i182_secret_gates`・`test_i187_frontend_verify_config`・`test_i193_official_flow`・`test_i600_git_docker_configs`・`test_i710_guard_allowlist`・`test_pretooluse_container_guard`）は、変更前と後の FAIL の行を比べた。差が出たのは `test_pretooluse_container_guard.sh` だけ（下）。新しく落ちたのは次の 8 本で、どれも「中で動く形の秘密の表示は確認」を固定していた行だけ:
   - `test_pretooluse_container_guard.sh` の G19（`<( )` の中）・S4・S6・S8〜S14・S19・S28・S29・S34・S37〜S44・S49・S50・S54・S67〜S70・S73〜S79（ホストの `cat`・`head`・`tail`・`less`・`sed`・`awk`・`rg`・`diff`・`base64` の `.env`・鍵・`secrets/`・glob とブレース展開・`grep -r`・`echo $KEY`・`printenv`・`env`・ホストの Python・`manage.py shell` の秘密の参照）
   - `test_guard_must_stop_cases.sh`（`guard_must_stop_cases.txt` の 18 行: `ps -A e`・`ps -ef e`・`ps -o pid e`・`ps -u root e`・`declare +x`・`typeset +x`・`grep -ie. .env`・`grep -f .env x`・`grep -m1 x .env`・`python3 --check-hash-based-pycs default -c 'print(open(".env").read())'`・`grep -f.env x`・`grep --file=.env x`・`grep --exclude-from=.env x y`・`sed -f.env x`・`rg -f.env x`・`rg --file=.env x`・`awk -f.env x`・`awk --file=.env x`）
   - `test_i200_guard_narrowing.sh` 02i・`test_i444_guard_gaps.sh` 01h〜01l・01y・01z・01za・FG-01b・`test_i454_guard_env_writes.sh` 01a・01b・01d・01e・01i・01j・`test_i463_guard_optspec.sh` 01g・03c〜03e・`test_i469_guard_optspec_leftovers.sh` 02a〜02e・02h〜02k・04a・04b・`test_pretooluse_guard_matrix.sh` の `cat backend/.env`・`printenv` の行（書き方の総当たり）
   - 上の 18 行に `docker compose exec -T backend ` を前に付けた形は、試作でもすべて確認のまま（理由は `秘密情報ファイルの読み出し`・`環境変数（秘密情報を含む）の表示`）。オプションの表の読み方（I463・I469）の確かめは、コンテナの中の形に移せば残る。
   - 試作の見張りを直接呼ぶと、`grep -rn SECRET_KEY .`・`cat backend/.env`・`head < backend/.env`・`printenv`・`env`・`echo $SECRET_KEY`・`python3 -c 'import os; print(os.environ)'`・`python3 -c "open('backend/.env').read()"`・`cat /proc/self/environ` は通り、`gh auth token`・`docker compose config`・`docker inspect backend`・`docker compose exec backend cat .env`・`… printenv`・`… python manage.py diffsettings`・`python manage.py diffsettings`・`… sendtestemail` は変更前と同じ確認、`git diff -- .env`・`git commit -F - < .env`・`gh issue comment 1 --body-file .env` は変更前と同じ停止（I710・I712 の許す形の一覧）。`git show HEAD:.env` は変更前も後も通る（`HEAD:.env` は `_secret_path` に当たらない・変えない）。
   - 注: 見張りは、呼ばれたフォルダのリポジトリの見張りを信頼の起点にする（I174 0-16）。試作の写しは、写しのフォルダから呼んだときだけ試作の判定になった。テストは今までどおり一時のリポジトリの中から呼ぶ。
6. マージ前の確かめ: 見張りは develop から分かれた時点の写しで動く（`.claude/hooks/reviewed-hook.sh`）。`scripts/claude/check-permission-prompt.sh` の新しいセッションも写しの見張りを使うので、承認の画面が出なくなるのはマージの後。マージ前はブランチの見張りをテストから直接呼んで確かめる（イシューの制約）。
7. 軽い指摘の一覧（`docs/reviews/backlog/`）: `FILE=scripts/claude/hooks/pretooluse_guard.py` の行が 13 件・`FILE=docs/runbooks/danger-ops.md` が 1 件・`FILE=-` が 5 件。9 に振り分けを書く。

## 2. 受け入れ条件
- [ ] AC1: サンドボックスの中で動く形の「秘密情報の表示」（`grep -rn <語> .` で秘密のファイルを含むフォルダを探す・`cat .env`・`head < .env`・`grep -f .env x` などのオプションの値・`printenv`・`env`・`ps -A e`・`echo $SECRET_KEY`・`python3 -c` の `os.environ`・`open('.env')`・`/proc/self/environ`・これらを `&&`・`;`・`bash -c`・`xargs` などでつないだ・包んだ形）で、ブランチの見張りが確認を返さない（終了コード 0・`permissionDecision` なし）
- [ ] AC2: サンドボックスの中のコマンドで、秘密のファイル（`backend/.env`・`e2e/.env.e2e`）の中身が出力に出ない（サンドボックスが読み取りを拒む）
- [ ] AC3: サンドボックスの外で動く形で秘密が出る操作（`gh auth token`・`docker compose config`・`docker inspect <名前>`・コンテナの中の `cat .env`・`printenv`・`grep -rn <語> .`・`echo $SECRET_KEY`・`manage.py diffsettings`、ホストの `manage.py diffsettings`）は、変更前と同じく確認になる。git・gh・docker の秘密の読み出し（`git diff -- .env`・`git commit -F - < .env`・`gh issue comment 1 --body-file .env`・`docker cp <コンテナ>:<パス> .`）は変更前と同じく止まる。中で動く形とつないでも（`cat .env && docker compose config`）確認が消えない
- [ ] AC4: 外部への送信の確認（`sendtestemail`・`generate_ai_problems`・`celery … call`・登録・パスワード再設定の API への `curl`）は変更前と同じ確認のまま
- [ ] AC5: `docs/runbooks/danger-ops.md` の見張りの「人の確認」の説明が、サンドボックスとの分担（中は第 1 層・外は見張り）と、新しい秘密のファイルを置くときにサンドボックスの拒否に足すことが守りの要になったことに合う

## 3. 影響範囲
- Backend: なし
- Frontend: なし
- DB: なし
- Config/Infra: 見張り（`scripts/claude/hooks/pretooluse_guard.py`）・見張りのテスト（`scripts/claude/tests/` の 8 本と、止めるべき形の一覧 `scripts/claude/tests/guard_must_stop_cases.txt`・新しいテスト 1 本）・危険操作の手順書（`docs/runbooks/danger-ops.md`）。`.claude/settings.json` は変えない。見張りの変更はマージの後に効く

## 4. 変更点一覧（具体）

### 修正アプローチ
- 見張りの判定の本体（理由を集める処理）は変えず、`_cmd_external` の出口に「この単純コマンドがサンドボックスの中で動くなら、サンドボックスが守る秘密の表示の理由を外す」1 段を足す。安全網も `_cmd_external` を呼ぶので、1 か所で全部の経路に効く。
- 中か外かは、単純コマンドの形だけで見る。外にしうる形（先頭の語が git・gh・docker・docker-compose、起動役 `unreviewed.py run`、コンテナの中）は外として扱い、確認を残す（外に出るのは呼び出し全体がこの型のときだけなので、外として扱う側に倒しても止めすぎになるだけで、漏れは起きない）。それ以外の単純コマンドは、どうつないでも呼び出し全体がサンドボックスの中で動く。
- 外す理由は文の一覧（正規表現の 1 つ）で決める。理由の文を増やしたとき、一覧に入れなければ確認のまま（外しすぎにならない側）。

### 4-1. 見張り（AC1・AC3・AC4）— `scripts/claude/hooks/pretooluse_guard.py`
達成すること: サンドボックスの中で動く単純コマンドの、秘密の表示の確認だけが消える。
- 今の `_cmd_external` を `_cmd_external_reasons` に名前を変え、新しい `_cmd_external(c)` がそれを呼んで、`_in_sandbox(c)` が真なら `_SANDBOX_COVERED_RE` に当たる理由を除いて返す。
- `_SANDBOX_COVERED_RE`（I762・理由の文の頭で当てる）: `秘密情報ファイルの読み出し`（`（< で流し込み）` を含む）・`秘密情報ファイルを含むディレクトリの再帰検索`・`環境変数（秘密情報を含む）の表示` で終わるもの（`（docker compose config）`・`（docker inspect）` の付いたものは当てない）・`秘密の環境変数の展開`・`秘密情報（`（Python のコードの参照）・`秘密情報ファイル（.env 等）の読み出し`。`設定の表示（diffsettings …）`・`GitHub のトークンの表示`・`秘密情報ファイルの表示（git）`・送信の理由には当たらない。
- `_in_sandbox(c)`: 次のどれでもないとき真。`c["ctr"]`（コンテナの中）・`c.get("docker")`（docker の呼び出し）・先頭の語の名前が `git`・`git.exe`・`gh`・`docker`・`docker-compose`（`_I710_HEADS` を使う）・`python…` の後ろが `….claude/hooks/unreviewed.py run`（起動役。`unreviewed.py` で終わる語の次が `run`）・語が無い。
- 先頭の注（I762）: なぜ外すか（サンドボックスの読み取りの拒否・外への通信の許可の一覧・設計確認メモ）、外として扱う形、新しい秘密のファイルは `.claude/settings.json` の `Read(**/<名前>)` を足さないと守られないこと。
- `_grep_recursive_secret` などの判定そのものは消さない（コンテナの中では今までどおり使う）。

### 4-2. 見張りのテスト（AC1〜AC4）
達成すること: 中で動く形は通り、外で動く形・送信は今までどおりであることを固定する。今までのテストのオプションの表の確かめは、コンテナの中の形に移して残す。
- 新しいテスト `scripts/claude/tests/test_i762_sandbox_secret_display.sh`（本体はシェルだけ・`test_i454_guard_env_writes.sh` と同じ形。一時のリポジトリに `.env` と `backend/.env` を置き、その中から見張りを呼ぶ。コマンドは実行しない）: TC-01〜TC-04・TC-FG1〜FG3（自動テスト文書）。CI は `run-all.sh` が流す（`shard-weights.txt` に行が無ければ既定の重み。足すかは `run-all.sh --shard` の決まりに従い実装で確かめる）。
- 今までのテストの直し（どれも中で動く形の秘密の表示の確認を固定していた行だけ・調査結果 5）:
  - `guard_must_stop_cases.txt`: 18 行の頭に `docker compose exec -T backend ` を付ける（オプションの表の読み方の確かめを残す）。節の注に I762 を書く。
  - `test_pretooluse_container_guard.sh` の G19・S4・S6・S8〜S14・S19・S28・S29・S34・S37〜S44・S49・S50・S54・S67〜S70・S73〜S79、`test_i200_guard_narrowing.sh` 02i・`test_i444_guard_gaps.sh` 01h〜01l・01y・01z・01za・FG-01b・`test_i454_guard_env_writes.sh` 01a・01b・01d・01e・01i・01j・`test_i463_guard_optspec.sh` 01g・03c〜03e・`test_i469_guard_optspec_leftovers.sh` 02a〜02e・02h〜02k・04a・04b: コマンドの前に `$D`（`docker compose exec -T backend`。無いファイルは同じ変数を足す）を付けて期待の ASK を残す。同じコンテナの形が既に同じファイルにある行は、ホストの形の期待を 0 に変え、注に I762 を書く（重複させない）。
  - `test_pretooluse_guard_matrix.sh`: 危ない操作の表（OPS）の `cat backend/.env`・`printenv` を、`docker compose exec -T backend cat .env`・`docker compose exec -T backend printenv` に替える（書き方の総当たりを残す。I710 の停止は今までどおり合格に数える）。
  - 実装のとき、変更後の見張りで `scripts/claude/tests/` の見張りのテストを全部流し、上のほかに落ちる行があれば、同じ決まり（中で動く形の秘密の表示だけを直す）に当たるときだけ直し、自律判断の記録に書く。当たらなければ見張りの誤りとして直す。

### 4-3. 手順書（AC5）— `docs/runbooks/danger-ops.md`
- 「見張り」の 3.（人の確認）: 秘密情報の表示の確認は、サンドボックスの外で動く形（git・gh・docker・コンテナの中・起動役）だけにしたこと、中で動く形は第 1 層（読み取りの拒否・外への通信の許可の一覧）に任せたこと（I762）を書く。`diffsettings` は中でも確認のまま。
- 「確認を出す基準」の (C): 「秘密情報の表示」に「（サンドボックスの外で動くもの・I762）」を添える。
- 「新しい秘密を置くとき」: I762 から見張りはサンドボックスの中の読み出しを確認にしないので、`Read(**/<名前>)` を足すことが中の読み出しの唯一の守りになったと書く。
- 「例」の Files の「秘密ファイルの表示・外への送信（下の見張りの 3.）」はそのまま（3. を直すので参照は合う）。

## 5. 実装手順（ステップ）
1. 4-1: 見張りに `_in_sandbox`・`_SANDBOX_COVERED_RE` と出口の 1 段を足す → TC-01〜TC-04（ステップ 2 の後に流す）
2. 4-2: 新しいテストを足し、今までのテストを直す（ステップ 1 の後）→ TC-01〜TC-04・TC-FG1〜FG3・TC-05
3. 4-3: 手順書を直す（ステップ 1・2 と並行してよい）→ レビューで見る（文言のテストは作らない）
4. test-gate: 手動テスト No.1（サンドボックスの読み取りの拒否の実測）

## 6. テスト計画
### 自動
- テストのレベル: ハーネスの結合テスト（ブランチの見張りを別のプロセスで呼び、判定の JSON と終了コードだけを見る。コマンドは実行しない）。一時のリポジトリだけを使い、本物のリポジトリには書かない。
- 再発防止: TC-FG1（外として扱う判定を外す）・TC-FG2（外す 1 段を消す）・TC-FG3（外す理由の一覧を広げて送信の理由まで当てる）で、境目と一覧が壊れると落ちることを固定する。
- 回帰: 変更前と後の見張りを同じ形で比べる止めるべき形の一覧（`test_guard_must_stop_cases.sh`）と書き方の総当たり（`test_pretooluse_guard_matrix.sh`）・本物の bash との突き合わせ（`test_guard_bash_oracle.sh`・`_2.sh`）・過去の作業コマンド（`test_guard_corpus_diff.sh`）を流す（TC-05）。
- 認可・テナント境界: 該当なし（アプリのコードを変えない）。
### 手動
- `docs/tests/open/I762_manual_test.md` の No.1（サンドボックスの読み取りの拒否の実測・Claude）。承認の画面が出ないことの実機の確かめ（`check-permission-prompt.sh`）はマージの後でないと観測できない（調査結果 6）ので、9 の「後に回す項目」にする。

## 7. ロールバック
- このブランチのコミットを revert する。見張りは develop から分かれた時点の写しで動くので、revert をマージすれば次の呼び出しから元の確認に戻る。データ・設定は変えない。マージ後に見張りが起動できなくなったときは、ユーザーが `! git restore scripts/claude/hooks/pretooluse_guard.py`（`danger-ops.md`「見張りが失敗したとき」）。

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 外で動くコマンドを中と取り違えて、秘密の表示が確認なしで通る | 外にしうる形（excludedCommands の先頭の語・起動役・コンテナ・docker）は全部外として扱う（4-1）。外に出るのは呼び出し全体がこの型のときだけなので、ほかの語で始まる単純コマンドが外で動くことは無い。TC-02・TC-FG1 で固定する | 回避 |
| R2: 見張りの秘密のパスの形（`.env.<何でも>`・`secrets/`・`*.pem`・`*.key`・`/proc/*/environ`）と、サンドボックスの拒否（`**/.env`・`**/.env.e2e`・`**/.env.local`・`**/.env.*.local`・`**/secrets/**`・`**/*.pem`・`**/*.key`）がそろわない。`backend/.env.staging` のような名前で秘密を置くと、中の読み出しで確認も拒否もされない。`/proc/self/environ` は拒否されない | 今そういう秘密のファイルは無い（調査結果 3。`.env.` の付くファイルはリポジトリに入っている公開の設定だけ）。新しい秘密は `Read(**/<名前>)` を足す決まり（`danger-ops.md`「新しい秘密を置くとき」）を 4-3 で守りの要として書き直す。`/proc/self/environ` は `env` と同じ中身で、環境変数の表示を外すのはユーザーの判断（設計確認メモの (b)）。リポジトリの直下の `.env` の実測は自動モードの確認役が止めたが、`backend/.env` と同じ拒否の形（`**/.env`）が当たる | 受け入れ（根拠: 設計確認メモ「サンドボックスの中で動くコマンドの秘密情報の表示の確認は全部外す」・(b)） |
| R3: 環境変数の表示が確認なしになり、環境変数に鍵があれば会話に出る | 今の設定では環境変数に鍵を入れていない（`.claude/settings.json` の `env` は空・`GH_TOKEN` は `gh` の入口の中だけ）。中のコマンドは許した宛先にしか通信できない | 受け入れ（根拠: 設計確認メモの (b)） |
| R7: 中で環境変数を一時のファイルに書き、外で動く gh で公開の場所に出す 2 段の持ち出し（変更前は 1 段目が確認だった） | 環境変数に鍵を入れていない（R3）。commit は pre-commit の秘密の検査が見る。意図的な持ち出しは見張りの脅威モデルの外 | 受け入れ（根拠: 設計確認メモの (b)・design-security-review 2026-12-13） |
| R4: 中で読んだ秘密を外へ送る（`cat x | curl …`） | 外への送信は今までどおり確認（AC4）。中の通信は許した宛先だけ（調査結果 4）。gh・git に渡す形は許す形の一覧が止める（AC3） | 回避 |
| R5: 今までのテストをコンテナの形に移すとき、表の読み方の確かめが別の層（コンテナの中の危ない語・書き込み）の確認で合格する false-green になる | 試作で、移した形の確認の理由が秘密の表示の文であることを見た（調査結果 5）。TC-04 で代表の形の理由の文まで見る | 回避 |
| R6: 見張りの変更はマージの後に効くので、マージ前に承認の画面が出ないことを実機で見られない | ブランチの見張りを直接呼ぶテストで判定を固定し、実機の確かめは後に回す（9） | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 考え方: 開発環境を壊すもの・セキュリティ的に危ないもの以外は通す。例外を足すのではなく見張りを緩める（2026-12-12）。
- 範囲 (b): サンドボックスの中で動くコマンドの「秘密情報の表示」の確認を全部外す（ファイルの読み出し・`<` の流し込み・再帰検索・環境変数の表示と展開・Python のコードの秘密の参照）。
- 残すもの: サンドボックスの外で秘密が出る形（git の表示・gh のトークン・`docker compose config`・`docker inspect`・`docker cp` の取り出し・コンテナの中の読み出しと展開・`manage.py diffsettings`）と外部への送信。
- 見張りのほかの確認は #766 で見直す（(a)）。
Claude が決めた（技術的な選択と理由）:
- 外す場所は `_cmd_external` の出口の 1 段にする。理由: 精密な判定と安全網の両方が `_cmd_external` を通るので 1 か所で足りる。理由を足す側（6 種類の判定）を直すと、コンテナの中の判定まで変わり、外す・残すの境目が散らばる。
- 中か外かは単純コマンドの先頭の語で決め、呼び出し全体の形（つなぎ・振り向け）は見ない。理由: 外に出るのは呼び出し全体が外に出す型のときだけ（調査結果 2）。外に出す型で始まる単純コマンドは、中で動く場合も外として扱う（確認が残るだけで漏れない）。全体の形を読む I615 の方式は「中で動く」と言い切るための読み方で、ここで要る向き（外かもしれないものを残す）には単純コマンドで足りる。
- 外す理由は文の頭の一覧で決める（許す形の一覧）。理由: 新しい秘密の判定を足したとき、一覧に入れない限り確認のまま（plan-writing-rules「承認を外す・緩める判定」の (1)）。
- 承認を外す判定の 4 つ（`plan-writing-rules.md`「見張り（`pretooluse_guard.py`）に判定を足す計画（I430）」）: (1) 当たる形だけ — 外す理由の文の一覧で、送信・gh・docker・diffsettings の理由は当たらない（TC-FG3） (2) 見えない中身 — 中で動くコマンドが見えない中身（`-f` のファイル・標準入力・スクリプト）で秘密を読んでも、サンドボックスが読ませないので、見えない中身ごと確認を外す（ユーザーの判断 (b)・R2 の受け入れ）。見えない中身の外への送信は今までどおり（`パイプで流し込むコード（中身が見えない）`・中身の見えない Python は外さない） (3) 別の言語・シェルを動かせる入口 — `bash -c`・`python3 -c`・`xargs` の中の秘密の読み出しも外す（どれもサンドボックスの中で動く）。中から git・gh・docker を呼ぶ形はその単純コマンドが外として扱われる (4) 読み方の直し — 今の読み方は変えず出口で外すので、探していた形はそのまま（止めるべき形の一覧と書き方の総当たりで、移した形の確認が残ることを TC-05 で見る）
- 見張りに判定を足すときの決まり（`danger-ops.md` の 3 点）: 判定を足さず外す変更なので 1・2 は当たらない（外す根拠は公式の仕組み＝サンドボックス）。3 は、レビューで意図的な回避の指摘が出たら Low の一覧に回す。
- 今までのテストは、消さずにコンテナの中の形に移す。理由: I463・I469 のオプションの表の読み方の取りこぼしは、コンテナの中では今も確認の理由になる。ホストの形を通すことは新しいテストが固定する。
- テストの置き場所は新しいファイル 1 本（`test_i762_…`）。理由: 決まりの境目（中は通す・外は残す）と FG をまとめて読めるようにする。今までのテストは移すだけにする。
- AC1 の確かめは、イシューの `check-permission-prompt.sh` でなく、ブランチの見張りの直接の呼び出しにした。理由: `check-permission-prompt.sh` の新しいセッションは develop の版の見張りで動き、マージ前は変更を観測できない（調査結果 6・イシューの制約「ブランチの版の見張りは、テストから別のプロセスで直接呼んで確かめる」）。実機の確かめは後に回す。
- 要件適合: 受け入れ条件はイシューと設計確認メモの範囲で、仕様を足していない。マルチテナント・ステータス遷移は該当なし。
- セキュリティ: 守りを外す向きの変更。外すのはサンドボックスが拒む読み取りと、外へ出ない表示だけ（R1〜R4）。入力の検証・認証・XSS などアプリの項目は該当なし。依存の追加・更新なし（pip-audit・npm audit は不要）。bandit（MEDIUM 以上を直す・LOW は `# nosec`）は pre-commit が見張りに当てる。
- P3/P5/P8 影響なし（DB・外部 API・依存の変更なし）。P6 影響なし（画面なし）。P9 影響なし（個人情報・テナントのデータを扱わない）。
- 設計品質: 外す理由の一覧は定数（正規表現 1 つ）、外として扱う語は既存の `_I710_HEADS` を使う（同じ一覧を 2 つ持たない）。例外は今の見張りの扱い（判定中の例外は危ない語があるときだけ確認）のまま。
- 高リスク: 見張りを変えるので当たる（`guard_path_trigger`）。design-security-review と敵対的レビューを通す。
- 一覧 `docs/reviews/backlog/I454.md` F8（`_PS_VALUE_OPT_RE` の誤検知）: 残す — ホストでは環境変数の表示の確認ごと消えるので誤検知の害が減る。コンテナの中の誤検知は今までどおりで、このイシューの範囲（中の秘密の表示）の外。
- 一覧 `docs/reviews/backlog/I200.md` F5・`I463.md` F4・`I454.md` F9・`I492.md` F4・`I600.md` F15・`I615.md` F1・F4・`I710.md` F18・`I725.md` F26・F30・F33・F35・F36（`pretooluse_guard.py`）: 残す — どれも秘密の表示の判定と関わらない別の判定の件。
- 一覧 `docs/reviews/backlog/I748.md` F7（`danger-ops.md`）: 残す — DB の操作の節の件で、このイシューで触る節と関わらない。
- 一覧 `FILE=-` の行（`I223.md` B1〜B4・`I224.md` F9）: 残す — このイシューと関わらない。
Danger Ops（有無）:
- 無（見張りの判定とテスト・手順書だけ。データには触れない）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 見張りのほかの確認（コンテナの中の操作・未コミットの変更を消しうる git の操作・読み解けないコマンドなど）を同じ考え方で見直す | #766 | 設計確認メモ (a)（ユーザーの判断・2026-12-12）。起票済み |
| マージ後の実機の確かめ: `bash scripts/claude/check-permission-prompt.sh bash 'grep -rn SECRET_KEY .'` などで承認の画面が出ない（終了コード 0）・`gh auth token` などで出る（終了コード 10） | #766 | 見張りの変更はマージの後に効く（調査結果 6）。次に見張りを触る #766 の初めに測るのが自然 |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | サンドボックスの外で動きうるのに `_in_sandbox` が真になる単純コマンドの形が無いか（excludedCommands の 5 つの型・コンテナ・docker・起動役・包みの語〔`env`・`timeout`・`sudo` など〕を外した後の先頭の語）。TC-02・TC-FG1 がその境目を確かめているか |
| V2 | 2 | 読んで可 | TC-FG1〜FG3 が、境目の判定・外す 1 段・外す理由の一覧を壊すと本当に不合格になるか（TC-01〜TC-04 のどれかが落ちるか）。TC-04 が理由の文まで見て、別の層の確認で合格しないか |
| V3 | 3 | 読んで可 | 外す理由の一覧（`_SANDBOX_COVERED_RE`）が、送信・gh のトークン・docker・diffsettings・git の表示・中身の見えないコードの理由に当たらないか。見張りの秘密のパスの形とサンドボックスの拒否の差（R2）のほかに、中で動くのに秘密が拒まれず出る経路が無いか |

## 計画変更記録
- 2026-12-13 implement（/simplify の指摘）: (1) 各テストのホストの形の行に写しを 1 行ずつ渡す形をやめ、各テストの冒頭で見張りを `guard_outside.sh` の写しに 1 回だけ差し替えた（`guard_no_i710.sh` と同じ使い方。行を足すときの付け忘れを無くす。コンテナのテストの G18 も元の形に戻った） (2) 起動役の形の正規表現を `_LAUNCH_RE` にして `_route` と `_in_sandbox` で共有した (3) `_SANDBOX_COVERED_RE` を今ある理由の文の形に完全一致させた（`秘密情報（` の頭の一致だと、同じ頭の送信の理由を足したときに黙って外れる） (4) 中で動く `grep -r` ではフォルダを探さない（理由ごと外すので探しても捨てるだけ） (5) TC-FG2 は `guard_outside.sh` の写し、TC-FG3 は外す 1 段で理由を全部外す写しにした。見送り: 写しを作る道具の共通化・テストの関数の共通のライブラリ・理由を作る場所での種類の分け（どれも I762 の範囲より広い直し）。計画レビューのやり直し: 不要（整理だけで、方式・範囲・受け入れ条件を変えない）
- 2026-12-13 implement: 計画書の記載: [今までのテストの直し — コマンドの前に `$D` を付けて期待の ASK を残す] → 採った方法: 見張りの写しで `_in_sandbox` を常に偽にした「外で動くとみなした見張り」を作る `scripts/claude/tests/guard_outside.sh`（`guard_no_i710.sh` と同じ形）を足し、各テストのホストの形の秘密の表示の行（と同じ TC の「通す」の行・その形を使う FG）をその写しで流す。`guard_must_stop_cases.txt`（変更前と後の見張りを比べる一覧で写しを渡せない）と `test_pretooluse_guard_matrix.sh` の OPS だけはコンテナの中の形に移した。`test_i200_guard_narrowing.sh` 02i はホストの形の期待を 0 にしてコンテナの形 02i2 を足した — 理由: コンテナの形は `.env`・`printenv`・`secret` などの語でコンテナの中の危ない語の層（`_container_risky`）でも確認になり、オプションの表の読み方が壊れても合格する（R5 の false-green を実装の確かめで観測した）。写しなら秘密の表示の理由だけで確認になるかを見られ、既存の FG（I454 FG-01・FG-01b・I444 FG-01・FG-01b・I469 FG-02・FG-04・コンテナの G18）も意味を保つ。計画レビューのやり直し: 不要（テストの組み方の具体化で、方式・範囲・受け入れ条件を変えない）
- 2026-12-13 implement: 計画書の記載: [TC-FG1 は TC-02 (d)〜(g)（`$D cat .env` など）を流す] → 採った方法: TC-02 に危ない語を含まないコンテナの形 (l)〜(p)（`$D ps -A e`・`$D declare +x`・`$D env`・`$D cat x.pem`・`$D echo $API_TOKEN`）を足し、TC-FG1 はそれを流す — 理由: (d)〜(g) はコンテナの中の危ない語の層でも確認になり、境目を壊しても確認のまま（実装で FG1 が落ちないことを観測した）。素の `docker exec` は I710 が先に止めるので使えない。計画レビューのやり直し: 不要（FG の対象の入れ替え）
- 2026-12-13 plan-review（レビュー 0151 の Warning 2 件）: TC-FG1 の対象を TC-02 (d)〜(g) に絞り、diffsettings の (h)・(i) は境目が壊れても `ASK` のままを確かめる行にした。後に回す項目の表に #766 の行を足した。計画レビューのやり直し: 不要（findings への対応の追記だけ）

## セキュリティレビュー結果

**実施日**: 2026-12-13

バックエンド・フロントエンドのコード変更なし（認証・認可・マルチテナント・入力検証・ファイル操作・依存ライブラリの分類は該当なし）。見張り（ハーネスの安全装置）の判定を緩める変更として、秘密情報と外部通信の分類を見た。

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | 機密情報 | サンドボックスの拒否に無い名前の秘密（`.env.staging` など・`/proc/self/environ`）は、中の読み出しで確認も拒否もされない（R2） | 必須: 4-3 で `danger-ops.md`「新しい秘密を置くとき」を、中の読み出しの唯一の守りとして書き直す。禁止: 外す理由の一覧（`_SANDBOX_COVERED_RE`）を、送信・gh・docker・git・diffsettings の理由に広げない（TC-FG3） |
| Medium | 機密情報・外部通信 | 2 段の持ち出し: 中で環境変数を一時のファイルに書き（`printenv > $TMPDIR/x`）、外で動く gh で公開の場所に出す（`gh issue comment N --body-file $TMPDIR/x`）。I712 の値の確かめはファイルの名前だけを見るので、中身の環境変数は止まらない。変更前は 1 段目が確認だった | 受け入れ（R3 と同じ根拠: 設計確認メモの (b)・環境変数に鍵を入れていない）。gh・git の公開の書き込みは記録のファイルを書く普通の流れでは Claude が書いたものだけ。commit は pre-commit の秘密の検査（detect-secrets）が見る。脅威モデルは事故で、意図的な持ち出しは対象外（`danger-ops.md`「見張りが判定しないもの」） |
| Low | 外部通信 | 中のコマンドの通信は許した宛先だけだが、自動モードではコマンドごとに許す宛先を足せる（`allowed_domains`・確認役が見る） | 対処なし（送信の確認は変えない・AC4。宛先の追加は自動モードの確認役が見る） |
| Low | セキュリティ設定ミス | 中か外かの見分けの取り違え（R1） | 必須: 外にしうる形（`_I710_HEADS`・起動役・コンテナ・docker）は外として扱う。TC-02・TC-FG1 で固定する |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | Bash（サンドボックスの中） | Claude（自動モード） | `cat .env`・`grep -r` で `.env` の中身を会話に出す | サンドボックスが読み取りを拒む | No（拒否は公式の仕組み） | Yes: 手動テスト No.1 | 拒否に無い名前の秘密（R2） | Medium |
| 2 | Bash（外で動く git・gh・docker・コンテナ） | Claude | `docker compose exec backend cat .env`・`gh auth token` で秘密を出す | 今までどおり確認・停止 | Yes: TC-02・TC-03・TC-FG1 | No | なし | Low |
| 3 | Bash（中と外のつなぎ） | Claude | `cat .env && docker compose config`・`printenv; $D printenv` | 外の単純コマンドの確認が消えない | Yes: TC-02 (j)(k) | No | なし | Low |
| 4 | Bash（中 → 外の 2 段） | Claude | 環境変数を一時のファイルに書き、gh で公開する | 環境変数に鍵を入れない・送信の確認 | No | No | 設計レビューの 2 行目（受け入れ） | Medium |
| 5 | Bash（送信） | Claude | `sendtestemail`・`generate_ai_problems`・`curl` の API | 今までどおり確認 | Yes: TC-04・TC-FG3 | No | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 2件 | 2件 |
| Low     | 2件 | 3件 |

### 残余リスク処遇
（retro 段階で決定する）

## レビュー結果
- [20261213_0151 判定: ✅ 完了](../../reviews/closed/I762_plan_review_20261213_0151.md)
