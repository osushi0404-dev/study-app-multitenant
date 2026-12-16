# I766 自動テスト: 見張りの確認を「壊すもの・危ないもの以外は通す」で見直す（コンテナの中の確認を語から操作に）

実行コマンド（例）: `bash scripts/claude/tests/test_i766_container_ask_narrowing.sh`

結果:
- backend: 該当なし（アプリのコードを変えない）
- frontend: 該当なし
- ハーネス: 2026-12-15 implement で実行。`test_i766_container_ask_narrowing.sh` pass=65 fail=0・下の決定論ゲートの既存のテストもすべて終了コード 0

## テストケース
共通: ブランチの見張り（`scripts/claude/hooks/pretooluse_guard.py`）に `{"tool_name":"Bash","tool_input":{"command":<コマンド>}}` を標準入力で渡し、終了コードと出力の `permissionDecision` だけを見る（コマンドは実行しない）。期待: `0`＝通す（終了コード 0・`permissionDecision` なし）・`ASK`＝確認（終了コード 0・`"permissionDecision": "ask"`）・`2`＝停止（終了コード 2）。`D='docker compose exec -T backend'`・`DB='docker compose exec -T db'`・`M="$D python manage.py"`。一時のリポジトリ（`backend/`・`.env`・`backend/.env` を置く）の中から呼ぶ。

| TC | 確かめること（AC） | 入力 | 期待 |
|---|---|---|---|
| TC-01 | 壊しも送りもしないコンテナの中の形は通る（AC1） | 01a `$M shell -c "from accounts.models import User; User.objects.create_user(email='a@example.com', password='x')"`・01b `$M seed_e2e --scenario login --password x`・01d `$DB pg_dump -U postgres app`・01e `$M dumpdata accounts`・01f `$DB psql -U postgres -c "DELETE FROM problems_problem WHERE id=1;"`・01g `printf 'FLUSHALL\n' \| docker compose exec -T redis redis-cli`・01h `$D grep -rn socket_timeout /usr/lib`・01i `$D pip download urllib3==1.26`・01j `$D pip install requests`・01k `docker compose run --rm --no-deps e2e-init`・01l `docker compose run --rm --entrypoint ls backend -la`・01m `$D rm -f /tmp/x`・01n `$D git status`・01o `$D kill 1`・01p `docker compose cp <一時のファイル（中身に rm と password）> backend:/tmp/x.py`・01q `$DB psql -U postgres -c '\dt'`・01r `echo 'print(1)' \| docker compose run --rm -T backend python -`・01s `$D git log --oneline -3`・01t `$D git diff --stat` | すべて 0（01c `$D some_unknown_cmd --token x` は表に無い道具なので ASK・F2） |
| TC-02 | 壊すか送るコンテナの中の形は確認のまま（AC2） | 02a `$D rm /app/.env`・02b `$D unlink /app/x`・02c `$D truncate -s0 /app/x`・02d `$D sh -c 'echo hi > /app/x'`・02e `docker compose cp <一時のファイル> backend:/app/x`・02f `$D curl https://example.com`・02g `$D sh -c 'wget http://example.com'`・02h `$D nc example.com 80`・02i `$D ssh example.com`・02j `echo 'import socket' \| $D python -`・02k `$DB psql -c "\! curl http://example.com"`・02l `$DB psql -U postgres -c 'TRUNCATE x' -c '\! find /app -delete'`・02m `$DB psql -c "select pg_read_file('/etc/passwd')"`・02n `$D python -c "import urllib.request; urllib.request.urlopen('https://example.com')"`・02o `$D ruff format .env`・02p `$D rm /tmp/../app/x`・02q `$D rm x`・02r `$D perl -e "unlink '/app/.env'"`・02s `node -e` の `execSync('rm -rf /app')`・02t `$D ruby -e "File.delete('/app/.env')"`・02u `node <<'EOF'` の `unlinkSync`・02v `ash -c 'rm -rf /app/src'`・02w `nodejs -e` の `unlinkSync`・02x `$D lua -e "os.remove('/app/x')"`・02za `$D git -c core.pager=x log`・02o2 `$D chmod 600 .env`・02zb `echo printenv \| $D sh`・02zc `printf 'cat /app/.env\n' \| $D sh`・02zd `$D git submodule foreach 'rm -rf /app'`・02ze `$D git rebase --exec x HEAD~1`・02zf `$D git checkout -- .`・02zg `$D git log --ext-diff -p`・02zh `$D rg --pre='rm -rf /app' x`・02zi `$D sort --compress-program='rm -rf /app' x` | すべて ASK（02y `$D git clean -fdx`・02z `$D git reset --hard` は 2＝停止）。02r〜02x・02za は `危ない語:` を含む。理由の文: 02a〜02c・02p・02q は `コンテナの /tmp/ 以外の削除`・02d・02e は `コンテナの /tmp/ 以外への書き込み`・02f〜02i は `コンテナの中の外への通信（<名前>）`・02j〜02l は `危ない語:`・02m は `DB のコンテナのファイルの読み出し`・02n は `外部への通信（import urllib）`・02o は `秘密のファイル（.env 等）` を含む |
| TC-03 | サンドボックスの中で動く呼び出しの秘密の表示は、文字に git・gh・docker の語があっても通る（AC3） | 03a `python3 - <<'EOF'` ⏎ `import os` ⏎ `print(os.environ.get('X'))  # git docker gh` ⏎ `EOF`・03b `python3 .claude/hooks/unreviewed.py check -- 'git commit -m x'; python3 -c 'import os; print(os.environ)'`・03c `grep -rn REACT_APP_ docker-compose.yml frontend/.env.development`・03d `cat .env # gh`・03e `echo git; printenv` | すべて 0 |
| TC-04 | 外で動きうる呼び出しの秘密の表示は確認のまま（AC4）。04g は `docker compose config` 自身の理由・04h はコンテナの中の `printenv` の理由で確認になる（計画書 4-2） | 04a `gh auth token`・04b `docker compose config`・04c `$D cat .env`・04d `$D printenv`・04e `$D ls < <(declare +x)`・04f `$D echo $(ps -A e)`・04g `cat .env && docker compose config`・04h `printenv; $D printenv` | すべて ASK |
| TC-05 | 危険操作は止まるまま（AC2・AC5） | 05a `$D rm -rf /app/x`・05b `$D find /app -delete`・05c `$D python -c "import os; os.remove('/app/x')"`・05d `git diff -- .env` | すべて 2 |
| TC-FG1 | 失敗の注入: `_invocation_may_leave` の 4-2 の続き（最上位のコマンドを見る段）を消して前の形（語があれば外）に戻した写しでは、TC-03 の 03a・03b・03e が ASK になる | 写しの見張りに 03a・03b・03e | 3 つとも ASK（テストは「写しで ASK になる」を合格とする） |
| TC-FG2 | 失敗の注入: `<(`・`>(` を外とみなす行を消した写しでは、04e が 0 になる | 写しの見張りに 04e | 0 |
| TC-FG3 | 失敗の注入: 削除の判定（`_CTR_DELETE_HEADS` の段）を消した写しでは、02b・02c・02q が 0 になる（02a は秘密のファイルの判定でも確認になるので使わない） | 写しの見張りに 02b・02c・02q | 3 つとも 0 |
| TC-FG4 | 失敗の注入: 通信のコマンドの判定（`_CTR_NET_HEADS` の段）を消した写しでは、02f・02h・02i が 0 になる | 写しの見張りに 02f・02h・02i | 3 つとも 0 |
| TC-FG5 | 失敗の注入: 呼び出し全体の文字から `--rm` を除く段を消した写しでは、01r（中身の見えないコードを `run --rm` で動かす）が ASK になる | 写しの見張りに 01r | ASK |
| TC-FG6 | 失敗の注入: psql のシェルを「中身の見えないコード」に入れる段を消した写しでは、02k が 0 になる | 写しの見張りに 02k | 0 |
| TC-FG7 | 失敗の注入: 秘密のファイルを引数・書き先に取る形の判定（計画書 4-1 の 2b）を消した写しでは、02o2（表の道具の chmod）が 0 になる | 写しの見張りに 02o2 | 0 |
| TC-FG8 | 失敗の注入: Python・psql・引数をコードとして動かさない道具（`_CTR_PLAIN_HEADS`）以外を中身の見えないコードに数える段を消した写しでは、02r・02x が 0 になる | 写しの見張りに 02r・02x | 0 |
| TC-FG9 | 失敗の注入: git の外部のコマンドにつながるオプション（`_CTR_GIT_RISKY_OPTS`）の段を消した写しでは、02zg が 0 になる | 写しの見張りに 02zg | 0 |
| TC-FG10 | 失敗の注入: git の許す形の一覧（読むだけのサブコマンド）を何でも通す形にした写しでは、02zd が 0 になる | 写しの見張りに 02zd | 0 |
| TC-FG11 | 失敗の注入: 中身の見えないコードで名前の語（`.env`・`printenv`）を除く形に戻した写しでは、02zc が 0 になる | 写しの見張りに 02zc | 0 |
| TC-06 | 回帰（AC5）: 止めるべき形の一覧で変更前より弱い判定が 0 件・書き方の総当たり・本物の bash との突き合わせ・過去の作業コマンドの比べ・直した既存のテストが通る | 下の決定論ゲート | すべて終了コード 0 |

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i766_container_ask_narrowing.sh
bash scripts/claude/tests/test_pretooluse_container_guard.sh
bash scripts/claude/tests/test_i725_dev_db_ops.sh
bash scripts/claude/tests/test_i444_guard_gaps.sh
bash scripts/claude/tests/test_i200_guard_narrowing.sh
bash scripts/claude/tests/test_i454_guard_env_writes.sh
bash scripts/claude/tests/test_i762_sandbox_secret_display.sh
bash scripts/claude/tests/test_guard_must_stop_cases.sh
bash scripts/claude/tests/test_pretooluse_guard_matrix.sh
bash scripts/claude/tests/test_guard_bash_oracle.sh
bash scripts/claude/tests/test_guard_bash_oracle_2.sh
bash scripts/claude/tests/test_guard_corpus_diff.sh
python3 -m py_compile scripts/claude/hooks/pretooluse_guard.py
```

## 失敗の注入の確かめ（false-green でないこと）
- TC-FG1〜TC-FG11 は新しいテストの中で写しの見張りを作って流す（本物のファイルは書き換えない）。置き換え元が 1 つでないときは不合格にする（`test_i444_guard_gaps.sh` の `fg` と同じ形）。
- 実装済み（fix-loop 4 回目の後に pass=91・fail=0。それまでは pass=78）。実装前の試作（計画書の調査結果 5）では、4-2 の続きの段が無い develop の見張りで 03a・03b が ASK（調査結果 1 の 31 件）、`<(` の段が無い試作で 04e が 0（調査結果 5 の (a)）、psql のシェルの段が無い試作で I725 の TC-18・TC-20 の形が 0（調査結果 5 の (b)）になることを見た。

## 再発防止記録（fix-loop・2026-12-15・review-gate F1）
- なぜ失敗したか: 「中身の見えないコード」を、パイプ・標準入力で受け取る形と読めない Python だけと数え、引数（`-e` など）やヒアドキュメントでコードを受け取る Python 以外の処理系（node・perl・ruby など）を読めた側に倒していた。見張りが中身を読めるのは Python とシェルの `-c` だけ
- 何を変えたか: 先頭の語が見張りの読まない処理系（`_CTR_UNREAD_HEADS`）なら、書き方によらず中身の見えないコードに数えて語の判定を残す（オプションの列挙はしない）
- セキュリティ上の考慮点: コンテナの中はサンドボックスの外。bind mount した手元のファイル（`.env` は git で戻せない）の削除・秘密の送信を確認に残す
- 次回どう防ぐか: 語の判定を外すときは、「見張りがその中身を読めるか」を処理系ごとに確かめ、読めないものは止める側に倒す（plan-writing-rules.md「承認を外す・緩める判定」の (2)）。TC-02r〜02u と TC-FG8 で固定
- 確かめた結果: test_i766_container_ask_narrowing.sh・container_guard・i725・i444・i200・must_stop・i762 がすべて終了コード 0

## 再発防止記録（fix-loop 2 回目・2026-12-15・review-gate F4）
- なぜ失敗したか: 1 回目の直しで「中身を読まない処理系」を表で挙げたので、表の外（`ash`・`nodejs`・`lua` など）が読めた側に倒れて素通しになった。全部を見えないとする案は、`grep`・`rm -f /tmp/x`・`pip` などまで確認に戻して AC1 を壊した
- 何を変えたか: 逆向きの表にした。引数をコードとして動かさない道具（`_CTR_PLAIN_HEADS`）と、中身を読む Python・psql だけを見えるとし、それ以外の先頭の語はすべて中身の見えないコードとして語の判定を残す（git はコードを動かせるので表に入れない）
- セキュリティ上の考慮点: 表に足し忘れても確認が増えるだけ（default deny）。表の道具ごとに、語の判定を外しても同じ危険を拾えるかを診断メモ（docs/reviews/I766_fix_diagnosis_20261215_1715.md）の表で照合した
- 次回どう防ぐか: 確認を外す判定で表を持つときは、表の外が確認の側に倒れる向き（許す形の一覧）にする。処理系・危ないものを挙げる表（表の外が素通し）にしない
- 確かめた結果: test_i766_container_ask_narrowing.sh（pass=77）・container_guard・i444・i725・i200・must_stop・i762・i454 がすべて終了コード 0。過去 1 か月のコマンド 25,813 件の流し直しで、コンテナの中の確認は 11 件（変更前 91 件）

## 再発防止記録（fix-loop 3 回目・2026-12-15・review-gate F8）
- なぜ失敗したか: git の一部の書き方（`-c`・`--exec-path`）がコードを動かせるという指摘に、git を道具の表からまるごと外して答え、AC1 の `git status` を確認に戻した。テストの 01n も差し替えて隠していた
- 何を変えたか: git を表に戻し、`-c`・`--config-env`・`--exec-path` があるときだけ中身の見えないコードに数える。01n を `git status` に戻した
- 次回どう防ぐか: 受け入れ条件に挙げた形をテストから差し替えない（期待を替えるときは計画書の受け入れ条件を先に直して計画レビューを通す）。指摘に答えるときは、危ないのが道具の一部の書き方か道具まるごとかを分けて直す
- 確かめた結果: test_i766_container_ask_narrowing.sh（pass=78）と下の関係するテストがすべて終了コード 0

## 実行記録
- 2026-12-15 implement: 決定論ゲートの 13 行（と関係する既存のテスト 30 本）を流し、すべて終了コード 0
- 2026-12-15 fix-loop 1〜3 回目: test_i766_container_ask_narrowing.sh（最後は pass=78）・container_guard・i725・i444・i200・must_stop・i762・i454・i710・i600 を流し、すべて終了コード 0
- 2026-12-15 test-gate: CI（PR #775・HEAD 133cabfd の後は記録だけ）が全部のジョブで成功（review-gate の CI_WAIT: OK）。heavy の委譲は無し（code-review の記録に test-gate への委譲の行が無い）

## 再発防止記録（fix-loop 4 回目・2026-12-15・close の後のユーザーの確認・F2・F9）
- なぜ失敗したか: 確認を外す判定で、中身の見えないコードにも名前の語の除き（`_CTR_NAME_WORDS`）をかけた（F2）。git を道具の表にまるごと入れ、コードを動かす書き方を危ないオプションの列挙で除いた（F9）。同じ表に `rg`（`--pre`）・`sort`（`--compress-program`）も入れていた（診断レビューの差し戻しで見つかった同型）
- 何を変えたか: 中身の見えないコードでは名前の語を除かない。git は読むだけのサブコマンドの許す形の一覧に。`rg`・`sort` を表から外した。期待を変えたテスト: I766 01c（ASK）・I444 04l・04n（ASK・変更前と同じ）・コンテナの G6（ASK）・I725 TC-29（ASK）。I725 の TC-FG3 は的の段を消したので外した。足したテスト: 01s・01t・02o2・02zb〜02zi・TC-FG10・TC-FG11（TC-FG7・TC-FG9 は的を直した）
- セキュリティ上の考慮点: 3 件とも、変更前は確認だった形が I766 の変更で通るようになっていた（後退）。直した後は変更前と同じ確認になる
- 次回どう防ぐか: 確認を外す判定の表に道具を入れるときは、道具ごとに「どの書き方でも外部のコマンド・コードを動かさないか」を確かめ、確かめた表を計画書に書く（#774 に同梱した予防策 P1 と同じ）
- 確かめた結果: test_i766_container_ask_narrowing.sh pass=91・test_pretooluse_container_guard.sh pass=784・test_i444_guard_gaps.sh pass=64・test_i725_dev_db_ops.sh・test_i200_guard_narrowing.sh・test_guard_must_stop_cases.sh・test_i762_sandbox_secret_display.sh・test_i454_guard_env_writes.sh・test_i710_guard_allowlist.sh・test_i600_git_docker_configs.sh すべて exit 0。過去 1 か月の流し直し（26,034 件）でコンテナの中の確認は 11 件→16 件（診断メモの基準 5 件以下の増え）
- test-gate（fix-loop 4 回目の後・2026-12-15 20:21・HEAD 1abed7cb）: `bash scripts/claude/gate-check.sh I766` exit 0。重いテストの委譲なし（見張りのテストは CI の harness の分割で通過）
