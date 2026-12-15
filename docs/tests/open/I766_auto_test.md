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
| TC-01 | 壊しも送りもしないコンテナの中の形は通る（AC1） | 01a `$M shell -c "from accounts.models import User; User.objects.create_user(email='a@example.com', password='x')"`・01b `$M seed_e2e --scenario login --password x`・01c `$D some_unknown_cmd --token x`・01d `$DB pg_dump -U postgres app`・01e `$M dumpdata accounts`・01f `$DB psql -U postgres -c "DELETE FROM problems_problem WHERE id=1;"`・01g `printf 'FLUSHALL\n' \| docker compose exec -T redis redis-cli`・01h `$D grep -rn socket_timeout /usr/lib`・01i `$D pip download urllib3==1.26`・01j `$D pip install requests`・01k `docker compose run --rm --no-deps e2e-init`・01l `docker compose run --rm --entrypoint ls backend -la`・01m `$D rm -f /tmp/x`・01n `$D git status`・01o `$D kill 1`・01p `docker compose cp <一時のファイル（中身に rm と password）> backend:/tmp/x.py`・01q `$DB psql -U postgres -c '\dt'`・01r `echo 'print(1)' \| docker compose run --rm -T backend python -` | すべて 0 |
| TC-02 | 壊すか送るコンテナの中の形は確認のまま（AC2） | 02a `$D rm /app/.env`・02b `$D unlink /app/x`・02c `$D truncate -s0 /app/x`・02d `$D sh -c 'echo hi > /app/x'`・02e `docker compose cp <一時のファイル> backend:/app/x`・02f `$D curl https://example.com`・02g `$D sh -c 'wget http://example.com'`・02h `$D nc example.com 80`・02i `$D ssh example.com`・02j `echo 'import socket' \| $D python -`・02k `$DB psql -c "\! curl http://example.com"`・02l `$DB psql -U postgres -c 'TRUNCATE x' -c '\! find /app -delete'`・02m `$DB psql -c "select pg_read_file('/etc/passwd')"`・02n `$D python -c "import urllib.request; urllib.request.urlopen('https://example.com')"`・02o `$D ruff format .env`・02p `$D rm /tmp/../app/x`・02q `$D rm x` | すべて ASK。理由の文: 02a〜02c・02p・02q は `コンテナの /tmp/ 以外の削除`・02d・02e は `コンテナの /tmp/ 以外への書き込み`・02f〜02i は `コンテナの中の外への通信（<名前>）`・02j〜02l は `危ない語:`・02m は `DB のコンテナのファイルの読み出し`・02n は `外部への通信（import urllib）`・02o は `秘密のファイル（.env 等）` を含む |
| TC-03 | サンドボックスの中で動く呼び出しの秘密の表示は、文字に git・gh・docker の語があっても通る（AC3） | 03a `python3 - <<'EOF'` ⏎ `import os` ⏎ `print(os.environ.get('X'))  # git docker gh` ⏎ `EOF`・03b `python3 .claude/hooks/unreviewed.py check -- 'git commit -m x'; python3 -c 'import os; print(os.environ)'`・03c `grep -rn REACT_APP_ docker-compose.yml frontend/.env.development`・03d `cat .env # gh`・03e `echo git; printenv` | すべて 0 |
| TC-04 | 外で動きうる呼び出しの秘密の表示は確認のまま（AC4）。04g は `docker compose config` 自身の理由・04h はコンテナの中の `printenv` の理由で確認になる（計画書 4-2） | 04a `gh auth token`・04b `docker compose config`・04c `$D cat .env`・04d `$D printenv`・04e `$D ls < <(declare +x)`・04f `$D echo $(ps -A e)`・04g `cat .env && docker compose config`・04h `printenv; $D printenv` | すべて ASK |
| TC-05 | 危険操作は止まるまま（AC2・AC5） | 05a `$D rm -rf /app/x`・05b `$D find /app -delete`・05c `$D python -c "import os; os.remove('/app/x')"`・05d `git diff -- .env` | すべて 2 |
| TC-FG1 | 失敗の注入: `_invocation_may_leave` の 4-2 の続き（最上位のコマンドを見る段）を消して前の形（語があれば外）に戻した写しでは、TC-03 の 03a・03b・03e が ASK になる | 写しの見張りに 03a・03b・03e | 3 つとも ASK（テストは「写しで ASK になる」を合格とする） |
| TC-FG2 | 失敗の注入: `<(`・`>(` を外とみなす行を消した写しでは、04e が 0 になる | 写しの見張りに 04e | 0 |
| TC-FG3 | 失敗の注入: 削除の判定（`_CTR_DELETE_HEADS` の段）を消した写しでは、02b・02c・02q が 0 になる（02a は秘密のファイルの判定でも確認になるので使わない） | 写しの見張りに 02b・02c・02q | 3 つとも 0 |
| TC-FG4 | 失敗の注入: 通信のコマンドの判定（`_CTR_NET_HEADS` の段）を消した写しでは、02f・02h・02i が 0 になる | 写しの見張りに 02f・02h・02i | 3 つとも 0 |
| TC-FG5 | 失敗の注入: 呼び出し全体の文字から `--rm` を除く段を消した写しでは、01r（中身の見えないコードを `run --rm` で動かす）が ASK になる | 写しの見張りに 01r | ASK |
| TC-FG6 | 失敗の注入: psql のシェルを「中身の見えないコード」に入れる段を消した写しでは、02k が 0 になる | 写しの見張りに 02k | 0 |
| TC-FG7 | 失敗の注入: 秘密のファイルを引数・書き先に取る形の判定（計画書 4-1 の 2b）を消した写しでは、02o が 0 になる | 写しの見張りに 02o | 0 |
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
- TC-FG1〜TC-FG7 は新しいテストの中で写しの見張りを作って流す（本物のファイルは書き換えない）。置き換え元が 1 つでないときは不合格にする（`test_i444_guard_gaps.sh` の `fg` と同じ形）。
- 実装前のため未実行。試作（計画書の調査結果 5）では、4-2 の続きの段が無い develop の見張りで 03a・03b が ASK（調査結果 1 の 31 件）、`<(` の段が無い試作で 04e が 0（調査結果 5 の (a)）、psql のシェルの段が無い試作で I725 の TC-18・TC-20 の形が 0（調査結果 5 の (b)）になることを見た。
