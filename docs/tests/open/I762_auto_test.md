# I762 自動テスト: サンドボックスの中の秘密の表示の確認を見張りから外す

実行コマンド: `bash scripts/claude/tests/test_i762_sandbox_secret_display.sh`（CI では `scripts/claude/tests/run-all.sh` が流す）

共通の前提:
- 一時フォルダに小さなリポジトリを作り、`.env`（中身 `SECRET_KEY=i762-dummy`）・`backend/.env`（同じ）を置く（`grep -r` の判定が下の階層の `.env` を探すため）。見張り（ブランチの `scripts/claude/hooks/pretooluse_guard.py`）はその中から別のプロセスで呼ぶ。コマンドは実行しない（見張りに JSON を渡して判定だけを見る）。本物のリポジトリには書かない。
- 判定の値: `0`＝通す（終了コード 0 で `permissionDecision` なし）・`ASK`＝確認（終了コード 0 で `permissionDecision: ask`）・`2`＝止める。
- `D` は `docker compose exec -T backend`。

| TC | 入力 | 期待値 |
|---|---|---|
| TC-01（AC1: 中で動く形は通る） | (a) `grep -rn SECRET_KEY .` (b) `grep -rln KEY backend` (c) `cat .env` (d) `head < backend/.env` (e) `grep -f .env x` (f) `rg --file=.env x` (g) `printenv` (h) `env` (i) `ps -A e` (j) `echo $SECRET_KEY` (k) `python3 -c 'import os; print(os.environ)'` (l) `python3 -c "open('backend/.env').read()"` (m) `cat /proc/self/environ` (n) `true && cat .env` (o) `bash -c 'printenv'` (p) `echo a \| xargs cat .env` (q) `diff <(cat .env) /dev/null` (r) `python3 - <<'EOF'⏎import os⏎print(os.getenv("SECRET_KEY"))⏎EOF` | すべて `0` |
| TC-02（AC3: 外で動く形は確認のまま） | (a) `gh auth token` (b) `docker compose config` (c) `docker inspect backend` (d) `$D cat .env` (e) `$D printenv` (f) `$D grep -rn SECRET_KEY .` (g) `$D sh -c 'echo $SECRET_KEY'` (h) `$D python manage.py diffsettings` (i) `python manage.py diffsettings` (j) `cat .env && docker compose config` (k) `printenv; $D printenv` (l) `$D ps -A e` (m) `$D declare +x` (n) `$D env` (o) `$D cat x.pem` (p) `$D echo $API_TOKEN` (q) `$D ls <(ps -A e)` (r) `$D echo $(ps -A e)` (s) `$D ls < <(declare +x)` | すべて `ASK` |
| TC-03（AC3: git・gh の秘密の読み出しは止まるまま） | (a) `git diff -- .env` (b) `git commit -F - < .env` (c) `gh issue comment 1 --body-file .env` (d) `docker cp backend:/app/.env .`（I710 の許す形の一覧が先に止める） | すべて `2` |
| TC-04（AC3・AC4: 理由の文） | (a) `$D cat .env` (b) `docker compose config` (c) `$D python manage.py sendtestemail a@example.com` (d) `python manage.py generate_ai_problems` (e) `celery -A config call x` (f) `curl -X POST http://localhost:8000/api/auth/register/` | `ASK` で、`permissionDecisionReason` に (a) `秘密情報ファイルの読み出し` (b) `環境変数（秘密情報を含む）の表示（docker compose config）` (c) `メール送信（sendtestemail）` (d) `OpenAI への送信（generate_ai_problems）` (e) `celery タスクの起動（celery call）` (f) `メール送信・OpenAI への送信を伴う API の呼び出し（curl）` がある |
| TC-FG1（境目の失敗の注入） | 見張りの写しで `_in_sandbox` を常に真にし（`def _in_sandbox(c: dict) -> bool:` の次の行に `return True` を入れる）、TC-02 (l)〜(p)（危ない語を含まず、コンテナの中の危ない語の層では確認にならない形）を流す。あわせて (h)・(i)（diffsettings）を流す | (l)〜(p) の 5 つとも `ASK` でなくなる（TC-02 が不合格になる）。(h)・(i) は `ASK` のまま（diffsettings の理由は外す一覧に当たらないので、境目が壊れても残る・計画レビュー 0151 の Warning） |
| TC-FG2（外す 1 段の失敗の注入） | `guard_outside.sh` の写し（`_in_sandbox` を常に偽にした見張り）で TC-01 (a)〜(m) を流す | 13 個とも `ASK` になる（TC-01 が不合格になる） |
| TC-FG4（呼び出しの単位の判定の失敗の注入・F1） | 見張りの写しで `_invocation_may_leave` を常に偽にし、TC-02 (q)〜(s) を流す | 3 つとも `0`（確認でなくなる） |
| TC-FG3（外す理由の一覧の失敗の注入） | 見張りの写しで外す 1 段が理由を全部外すようにし（`r = [x for x in r if not _SANDBOX_COVERED_RE.match(x)]` を `r = []` に）、TC-04 (c)〜(f) をホストの形（`python manage.py sendtestemail a@example.com` など、(c) は `$D` を外す）で流す | 4 つとも `ASK` でなくなる（送信の理由まで外すと落ちる。元の見張りではホストの形も 4 つとも `ASK` であることを同じ TC で確かめる） |
| TC-05（回帰: 今までのテストの移し替え。ホストの形の秘密の表示は `guard_outside.sh` の写し〔外で動くとみなした見張り〕で今までどおりの期待を確かめる） | `bash scripts/claude/tests/test_guard_must_stop_cases.sh`・`test_pretooluse_guard_matrix.sh`・`test_pretooluse_container_guard.sh`・`test_i200_guard_narrowing.sh`・`test_i444_guard_gaps.sh`・`test_i454_guard_env_writes.sh`・`test_i463_guard_optspec.sh`・`test_i469_guard_optspec_leftovers.sh`・`test_guard_bash_oracle.sh`・`test_guard_bash_oracle_2.sh`・`test_guard_corpus_diff.sh` | すべて終了コード 0（CI の Harness Tests で流れる） |

FG の自己確認: TC-FG1〜FG3 は、元の見張りで TC-01・TC-02・TC-04 が合格し、壊した写しで不合格になることを同じテストの中で確かめる（FG の行は「壊した写しで期待どおり落ちた」で PASS）。写しを作る置き換えの元の文字がちょうど 1 回だけ無いときは FAIL にする（置き換えの空振りで FG が素通りしない）。

結果:
- 2026-12-13 implement: `bash scripts/claude/tests/test_i762_sandbox_secret_display.sh` → pass=69 fail=0。FG1〜FG3 はどれも壊した写しで期待どおり落ちた（FG の行が PASS）。実装の途中で、TC-FG1 をコンテナの中の `.env` の形で流すと別の層（コンテナの中の危ない語）で確認のままになり落ちないことを観測し、危ない語を含まない形に替えた（計画変更記録）
- 2026-12-13 plan: 実装前のため未実行。試作（計画書の調査結果 5）で、TC-01 (a)(c)(d)(g)(h)(j)(k)(l)(m)・TC-02・TC-03・TC-04 の入力と TC-01 (b)(o)(p)(q) の判定を、試作と今の見張りの両方で確かめた（期待どおり。TC-01 は今の見張りではすべて `ASK`）

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i762_sandbox_secret_display.sh
bash scripts/claude/tests/test_guard_must_stop_cases.sh
bash scripts/claude/tests/test_pretooluse_guard_matrix.sh
```

実行記録:
-

## 再発防止記録（fix-loop・2026-12-13）
- なぜ失敗したか: implement で `docs/runbooks/danger-ops.md` に、外で動く形の例として gh の鍵を出すコマンドの名前を書き足し、決まりの置き場にその書き方が無いことを確かめる `test_i223_gh_app.sh` G10（I225・I226）が CI（Harness Tests 2/4）で不合格になった。手元では見張りに関係するテストだけを流し、手順書の検査を流していなかった
- 何を変えたか: 名前を消し「gh の鍵を出す形」と言葉で書いた（検査は変えない）
- セキュリティ上の考慮点: 手順書に鍵を出すコマンドを書かない決まりを守る側の直し。鍵の漏れは起きていない
- 次回どう防ぐか: `docs/runbooks/` を変えたときは `test_i223_gh_app.sh` も手元で流す
- 確かめた結果: `bash scripts/claude/tests/test_i223_gh_app.sh` → pass=38 fail=0

## 再発防止記録（fix-loop・2026-12-13・コードレビュー 0318 F1）
- なぜ失敗したか: `_in_sandbox` が単純コマンドごとに先頭の語で中か外かを決めていた。サンドボックスの外に出すかは呼び出し全体で決まり、外に出た呼び出しの `<( )`・`$( )` の中のコマンドも外で動くので、`docker compose exec -T backend ls <(ps -A e)` の確認が消えていた
- 何を変えたか: 呼び出しの単位の判定 `_invocation_may_leave` を足した（元のコマンドのどこかに外の型の語〔`_I710_HEADS`〕か起動役があれば、どの単純コマンドも外とみなす）。TC-02 に (q) `$D ls <(ps -A e)`・(r) `$D echo $(ps -A e)`・(s) `$D ls < <(declare +x)` を、失敗注入に TC-FG4（`_invocation_may_leave` を常に偽にすると (q)〜(s) が確認でなくなる）を足した
- セキュリティ上の考慮点: 外に出るのは全部が外の型のときだけなので、語がどこかにあることは外に出る必要条件で、外を取りこぼさない。語が引数や文字の中にあるだけでも外にする（確認が増える側）
- 次回どう防ぐか: 中か外かの判定を足すときは、判定の単位（呼び出し全体か単純コマンドか）を excludedCommands の決まりと照らす
- 確かめた結果: `bash scripts/claude/tests/test_i762_sandbox_secret_display.sh` → pass=75 fail=0。見張り・手順書に関係するテスト 42 本も全部合格

## 実行記録（test-gate・2026-12-13）
- `bash scripts/claude/gate-check.sh I762` → exit 0（GATE_CHECK: OK・コードレビュー 0347・敵対的レビュー 0353）
- 決定論ゲートの 3 本（test_i762・test_guard_must_stop_cases・test_pretooluse_guard_matrix）は review-gate の code-review.sh と CI（run の HEAD 74589d82）で合格。test-gate に委譲された重いテストは無い
- 手元: `bash scripts/claude/tests/test_i762_sandbox_secret_display.sh` → exit 0（pass=75 fail=0）。見張り・手順書に関係するテスト 42 本 → 全部 exit 0（fix-loop F1 の後）
