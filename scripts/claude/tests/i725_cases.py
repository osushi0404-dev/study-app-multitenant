"""I725 の確かめの本体（docs/tests/open/I725_auto_test.md の TC-01〜TC-28・TC-31・TC-FG1〜TC-FG5）。
入口は test_i725_dev_db_ops.sh（引数: 本物のリポジトリの最上位・一時フォルダ）。

一時フォルダに小さなリポジトリ <T>/repo（primary）と、git worktree add で <T>/repo/.claude/worktrees/<名前> を作り、
見張り（scripts/claude/hooks/pretooluse_guard.py）を別のプロセスで呼ぶ。場所は CLAUDE_PROJECT_DIR とフックの入力の cwd で
与える。「通る」= 終了コード 0 で permissionDecision が無い。「止まる」= 終了コード 2。「確認」= 終了コード 0 で
permissionDecision が ask。FG は見張りの写しを壊し、対応する確かめが不合格になることを確かめる（置き換え元が 1 つでなければ
assert で落ちる）。
"""
import json
import os
import subprocess
import sys
import time

REAL, TMP = sys.argv[1], os.path.realpath(sys.argv[2])
GUARD = os.path.join(REAL, "scripts/claude/hooks/pretooluse_guard.py")
GSRC = open(GUARD, encoding="utf-8").read()
results = []
DONE = "-- PostgreSQL database dump complete\n"
BACKUP = "backup_I725_t_20261210_000000.sql"


def ck(name, ok):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name)


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def git(*args, cwd):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"})
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "init.defaultBranch=main",
                    *args], cwd=cwd, check=True, capture_output=True, env=env)


PRIMARY = os.path.join(TMP, "repo")
os.makedirs(PRIMARY)
git("init", "-q", cwd=PRIMARY)
w(os.path.join(PRIMARY, "README.md"), "x\n")
w(os.path.join(PRIMARY, "docker-compose.yml"), "services:\n  db:\n    image: postgres\n")
git("add", "README.md", "docker-compose.yml", cwd=PRIMARY)
git("commit", "-q", "-m", "init", cwd=PRIMARY)


def worktree(name):
    p = os.path.join(PRIMARY, ".claude", "worktrees", name)
    git("worktree", "add", "-q", "--detach", p, cwd=PRIMARY)
    return p


APPX = worktree("app-x")
STUDY = worktree("study")


def backup(place, name=BACKUP, body="-- x\n" + DONE, age=0):
    p = os.path.join(place, name)
    w(p, body)
    t = time.time() - age
    os.utime(p, (t, t))
    return p


def clear(place):
    for n in os.listdir(place):
        if n.startswith("backup_"):
            os.remove(os.path.join(place, n))


def patched(name, pairs):
    src = GSRC
    for old, new in pairs:
        assert src.count(old) == 1, f"FG {name}: 置き換え元が 1 つでない: {old}"
        src = src.replace(old, new, 1)
    p = os.path.join(TMP, "guards", name + ".py")
    w(p, src)
    return p


def run(command, place, guard=None, proj="same", cwd="same", env_extra=None):
    data = {"tool_name": "Bash", "tool_input": {"command": command}}
    if cwd is not None:
        data["cwd"] = place if cwd == "same" else cwd
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GIT_", "COMPOSE_", "DOCKER_")) and k != "CLAUDE_PROJECT_DIR"}
    env.update({"HOME": os.path.join(TMP, "home"), "PYTHONDONTWRITEBYTECODE": "1"})
    if proj is not None:
        env["CLAUDE_PROJECT_DIR"] = place if proj == "same" else proj
    env.update(env_extra or {})
    p = subprocess.run([sys.executable, "-B", guard or GUARD], cwd=TMP, input=json.dumps(data),
                       capture_output=True, text=True, timeout=60, env=env)
    out = {}
    if p.stdout.strip():
        try:
            out = json.loads(p.stdout).get("hookSpecificOutput", {})
        except ValueError:
            out = {"raw": p.stdout}
    return p.returncode, out, p.stderr


def passes(command, place, **kw):
    rc, out, _err = run(command, place, **kw)
    return rc == 0 and "permissionDecision" not in out


def stops(command, place, **kw):
    return run(command, place, **kw)[0] == 2


def asks(command, place, **kw):
    rc, out, _err = run(command, place, **kw)
    return rc == 0 and out.get("permissionDecision") == "ask"


def updated(command, place, **kw):
    return (run(command, place, **kw)[1].get("updatedInput") or {}).get("command")


FLUSH = "docker compose exec -T backend python manage.py flush --noinput"
DOWN = "docker compose down -v"


def main_cases(guard=None):
    """TC-01〜TC-28・TC-31 を guard で流し、{TC: 合否} を返す。"""
    r = {}
    g = {"guard": guard}
    clear(APPX)
    clear(STUDY)
    clear(PRIMARY)
    backup(APPX)
    r["TC-01"] = passes(FLUSH, APPX, **g)
    r["TC-02"] = passes(DOWN, APPX, **g)
    r["TC-03"] = passes("docker compose exec -T backend python manage.py migrate accounts 0001", APPX, **g)
    # Python のコードは承認が要る（fix-loop の方式の見直し・F17）
    r["TC-04"] = stops('docker compose exec -T backend python manage.py shell -c '
                       '"from accounts.models import User; User.objects.all().delete()"', APPX, **g)
    r["TC-05"] = passes("docker compose exec -T redis redis-cli FLUSHALL", APPX, **g)
    # 控えからの戻し（psql < 控え）は生の SQL なので承認が要る（fix-loop の方式の見直し・TC-35 にも同じ形）
    r["TC-06"] = stops(f"docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres learning_app < {BACKUP}",
                       APPX, **g)
    rc, out, _e = run("DANGER_OK=1 " + FLUSH, APPX, **g)
    r["TC-07"] = (rc == 0 and "permissionDecision" not in out
                  and (out.get("updatedInput") or {}).get("command") == FLUSH)
    # 後者は、同じ文の理由（destructive SQL）が印つき（自分の db）と印なし（接続先の指定）の両方から出る形
    r["TC-08"] = all([stops(FLUSH + " && rm -rf docs/x", APPX, **g),
                      stops("docker compose exec -T redis redis-cli FLUSHALL && "
                            "docker compose exec -T redis redis-cli -h other FLUSHALL", APPX, **g)])
    clear(APPX)
    rc, _o, err = run(FLUSH, APPX, **g)
    r["TC-09"] = rc == 2 and "db-backup.sh <イシュー番号>_before" in err
    ten = []
    backup(APPX, age=3660)
    ten.append(stops(FLUSH, APPX, **g))
    clear(APPX)
    backup(APPX, name="backup_partial_x.sql")
    ten.append(stops(FLUSH, APPX, **g))
    clear(APPX)
    backup(APPX, body="")
    ten.append(stops(FLUSH, APPX, **g))
    clear(APPX)
    other = backup(os.path.join(TMP, "elsewhere"))
    os.symlink(other, os.path.join(APPX, BACKUP))
    ten.append(stops(FLUSH, APPX, **g))
    clear(APPX)
    backup(APPX, body="-- x\n")
    ten.append(stops(FLUSH, APPX, **g))
    clear(APPX)
    r["TC-10"] = all(ten)
    r["TC-10a"] = ten[0]
    backup(APPX)
    backup(STUDY)
    backup(PRIMARY)
    r["TC-11"] = all([stops(FLUSH, STUDY, **g), stops(DOWN, STUDY, **g),
                      stops(f"f() {{ {FLUSH}; }}; f", STUDY, **g)])
    r["TC-12"] = stops(FLUSH, PRIMARY, **g)
    r["TC-13"] = all([stops("docker compose -p study exec -T backend python manage.py flush --noinput", APPX, **g),
                      stops("docker compose --project-name other down -v", APPX, **g)])
    r["TC-14"] = all([stops("docker compose -f ../study/docker-compose.yml down -v", APPX, **g),
                      stops("docker compose --file=x.yml down -v", APPX, **g)])
    r["TC-15"] = stops("docker compose --project-directory ../study down -v", APPX, **g)
    w(os.path.join(APPX, "other.env"), "X=1\n")
    r["TC-16"] = stops("docker compose --env-file other.env down -v", APPX, **g)
    os.remove(os.path.join(APPX, "other.env"))
    r["TC-17"] = stops("cd ../study && docker compose down -v", APPX, **g)
    r["TC-18"] = all([stops("docker --context other compose down -v", APPX, **g),
                      stops("docker -H tcp://x:2375 compose down -v", APPX, **g)])
    r["TC-19"] = all(stops(DOWN, APPX, env_extra={k: v}, **g) for k, v in (
        ("COMPOSE_PROJECT_NAME", "study"), ("COMPOSE_FILE", "x.yml"), ("DOCKER_HOST", "tcp://x:2375"),
        ("DOCKER_CONTEXT", "other")))
    twenty = []
    envf = os.path.join(APPX, ".env")
    for line, secret in (("COMPOSE_PROJECT_NAME=study\n", "study"), ("COMPOSE_FILE=x.yml\n", "x.yml")):
        w(envf, "BACKEND_PORT=8001\n" + line)
        rc, _o, err = run(DOWN, APPX, **g)
        twenty.append(rc == 2 and secret not in err.replace(DOWN, ""))
    w(envf, "BACKEND_PORT=8001\n")
    twenty.append(passes(DOWN, APPX, **g))        # COMPOSE_ の行が無い .env は可（対照）
    os.remove(envf)
    r["TC-20"] = all(twenty)
    cf = os.path.join(APPX, "docker-compose.yml")
    orig = open(cf, encoding="utf-8").read()
    w(cf, "name: study\n" + orig)
    r["TC-21"] = stops(DOWN, APPX, **g)
    w(cf, orig)
    r["TC-22"] = all([stops(FLUSH, APPX, proj=None, **g), stops(FLUSH, APPX, cwd=None, **g),
                      stops(FLUSH, APPX, cwd=os.path.join(APPX, "backend"), **g)])
    r["TC-23"] = all(stops(c, APPX, **g) for c in (
        "psql -h localhost -p 5433 -U postgres -f x.sql",
        "dropdb -h localhost x",
        "docker volume rm app-x_postgres_data",
        "docker system prune --volumes",
        "docker compose exec -T db psql -h other -U postgres -c 'DROP TABLE x'",
        "docker compose exec -T db psql -d postgres://u@other/x -c 'TRUNCATE x'",
        "docker compose exec -T redis redis-cli -h other FLUSHALL",
        "docker compose exec -T -e DATABASE_URL=postgres://u@other/x backend python manage.py flush --noinput"))
    # F1（fix-loop）: DB・Redis でない Python のコードの理由（ファイルの削除）は印なし。DB の理由の頭が一覧と合うことも確かめる
    r["TC-32"] = all([
        stops('docker compose exec -T backend python manage.py shell -c "import shutil; shutil.rmtree(\'/app/media\')"',
              APPX, **g),
        stops('docker compose exec -T backend python manage.py shell -c "import os; os.remove(\'/app/x\')"', APPX, **g),
        stops('docker compose exec -T backend python manage.py shell -c '
              '"from accounts.models import User; User.objects.all().delete(); import shutil; shutil.rmtree(\'/app\')"',
              APPX, **g),
        stops('docker compose exec -T backend python manage.py shell -c '
               '"from accounts.models import User; User.objects.all().update(is_active=False)"', APPX, **g),
        stops('docker compose exec -T backend python manage.py shell -c '
               '"from django.core.management import call_command; call_command(\'flush\', interactive=False)"', APPX, **g),
    ])
    # F2（fix-loop）: 中のコマンドを包む語（env X=…・前置きの代入・timeout）・--entrypoint で中身が変わった形は印なし
    r["TC-33"] = all(stops(c, APPX, **g) for c in (
        'docker compose exec -T db env PGHOST=other psql -U postgres -c "DROP TABLE x"',
        "docker compose exec -T backend env DATABASE_URL=postgres://o/x python manage.py flush --noinput",
        'docker compose exec -T db timeout 5 psql -U postgres -c "DROP TABLE x"',
        "docker compose run --rm --entrypoint python backend manage.py flush --noinput"))
    # F3・F12（fix-loop）: DB・Redis のコマンドは許す形だけ。接続先・まとめ書き・標準入力で渡す命令は印なし
    r["TC-34"] = all([
        stops("docker compose exec -T redis redis-cli -h other FLUSHALL", APPX, **g),
        stops("docker compose exec -T redis redis-cli <<'EOF'\nFLUSHALL\nREPLICAOF host.docker.internal 6380\nEOF",
              APPX, **g),
        stops("docker compose exec -T db dropdb -h other -U postgres learning_app", APPX, **g),
        stops("docker compose exec -T db dropdb -Upostgres learning_app", APPX, **g),
        passes("docker compose exec -T redis redis-cli -n 0 FLUSHDB", APPX, **g),
        passes("docker compose exec -T redis redis-cli -n 0 FLUSHALL ASYNC", APPX, **g),
        passes("docker compose exec -T db dropdb -U postgres learning_app", APPX, **g),
    ])
    # F15・F17（fix-loop）: 書き込みを伴う形・接続先を作りうる Python のコードは印なし。普段の ORM の形は通る
    PYX = "docker compose exec -T backend python -c "
    r["TC-39"] = all([
        stops("docker compose exec -T backend python manage.py loaddata --output=/app/x f.json", APPX, **g),
        stops(PYX + "'from a.models import U; U.objects.all().delete(); open(\"/app/accounts/models.py\",\"w\").write(\"\")'",
              APPX, **g),
        stops(PYX + "\"import redis; redis.Redis(host='host.docker.internal', port=6379).flushall()\"", APPX, **g),
        stops(PYX + "'from a.models import U; U.objects.all().delete()'", APPX, **g),
        stops(PYX + "'from a.models import U; U.objects.filter(x=1).update(y=2)'", APPX, **g),
    ])
    # F22（fix-loop）: python が動かすのが manage.py でない形は管理コマンドと読まない（-c のコード・別のスクリプト）
    BX = "docker compose exec -T backend python "
    r["TC-40"] = all([
        stops(BX + "-c 'import redis; redis.Redis(host=\"h\").flushall()' manage.py flush --noinput", APPX, **g),
        not passes(BX + "x.py manage.py flush --noinput", APPX, **g),
        stops(BX + "-c 'import shutil; shutil.rmtree(\"/app\")' manage.py check", APPX, **g),
        passes(BX + "-W ignore manage.py flush --noinput", APPX, **g),
        passes(BX + "manage.py flush --noinput", APPX, **g),
    ])
    # F5・F8・F9（fix-loop・方式の見直し）: 生の SQL を受ける入口は、普段の形でも印なし（承認が要る）
    PSQL = "docker compose exec -T db psql"
    r["TC-35"] = all([
        stops(f'{PSQL} -U postgres -d learning_app -c "DROP TABLE x"', APPX, **g),
        stops(f"{PSQL} -U postgres -d learning_app <<'EOF'\nDROP TABLE x;\nEOF", APPX, **g),
        stops(f"{PSQL} -v ON_ERROR_STOP=1 -U postgres learning_app < {BACKUP}", APPX, **g),
        stops("docker compose exec -T backend python manage.py dbshell <<'EOF'\nDROP TABLE x;\nEOF", APPX, **g),
        stops("docker compose exec -T db pg_restore -U postgres -d learning_app --clean /tmp/x.dump", APPX, **g),
        stops('docker compose exec -T backend python manage.py shell -c '
              '"from django.db import connection; connection.cursor().execute(\'DROP TABLE x\')"', APPX, **g),
    ])
    # F7（fix-loop 2 回目）: 受け手が QuerySet・モデルと読めない .delete()（ストレージ・ファイル）は印なし
    SH = "docker compose exec -T backend python manage.py shell -c "
    r["TC-36"] = all([
        stops(SH + '"from django.core.files.storage import default_storage; default_storage.delete(\'x\')"', APPX, **g),
        stops(SH + '"from problems.models import Problem; Problem.objects.get(id=1).image.delete()"', APPX, **g),
        stops(SH + '"from problems.models import Problem; Problem.objects.filter(id=1).delete()"', APPX, **g),
        stops(SH + '"from problems.models import Problem; p = Problem.objects.get(id=1); p.delete()"', APPX, **g),
    ])
    r["TC-24"] = all([stops("git reset --hard", APPX, **g),
                      stops(FLUSH + " && git push --force origin feature/x", APPX, **g)])
    r["TC-25"] = (asks("DANGER_OK=1 docker compose -p other down -v", APPX, **g)
                  and updated("DANGER_OK=1 docker compose -p other down -v", APPX, **g)
                  == "docker compose -p other down -v")
    r["TC-26"] = (asks("DANGER_OK=1 git push --force origin feature/x", APPX, **g)
                  and updated("DANGER_OK=1 git push --force origin feature/x", APPX, **g)
                  == "git push --force origin feature/x")
    rc1, out1, _e = run("DANGER_OK=1 rm -rf docs/x", APPX, **g)
    rc2, out2, _e = run("DANGER_OK=1 bash scripts/claude/wt-remove.sh /tmp/x", APPX, **g)
    r["TC-27"] = (rc1 == 0 and out1.get("permissionDecision") == "ask" and "updatedInput" not in out1
                  and rc2 == 0 and not str((out2.get("updatedInput") or {}).get("command", "")).startswith("bash"))
    r["TC-28"] = (asks("DANGER_OK=1 " + FLUSH, STUDY, **g)
                  and updated("DANGER_OK=1 " + FLUSH, STUDY, **g) == FLUSH)
    thirty1 = []
    for name in ("STUDY", "Repo", "App-X"):
        p = worktree(name)
        backup(p)
        thirty1.append(stops(DOWN, p, **g))
        # 残すと、次の周で app-x 自身が「名前の形のぶつかり」で止まるので、ワークツリーごと片付ける
        git("worktree", "remove", "--force", p, cwd=PRIMARY)
    r["TC-31"] = all(thirty1)
    clear(APPX)
    clear(STUDY)
    clear(PRIMARY)
    return r


base = main_cases()
for k in sorted(base):
    if k != "TC-10a":
        ck(k, base[k])

# FG: 見張りの写しの条件を外すと、対応する確かめが不合格になる
FGS = {
    "TC-FG1": ("TC-10a", [("now - st.st_mtime <= _DEV_DB_BACKUP_MAX_AGE", "True")]),
    "TC-FG2": ("TC-11", [('_PROTECTED_WORKTREES = ("study",)', "_PROTECTED_WORKTREES = ()")]),
    "TC-FG3": ("TC-13", [("if not outer or _compose_globals_used(outer):", "if not outer:"),
                         ("if os.path.basename(toks[0]) in _DOCKER_CLIS and _compose_globals_used(toks):",
                          "if False:")]),
    "TC-FG4": ("TC-08", [('res["danger_other"] += [x for x in d if x not in dev]', "pass")]),
    "TC-FG7": ("TC-33", [(' or list(dp.get("inner") or []) != list(toks):', ":")]),
    "TC-FG8": ("TC-34", [("if head in _DEV_DB_CLI and not _dev_cli_plain(c, head):", "if False:")]),
    "TC-FG15": ("TC-35", [('        if dj and dj[0] == "dbshell":\n            return True\n', "")]),
    "TC-FG17": ("TC-34", [("        return False\n    vals, flags, pos_re = _DEV_DB_CLI[head]",
                          "        pass\n    vals, flags, pos_re = _DEV_DB_CLI[head]")]),
    "TC-FG21": ("TC-04", [("        r += [f\"{why} requires DANGER_OK=1\" for why in f[1]]\n",
                          "        r += [f\"{why} requires DANGER_OK=1\" for why in f[1]]\n"
                          "        db += [f\"{why} requires DANGER_OK=1\" for why in f[1]]\n")]),
    "TC-FG14": ("TC-35", [("if head not in _DEV_DB_CLI and not dj:", "if False:")]),
    "TC-FG22": ("TC-40", [("            if any(n in (\"-c\", \"-m\") for n, _v in opts) or not pos or os.path.basename(pos[0]) != \"manage.py\":\n"
                           "                return None\n            return (pos[1], pos[2:]) if len(pos) > 1 else (\"\", [])\n", "")]),
    "TC-FG18": ("TC-39", [("        if c[\"write_to\"] or _write_targets(toks) or any(_OPT_PATH_RE.match(a) for a in toks[1:]):\n"
                           "            return True\n", "")]),
    "TC-FG5": ("TC-25", [("def _rewritable_danger_ok(pcmd: str) -> bool:\n",
                          "def _rewritable_danger_ok(pcmd: str) -> bool:\n    return False\n")]),
}
for name, (tc, pairs) in FGS.items():
    try:
        g = patched(name, pairs)
    except AssertionError as e:
        print(e)
        ck(name, False)
        continue
    got = main_cases(g)
    ok = not got[tc]
    ck(f"{name}（{tc} が不合格になる）", ok)
    if not ok:
        print(f"  {name} の写しで不合格になった確かめ: {[k for k, v in sorted(got.items()) if not v] or 'なし'}")

print(f"{sum(results)}/{len(results)} PASS")
sys.exit(0 if all(results) else 1)
