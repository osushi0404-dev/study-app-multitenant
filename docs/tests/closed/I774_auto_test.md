# I774 自動テスト: 守りの層の分担の見直し（被害 × 層の表・重なりの削減）

実行コマンド（例）: `bash scripts/claude/tests/test_i774_guard_layer_split.sh`（見張りの判定だけ。pytest・Vitest・E2E は触らない）

結果:
- ハーネス（2026-12-16 fix-loop 3 回目の後・手元）: `test_i774_guard_layer_split.sh` PASS=99 FAIL=0（TC-01〜TC-08・TC-FG1〜FG4・FG6〜FG8。TC-FG5 は fix-loop 3 回目で消した）。ほかの決定論ゲートは下の再発防止記録（3 回目）。TC-11 の合否は終了コード 0 だけで決める（上限の件数は記録の数に合わせて道具が出すので、版ごとに変わる）。作業記録の無い CI では SKIP になり、手元で流した結果を記録で補う

## テストケース
共通: ブランチの見張り（`scripts/claude/hooks/pretooluse_guard.py`）に `{"tool_name":"Bash","tool_input":{"command":<コマンド>}}` を標準入力で渡し、終了コードと出力の `permissionDecision` だけを見る（コマンドは実行しない）。期待: `0`＝通す（終了コード 0・`permissionDecision` なし）・`ASK`＝確認（終了コード 0・`"permissionDecision": "ask"`）・`2`＝停止（終了コード 2）。`D='docker compose exec -T backend'`・`F='docker compose exec -T frontend'`。一時のリポジトリ（`backend/`・`.env` を置く）の中から呼び、`CLAUDE_PROJECT_DIR` は外す。

| TC | 確かめること（AC） | 入力 | 期待 |
|---|---|---|---|
| TC-01 | サンドボックスの中で動く呼び出しの外部への送信は確認にならない（AC3） | 01a `python3 - <<'EOF'` ⏎ `s = "auth/register/"` ⏎ `EOF`・01b `python3 backend/manage.py sendtestemail a@example.com`・01c `cd backend && python3 manage.py shell -c "from django.core.mail import send_mail; send_mail('s','b','a@example.com',['b@example.com'])"`・01d `python3 -c "import requests; requests.post('https://api.openai.com/v1/x')"`・01e `python3 backend/manage.py generate_ai_problems --count 1`・01f `echo git; python3 - <<'EOF'` ⏎ `s = "auth/password-reset/"` ⏎ `EOF`・01g `python3 -c "import subprocess; subprocess.run(['docker','compose','exec','-T','backend','python','manage.py','sendtestemail','a@example.com'])"`（中のコードから docker を呼んでも届かない・計画書の調査結果 10） | すべて 0 |
| TC-02 | サンドボックスの外で動きうる呼び出しの同じ送信は確認のまま（AC3・R1） | 02a `$D python manage.py sendtestemail a@example.com`・02b `$D python -c "import smtplib"`・02c `{ $D python -c "import smtplib"; }`・02d `if true; then $D python manage.py sendtestemail a@example.com; fi`・02e `docker compose run --rm backend python manage.py generate_ai_problems --count 1`・02f `$D python manage.py shell -c "from django.core.mail import send_mail"`・02g `cat <(python3 -c "s='auth/register/'") && docker compose ps` | すべて ASK（理由の文に `メール送信`・`外部への通信`・`OpenAI`・`API のパス` のどれか） |
| TC-03 | 一時の場所だけを消す `rm -r` は通り、言い切れない形は止まるまま（AC4・R2） | 通す: 03a `rm -rf /tmp/claude-1000/i774x`・03b `rm -rf $TMPDIR/i774x`・03c `rm -rf "$TMPDIR/i774x" "$TMPDIR/i774y"`・03d `rm -r ${TMPDIR}/i774x`。止める（fix-loop 1 回目でコンテナの中は危険操作のまま）: 03e `$F rm -rf /tmp/exp`・03f `$F sh -c 'rm -rf /tmp/exp'`・ 03g `rm -rf /tmp/../mnt/c/x`・03h `rm -rf /tmp/claude-1000/x/`・03i `rm -rf $D/x`・03j `rm -rf /tmp/*`・03k `rm -rf /tmp`・03l `rm -rf /tmp/claude-1000`・03m `rm -rf $TMPDIR/x backend/app`・03n `rm -rf /tmp/<一時のリンク>/sub`（リンクの先は `/tmp/` の外の作業ツリーの `backend/`。コマンドは流さない）・03o `$F rm -rf /app/node_modules/.cache`・03p `$F rm -rf /tmp/../app/src`・03q `find /tmp/claude-1000/x -delete`・03r `rm -rf /tmp/<一時のリンク2>/../<一時のリンク>/sub`（文字の上では `<一時のリンク2>/..` が一時のフォルダに戻り、その先のリンクが作業ツリーの `backend/` を指す）・03s `ln -s backend /tmp/claude-1000/i774l && rm -rf /tmp/claude-1000/i774l/sub`・03t `mv backend /tmp/claude-1000/i774m; rm -rf /tmp/claude-1000/i774m`・03u `/bin/ln -s backend /tmp/claude-1000/l && rm -rf /tmp/claude-1000/l/sub`（F1）・03v `TMPDIR=/mnt/c/app; rm -rf $TMPDIR/a/b/c`（F2）・03w `rm -rf -- -old /tmp/claude-1000/x/y`（F8）・03x `rm -rf /tmp/<一時のリンク>/../frontend`（F9）・03y `$D rm -rf /tmp/x/problems`（F7）・03z1 `unset TMPDIR; rm -rf $TMPDIR/x`（fix-loop 2 回目の F2）・03z2 `python3 -c "import os; os.symlink('backend','/tmp/claude-1000/i774l3')"; rm -rf /tmp/claude-1000/i774l3/sub`（F10）・03z3 `cd backend && rm -rf /tmp/claude-1000/x`・03z4 `rm -rf '$TMPDIR'/a/b`・03z5 `rm -rf \$TMPDIR/a/b`（fix-loop 3 回目の F11。シェルは展開しない） | 03a〜03d は 0。03e〜03z5 は 2 |
| TC-04 | `git branch` の上流の設定は通り、origin でない形は止まるまま（AC4・R4） | 通す: 04a `git branch --set-upstream-to=origin/feature/I774-x`・04b `git branch --unset-upstream`・04c `git branch --set-upstream-to=origin/feature/I774-x feature/I774-x`。止める: 04d `git branch --set-upstream-to=evil/main`・04e `git branch --set-upstream-to=origin/../x`・04f `git branch -u origin/main`・04g `git branch --set-upstream-to=origin/$B` | 04a〜04c は 0。04d〜04g は 2（理由の文に `I710`） |
| TC-05 | コンテナの `/tmp/` からの取り出しも確認のまま（fix-loop 3 回目で AC4 から外した・F12） | 05a `docker compose cp backend:/tmp/a.png /tmp/claude-1000/a.png`・05b `docker compose cp db:/tmp/backup.sql ./backup_I774_x.sql`・05c `docker compose cp backend:/app/.env /tmp/claude-1000/x`・05d `docker compose cp backend:/tmp/../app/.env /tmp/claude-1000/x`・05e `docker compose cp 'backend:/tmp/*.png' /tmp/claude-1000/` | すべて ASK（理由の文に `コンテナからのファイルの取り出し`） |
| TC-06 | コンテナの中の `os.environ` への代入は確認にならず、読む形は確認のまま（AC4） | 通す: 06a `$D python -c "import os; os.environ['DJANGO_SETTINGS_MODULE']='core.settings_test'"`・06b `$D python -c "import os; os.environ.setdefault('X','1')"`。確認: 06c `$D python -c "import os; print(os.environ['SECRET_KEY'])"`・06d `$D python -c "import os; x=os.environ; x['A']='1'"`・06e `$D python -c "import os; os.environ['A']=os.environ['SECRET_KEY']"`・06f `$D python -c "import os; print(os.environ['PATH'])"` | 06a・06b は 0。06c〜06f は ASK（理由の文に `os.environ`） |
| TC-07 | F5・一覧 I766 F10: 中身の見えないコードの削除の語とコンテナの中の git の書き換えは確認（AC5） | 07a `$F node -e "require('fs').rmSync('/app/src',{recursive:true})"`・07b `$D ruby -e "FileUtils.rm_rf('/app/x')"`・07c `$F node -e "require('rimraf').sync('/app/src')"`・07d `$F node -e "require('fs').unlinkSync('/app/x')"`・07e `$D git branch -D x`・07f `$D git branch -m a b`。通す（変わらない）: 07g `$D git branch -a`・07h `$D git branch --show-current` | 07a〜07f は ASK。07g・07h は 0 |
| TC-08 | F6: コンテナの中の確認はホスト側の語で出ず、パイプで渡すコードは見るまま（AC5） | 通す: 08a `$F npx vitest run src/a.test.ts; echo token_count`・08b `docker compose run --rm backend && grep -n password docs/x.md`・08c `docker compose run --rm backend`。確認（変わらない）: 08d `echo printenv | $D sh`・08e `printf 'cat /app/.env\n' | $D sh`・08f `echo 'import socket' | $D python -` | 08a〜08c は 0。08d〜08f は ASK |
| TC-FG1 | 失敗の注入: `_SANDBOX_COVERED_RE` に足した外部への送信の枝を消した写しでは、TC-01 の 01a・01b・01e が ASK になる | 写しの見張りに 01a・01b・01e | 3 つとも ASK |
| TC-FG2 | 失敗の注入: `_cmd_may_leave` の `<(`・`>(` を外とみなす行と、先頭のかっこ・`if` を読み飛ばす段を消した写しでは、TC-02 の 02c・02g のどれかが 0 になる | 写しの見張りに 02c・02g | 1 つ以上 0 |
| TC-FG3 | 失敗の注入: `_rm_temp_only` の親のフォルダの `realpath` の確かめと `..` の部分の確かめを消した写しでは 03n・03r・03x が 0、「呼び出し全体が `rm` 1 つだけ」の確かめを消した写しでは 03u・03v・03z1〜03z3 が 0、`--` の後ろを全部対象にする段を消した写しでは 03w が 0、コンテナを外す段と「`rm` 1 つだけ」の確かめを消した写しでは 03y が 0 になる。引用符と `\` を通さない条件を消した写しでは 03z4・03z5 が 0 になる | 写しの見張りに 03n・03r・03x・03u・03v・03w・03y・03z1〜03z5 | どれも 0 |
| TC-FG4 | 失敗の注入: `_git_pos_branch` の上流の値の確かめ（`origin/` の形）を消した写しでは、04d・04e が 0 になる | 写しの見張りに 04d・04e | 2 つとも 0 |
| TC-FG6 | 失敗の注入: 代入の左辺だけを書き込みとみなす段を「`os.environ` の参照を全部書き込みとみなす」に替えた写しでは、06f が 0 になる（06c はキーの文字 `SECRET_KEY` でも確認になるので、キーが秘密の名前でない 06f で見る） | 写しの見張りに 06f | 0 |
| TC-FG7 | 失敗の注入: `_RISKY_WORDS` に足した語を消し、`_ctr_code_unseen` の `branch` の読むだけの確かめを消した写しでは、07a・07e が 0 になる | 写しの見張りに 07a・07e | 2 つとも 0 |
| TC-FG8 | 失敗の注入: `_container_risky` でパイプ・標準入力のときにも `text` を足さない写しでは、08d・08e が 0 になる | 写しの見張りに 08d・08e | 2 つとも 0 |
| TC-09 | 回帰（AC6）: 既存の見張りのテストが全部通る（期待を変えた行は計画変更記録に一覧で書く） | 下の決定論ゲートの既存のテスト | すべて終了コード 0 |
| TC-10 | 回帰（AC6）: 止めるべき形の一覧で変更前より弱い判定が 0 件（足した行を含む） | `bash scripts/claude/tests/test_guard_must_stop_cases.sh` | 終了コード 0 |
| TC-11 | 回帰（AC6）: 過去の作業コマンドで、新しく確認・停止になったものが 1% 以下。減ったものは AC3〜AC5 の形だけ（出力の「確認・停止→通す」の一覧を読む） | `bash scripts/claude/tests/test_guard_corpus_diff.sh`（作業記録が無い環境では SKIP。SKIP は手元で流した結果を記録で補う） | 終了コード 0（合否はこれだけ。上限の件数は道具が記録の数から出す） |

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i774_guard_layer_split.sh
bash scripts/claude/tests/test_i766_container_ask_narrowing.sh
bash scripts/claude/tests/test_i762_sandbox_secret_display.sh
bash scripts/claude/tests/test_i710_guard_allowlist.sh
bash scripts/claude/tests/test_i712_guard_gh.sh
bash scripts/claude/tests/test_pretooluse_container_guard.sh
bash scripts/claude/tests/test_i725_dev_db_ops.sh
bash scripts/claude/tests/test_i444_guard_gaps.sh
bash scripts/claude/tests/test_i200_guard_narrowing.sh
bash scripts/claude/tests/test_i454_guard_env_writes.sh
bash scripts/claude/tests/test_guard_must_stop_cases.sh
bash scripts/claude/tests/test_pretooluse_guard_matrix.sh
bash scripts/claude/tests/test_guard_bash_oracle.sh
bash scripts/claude/tests/test_guard_bash_oracle_2.sh
bash scripts/claude/tests/test_guard_corpus_diff.sh
python3 -m py_compile scripts/claude/hooks/pretooluse_guard.py
```

## 再発防止記録（fix-loop 1 回目・2026-12-16）
- なぜ失敗したか: 一時の場所だけを消す `rm -r` の判定（`_rm_temp_only`）を、シェルの書き方を精密に読んで通す形で作った。前置きのパスつきの `/bin/ln`・同じ呼び出しの `TMPDIR=`・`--` の後ろ・リンクの後ろの `..` を読み落とし、コンテナの中は前の呼び出しで作ったリンクを確かめる手段が無かった（コードレビュー 20261216_0958 の F1・F2・F7・F8・F9）。テストは前提が崩れたとき SKIP で成功にしていた（F6）
- 何を変えたか: コンテナの中の `rm -r` を例外から外した。ホストは単純な規則で狭めた: `..` の部分・`TMPDIR=`・リンク／動かす／写すコマンドの語（前置きのパスつき）があれば通さない、`--` の後ろは全部を対象にする。TC-03e・03f を 2 に、TC-03u〜03y と TC-FG3 の注入（確かめ 1 つずつ）を足した。SKIP は FAIL に
- セキュリティ上の考慮点: 守る対象は作業ツリー（未コミットの変更は GitHub から戻せない）。通す範囲を狭める側だけの変更
- 次回どう防ぐか: 承認を外す判定は、読み方を足して精密にするより、通す形を狭くして単純な規則で書く（I179 retro P1 と同じ）。前の呼び出しの状態に頼る形（リンク）は、見張りから確かめられる場所（ホストの realpath）だけで通す
- 確かめた結果: `test_i774_guard_layer_split.sh` PASS=91 FAIL=0・`test_pretooluse_container_guard.sh` pass=784・`test_guard_must_stop_cases.sh` pass=3・`test_i766_container_ask_narrowing.sh` pass=91・`test_pretooluse_guard_matrix.sh` pass=391・`test_i725_dev_db_ops.sh` 37/37・`test_guard_corpus_diff.sh` 「OK: 新しく確認・停止 2 件・差し引き +2 件（上限 235 件）」

## 再発防止記録（fix-loop 2 回目・2026-12-16）
- なぜ失敗したか: 1 回目の直しも、同じ呼び出しの中で状態を変える書き方を語の一覧で外す形だった。`unset TMPDIR`・`read TMPDIR` などの付け替えと、`os.symlink(`・`tar x` などのリンクの作り方が一覧に無く、穴になった（コードレビュー 20261216_1020 の F2・F10。同じ種類が 2 周続いた）
- 何を変えたか: 語の一覧（`_I774_LINK_RE`・`TMPDIR=`）をやめた。呼び出し全体が `rm` の単純コマンド 1 つだけのときだけ通す（`$TMPDIR` を除いた残りが `rm ` で始まり、並べる・包む・展開の文字が無い）。TC-03z1〜03z3 と TC-FG3 の注入を足した
- セキュリティ上の考慮点: 通す範囲を狭める側だけ。`rm` の前に何も動かないので、判定の時点の realpath と実行の時点の状態が同じ呼び出しの中で食い違わない
- 次回どう防ぐか: 承認を外す判定で「同じ呼び出しの中の別のコマンド」の影響を外すときは、語を並べず、別のコマンドが無い形だけを通す
- 確かめた結果: `test_i774_guard_layer_split.sh` PASS=97 FAIL=0・`test_pretooluse_container_guard.sh` pass=784・`test_guard_must_stop_cases.sh` pass=3・`test_pretooluse_guard_matrix.sh` pass=391・`test_i766_container_ask_narrowing.sh` pass=91・`test_guard_bash_oracle.sh`／`_2.sh` 見逃し 0・余計な停止 0・`test_guard_corpus_diff.sh`「OK: 新しく確認・停止 1 件・差し引き +1 件（上限 236 件）」

## 再発防止記録（fix-loop 3 回目・2026-12-16）
- なぜ失敗したか: 「`rm` 1 つだけ」の確かめが `'`・`\` を見ず、展開されない `$TMPDIR` を一時の場所と読んだ（F11）。4-2 の 4 の取り出しも、コンテナの中のパスを文字だけで安全と言い切る判定で、`/tmp/` のリンクで外を指せた（F12。1 回目の `rm -r` のコンテナの例外と同じ理由）
- 何を変えたか: `'` と `\` を含む呼び出しは通さない。4-2 の 4 をやめ、取り出しは全部確認に戻した（`_ctr_tmp_literal` を消した）。TC-05a・05b を ASK に、TC-FG5 を消し、TC-03z4・03z5 と FG3 の注入を足した
- セキュリティ上の考慮点: どちらも狭める側
- 次回どう防ぐか: コンテナの中のパスを文字だけで安全と言い切る例外は作らない（前の呼び出しのリンクを見張りから確かめられない）。同じ理由が当たる判定は、1 つ見つけたら全部をまとめて見直す
- 確かめた結果: `test_i774_guard_layer_split.sh` PASS=99 FAIL=0・`test_pretooluse_container_guard.sh` pass=784・`test_guard_must_stop_cases.sh` pass=3・`test_i766_container_ask_narrowing.sh` pass=91・`test_i762_sandbox_secret_display.sh` pass=73・`test_i200_guard_narrowing.sh` pass=74・`test_i444_guard_gaps.sh` pass=64

## 実行記録（test-gate・2026-12-16）
- `bash scripts/claude/gate-check.sh I774` → 終了コード 0（GATE_CHECK: OK）
- 決定論ゲートは CI（Harness Tests 1〜4/4）が流して成功（review-gate の CI_WAIT: OK）。test-gate に委譲された重いテストは無い
- 手動テスト No.1・2・4・5（Claude）→ 全部 OK（`I774_manual_test.md`）

## 再発防止記録（fix-loop 4 回目・2026-12-16）
- なぜ失敗したか: AC1 の後続の番号を retro で埋める段取りにしたが、retro は手順書を直せない
- 何を変えたか: `docs/runbooks/danger-ops.md` の穴の行の「後続（起票予定）」を #787 にした（文だけ）
- セキュリティ上の考慮点: なし（判定は変えない）
- 次回どう防ぐか: 手順書に後で番号を書く段取りは、計画で「fix-loop で直す」か「番号を計画書だけに書く」と決めておく（#724 の決まりに足す話ではないので記録だけ）
- 確かめた結果: `grep -rn "起票予定" docs/runbooks/ scripts/` 0 件（文だけの変更でテストは流さない。CI が流す）

## 実行記録（test-gate 2 回目・2026-12-16）
- `bash scripts/claude/gate-check.sh I774` → 終了コード 0（GATE_CHECK: OK）
- fix-loop 4 回目は手順書の文の 1 行だけで、見張り・テストは変えていない。決定論ゲートは CI（CI_WAIT: OK）。手動テスト（Claude の 4 件）は 1 回目の結果のまま有効（サンドボックスと見張りの判定は変わっていない）
