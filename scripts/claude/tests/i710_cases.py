"""I710 の確かめの本体（docs/tests/open/I710_auto_test.md の TC-A1〜A12・TC-G1〜G23・TC-K1〜K6・TC-D1〜D5・TC-R1・
TC-W4 と FG1〜FG48〔FG14・FG26 は test_i468_lint_frontend.sh〕）。入口は test_i710_guard_allowlist.sh
（引数: 本物のリポジトリの最上位・一時フォルダ）。

見張り（scripts/claude/hooks/pretooluse_guard.py）を別のプロセスで呼び、「止める」= 終了コード 2 で標準エラーに I710 か
I600、「通る」= 標準エラーに I710・I600 が無い（ほかの判定の確認・止めは見ない）で判定する。一時のリポジトリは /tmp の
下にできるので、作業ツリーの外のパスを確かめるケースは、一時フォルダの一覧から /tmp を外した写し（GUARD_T）で流す。
FG は写しを壊し、対応する確かめが不合格になることを確かめる（置き換え元が無ければ assert で落ちる）。
"""
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
from concurrent.futures import ThreadPoolExecutor

REAL, TMP = sys.argv[1], sys.argv[2]
TMP = os.path.realpath(TMP)
GUARD = os.path.join(REAL, "scripts/claude/hooks/pretooluse_guard.py")
GSRC = open(GUARD, encoding="utf-8").read()
TMPD = os.path.join(TMP, "tmpdir")
os.makedirs(TMPD, exist_ok=True)
results = []
POOL = ThreadPoolExecutor(8)   # 見張りの呼び出しは互いに独立なので並べて流す


def ck(name, ok):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name)


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def patch_text(src, pairs, what):
    for old, new in pairs:
        assert src.count(old) == 1, f"{what}: 置き換え元が 1 つでない: {old}"
        src = src.replace(old, new, 1)
    return src


def patched(name, pairs, base=None):
    """見張りの写しを、pairs（置き換え元, 置き換え先）で書き換えて置く。"""
    p = os.path.join(TMP, "guards", name + ".py")
    w(p, patch_text(base or GSRC, pairs, "見張り"))
    return p


NO_TMP = ('_I600_TMP_ROOTS = ("/tmp",)', "_I600_TMP_ROOTS = ()")
GSRC_T = patch_text(GSRC, [NO_TMP], "見張り")
GUARD_T = patched("t", [], base=GSRC_T)


def fg(name, pairs):
    return patched("fg_" + name, pairs, base=GSRC_T)


def run(root, command, cwd=None, guard=None, proj=None):
    data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd or root}
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"CLAUDE_PROJECT_DIR": proj or root, "TMPDIR": TMPD, "HOME": os.path.join(TMP, "home"),
                "PYTHONDONTWRITEBYTECODE": "1"})
    p = subprocess.run([sys.executable, "-B", guard or GUARD_T], cwd=TMP, input=json.dumps(data),
                       capture_output=True, text=True, timeout=60, env=env)
    return p.returncode, p.stdout, p.stderr


def stops(root, command, **kw):
    rc, _out, err = run(root, command, **kw)
    return rc == 2 and ("I710" in err or "I600" in err)


def passes(root, command, **kw):
    err = run(root, command, **kw)[2]
    return "I710" not in err and "I600" not in err


def all_stop(root, cmds, **kw):
    bad = [c for c, ok in zip(cmds, POOL.map(lambda c: stops(root, c, **kw), cmds)) if not ok]
    for c in bad:
        print("    止まらない: " + c.replace("\n", "⏎"))
    return not bad


def all_pass(root, cmds, **kw):
    bad = [c for c, ok in zip(cmds, POOL.map(lambda c: passes(root, c, **kw), cmds)) if not ok]
    for c in bad:
        print("    止まった: " + c.replace("\n", "⏎"))
    return not bad


def both(root, stop, ok, **kw):
    a = all_stop(root, stop, **kw)
    return all_pass(root, ok, **kw) and a


def git(*args, cwd=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t",
                "GIT_COMMITTER_EMAIL": "t@x"})
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout


_n = [0]


def repo():
    """一時のリポジトリ（primary の形・最上位に本物の docker-compose.yml の写しと中身の無い .env）。"""
    _n[0] += 1
    r = os.path.join(TMP, f"r{_n[0]}")
    os.makedirs(os.path.join(r, "docs"))
    git("init", "-q", r)
    shutil.copy(os.path.join(REAL, "docker-compose.yml"), os.path.join(r, "docker-compose.yml"))
    w(os.path.join(r, ".env"), "POSTGRES_DB=x\n")
    return r


def worktree(proj, name):
    """proj/.claude/worktrees/<name> に、相対の gitdir: を持つワークツリーの形を手で作る（F9）。"""
    wt = os.path.join(proj, ".claude", "worktrees", name)
    admin = os.path.join(proj, ".git", "worktrees", name)
    os.makedirs(wt)
    w(os.path.join(wt, ".git"), f"gitdir: ../../../.git/worktrees/{name}\n")
    w(os.path.join(admin, "HEAD"), "ref: refs/heads/main\n")
    w(os.path.join(admin, "commondir"), "../..\n")
    w(os.path.join(admin, "gitdir"), os.path.join(wt, ".git") + "\n")
    return wt


R = repo()
PLAIN = os.path.join(TMPD, "plain")      # リポジトリでない一時のフォルダ
os.makedirs(PLAIN, exist_ok=True)


def fill(cmds, r=None):
    r = r or R
    return [c.replace("<proj>", r).replace("<tmp>", TMPD) for c in cmds]


# --- 判定の範囲・読み方（4-1） ---
A1 = ["(git -c x=y status)", "{ git -c x=y status; }", "! git -c x=y status"]
A2 = ["time git -c a=b status", "timeout 30 git fetch origin", "nice git status", "xargs git status"]
A3 = ["env GIT_DIR=x git status", "time GIT_DIR=x git status"]
A4 = ["HOME=/tmp/h git status", "LD_PRELOAD=x git status", "XDG_CONFIG_HOME=/tmp/x git status",
      "PATH=/tmp:$PATH git status", "SKIP=eslint git commit -m x"]
A5 = ["git config core.hooksPath /x \\; ls", "git fetch origin \\& ls"]
A6 = ["git fetch origin ';' --upload-pack=x", 'git fetch origin "&&" --upload-pack=x']
A7 = ["git config core.hooksPath /tmp/h # --get"]
A8 = ["timeout 30 grep -rn git -C 3 .", "echo git -c x"]
A9 = ["cd /nonexistent_i710 && git config a.b c", "cd <tmp> && git -c x=y status", "git -C <tmp>/plain log"]
A10_OK = ["if git diff --quiet; then echo ok; fi", "ls && git status --short", "git diff --stat | tail -3"]
A10_STOP = ["if git -c x=y status; then :; fi", "while git -c x=y status; do :; done"]
A11 = ["git fetch origin <<X --upload-pack=evil\nbody\nX"]
A11_OK = ["cat <<'EOF' > /dev/null\ngit -c x=y status\nEOF"]
A12 = ["/usr/bin/git -c a=b status", "./git -c a=b status"]


def a_scope(guard):
    return (all_stop(R, A1, guard=guard) and all_stop(R, A2 + A3, guard=guard))


# --- git の一覧（4-2） ---
G1 = ["git status --short", "git diff --stat origin/develop...HEAD", "git add -u",
      "git commit -q -m \"$(cat <<'EOF'\nmsg\nEOF\n)\"", "git push -u origin feature/x",
      "git checkout --no-track -b feature/x origin/develop", "git log --oneline -5 --format=%h",
      "git -C <proj> status", "git show HEAD:docs/x.md", "git mv -- docs/a.md docs/y/",
      "git add docs/tests/open/I710_*.md", "git fetch origin", "git pull --ff-only", "git merge --no-edit origin/develop",
      "git config --get user.name", "git rev-parse --short HEAD", "git worktree list --porcelain", "git stash list",
      'git diff --stat > "$TMPDIR/x"', "git status --short 2>&1", "git --no-pager log -1"]
G2 = ["git init", "git clone https://x/y z", "git submodule foreach id", "git bisect run id", "git difftool -x id",
      "git filter-branch", "git update-ref refs/x HEAD", "git replace a b", "git co main"]
G3 = ["git fetch --upload-pack=x origin", "git ls-remote --upload-pack=x origin", "git rebase -x id HEAD~1",
      "git rebase --exec id HEAD~1", "git grep -Oid foo", "git branch --set-upstream-to=origin/x",
      "git diff --ext-diff", "git push --receive-pack=x origin x"]
G4 = ["git status --porc", "git fetch --upload-pa=x origin", "git log --form=%h"]
G5 = ["git -c core.pager=cat status", "git --git-dir=x status", "git --exec-path=x status", "git --bare status",
      "git --config-env=a=B status", "git -C /tmp status"]
G6 = ["git fetch 'ext::sh -c x' main", "git fetch /tmp/r", "git push https://x/y main", "git pull upstream main",
      "git ls-remote ../r"]
G7_STOP = ["git fetch origin HEAD:refs/remotes/origin/develop", "git fetch origin x:y",
           "git push origin HEAD:remotes/origin/develop", "git push origin HEAD:refs/remotes/origin/develop",
           "git push origin x:refs/tags/y", "git fetch --refmap=x origin"]
G7_OK = ["git push origin HEAD:refs/heads/feature/x", "git push origin feature/x"]
G8_STOP = ["git config core.hooksPath /tmp/h", "git config --unset x.y", "git config --add x.y z",
           "git config set x.y z", "git config --file /tmp/c x.y"]
G8_OK = ["git config get user.name", "git config --list --show-origin", "git config user.name"]
G9_STOP = ["git push origin $B", "git show $B:x", "git $SUB status", 'git mv "$f" docs/y/', 'git fetch origin "$R"',
           'git add -- "$f"', 'git mv -- "$f" docs/y/', "git rm -- $(ls)"]
G9_OK = ['git commit -m "$(cat x)"', 'git log --format="$F"', "git add -- docs/a.md"]
G10_STOP = ["git add *", "git add ?x", "git add [a]x", "git add -- *"]
G10_OK = ["git add docs/*.md", "git add -- docs/*.md"]
G11_STOP = ["git diff --output=/home/u/.bashrc", "git show --output /etc/x HEAD", "git archive -o /home/u/x.tar HEAD",
            "git diff --output=$HOME/x"]
G11_OK = ["git diff --output=<tmp>/x", "git archive -o <proj>/x.tar HEAD"]
G13_STOP = ["git add -f backend/.env", "git add --force x",
            "git diff --no-index /home/u/.config/github-app/app.pem /dev/null", "git grep --no-index foo /etc",
            "git grep -f /home/u/x foo", "git cat-file --textconv HEAD:x",
            "git commit -F /home/u/.config/github-app/app.pem", "git commit -F backend/.env"]
G13_OK = ["git commit -F <tmp>/msg.txt"]
G14_STOP = ["git mv x docker-compose.yml", "git mv -- x .pre-commit-config.yaml", "git rm docker-compose.yml",
            "git checkout HEAD~1 -- docker-compose.yml", "git restore -s HEAD~1 -- .env", "git mv x .git/hooks/pre-commit",
            "git mv x .claude/settings.json", "git apply p.patch", "git mv x compose.yaml"]
G14_OK = ["git mv -- docs/a.md docs/b.md", "git rm -q docs/x.md"]
G15_STOP = ["git diff --output=docker-compose.yml", "git archive -o .env HEAD", "docker compose cp backend:/x .env",
            "docker compose cp backend:/x .pre-commit-config.yaml"]
G15_OK = ["docker compose cp backend:/x <tmp>/y"]
G17_STOP = ["git diff > docker-compose.yml", "git show HEAD:x >> .pre-commit-config.yaml", "git log &> .git/config",
            "git diff > ../x", "git commit -F - < .env", "git log 2> ~/x"]
G17_OK = ["git log 2>/dev/null", "git status 2>&1", "git diff > docs/x.patch"]
# TC-G18 語に分けた後では見分けられない形（review-gate F1・F3・F5）
G18_REDIR = ["git log origin/develop>docs/x", "git log HEAD>.claude/settings.json"]
G18_QUOTED = ['git rm --ignore-unmatch "0<" .claude/settings.json', "git log '>x' HEAD"]
G18_BRACE = ["git log --format=x {--output=docs/x,HEAD}", "git archive {-odocs/x.tar,HEAD}", "git log HEAD{--output=x,}",
             "git log {1..3}"]
G18_OK = ["git log --oneline -5 2>&1", "git log HEAD@{1}", "git diff HEAD &>/dev/null", "git commit -m 'a > b'",
          "git log --format='%h %s' -3", "git status # a>b"]
# TC-G19 -- の後ろのリモート名・refspec（F2）
G19_STOP = ["git fetch -- other main", "git push -- other HEAD:refs/heads/x", "git fetch origin -- main:refs/heads/x"]
G19_OK = ["git fetch origin", "git push origin HEAD:refs/heads/feature/x"]
# TC-G20 作業ツリーの最上位を指すパス（F4）
G20_STOP = ["git checkout HEAD -- .", "git restore --source=HEAD -- .", "git checkout .", "git clean -n -- ."]
G20_OK = ["git checkout -- docs/a.md", "git restore docs/a.md"]
# TC-G21 前の区間で設定した環境変数（F6）
G21_STOP = ["export GIT_CONFIG_PARAMETERS=x; git status", "GIT_DIR=x; git status", "export DOCKER_HOST=tcp://x; docker ps",
            "declare -x GIT_DIR=x && git status", "source x.sh && git status"]
G21_OK = ["X=1; git status", "export FOO=1; git status"]
# TC-G22 中のコマンドの先頭を読めない書き方（F7）と、引用符・\ で綴った名前（F8）
G22_SHELL = ["case a in a) git config core.hooksPath x ;; esac", "f(){ git status; }; f", "function f { git status; }"]
G22_NAME = ["'g'it config core.hooksPath x", "g\\it status", "'docker' ps"]
G22_OK = ["git status", "echo 'use git' && git status", "for f in a; do git status; done"]
# TC-G23 書き出す先・振り向けの行き先のワイルドカード（bash がほかのパスに広げる）
G23_STOP = ["git log --output=.clau?e/x HEAD", "git log HEAD > .clau*/settings.json"]
G23_OK = ["git log --output=docs/x HEAD"]


def g12(guard):
    p = repo()
    sub = os.path.join(p, "sub")
    w(os.path.join(sub, "HEAD"), "ref: refs/heads/main\n")
    w(os.path.join(sub, "commondir"), "..\n")
    wt = worktree(p, "w")
    ok1 = all_stop(p, ["git status"], cwd=sub, guard=guard)
    ok2 = all_pass(wt, ["git status"], guard=guard)
    return ok1 and ok2


G16_PROJ = repo()
G16_W = worktree(G16_PROJ, "w")
G16_V = worktree(G16_PROJ, "v")


def g16(guard):
    def f(c):
        return c.replace("<proj>", G16_PROJ).replace("<v>", G16_V)
    stop = [f(c) for c in ["git -C <proj> checkout x", "git -C <v> add -u", "git -C <proj> commit -m x",
                           "git -C <proj> branch -- newb"]]
    ok = [f(c) for c in ["git -C <proj> status --short", "git -C <v> log --oneline -1"]]
    return both(G16_W, stop, ok, guard=guard)


# --- docker の一覧（4-3） ---
K1 = ["docker run --rm alpine", "docker exec c ls", "docker build .", "docker cp a c:/x", "docker buildx build .",
      "docker start c", "docker rm -f c"]
K2 = ["docker --config /tmp/c ps", "docker --tlscacert x --config y ps", "docker -H tcp://x ps", "docker --context x ps"]
K3_STOP = ["docker compose -f x.yml up", "docker compose --project-directory /tmp ps", "docker compose --file=x ps",
           "docker-compose -f x.yml ps"]
K3_OK = ["docker compose --env-file .env --profile e2e ps", "docker compose -p i710 ps"]
K4_STOP = ["docker compose run --rm -v /:/h backend ls", "docker compose run --rm -v ./x:/x backend ls",
           "docker compose run --mount type=bind,src=/,dst=/h backend ls", "docker compose run --privileged backend ls",
           "docker compose run --cap-add SYS_ADMIN backend ls", "docker compose run --network host backend ls",
           "docker compose run --env-file x backend ls", "docker compose exec --privileged backend sh"]
K4_OK = ["docker compose run --rm --no-deps -T --entrypoint npm frontend run lint",
         "docker compose exec -T -e X=1 backend python manage.py test"]
K5_OK = ["docker compose ps --format json", "docker compose up -d --wait --build",
         "docker compose logs --since 5m --tail 50 backend", "docker compose port backend 8000",
         "docker compose restart backend", "docker ps --format x", "docker inspect -f x c", "docker volume ls",
         "docker --version 2>&1"]
K5_STOP = ["docker compose create", "docker compose watch", "docker compose up --attach-dependencies",
           "docker compose -p Bad/Name ps", "docker --version ps"]


def k6(guard):
    p = repo()
    w(os.path.join(p, "compose.yaml"), "services: {}\n")
    return all_stop(p, ["docker compose ps"], guard=guard)


K6_CP = ["docker compose cp backend:/x /etc/y"]


# --- 危険操作・確認の流れ ---
def asks(root, command, **kw):
    rc, out, err = run(root, command, **kw)
    return rc == 0 and '"ask"' in out and "I710" not in err


def d_flow(guard):
    ok = all(asks(R, c, guard=guard) for c in ["DANGER_OK=1 git push --force origin feature/x",
                                               "DANGER_OK=1 git reset --hard HEAD", "DANGER_OK=1 docker compose down -v",
                                               "git push origin --delete feature/x"])
    rc, _out, err = run(R, "git push --force origin feature/x", guard=guard)
    return ok and rc == 2 and "I710" not in err


def d5(guard):
    ok = all(asks(R, c, guard=guard) or passes(R, c, guard=guard)
             for c in ["DANGER_OK=1 docker volume rm x", "DANGER_OK=1 docker system prune -f"])
    return all_stop(R, ["DANGER_OK=1 docker rm -f c", "DANGER_OK=1 docker stop c"], guard=guard) and ok


# --- 起動役の git（TC-R1・F6） ---
HOOK_SH = open(os.path.join(REAL, ".claude/hooks/reviewed-hook.sh"), encoding="utf-8").read()
UNREV_PY = open(os.path.join(REAL, ".claude/hooks/unreviewed.py"), encoding="utf-8").read()


def r1_repo():
    p = os.path.join(TMP, "launcher")
    git("init", "-q", "-b", "main", p)
    shas = []
    for t in "abc":
        w(os.path.join(p, "f"), t)
        git("add", "f", cwd=p)
        git("commit", "-q", "-m", t, cwd=p)
        shas.append(git("rev-parse", "HEAD", cwd=p).strip())
    a, b, c = shas
    git("branch", "dev", b, cwd=p)
    git("replace", b, a, cwd=p)                         # B の中身を A に差し替える
    w(os.path.join(p, ".git", "info", "grafts"), f"{c} {a}\n")   # C の親を A にする（B が C の祖先でなくなる）
    return p, b


R1, R1_B = r1_repo()


def hook_results(sh_src):
    _n[0] += 1
    path = os.path.join(TMP, "hooks", f"h{_n[0]}.sh")
    w(path, sh_src)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    mb = subprocess.run(["bash", "-c", '. "$1"; _reviewed_git "$2" merge-base main dev', "_", path, R1],
                        capture_output=True, text=True, env=env).stdout.strip()
    ar = subprocess.run(["bash", "-c", '. "$1"; _reviewed_git "$2" archive --format=tar dev', "_", path, R1],
                        capture_output=True, env=env).stdout
    try:
        with tarfile.open(fileobj=io.BytesIO(ar)) as tf:
            content = tf.extractfile("f").read().decode()
    except Exception:
        content = None
    return mb, content


def unrev_result(py_src):
    _n[0] += 1
    name = f"unrev_copy{_n[0]}"
    path = os.path.join(TMP, "hooks", name + ".py")
    w(path, py_src)
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m                              # dataclass が自分のモジュールを引く
    spec.loader.exec_module(m)
    return m._git(R1, "merge-base", "main", "dev").strip(), m._git(R1, "show", "dev:f")


def r1(sh_src, py_src):
    mb, content = hook_results(sh_src)
    umb, ucontent = unrev_result(py_src)
    ok = mb == R1_B and content == "b" and umb == R1_B and ucontent == "b"
    if not ok:
        print(f"    起動役: merge-base={mb[:7]} archive={content!r} / unreviewed: merge-base={umb[:7]} show={ucontent!r}")
    return ok


# --- close の記録の移し方（TC-W4） ---
CLOSE_SH = open(os.path.join(REAL, "scripts/claude/close-move-records.sh"), encoding="utf-8").read()


def w4(sh_src, label):
    p = os.path.join(TMP, f"w4_{label}")
    git("init", "-q", p)
    for d in ("issues", "plans", "tests", "reviews"):
        w(os.path.join(p, "docs", d, "closed", ".keep"), "")
    w(os.path.join(p, "docs/issues/open/I710.md"), "i\n")
    w(os.path.join(p, "docs/plans/open/plan_I710.md"),
      "## レビュー結果\n- [x](../../reviews/I710_plan_review_x.md)\n")
    w(os.path.join(p, "docs/tests/open/I710_auto_test.md"), "t\n")
    w(os.path.join(p, "docs/reviews/open/I710_review.md"), "r\n")
    git("add", "-A", cwd=p)
    git("commit", "-q", "-m", "init", cwd=p)
    w(os.path.join(p, "docs/reviews/I710_plan_review_x.md"), "x\n")     # 未追跡
    script = os.path.join(TMP, f"close_{label}.sh")
    w(script, sh_src)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def go(num):
        return subprocess.run(["bash", script, num], cwd=p, capture_output=True, text=True, env=env).returncode

    bad = [go("71"), go("7a0")]
    files_bad = git("ls-files", cwd=p).split()
    rc = go("710")
    files = git("ls-files", cwd=p).split()
    plan = open(os.path.join(p, "docs/plans/closed/plan_I710.md"), encoding="utf-8").read() \
        if os.path.isfile(os.path.join(p, "docs/plans/closed/plan_I710.md")) else ""
    want = {"docs/issues/closed/I710.md", "docs/plans/closed/plan_I710.md", "docs/tests/closed/I710_auto_test.md",
            "docs/reviews/closed/I710_review.md", "docs/reviews/closed/I710_plan_review_x.md"}
    ok_bad = bad == [1, 1] and "docs/issues/open/I710.md" in files_bad
    ok_good = (rc == 0 and want <= set(files) and not [f for f in files if "/open/I710" in f]
               and "(../../reviews/closed/I710_plan_review_x.md)" in plan)
    if not (ok_bad and ok_good):
        print(f"    close: 形の違う番号の終了コード={bad} 正しい番号の終了コード={rc} files={sorted(set(files) - {'x'})}")
    return ok_bad, ok_good


# ======== 本体 ========
ck("TC-A1 かっこ・{ }・! の後ろの git も判定する", all_stop(R, A1))
ck("TC-A2 包みの語の後ろの git は止まる", all_stop(R, A2))
ck("TC-A3 env・time と前置きの GIT_ は止まる", all_stop(R, A3))
ck("TC-A4 前置きの代入つきの git は止まる", all_stop(R, A4))
ck("TC-A5・A6 区切りの印・引用符の中の区切りは止まる", all_stop(R, A5 + A6))
ck("TC-A7 config の値の後ろのコメントでも止まる（単調）", all_stop(R, A7))
ck("TC-A8 区間の先頭でない git の語は判定しない", all_pass(R, A8))
ck("TC-A9 cd の後ろ・-C の行き先の形でも判定が同じ", all_stop(R, fill(A9)))
ck("TC-A10 シェルの書き方の語・つなぎの普段の形は通る・語の後ろの git も判定する", both(R, A10_STOP, A10_OK))
ck("TC-A11 ヒアドキュメントの印の後ろの引数は判定し、本文は判定しない", both(R, A11, A11_OK))
ck("TC-A12 パスつきの git も判定する", all_stop(R, A12))
ck("TC-G1 普段の形は通る", all_pass(R, fill(G1)))
ck("TC-G2 一覧に無いサブコマンドは止まる", all_stop(R, G2))
ck("TC-G3 一覧に無いオプションは止まる", all_stop(R, G3))
ck("TC-G4 略した書き方は止まる", all_stop(R, G4))
ck("TC-G5 起動のオプションは止まる", all_stop(R, G5))
ck("TC-G6 origin でないリモートは止まる", all_stop(R, G6))
ck("TC-G7 取り込みの書き先・送り先", both(R, G7_STOP, G7_OK))
ck("TC-G8 config は読み取りの形だけ", both(R, G8_STOP, G8_OK))
ck("TC-G9 変数", both(R, G9_STOP, G9_OK))
ck("TC-G10 ワイルドカード", both(R, G10_STOP, G10_OK))
ck("TC-G11 書き出す先", both(R, G11_STOP, fill(G11_OK)))
ck("TC-G11 /tmp の書き出す先は本物の見張りで通る", all_pass(R, ["git diff --output=/tmp/x"], guard=GUARD))
ck("TC-G12 使うリポジトリ（管理フォルダの形・相対の gitdir）", g12(GUARD_T))
ck("TC-G13 読み取り禁止の迂回（D1）", both(R, G13_STOP, fill(G13_OK)))
ck("TC-G14 書き込み禁止の迂回（D2）", both(R, G14_STOP, G14_OK))
ck("TC-G15 書き出す先（D3）", both(R, G15_STOP, fill(G15_OK)))
ck("TC-G16 ほかのワークツリーは読み取りだけ（D4）", g16(GUARD_T))
ck("TC-G17 振り向け（D1・D3）", both(R, G17_STOP, G17_OK))
ck("TC-G17 /tmp への振り向けは本物の見張りで通る", all_pass(R, ["git diff > /tmp/x"], guard=GUARD))
ck("TC-G18 語の途中・引用符で包んだリダイレクト・ブレース展開", both(R, G18_REDIR + G18_QUOTED + G18_BRACE, G18_OK))
ck("TC-G19 -- の後ろのリモート名・refspec", both(R, G19_STOP, G19_OK))
ck("TC-G20 作業ツリーの最上位を指すパス", both(R, G20_STOP, G20_OK))
ck("TC-G21 前の区間で設定した環境変数", both(R, G21_STOP, G21_OK))
ck("TC-G22 case・関数・引用符で綴った名前", both(R, G22_SHELL + G22_NAME, G22_OK))
ck("TC-G23 書き出す先・振り向けの行き先のワイルドカード", both(R, G23_STOP, G23_OK))
ck("TC-K1 docker を直接使う形は止まる", all_stop(R, K1))
ck("TC-K2 docker の起動のオプションは止まる", all_stop(R, K2))
ck("TC-K3 compose の起動のオプション", both(R, K3_STOP, K3_OK))
ck("TC-K4 compose run・exec のオプション", both(R, K4_STOP, K4_OK))
ck("TC-K5 compose・docker のサブコマンド", both(R, K5_STOP, K5_OK))
ck("TC-K6 最上位の別の compose ファイル・cp のホスト側は止まる（I600）", k6(GUARD_T) and all_stop(R, K6_CP))
ck("TC-D1〜D4 DANGER_OK=1 の形は承認・--force は危険操作で止まる", d_flow(GUARD_T))
ck("TC-D5 docker の直接の危険操作は volume・system だけ判定に進む", d5(GUARD_T))
ck("TC-R1 起動役の git は置き換え・grafts を使わない", r1(HOOK_SH, UNREV_PY))
W4_BAD, W4_GOOD = w4(CLOSE_SH, "real")
ck("TC-W4 close の記録の移し方（正しい番号で移す・形の違う番号は何も動かさない）", W4_BAD and W4_GOOD)

# ======== FG（写しを壊すと不合格になる） ========
ck("FG1 fetch に --upload-pack を足すと TC-G3 が不合格", not all_stop(R, G3, guard=fg("1", [(
    '"--depth --deepen --shallow-since --shallow-exclude -j= --jobs="',
    '"--depth --deepen --shallow-since --shallow-exclude -j= --jobs= --upload-pack"')])))
ck("FG2 一覧に無いサブコマンドを通すと TC-G2 が不合格", not all_stop(R, G2, guard=fg("2", [(
    '    spec = _GIT_ALLOW.get(sub)\n    if spec is None:\n        return [f"git {sub}（一覧に無いサブコマンド）"]',
    "    spec = _GIT_ALLOW.get(sub) or _i710_spec()")])))
ck("FG3 $・バッククォートの規則を外すと TC-G9 が不合格", not all_stop(R, G9_STOP, guard=fg("3", [(
    '        if "$" in p or "`" in p:\n            out.append(f"位置引数に変数',
    '        if False:\n            out.append(f"位置引数に変数')])))
ck("FG4 区切りの印の規則を外すと TC-A5・A6 が不合格", not all_stop(R, A5 + A6, guard=fg("4", [(
    "    if has_gd and _i710_split_marks(body):", "    if False:")])))
ck("FG5 包みの語の規則を外すと TC-A2・A3 が不合格", not all_stop(R, A2 + A3, guard=fg("5", [(
    "            if head in _I710_WRAPPERS:", "            if False:")])))
ck("FG6 前置きの代入の規則を外すと TC-A4 が不合格", not all_stop(R, A4, guard=fg("6", [(
    "                if k:\n                    out.append(\"前置きの代入つきの docker",
    "                if False:\n                    out.append(\"前置きの代入つきの docker")])))
ck("FG7 リモートを origin に限る規則を外すと TC-G6 が不合格", not all_stop(R, G6, guard=fg("7", [(
    '    if pos and pos[0] != "origin":', "    if False:")])))
ck("FG8 push の送り先の規則を外すと TC-G7 が不合格", not both(R, G7_STOP, G7_OK, guard=fg("8", [(
    '    if ctx["sub"] == "push":\n', "    if False:\n")])))
ck("FG9 書き出す先の規則を外すと TC-G11 が不合格", not both(R, G11_STOP, fill(G11_OK), guard=fg("9", [(
    '        if (name == "--output" or (sub == "archive" and name == "-o")):', "        if False:")])))
ck("FG10 compose run に -v を足すと TC-K4 が不合格", not both(R, K4_STOP, K4_OK, guard=fg("10", [(
    '"-e --env --entrypoint -w --workdir -u --user --name -l --label -p --publish"',
    '"-e --env --entrypoint -w --workdir -u --user --name -l --label -p --publish -v"')])))
ck("FG11 先頭のかっこ・シェルの書き方の語を外す処理を消すと TC-A1 が不合格", not all_stop(R, A1, guard=fg("11", [(
    "        while toks:                                   # 先頭のかっこ・シェルの書き方の語（F22）",
    "        while False:")])))
FG12 = fg("12", [('    return None if len(pos) == 1 else "git config の書き込み（値を書く形）"', "    return None")])
ck("FG12 config の位置引数の数の上限を外すと TC-A7・G8 が不合格",
   not (all_stop(R, A7, guard=FG12) and both(R, G8_STOP, G8_OK, guard=FG12)))
ck("FG13 起動役から --no-replace-objects を外すと TC-R1 が不合格",
   not r1(patch_text(HOOK_SH, [("git --no-replace-objects -c", "git -c")], "起動役"),
          patch_text(UNREV_PY, [('["git", "--no-replace-objects", *GIT_SAFE_OPTS', '["git", *GIT_SAFE_OPTS')], "起動役")))
ck("FG13 起動役から GIT_GRAFT_FILE=/dev/null を外すと TC-R1 が不合格",
   not r1(patch_text(HOOK_SH, [("  GIT_GRAFT_FILE=/dev/null git", "  git")], "起動役"),
          patch_text(UNREV_PY, [('    env["GIT_GRAFT_FILE"] = os.devnull\n', "")], "起動役")))
ck("FG15 docker の起動のオプションに --config を足すと TC-K2 が不合格", not all_stop(R, K2, guard=fg("15", [(
    '        if rest[k] not in ("--version", "-v", "--help"):\n',
    '        if rest[k] == "--config":\n            k += 2\n            continue\n'
    '        if rest[k] not in ("--version", "-v", "--help"):\n')])))
ck("FG16 add に -f を足すと TC-G13 が不合格", not both(R, G13_STOP, fill(G13_OK), guard=fg("16a", [(
    '"--sparse", "--chmod", kind="wi"),', '"--sparse -f --force", "--chmod", kind="wi"),')])))
ck("FG16 commit -F の値の確かめを外すと TC-G13 が不合格", not both(R, G13_STOP, fill(G13_OK), guard=fg("16b", [(
    '        if sub == "commit" and name in ("-F", "--file"):', "        if False:")])))
ck("FG17 守っているパスの確かめを外すと TC-G14 が不合格", not both(R, G14_STOP, G14_OK, guard=fg("17", [(
    "    if _i710_protected(ap, root):\n        return f\"守っているパス", "    if False:\n        return f\"守っているパス")])))
ck("FG18 書き出す先・cp の守っているパスの確かめを外すと TC-G15 が不合格", not both(R, G15_STOP, fill(G15_OK), guard=fg("18", [(
    "    if _i600_under(ap, root) and _i710_protected(ap, root):", "    if False:")])))
ck("FG19 -C の行き先がほかのワークツリーのときの制限を外すと TC-G16 が不合格", not g16(fg("19", [(
    "    if _path_key(root) != _path_key(sess_root) and not _git_is_read(sub, pos, used, after):", "    if False:")])))
ck("FG20 -- の後ろの $ のパスの規則を外すと TC-G9 が不合格", not both(R, G9_STOP, G9_OK, guard=fg("20", [(
    '    if "$" in p or "`" in p or p.startswith(("~", ":")):\n        return f"パス {p} の行き先',
    '    if False:\n        return f"パス {p} の行き先')])))
ck("FG21 ヒアドキュメントの本文を切り離す処理を外すと TC-A11 が不合格", not both(R, A11, A11_OK, guard=fg("21", [(
    "    body = _i600_heredocs_cut(cmd)\n    out = []", "    body = cmd\n    out = []")])))
ck("FG22 basename で見分ける規則を外すと TC-A12 が不合格", not all_stop(R, A12, guard=fg("22", [(
    "            head = os.path.basename(toks[k])\n            if head in _I710_WRAPPERS:",
    "            head = toks[k]\n            if head in _I710_WRAPPERS:")])))
ck("FG23 _i600_root の commondir の判定を戻すと TC-G12 が不合格", not g12(fg("23a", [(
    '                os.path.isfile(os.path.join(d, "commondir"))\n                or ', "                ")])))
ck("FG23 相対の gitdir の判定を戻すと TC-G12 が不合格", not g12(fg("23b", [(
    "    if not os.path.isabs(admin):                      # 相対の gitdir: はワークツリーの最上位から解く（F9）\n"
    "        admin = os.path.join(root, admin)\n", "")])))
ck("FG24 docker run を通すと TC-K1 が不合格", not all_stop(R, K1, guard=fg("24", [(
    "_DOCKER_ALLOW = {", '_DOCKER_ALLOW = {"run": _i710_spec("--rm"),')])))
ck("FG25 compose -p の名前の確かめを外すと TC-K5 が不合格", not both(R, K5_STOP, K5_OK, guard=fg("25", [(
    '        if name in ("-p", "--project-name") and not _COMPOSE_PROJECT_RE.match(v):', "        if False:")])))
ck("FG27 DANGER_OK=1 の前置きを通す処理を消すと TC-D1〜D4 が不合格", not d_flow(fg("27", [(
    '    pcmd = re.sub(r"^\\s*DANGER_OK=1[ \\t]+", "", raw)', "    pcmd = raw")])))
ck("FG28 区間の先頭でない git も判定にかけると TC-A8 が不合格", not all_pass(R, A8, guard=fg("28", [(
    "heads = [os.path.basename(inner[0])] if inner else [os.path.basename(x) for x in toks[k + 1:]]",
    "heads = [os.path.basename(x) for x in toks[k + 1:]]")])))
ck("FG29 シェルの予約語を外す処理を消すと TC-A10 が不合格", not both(R, A10_STOP, A10_OK, guard=fg("29", [(
    '_I710_SHELL_WORDS = frozenset({"(", "{", "!", "if", "then", "elif", "else", "do", "while", "until"})',
    '_I710_SHELL_WORDS = frozenset({"(", "{", "!"})')])))
ck("FG30 最上位の別の compose ファイルの判定の呼び出しを消すと TC-K6 が不合格", not k6(fg("30a", [(
    "    out = _compose_files_stop(env_files, cwd, _i600_root(cwd) or cwd)", "    out = []")])))
ck("FG30 cp のホスト側の判定を消すと TC-K6 が不合格", not all_stop(R, K6_CP, guard=fg("30b", [(
    "                why = _i710_out_bad(a, cwd, sess_root)\n                if why:\n"
    "                    out.append(f\"docker compose cp",
    "                why = None\n                if why:\n                    out.append(f\"docker compose cp")])))
ck("FG31 オプションを前方一致で照らすと TC-G4 が不合格", not all_stop(R, G4, guard=fg("31", [(
    "            if not eq and name in flags:", "            if not eq and any(f.startswith(name) for f in flags):")])))
ck("FG32 git の起動のオプションで -c を通すと TC-G5 が不合格", not all_stop(R, G5, guard=fg("32", [(
    "        if a in _GIT_SAFE_GLOBAL:\n            i += 1\n            continue",
    '        if a == "-c":\n            i += 2\n            continue\n'
    "        if a in _GIT_SAFE_GLOBAL:\n            i += 1\n            continue")])))
ck("FG33 ワイルドカードの語の規則を外すと TC-G10 が不合格", not both(R, G10_STOP, G10_OK, guard=fg("33", [
    ('        elif p[:1] in ("*", "?", "["):', "        elif False:"),
    ("    m = _I710_WILD_RE.search(p)\n    if m:", "    m = None\n    if m:")])))
ck("FG34 -C の行き先の確かめを外すと TC-A9 が不合格", not all_stop(R, fill(A9), guard=fg("34", [(
    "            if not _i600_under(where, project):", "            if False:")])))
ck("FG35 fetch に --refmap を足すと TC-G7 が不合格", not both(R, G7_STOP, G7_OK, guard=fg("35", [(
    '"--depth --deepen --shallow-since --shallow-exclude -j= --jobs="',
    '"--depth --deepen --shallow-since --shallow-exclude -j= --jobs= --refmap"')])))
FG36_BAD, _ = w4(patch_text(CLOSE_SH, [('if ! [[ "$ISSUE_NUM" =~ ^[0-9]{3,}$ ]]; then', "if false; then")], "close"),
                 "fg36")
ck("FG36 close の番号の形の確かめを外すと TC-W4 が不合格", not FG36_BAD)
FG37 = fg("37", [("_DOCKER_ALLOW = {", '_DOCKER_ALLOW = {"stop": _i710_spec(), "rm": _i710_spec("-f --force"),')])
ck("FG37 compose でない docker の表に stop を足すと TC-D5・K1 が不合格", not (d5(FG37) and all_stop(R, K1, guard=FG37)))
ck("FG38 振り向けの行き先・元の確かめを外すと TC-G17 が不合格", not both(R, G17_STOP, G17_OK, guard=fg("38", [(
    "    out = []\n    for d, tgt in reds:", "    out = []\n    return out\n    for d, tgt in reds:")])))
ck("FG39 語の途中のリダイレクトの確かめを外すと TC-G18 が不合格", not all_stop(R, G18_REDIR, guard=fg("39", [(
    "            if w and not (w.isdigit() and not any(quoted)):", "            if False:")])))
ck("FG40 引用符で包んだリダイレクトの印の確かめを外すと TC-G18 が不合格", not all_stop(R, G18_QUOTED, guard=fg("40", [(
    "        if m and quoted[len(m.group(1))]:", "        if False:")])))
ck("FG41 ブレース展開の確かめを外すと TC-G18 が不合格", not all_stop(R, G18_BRACE, guard=fg("41", [(
    "            if braces.pop():", "            if braces.pop() and False:")])))
ck("FG42 -- の後ろを外すと TC-G19 が不合格", not all_stop(R, G19_STOP, guard=fg("42", [(
    "    pos = list(pos) + list(after)\n", "")])))
ck("FG43 最上位の確かめを rm だけにすると TC-G20 が不合格", not all_stop(R, G20_STOP, guard=fg("43", [(
    "whole=True, index_only=", 'whole=(sub == "rm"), index_only=')])))
ck("FG44 前の区間の環境変数の確かめを外すと TC-G21 が不合格", not all_stop(R, G21_STOP, guard=fg("44", [(
    "        env = _i710_env_set(toks) if has_gd else None", "        env = None")])))
ck("FG45 case・関数の確かめを外すと TC-G22 が不合格", not all_stop(R, G22_SHELL, guard=fg("45", [
    ('        if w in ("case", "function") and not any(quoted):', "        if False:"),
    ('            if c == "(" and word and body[i + 1:].lstrip(" \\t").startswith(")"):', "            if False:")])))
ck("FG46 引用符で綴った名前の確かめを外すと TC-G22 が不合格", not all_stop(R, G22_NAME, guard=fg("46", [
    ("        if any(quoted) and os.path.basename(w) in _I710_HEADS:", "        if False:"),
    ('    plain = _I710_QUOTE_CHARS_RE.sub("", cmd) ', "    plain = cmd "),
    ('    has_gd = bool(_I710_HEAD_RE.search(body) or _I710_HEAD_RE.search(_I710_QUOTE_CHARS_RE.sub("", body)))',
     "    has_gd = bool(_I710_HEAD_RE.search(body))")])))
ck("FG47 行き先のワイルドカードの確かめを外すと TC-G23 が不合格", not all_stop(R, G23_STOP, guard=fg("47", [(
    "    if _I710_WILD_RE.search(v):\n        return f\"{v} にワイルドカード", "    if False:\n        return f\"{v} にワイルドカード")])))
ck("FG48 branch の -- の後ろを読み取りに数えると TC-G16 が不合格", not g16(fg("48", [(
    "        return not pos and not after and not used", "        return not pos and not used")])))

print(f"pass={sum(results)} fail={len(results) - sum(results)}")
sys.exit(0 if all(results) else 1)
