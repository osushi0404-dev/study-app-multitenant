"""I725 の確かめの本体（docs/tests/open/I725_auto_test.md の TC-01〜TC-20・TC-25〜TC-27・TC-FG1〜TC-FG12）。
入口は test_i725_dev_db_ops.sh（引数: 本物のリポジトリの最上位・一時フォルダ）。

一時フォルダに小さなリポジトリ <T>/repo（primary）と、git worktree add で <T>/repo/.claude/worktrees/<名前> を作り、
見張り（scripts/claude/hooks/pretooluse_guard.py）を別のプロセスで呼ぶ。場所は CLAUDE_PROJECT_DIR とフックの入力の cwd で
与える。「通る」= 終了コード 0 で permissionDecision が無い。「止まる」= 終了コード 2 で、標準エラーにその TC の理由の文
（why）がある。「確認」= 終了コード 0 で permissionDecision が ask で、permissionDecisionReason に why がある（I748: ほかの層で
止まった・確認になったときに合格しないため）。FG は見張りの写しを壊し、対応する確かめが不合格になることを確かめる（置き換え元が
1 つでなければ assert で落ちる）。TC-FG13・FG14 は、別の理由で止める・確認にする小さな見張りに替えて流す（I748）。
"""
import json
import os
import re
import subprocess
import sys

REAL, TMP = sys.argv[1], os.path.realpath(sys.argv[2])
GUARD = os.path.join(REAL, "scripts/claude/hooks/pretooluse_guard.py")
GSRC = open(GUARD, encoding="utf-8").read()
results = []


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


def patched(name, pairs):
    src = GSRC
    for old, new in pairs:
        assert src.count(old) == 1, f"FG {name}: 置き換え元が 1 つでない: {old}"
        src = src.replace(old, new, 1)
    p = os.path.join(TMP, "guards", name + ".py")
    w(p, src)
    return p


def run(command, place, guard=None):
    data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": place}
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GIT_", "COMPOSE_", "DOCKER_")) and k != "CLAUDE_PROJECT_DIR"}
    env.update({"HOME": os.path.join(TMP, "home"), "PYTHONDONTWRITEBYTECODE": "1", "CLAUDE_PROJECT_DIR": place})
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


def has_why(text, why):
    """理由の文 text に why があるか（I748）。why は部分の文字列か、risky(語) が返す確かめ。"""
    return why(text) if callable(why) else why in text


def risky(word):
    """コンテナの中の確認の理由の「（危ない語: a・b）」の並びに word があるかの確かめ（I748）。理由の文には
    コマンドの写しも入るので、部分の文字列で語を探すと、コマンドの中の同じ語に当たってしまう。"""
    return lambda text: any(word in m.split("・") for m in re.findall(r"危ない語: ([^）]*)）", text))


def stops(command, place, why, **kw):
    """終了コード 2 で、標準エラーに理由の文 why があるときだけ真（I748）。"""
    rc, _out, err = run(command, place, **kw)
    return rc == 2 and has_why(err, why)


def asked(rc, out, why):
    """run の結果が、permissionDecision が ask で permissionDecisionReason に why がある確認か（I748）。"""
    return rc == 0 and out.get("permissionDecision") == "ask" and has_why(str(out.get("permissionDecisionReason", "")), why)


def asks(command, place, why, **kw):
    """終了コード 0・permissionDecision が ask で、permissionDecisionReason に why があるときだけ真（I748）。"""
    rc, out, _err = run(command, place, **kw)
    return asked(rc, out, why)


FLUSH = "docker compose exec -T backend python manage.py flush --noinput"
BE = "docker compose exec -T backend python manage.py "
SH = BE + "shell -c "
DB = "docker compose exec -T db "
# I748: 止めた・確認にした理由の文（見張りの出力の部分の文字列）
WHY_FILE = "ファイルの削除（shutil.rmtree / os.remove 等）"
WHY_VOL = "ボリュームの削除（docker "


def cases(g):
    """TC の名前 → 確かめ（引数なし・合否を返す）。g は run に渡す {"guard": …}。"""
    PY = "docker compose exec -T backend python "
    c = {}
    c["TC-01"] = lambda: passes(FLUSH, APPX, **g)
    c["TC-02"] = lambda: all([passes("docker compose down -v", APPX, **g),
                      passes("docker compose rm -v -f db", APPX, **g)])
    c["TC-03"] = lambda: all([passes(BE + "migrate accounts 0001", APPX, **g),
                      passes(BE + "loaddata f.json", APPX, **g),
                      passes(BE + "seed_e2e --flush", APPX, **g)])
    c["TC-04"] = lambda: all([
        passes(SH + '"from accounts.models import User; User.objects.all().delete()"', APPX, **g),
        passes(SH + '"from accounts.models import User; User.objects.all().update(is_active=False)"', APPX, **g),
        passes(SH + '"from django.core.files.storage import default_storage; default_storage.delete(\'x\')"',
               APPX, **g),
    ])
    c["TC-05"] = lambda: passes("docker compose exec -T redis redis-cli FLUSHALL", APPX, **g)
    c["TC-06"] = lambda: all([
        passes(DB + 'psql -U postgres -c "DROP TABLE x"', APPX, **g),
        passes(DB + "psql -v ON_ERROR_STOP=1 -U postgres learning_app < backup_x.sql", APPX, **g),
        passes(BE + "dbshell <<'EOF'\nDROP TABLE x;\nEOF", APPX, **g),
        passes(DB + "pg_restore -U postgres -d learning_app --clean /tmp/x.dump", APPX, **g),
        passes(DB + "dropdb -U postgres learning_app", APPX, **g),
    ])
    c["TC-07"] = lambda: all([passes(FLUSH, STUDY, **g), passes(FLUSH, PRIMARY, **g),
                      passes("docker compose -p other down -v", STUDY, **g),
                      passes("docker compose -p other down -v", PRIMARY, **g)])
    c["TC-08"] = lambda: passes("DANGER_OK=1 " + FLUSH, APPX, **g)
    c["TC-09"] = lambda: all([stops(FLUSH + " && rm -rf docs/x", APPX, "rm -rf requires DANGER_OK=1", **g),
                      stops(FLUSH + " && git push --force origin feature/x", APPX, "force push requires DANGER_OK=1", **g),
                      stops(FLUSH + " && git reset --hard", APPX, "git reset --hard requires DANGER_OK=1", **g),
                      stops("docker compose down -v && docker volume prune -f", APPX, WHY_VOL + "volume prune）", **g)])
    c["TC-10"] = lambda: all([stops("docker volume rm x", APPX, WHY_VOL + "volume rm）", **g),
                      stops("docker volume prune -f", APPX, WHY_VOL + "volume prune）", **g),
                      stops("docker system prune --volumes -f", APPX, WHY_VOL + "system prune --volumes）",
                            **g)])
    c["TC-11"] = lambda: all([
        stops(SH + '"from accounts.models import User; User.objects.all().delete(); import shutil; '
              'shutil.rmtree(\'/app\')"', APPX, WHY_FILE, **g),
        stops(SH + '"import os; os.remove(\'/app/x\')"', APPX, WHY_FILE, **g),
    ])
    c["TC-12"] = lambda: asks(BE + "loaddata --output=/app/x f.json", APPX, "（コンテナの /tmp/ 以外への書き込み）", **g)
    # I766: 見える SQL の名前の語（password）では確認にしない（変更前は確認）
    c["TC-13"] = lambda: passes(DB + 'psql -U postgres -c "DROP TABLE x; SELECT password FROM u"', APPX, **g)
    c["TC-14"] = lambda: all([
        stops(PY + "-c 'import shutil; shutil.rmtree(\"/app\")' manage.py flush --noinput", APPX, WHY_FILE, **g),
        passes(PY + "x.py manage.py flush --noinput", APPX, **g),  # I766: 見える操作の語では確認にしない
        passes(PY + "-W ignore manage.py flush --noinput", APPX, **g),
    ])
    c["TC-15"] = lambda: asks(SH + '"from accounts.models import User; User.objects.all().delete(); import requests; '
                      'requests.post(\'http://example.invalid\')"', APPX, "外部への送信・秘密情報の表示", **g)
    c["TC-16"] = lambda: all([passes('psql -h localhost -U postgres -c "DROP TABLE x"', APPX, **g),
                      passes("redis-cli FLUSHALL", APPX, **g),
                      passes("dropdb -h localhost -U postgres x", APPX, **g)])

    # F24: python 風の語が続く形（uv run -p python3.12 python manage.py）でも manage.py の shell のコードを読む
    c["TC-17"] = lambda: (stops("uv run -p python3.12 python manage.py shell -c \"import shutil; shutil.rmtree('/app')\"",
                                APPX, WHY_FILE, **g)
                          and passes("uv run -p python3.12 python manage.py flush --noinput", APPX, **g))
    # F27: psql のシェルを動かす書き方（\!）があれば、DB の操作の語を除かない（変更前と同じ確認）
    c["TC-18"] = lambda: (asks(DB + "psql -U postgres -c 'TRUNCATE x' -c '\\! find /app -delete'", APPX, risky("delete"), **g)
                          and passes(DB + "psql -U postgres -c 'TRUNCATE x'", APPX, **g))

    # F31: 包みの語（env）が python と manage.py の間にあっても、manage.py の shell のコードを読む
    c["TC-19"] = lambda: (stops("uv run -p python3.12 env python manage.py shell -c \"import shutil; shutil.rmtree('/app')\"",
                                APPX, WHY_FILE, **g)
                          and passes("env python manage.py flush --noinput", APPX, **g))
    # F32: psql の -o・--output の値が | で始まる（出力をシェルに渡す）なら、DB の操作の語を除かない
    c["TC-20"] = lambda: (asks(DB + "psql -U postgres -c 'TRUNCATE x' -o '|find /app -delete'", APPX, risky("delete"), **g)
                          and asks(DB + "psql -U postgres -c 'TRUNCATE x' --output='|find /app -delete'", APPX, risky("delete"),
                                   **g)
                          and passes(DB + "psql -U postgres -c 'TRUNCATE x' -o /tmp/x", APPX, **g))

    def tc25_27(cmd, want):
        rc, out, _e = run(cmd, APPX, **g)
        return asked(rc, out, "DANGER_OK=1 付きの危険操作です") and (out.get("updatedInput") or {}).get("command") == want
    c["TC-25"] = lambda: tc25_27("DANGER_OK=1 docker volume prune -f", "docker volume prune -f")
    c["TC-26"] = lambda: tc25_27("DANGER_OK=1 git push --force origin feature/x", "git push --force origin feature/x")

    def tc27():
        rc1, out1, _e = run("DANGER_OK=1 rm -rf docs/x", APPX, **g)
        rc2, out2, _e = run("DANGER_OK=1 bash scripts/claude/wt-remove.sh /tmp/x", APPX, **g)
        return (asked(rc1, out1, "DANGER_OK=1 付きの危険操作です") and "updatedInput" not in out1
                and rc2 == 0 and "updatedInput" not in out2)
    c["TC-27"] = tc27
    # I766: 中身の見えないコード（標準入力の SQL）でも、DB の操作の語（truncate）は除く（FG4 の的）
    # I766: 中身の見えないコードでも、名前が入るだけの語（password）では確認にしない（FG3 の的）
    c["TC-29"] = lambda: passes("printf 'select password from u\\n' | " + DB + "psql -U postgres", APPX, **g)
    c["TC-28"] = lambda: passes(DB + 'psql -U postgres -c "TRUNCATE x" < /tmp/q.sql', APPX, **g)
    return c


def main_cases(guard=None, only=None):
    """TC を guard で流し、{TC: 合否} を返す（only を渡すとその TC だけ）。"""
    c = cases({"guard": guard})
    return {k: f() for k, f in c.items() if only is None or k == only}


base = main_cases()
for k in sorted(base):
    ck(k, base[k])

# FG: 見張りの写しの条件を外すと、対応する確かめが不合格になる
FGS = {
    "TC-FG1": ("TC-01", [('            dbops.append(f"DB 全消去（{sub}）")', '            r.append(f"DB 全消去（{sub}）")')]),
    "TC-FG2": ("TC-10", [('            r.append(f"ボリュームの削除（docker volume {args[0]}）requires DANGER_OK=1")',
                          '            dbops.append(f"ボリュームの削除（docker volume {args[0]}）")')]),
    "TC-FG3": ("TC-29", [("[w for w in _risky_words(body) if w not in _CTR_NAME_WORDS and w not in skip]",
                          "[w for w in _risky_words(body) if w not in skip]")]),
    "TC-FG4": ("TC-28", [("_container_risky(c, text, _DB_RISKY_WORDS if c.get(\"dbops\") and not _PSQL_SHELL_RE.search(text) else ())",
                          "_container_risky(c, text, ())")]),
    "TC-FG5": ("TC-25", [("def _rewritable_danger_ok(pcmd: str) -> bool:\n",
                          "def _rewritable_danger_ok(pcmd: str) -> bool:\n    return False\n")]),
    "TC-FG6": ("TC-11", [("            if why.startswith(_DB_CODE_KINDS):", "            if True:")]),
    "TC-FG7": ("TC-14", [('os.path.basename(pos[0]) == "manage.py" and not any(n in ("-c", "-m") for n, _v in opts):',
                          'os.path.basename(pos[0]) == "manage.py":')]),
    "TC-FG9": ("TC-19", [('            if any(n in ("-c", "-m") for n, _v in opts) or (pos and pos[0].endswith(".py")):\n'
                          '                return None\n', '            return None\n')]),
    "TC-FG10": ("TC-18", [(' and not _PSQL_SHELL_RE.search(text) else ())', ' else ())')]),
    # I766: TC-FG11（x.py の後ろの manage.py を読まない）は外した。I766 から見える操作の語（flush）では確認にしないので、
    # 読み違えても TC-14 の結果が変わらない（読み違えたときは確認・停止が増える側にだけ動く）
    "TC-FG12": ("TC-20", [("|(?:^|\\s)(?:-o|--output)(?:\\s*=?\\s*|\\s+)['\\\"]?\\|\", re.I)", "\", re.I)")]),
    "TC-FG8": ("TC-27", [('_DANGER_OK_STRIP_HEADS = ("docker", "docker-compose", "git", "gh")',
                          '_DANGER_OK_STRIP_HEADS = ("docker", "docker-compose", "git", "gh", "rm")')]),
}
for name, (tc, pairs) in FGS.items():
    try:
        gpath = patched(name, pairs)
    except AssertionError as e:
        print(e)
        ck(name, False)
        continue
    ok = not main_cases(gpath, only=tc)[tc]
    ck(f"{name}（{tc} が不合格になる）", ok)

# I748 TC-FG13・FG14: 別の理由で止める・確認にする見張りに替えると、理由を見る確かめが不合格になる
# （理由を見ない確かめ〔終了コード・ask だけ〕に戻すと、ここが不合格になる）。対象は止める側・確認の側だけで決まる TC
OTHER = {
    "TC-FG13": ("other_stop", ("TC-09", "TC-10", "TC-11"),
                'import sys\nsys.stdin.read()\nprint("[guard] I748 の注入: 別の層の理由", file=sys.stderr)\nsys.exit(2)\n'),
    "TC-FG14": ("other_ask", ("TC-12", "TC-13", "TC-15", "TC-27"),
                'import json, sys\nsys.stdin.read()\nprint(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", '
                '"permissionDecision": "ask", "permissionDecisionReason": "I748 の注入: 別の層の確認"}}))\n'),
}
for name, (fname, tcs, src) in OTHER.items():
    gpath = os.path.join(TMP, "guards", fname + ".py")
    w(gpath, src)
    ck(f"{name}（{'・'.join(tcs)} がすべて不合格になる）", not any(main_cases(gpath, only=tc)[tc] for tc in tcs))

print(f"{sum(results)}/{len(results)} PASS")
sys.exit(0 if all(results) else 1)
