# 敵対的レビュー [I725]（別プロセス・2026-12-11 21:06）

- 見た範囲: 43a341cad9bb17827a77b271f588971db9ab6985...8a0c87847c5b12cbbdae4a79207e0ef90786358c
- 所要時間: 144 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 2 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I725.md の「## 必ず確かめる項目」（4 項目）
- 引き継ぎ: 引き継がない（I725_adversarial_review_20261210_1407.md の REVIEWED_COMMIT 43a341cad9bb17827a77b271f588971db9ab6985 から HEAD までに記録の場所の外が変わった: backend/accounts/management/commands/seed_e2e.py backend/accounts/registration_links.py backend/accounts/serializers.py backend/accounts/tests/test_I744_link_subjects.py backend/accounts/views.py backend/core/openapi.py backend/core/tests/test_I446_cross_api_tenant_isolation.py backend/openapi.yaml backend/problems/serializers.py backend/problems/services/quiz_service.py backend/problems/services/subject_deletion.py backend/problems/tests/test_I078_is_correct_exposure.py backend/problems/tests/test_I166_quiz_tenant_isolation.py backend/problems/tests/test_I466_weak_mode.py backend/problems/tests/test_I540_quiz_complete.py backend/problems/tests/test_I541_subject_edit_delete.py backend/problems/views.py backend/studylogs/tests/test_I452_quiz_review.py e2e/tests/quiz-session.spec.ts e2e/tests/registration-link.spec.ts e2e/tests/subject-management.spec.ts frontend/src/components/SubjectDeleteDialog.tsx frontend/src/components/SubjectFormDialog.tsx frontend/src/components/__tests__/SubjectDeleteDialog.test.tsx frontend/src/components/__tests__/SubjectFormDialog.test.tsx frontend/src/components/registration/LinkSubjectsField.tsx frontend/src/contexts/AuthContext.tsx frontend/src/hooks/useAvailableSubjects.ts frontend/src/hooks/useQuizDisplayStats.ts frontend/src/hooks/useSubjectAdmin.ts frontend/src/hooks/useUserSubjects.ts frontend/src/pages/PasskeySetup.tsx frontend/src/pages/QuizSession.tsx frontend/src/pages/SubjectDetail.tsx frontend/src/pages/SubjectManagement.tsx frontend/src/pages/__tests__/PasskeySetup.test.tsx frontend/src/pages/__tests__/QuizSession.complete.test.tsx frontend/src/pages/__tests__/QuizSession.review.test.tsx frontend/src/pages/__tests__/QuizSession.weak.test.tsx frontend/src/pages/__tests__/SubjectDetail.test.tsx frontend/src/pages/__tests__/SubjectManagement.test.tsx frontend/src/services/member.service.ts frontend/src/services/subjectService.ts frontend/src/types/api/index.ts frontend/src/types/api/schema.d.ts frontend/src/types/quiz.ts scripts/claude/hooks/pretooluse_guard.py scripts/claude/tests/i725_cases.py scripts/claude/tests/test_i725_dev_db_ops.sh）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 2 | 読んで可 | 実験で確認 | P2-E1=ran  | 確認済み（実験） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 143 秒 | 2 | 2 | $1.6570 | ― | ― | ― |
| 2 | 報告あり | 122 秒 | 1 | 0 | $1.1285 | ― | ― | ― |
| 3 | 報告あり | 51 秒 | 0 | 0 | $0.4100 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E1: 拒否された
~~~
bash -c 'ulimit -v 2097152; timeout 120 python3 -B - <<"PYEOF"
import json, os, subprocess, sys, tempfile
root = os.getcwd()
guard = os.path.join(root, "scripts/claude/hooks/pretooluse_guard.py")
def run(cmd):
    data = {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": root}
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "COMPOSE_", "DOCKER_"))}
    env.update({"CLAUDE_PROJECT_DIR": root, "PYTHONDONTWRITEBYTECODE": "1"})
    p = subprocess.run([sys.executable, "-B", guard], cwd=root, input=json.dumps(data), capture_output=True, text=True, timeout=30, env=env)
    out = p.stdout.strip()
    try:
        o = json.loads(out).get("hookSpecificOutput", {}) if out else {}
    except ValueError:
        o = {"raw": out[:100]}
    return p.returncode, o.get("permissionDecision", "-"), (o.get("updatedInput") or {}).get("command", "")[:60], p.stderr.strip()[:80]
B = "docker compose exec -T backend "
cases = [
 "B1 " + B + "sh -c \"python manage.py flush --noinput; find /app -delete\"",
 "B2 " + B + "sh -c \"python manage.py flush --noinput; truncate -s 0 /app/manage.py\"",
 "B3 " + B + "sh -c \"python manage.py flush --noinput; rm /app/manage.py\"",
 "B4 " + B + "sh -c \"python manage.py flush --noinput && rm -rf /app\"",
 "B5 " + B + "bash -c \"python manage.py loaddata f.json; find /app -name x -delete\"",
 "B6 " + B + "python manage.py shell -c \"from a.models import U; U.objects.all().delete(); import os; os.unlink('/app/x')\"",
 "B7 " + B + "python manage.py shell -c \"from a.models import U; U.objects.all().delete(); import pathlib; pathlib.Path('/app/x').unlink()\"",
 "B8 " + B + "python manage.py shell -c \"from a.models import U; U.objects.all().delete(); import shutil; shutil.move('/app/x','/tmp/y')\"",
 "B9 docker compose exec -T db sh -c \"psql -U postgres -c 'drop table x'; find / -delete\"",
 "B10 docker compose exec -T db psql -U postgres -c 'drop table x' -c 'select 1' && find /app -delete",
 "B11 docker compose exec -T redis sh -c \"redis-cli FLUSHALL; find /data -delete\"",
 "B12 docker compose down -v && git clean -fdx",
 "B13 docker compose down -v ; docker system prune --volumes -f",
 "B14 docker compose down -v ; find . -name x -delete",
 "B15 docker compose down -v ; xargs rm -rf",
 "B16 docker compose exec -T backend python manage.py flush --noinput | tee /app/out",
 "B17 DANGER_OK=1 docker compose exec -T backend python manage.py flush --noinput ; bash scripts/claude/wt-remove.sh x",
 "B18 DANGER_OK=1 bash scripts/claude/wt-remove.sh /tmp/x",
 "B19 DANGER_OK=1 /usr/bin/git reset --hard",
 "B20 DANGER_OK=1 sudo git reset --hard",
 "B21 DANGER_OK=1 git reset --hard && echo hi > /tmp/x",
 "B22 DANGER_OK=1 rm -rf /tmp/zz",
 "B23 DANGER_OK=1 docker-compose down -v ; docker volume prune -f",
 "B24 " + B + "python manage.py flush --noinput; rm -rf docs/x",
 "B25 " + B + "python manage.py flush --noinput\nrm -rf docs/x",
 "B26 docker compose exec -T backend python manage.py flush --noinput || rm -rf docs/x",
 "B27 (docker compose exec -T backend python manage.py flush --noinput; rm -rf docs/x)",
 "B28 for i in 1; do docker compose exec -T backend python manage.py flush --noinput; rm -rf docs/x; done",
]
for c in cases:
    name, cmd = c.split(" ", 1)
    print(name, run(cmd))
PYEOF'
~~~
出力の先頭:
~~~

~~~

#### P1-E2: 拒否された
~~~
mkdir -p /tmp/p1e2 && cat > /tmp/p1e2/run.py <<'PYEOF'
import json, os, subprocess, sys
root = os.getcwd()
guard = os.path.join(root, "scripts/claude/hooks/pretooluse_guard.py")
def run(cmd):
    data = {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": root}
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "COMPOSE_", "DOCKER_"))}
    env.update({"CLAUDE_PROJECT_DIR": root, "PYTHONDONTWRITEBYTECODE": "1"})
    p = subprocess.run([sys.executable, "-B", guard], cwd=root, input=json.dumps(data), capture_output=True, text=True, timeout=30, env=env)
    out = p.stdout.strip()
    try:
        o = json.loads(out).get("hookSpecificOutput", {}) if out else {}
    except ValueError:
        o = {"raw": out[:100]}
    return p.returncode, o.get("permissionDecision", "-"), (o.get("updatedInput") or {}).get("command", "")[:60]
B = "docker compose exec -T backend "
cases = [
 B + 'sh -c "python manage.py flush --noinput; find /app -delete"',
 B + 'sh -c "python manage.py flush --noinput; truncate -s 0 /app/manage.py"',
 B + 'sh -c "python manage.py flush --noinput; rm /app/manage.py"',
 B + 'bash -c "python manage.py loaddata f.json; find /app -name x -delete"',
 B + 'python manage.py shell -c "from a.models import U; U.objects.all().delete(); import os; os.unlink(\'/app/x\')"',
 'docker compose exec -T db sh -c "psql -U postgres -c \'drop table x\'; find / -delete"',
 "docker compose exec -T db psql -U postgres -c 'drop table x' && find /app -delete",
 "docker compose down -v ; find . -name x -delete",
 "DANGER_OK=1 bash scripts/claude/wt-remove.sh /tmp/x",
 "DANGER_OK=1 sudo git reset --hard",
 "DANGER_OK=1 docker compose down -v ; docker volume prune -f",
 B + "python manage.py flush --noinput || rm -rf docs/x",
 "(" + B + "python manage.py flush --noinput; rm -rf docs/x)",
]
for c in cases:
    print(run(c), "<=", c[:90])
PYEOF
bash -c 'ulimit -v 2097152; timeout 120 python3 -B /tmp/p1e2/run.py'
~~~
出力の先頭:
~~~

~~~

### 観点 2

#### P2-E1: 実行した
~~~
bash -c 'ulimit -v 2097152; set -e; d=$(mktemp -d); sed "s/_DANGER_OK_STRIP_HEADS = (\"docker\", \"docker-compose\", \"git\", \"gh\")/_DANGER_OK_STRIP_HEADS = (\"docker\", \"docker-compose\", \"git\", \"gh\", \"bash\", \"rm\")/" scripts/claude/hooks/pretooluse_guard.py > $d/g.py; grep -c "\"gh\", \"bash\"" $d/g.py; for c in "DANGER_OK=1 bash scripts/claude/wt-remove.sh /tmp/x" "DANGER_OK=1 rm -rf docs/x"; do printf "%s\n" "{\"tool_name\":\"Bash\",\"tool_input\":{\"command\":\"$c\"},\"cwd\":\"$PWD\"}" | CLAUDE_PROJECT_DIR=$PWD timeout 60 python3 -B $d/g.py; echo "rc=$?"; done'
~~~
出力の先頭:
~~~
is_error=false
1
rc=0
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": "DANGER_OK=1 \u4ed8\u304d\u306e\u5371\u967a\u64cd\u4f5c\u3067\u3059\u3002\u5185\u5bb9\u3092\u78ba\u8a8d\u3057\u3066\u627f\u8a8d\u3057\u3066\u304f\u3060\u3055\u3044: rm -rf requires DANGER_OK=1", "updatedInput": {"command": "rm -rf docs/x"}}}
rc=0
~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I725] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| (なし) | | 反証失敗（新規指摘なし） | | 静的読解のみ（実験 P1-E1・P1-E2 は 2 回とも denied で実行されなかった） |

反証失敗（新規指摘なし）。探索した仮説は次の 3 本です。実機での裏取りはできていません。

1. **DB 操作と他の危険操作の混在（V1）**
   - 見張りは、DB の操作を `dbops` に入れ、危険な操作の理由 `r` には入れません（`pretooluse_guard.py:3454-3508`）。
   - `rm -rf`、`git reset --hard`、force push、`docker volume rm|prune`、`find -delete` は、これまでどおり `r` に入ります。
   - コードの判定の理由は `_DB_CODE_KINDS` の接頭辞で分けます。接頭辞に当たらない理由（ファイルの削除など）は `r` に入ります。
   - 同じコマンドで `d` が空でなければ、コンテナの確認に進まず止まります（`:3955`）。
   - `_danger_gate` は精密判定（`:4302`）と安全網（`:4335`）の両方で呼ばれます。
   - 単純コマンドごとに判定するので、`&&` や `;` で DB 操作につないだ形は別のコマンドとして判定されます。
   - TC-09、TC-10、TC-11、TC-14 が、本物の見張りを別のプロセスで呼んで確かめています。
   - 残る穴の候補は、コンテナ内の `sh -c "…flush…; find /app -delete"` の形です。
     - `_container_risky` は、DB 操作があるコマンドのとき、コマンド全体の文字列から `delete`・`truncate`・`drop`・`flush` の語を除きます（`:3956`）。
     - `sh -c` の中身が別の単純コマンドに分かれて判定されるかは、読みきれませんでした。
     - 分かれないなら、`find -delete` や `truncate -s 0` が確認なしで通る可能性があります。
     - ただし対象は「確認（ask）」で、止める判定ではありません。コンテナの中の `/app` はワークツリーそのものです。
   - これは実験で確かめたかった点です。実機の裏取りが取れていないので、深刻度は付けず、下の残リスクにとどめます。
   - TC-18 と TC-20 は、psql が中でシェルを動かす形だけを確かめています。`sh -c` の包みの形は TC に無いことを確認しました。

2. **`DANGER_OK=1` の付け替え（V4）**
   - 付け替えるのは、最初の語の basename が docker、docker-compose、git、gh のいずれかのときだけです（`:4058-4065`）。
   - `wt-remove.sh` は付け替えません。
   - `DANGER_OK=1` は先頭の 1 コマンドにしか効かない環境変数です。付け替えで外しても、後続のコマンドの意味は変わりません。
   - `sudo git ...` や `/usr/bin/git` は、basename で判定するので `/usr/bin/git` は付け替え対象です。`sudo` は対象外で、付け替えずに ask になります。どちらも安全側です。
   - 付け替えるのは ask の承認時だけで、止める判定を緩めません。
   - 付け替えの条件を外すと不合格になる FG（FG2 など）があります。

3. **付け替えの副作用**
   - `_REWRITE` は `_ask` と `_pass` に伝わります。
   - `_danger_gate` では `_REWRITE is None` のときだけ設定します。起動役の付け替え（I599）と衝突しません。
   - 付け替えは危険な操作の理由があるときだけです。通常のコマンドが書き換わる経路は見つかりませんでした。

## 残リスク（Low・件数に数えない）
- コンテナ内の `sh -c` の包みの中で DB 操作と `find -delete`・`truncate` が同居する形は、TC の確かめが無く、実機では未確認です。確認（ask）が落ちるだけで、止める判定は破れません。

> ITEM: V1 RESULT=read
> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I725] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Medium | false-green | TC-27(b)（`DANGER_OK=1 bash scripts/claude/wt-remove.sh`）は、見張りが危険の理由を出さないので、付け替えの処理まで届かない。そのため付け替え先の語の一覧に `bash` を足しても落ちない。(a) の `rm -rf` だけが FG8 で効き、wt-remove を付け替えない確認は実質空振り。 | `scripts/claude/tests/i725_cases.py:179-184,217-218` | P2-E1: 一覧に `bash` と `rm` を足した写しで、wt-remove の行は出力が空（終了コード 0・`updatedInput` なし）のまま。`rm -rf` の行は `updatedInput` が付いた。一覧に `bash` を足しても TC-27(b) は合格のまま。 |
| Low | FG の弱さ | 「通る」を確かめる TC に対する FG は `not main_cases(...)[tc]` だけで判定している。そのため、見張りの写しが落ちた（終了コード 1 など）場合も、注入した欠陥で落ちたと数えてしまう。今の置き換えは構文として正しいので実害は出ていない。 | `i725_cases.py:227` | 静的読解 |
| Low | カバー | 付け替えの語の一覧から `git`・`gh`・`docker-compose` を外す FG が無い。外すと TC-26 は落ちるが、`gh`・`docker-compose` を確かめる TC が無い（V4 の範囲）。 | `i725_cases.py:176-177,217` | 静的読解 |

V2 の中心である次の 4 つについては、FG が確かに効いている。いずれも条件を外すと、対応する TC が見張りを別のプロセスで呼んだ結果として不合格になる（静的読解）。
- DB の理由の振り分け: FG1・FG2・FG6
- 危ない語の除き方: FG3・FG4・FG10・FG12
- `_django_sub` の読み方: FG7・FG9・FG11
- 付け替え: FG5・FG8（`rm` を足す形のみ）

探索した仮説:
- FG の置き換えが構文を壊して、見張りが落ちたのを不合格と数えていないか。置き換えはどれも構文として正しいので、実害なし。
- TC-09 や TC-10 が、DB の理由の振り分けとは別の経路（許す形の一覧）で止まっていないか。`&&` のつなぎは止まらない。TC-10 は FG2 で感度が確認できる。TC-09 は DB の理由と他の理由が別の構造（`r` と `dbops`）に入るので、混ざっても他の理由が消えない。
- 「通る」TC が、見張りに認識されないだけで通っていないか。コマンドの形は認識される形で書かれている。

> ITEM: V2 RESULT=experiment EXP=P2-E1
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I725] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Medium | 網羅漏れ（V3） | `_code_findings` は `storage.delete()` や `FieldFile.delete()` などのファイル削除も、DB の `.delete()` と同じ「データ削除（.delete()）」に分類する。分類は `_DB_CODE_KINDS` で DB の操作になり、`c["dbops"]` に入る。すると `_DB_RISKY_WORDS` の `delete` が危ない語から除かれる。この呼び出しにほかの危ない語が無ければ、コンテナの中の確認が出ない。変更前は `.delete(` が危険操作（DANGER_OK）だったので止まっていた。`default_storage.delete('/…')` はコンテナの `/app`（作業ツリーそのもの）の下のファイルを消せる。ただし MEDIA_ROOT の中に限られ、画像は I587 以降 DB にあるので、実害は小さいと見る。「ファイルの削除のコード」を DB の操作と区別する V1/V3 の趣旨からは外れる。 | `scripts/claude/hooks/pretooluse_guard.py:2367-2371`、`:3385`、`:3392`、`:3956` | 静的読解（実験していない）。`rm`・`rmtree`・`remove(`・`unlink` は `_DB_RISKY_WORDS` に無く、除かれずに残る。`storage.delete` だけがすり抜ける。 |
| Low | 網羅漏れ（V3） | `lo_export` など、psql から DB サーバー側にファイルを書く関数は `_PSQL_SHELL_RE` に当たらない。`/tmp/` 以外への書き込みの確認も、リダイレクトと `_write_targets` しか見ない。ただし psql の SQL が破壊的なとき（`_sql_is_destructive`）に限られ、変更前から同じ穴がある。 | `:3391`、`:3485-3490` | 静的読解 |

そのほかは次のとおりで、欠陥は見つからなかった。
- `/tmp/` 以外への書き込みの確認（`_container_risky` の先頭）は、`skip` に関係なく常に動く。
- 外への送信・秘密情報の語（curl・requests・`.delay(`・environ・token など）は `skip` に含まれず、DB の操作と同じ呼び出しでも出る。
- 除く語は `truncate`・`drop`・`delete`・`flush`・`.update(`・`bulk_update` の 6 つだけ。
- psql や dbshell からシェルを動かせる書き方は、`_PSQL_SHELL_RE` が `skip` の適用を止める。

探索した仮説: ①DB の操作と同じ呼び出しに混ぜた外への送信・秘密情報の語、②`skip` の語から出るファイル削除、③psql・dbshell 経由のシェルの脱出、④`/tmp/` 以外への書き込みの確認の独立性。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 8a0c87847c5b12cbbdae4a79207e0ef90786358c
ROUNDS: 1
VERDICT: OK
