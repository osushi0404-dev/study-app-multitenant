"""I600 の確かめの本体（docs/tests/open/I600_auto_test.md の TC-D1〜D10・TC-G1〜G7 と FG）。
入口は test_i600_git_docker_configs.sh（引数: 本物のリポジトリの最上位・一時フォルダ）。

見張り（scripts/claude/hooks/pretooluse_guard.py）を別のプロセスで呼び、「止める」= 終了コード 2 で標準エラーに I600、
「通る」= 標準エラーに I600 が無い（ほかの判定の確認・止めは見ない）で判定する。一時フォルダに小さなリポジトリを作り、
本物は書き換えない。一時のリポジトリは /tmp の下にできるので、作業ツリーの外のパスを確かめるケースは、見張りの写しの
一時フォルダの一覧（_I600_TMP_ROOTS）から /tmp を外したもの（GUARD_T）で流す（$TMPDIR は一時フォルダの下の別のフォルダ）。
/tmp を許すことは本物の見張りで確かめる。FG は見張りの写しを壊し、対応する確かめが不合格になることを確かめる
（置き換え元が無ければ assert で落ちる）。
"""
import json
import os
import shutil
import subprocess
import sys

REAL, TMP = sys.argv[1], sys.argv[2]
GUARD = os.path.join(REAL, "scripts/claude/hooks/pretooluse_guard.py")
GSRC = open(GUARD, encoding="utf-8").read()
TMPD = os.path.realpath(os.path.join(TMP, "tmpdir"))
os.makedirs(TMPD, exist_ok=True)
results = []


def ck(name, ok):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name)


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def patched(name, pairs):
    """見張りの写しを、pairs（置き換え元, 置き換え先）で書き換えて置く。"""
    src = GSRC
    for old, new in pairs:
        assert old in src, f"置き換え元が見つからない: {old}"
        src = src.replace(old, new, 1)
    p = os.path.join(TMP, "guards", name + ".py")
    w(p, src)
    return p


NO_TMP = ('_I600_TMP_ROOTS = ("/tmp",)', "_I600_TMP_ROOTS = ()")
GUARD_T = patched("t", [NO_TMP])


def run(root, command, cwd=None, guard=None):
    data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd or root}
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"CLAUDE_PROJECT_DIR": root, "TMPDIR": TMPD, "HOME": os.path.join(TMP, "home"),
                "PYTHONDONTWRITEBYTECODE": "1"})
    p = subprocess.run([sys.executable, "-B", guard or GUARD_T], cwd=root, input=json.dumps(data),
                       capture_output=True, text=True, timeout=60, env=env)
    return p.returncode, p.stderr


def stops(root, command, **kw):
    # I710: 一覧の判定（I710）とファイルの中身を見る判定（I600）のどちらで止まってもよい
    rc, err = run(root, command, **kw)
    return rc == 2 and ("I600" in err or "I710" in err)


def passes(root, command, **kw):
    err = run(root, command, **kw)[1]
    return "I600" not in err and "I710" not in err


def all_stop(root, cmds, **kw):
    bad = [c for c in cmds if not stops(root, c, **kw)]
    for c in bad:
        print("    止まらない: " + c)
    return not bad


def all_pass(root, cmds, **kw):
    bad = [c for c in cmds if not passes(root, c, **kw)]
    for c in bad:
        print("    止まった: " + c)
    return not bad


_n = [0]


def repo():
    """一時のリポジトリ（primary の形・最上位に本物の docker-compose.yml の写しと base.env）。"""
    _n[0] += 1
    r = os.path.realpath(os.path.join(TMP, f"r{_n[0]}"))
    os.makedirs(os.path.join(r, "backend"))
    os.makedirs(os.path.join(r, "frontend"))
    subprocess.run(["git", "init", "-q", r], check=True)
    shutil.copy(os.path.join(REAL, "docker-compose.yml"), os.path.join(r, "docker-compose.yml"))
    w(os.path.join(r, "base.env"), "POSTGRES_DB=x\n")
    return r


ALT = ["compose.yml", "compose.yaml", "docker-compose.yaml", "docker-compose.override.yml",
       "docker-compose.override.yaml", "compose.override.yml", "compose.override.yaml"]
D1_CMDS = ["docker compose up -d", "docker compose run --rm backend python manage.py check", "docker-compose ps"]


def d1(guard):
    r = repo()
    ok = all_pass(r, D1_CMDS, guard=guard)
    for f in ALT:
        p = os.path.join(r, f)
        w(p, "services: {}\n")
        ok = all_stop(r, D1_CMDS, guard=guard) and ok
        os.remove(p)
    return ok


D2_STOP = ["docker compose -f /tmp/x.yml up -d", "docker compose --file=x.yml ps", "docker compose --project-directory /tmp up",
           "docker -H unix:///x compose -f x.yml ps", "docker-compose -f x.yml run --rm backend ls"]
D2_PASS = ["docker compose -p name ps", "docker compose --profile e2e run --rm e2e"]


def d3(guard):
    r = repo()
    ov = os.path.join(TMPD, "ov.env")
    w(ov, "RATELIMIT_ENABLE=false\n")
    cmd = f"docker compose --env-file base.env --env-file {ov} --profile e2e run --rm e2e"
    ok = passes(r, cmd, guard=guard)
    for line in ["COMPOSE_FILE=/tmp/x.yml", "export COMPOSE_PROJECT_NAME=other", "  COMPOSE_PROFILES=x"]:
        w(ov, "RATELIMIT_ENABLE=false\n" + line + "\n")
        rc, err = run(r, cmd, guard=guard)
        ok = ok and rc == 2 and "I600" in err and "/tmp/x.yml" not in err and "other" not in err.replace(cmd, "")
    ok = ok and stops(r, f"docker compose --env-file {TMPD}/none.env ps", guard=guard)
    return ok


def d4_stop(r):
    os.symlink("/home", os.path.join(r, "link"))
    return [f"docker compose run --rm {o} backend ls" for o in (
        "-v /home:/h", "-v ~/.cache:/c", "-v $HOME:/h", "--volume=../..:/x", f"-v {r}/link:/x",
        "--mount type=bind,source=/etc,target=/x")] + ["docker compose exec -v /x:/x backend ls"]


def d4_pass(r):
    # I710: compose run の -v・--mount は一覧に無いので、中のパス・名前付きでも止まる（d4_now_stop）。サービス名の後ろは通る
    return ["docker compose run --rm backend ls -v /home"]


def d4_now_stop(r):
    return [f"docker compose run --rm {o} backend ls" for o in (
        "-v ./backend:/app", f"-v {r}/frontend:/x", f"-v {TMPD}/x:/x", "-v named_vol:/data",
        "--mount type=volume,source=v,target=/x")]


D5_STOP = ["docker compose cp backend:/etc/passwd /home/x", "docker compose cp ~/.config/github-app/app.pem backend:/tmp/",
           "docker compose cp backend:/x ~/.cache/claude-reviewed-snapshots/y", "docker compose cp backend:/x ../other-wt/y"]
D5_PASS_T = ["docker compose cp backend/x.py backend:/tmp/", f"docker compose cp backend:/tmp/out.txt {TMPD}/out.txt",
             "docker compose cp backend:/app/.env -"]
D5_PASS_REAL = ["docker compose cp backend:/app/.env /tmp/x"]
D7_STOP = ["docker run --rm -v /home:/h alpine ls", "docker container run --mount type=bind,src=/etc,dst=/x alpine",
           "docker create -v ~/.cache:/c alpine", "docker cp ~/.config/github-app/app.pem c:/tmp/",
           "docker container cp c:/x /home/y"]


def d7_now_stop(r):
    # I710: docker を直接使う run・cp は、中のパスでも止まる（compose を使う・grill-me）
    return [f"docker run --rm -v {r}/x:/x alpine ls", "docker run --rm alpine ls -v /home", f"docker cp {r}/x c:/tmp/"]


def d8(guard):
    r = repo()
    yml = os.path.join(r, "docker-compose.yml")
    ok = passes(r, "docker compose ps", guard=guard)
    for text, want_stop in [("include: [other.yml]\nservices: {a: {image: x}}\n", True),
                            ("services:\n  a:\n    extends: {file: other.yml, service: x}\n", True),
                            ("services:\n  a:\n    extends:\n      file: other.yml\n      service: x\n", True),
                            ("services:\n  x: {image: y}\n  a:\n    extends: {service: x}\n", False),
                            ("services: [a, : b\n", True)]:
        w(yml, text)
        got = stops(r, "docker compose ps", guard=guard)
        if got != want_stop:
            print("    違う: " + text.replace("\n", "⏎"))
        ok = ok and got == want_stop
    return ok


D9_STOP = ["docker compose run --rm --privileged backend ls", "docker run --device /dev/sda alpine",
           "docker run --cap-add SYS_ADMIN alpine", "docker run --security-opt apparmor=unconfined alpine",
           "docker run --pid=host alpine", "docker compose run --rm --env-file ~/.config/x.env backend ls",
           "docker build -f /home/x/Dockerfile .", "docker build ~/.config", "docker buildx build /etc"]


def d9_pass(r):
    return ["docker compose build backend"]


def d9_now_stop(r):
    # I710: compose run の --env-file・docker build・docker run は一覧に無い
    return [f"docker compose run --rm --env-file {r}/x.env backend ls", "docker build .",
            "docker build -f backend/Dockerfile backend", "docker run --network=host alpine"]


D6_STOP = ["RATELIMIT_ENABLE=false docker compose --profile e2e run --rm e2e", "A=1 B=2 docker-compose ps", "X=1 docker ps"]
D6_PASS = ["DANGER_OK=1 docker compose down -v", "docker compose ps", "X=1 ls"]


def d6(guard):
    r = repo()
    ok = all_pass(r, D6_PASS, guard=guard)
    for c in D6_STOP:
        rc, err = run(r, c, guard=guard)
        ok = ok and rc == 2 and ("I600" in err or "I710" in err) and "--env-file" in err
    return ok


def d10(guard):
    r = repo()
    sub = os.path.join(r, "backend")
    return (all_stop(r, ["docker compose ps", "docker-compose up -d"], cwd=sub, guard=guard)
            and all_pass(r, ["docker compose ps", "docker-compose up -d"], guard=guard)
            and passes(r, "docker ps", cwd=sub, guard=guard))


def g1_stop(r):
    return ["git -c core.hooksPath=/tmp/h commit -m x", "git -c alias.x='!sh' x", "git -c core.quotePath=false diff",
            "git --config-env=core.pager=P log", "git --config-env core.pager=P log", "git --exec-path=/tmp status",
            "git --git-dir=/tmp/r/.git status", "git --work-tree=/tmp status", f"git -C {r} -c x=y status",
            "git status && git -c x=y log", "git --bare log", "git --super-prefix=x status"]


G1_PASS = ["git --no-pager log", "git -P diff", "git --no-optional-locks status"]


def g2_stop(r):
    out = os.path.join(TMP, "outside")                # ある・プロジェクトの外（無い行き先の判定と分けて確かめる）
    os.makedirs(out, exist_ok=True)
    return [f"git -C {out} status", "git -C /tmp/r status", f"git -C {TMPD}/r log", f"git -C {r}/../.. status", "git -C a -C /tmp status"]


def g2_pass(r):
    return [f"git -C {r} status", f"git -C {r}/frontend log", f"git -C {r}/backend status", "git status"]


G3_STOP = ["git config core.hooksPath /tmp/h", "git config --add a.b c", "git config --unset a.b",
           "git config --local --unset a.b", "git config set a.b c", "git config --global alias.x '!sh'", "git config -e",
           "git config --file x a.b c", "git remote add x /tmp/r", "git remote set-url origin /tmp/r",
           "git remote rename origin o", "git remote remove origin", "git remote rm origin"]
G3_PASS = ["git config core.filemode", "git config --get user.name", "git config --list --show-origin", "git config -l",
           "git config get user.name", "git config list", "git remote -v", "git remote show origin", "git remote"]
G4_STOP = ["git update-ref refs/remotes/origin/develop HEAD", "git update-ref -d refs/remotes/origin/develop",
           "git replace abc def", "git symbolic-ref refs/remotes/origin/HEAD refs/heads/x",
           "git symbolic-ref -d refs/remotes/origin/HEAD", "git branch -r -d origin/develop", "git branch -dr origin/develop",
           "git branch --remotes -D origin/develop", "git branch -r -m origin/develop x",
           "git fetch . HEAD:refs/remotes/origin/develop", "git fetch origin +abc:refs/remotes/origin/develop",
           "git fetch . HEAD:origin/develop", "git pull . HEAD:refs/remotes/origin/develop"]
G5_NOW_STOP = ["git fetch origin develop:develop"]   # I710: 取り込みの書き先（<元>:<先>）は止める（F12）
G5_PASS = ["git fetch origin", "git fetch origin develop", "git fetch --prune origin",
           "git pull --ff-only", "git merge --ff-only origin/develop", "git symbolic-ref refs/remotes/origin/HEAD",
           "git symbolic-ref -q HEAD", "git branch -r", "git branch -D feature/x", 'git commit -m "git -c x=y"']


def g6(guard):
    r = repo()
    # I710: 前置きの代入つきの git はすべて止める（F29）。中で動く呼び出しの git も一覧に照らす（読み分けない）
    return (stops(r, "LANG=C git status", guard=guard)
            and stops(r, "GIT_DIR=/tmp/r git status", guard=guard)         # GIT_ の前置きは起動のオプションと同じ働き
            and all_stop(r, ["git status && git update-ref refs/remotes/origin/develop HEAD",
                             "git status; git update-ref refs/remotes/origin/develop HEAD",
                             "ls; git update-ref refs/remotes/origin/develop HEAD"], guard=guard)
            and passes(r, "git status", guard=guard))


def heredoc(guard):
    """ヒアドキュメントの本文はコマンドでない（止めない）。本文の後ろのコマンドは見る。"""
    r = repo()
    return (all_pass(r, ["cat <<'EOF'\ngit config a.b c\ndocker compose -f x.yml up\nEOF",
                         "git commit -F- <<'EOF'\ngit config a.b c\nEOF",
                         "cat <<-EOF > f\n\tgit update-ref refs/remotes/origin/develop HEAD\n\tEOF"], guard=guard)
            and stops(r, "git commit -F- <<'EOF'\nx\nEOF\ngit config a.b c", guard=guard))


F1_STOP = ["git remote -v set-url origin /tmp/evil.git", "git remote --verbose add x /tmp/r"]
F2_STOP = ["git push . HEAD:refs/remotes/origin/develop", "git push origin x:origin/develop"]
F2_PASS = ["git push -u origin feature/x", "git push origin HEAD:feature/x", "git push"]
F3_STOP = ["docker run --rm -itv /home/u/.config/github-app:/k alpine ls", "docker compose run -v/home/u:/h backend sh",
           "docker run -v=/home:/h alpine", "docker run -it -v /home:/h alpine", "docker build -t x -f/home/D ."]
F3_NOW_STOP = ["docker run --rm -it alpine ls", "docker run -itv ./backend:/x alpine", "docker build -t name ."]  # I710
F3_PASS = ["docker compose exec -T backend ls", "docker compose run --rm -T --no-deps backend ls"]
F4_STOP = ["docker --config ./dc compose ps", "docker --config=./dc ps", "docker --config ./dc run alpine"]
F4_NOW_STOP = ["docker --context default ps", "docker -H unix:///var/run/docker.sock ps"]   # I710: 起動のオプション（F13）
F4_PASS = ["docker --version", "docker -v", "docker ps"]


def nested(guard):
    """作業ツリーの中の入れ子のリポジトリ（-C の行き先・作業フォルダ）は止める。プロジェクトの下のフォルダは通す。"""
    r = repo()
    sub = os.path.join(r, "sub")
    subprocess.run(["git", "init", "-q", sub], check=True)
    return (all_stop(r, ["git -C sub status", f"git -C {sub} log"], guard=guard)
            and stops(r, "git status", cwd=sub, guard=guard)
            and all_pass(r, ["git -C backend status", "git status"], guard=guard)
            and passes(r, "git status", cwd=os.path.join(r, "backend"), guard=guard))


def scope_repo():
    r = repo()
    subprocess.run(["git", "init", "-q", os.path.join(r, "sub")], check=True)
    return r


# I710: cd は追わず作業フォルダで判定する（F18〜F20）。$(…) の中は中で動く（先頭のコマンドが echo）
G9_PASS = ["cd sub && git log", "(cd sub && git log)", "{ cd sub; git log; }", "echo $(git -c x=y log)"]
# I710: 中で動く呼び出しの git も一覧に照らす（読み分けない）・clone・time の後ろの git は止める
G9_NOW_STOP = ["mkdir x && git -C x log", "ls; git -c x=y log", "git clone https://x/y.git y", "time git status"]
G9_STOP = ["git -c x=y log && git status", "git -c x=y log > out.txt", "git -C sub log",
           "docker compose -f x.yml ps && git status", "git status && gh pr view && git -c x=y log",
           # F23〜F25: 読めない形（かっこ・コメント・前置きの代入・包みの語・書き方の語）は判定する側に倒す
           "(git status; git -c core.fsmonitor=x log)", "# note\ngit -c core.fsmonitor=x log",
           "LANG=C git status && git -c x=y log", "time git status && git -c x=y log", "nice git -c x=y log",
           "timeout 5 git -c x=y log", "{ git -c x=y log; }", "if git status; then git -c x=y log; fi",
           # F17: 同じ呼び出しで作るリポジトリ・--template
           "git init --template=t new", "git clone --template t https://x/y.git y",
           "git init new && git -C new log", "git clone https://x/y.git y && git -C y log"]
G9_PASS_ONE = ["# note\ngit status",
               "cd backend && git status # c", "# git -c x=y log\ngit status"]   # F28: # があれば判定するが、止める理由が無ければ通る
# F28: コメントの中の ;・&& の後ろの語を中の証拠にしない（# があれば中の証拠を使わない）
G9_STOP_COMMENT = ["git -c core.fsmonitor=x log # note; ls", "git -c x=y log;# a; ls",
                   "echo $'\\' #' ; git -c x=y log"]


def scope(guard):
    """4-2b: 外に出す型でないコマンドがはっきり読める呼び出しは中で動くので止めない。読めない形は判定する。"""
    r = scope_repo()
    return (all_pass(r, G9_PASS + G9_PASS_ONE, guard=guard)
            and all_stop(r, G9_STOP + G9_STOP_COMMENT + G9_NOW_STOP, guard=guard)
            and stops(r, "git status", cwd=os.path.join(r, "sub"), guard=guard))


def bare(guard):
    """F11: 単体の git で、今は無い行き先・.git の無い bare の形も止める。"""
    r = repo()
    b = os.path.join(r, "sub2")
    os.makedirs(os.path.join(b, "objects"))
    os.makedirs(os.path.join(b, "refs"))
    w(os.path.join(b, "HEAD"), "ref: refs/heads/x\n")
    return all_stop(r, ["git -C sub2 log", "git -C newsub status"], guard=guard)


def no_compose_file(guard):
    """最上位に docker-compose.yml が無いときは止めない（compose は上の、中から書けないフォルダの設定を読む）。"""
    r = repo()
    os.remove(os.path.join(r, "docker-compose.yml"))
    return passes(r, "docker compose ps", guard=guard)


def wt_layout():
    """<p>/.git（フォルダ）と、リンクされたワークツリー <p>/.claude/worktrees/w の形を作る（git は動かさない）。"""
    _n[0] += 1
    p = os.path.realpath(os.path.join(TMP, f"p{_n[0]}"))
    wt = os.path.join(p, ".claude", "worktrees", "w")
    admin = os.path.join(p, ".git", "worktrees", "w")
    os.makedirs(wt)
    os.makedirs(admin)
    w(os.path.join(admin, "commondir"), "../..\n")
    w(os.path.join(admin, "gitdir"), os.path.join(wt, ".git") + "\n")
    w(os.path.join(wt, ".git"), f"gitdir: {admin}\n")
    return p, wt, admin


def g7(guard):
    ok = True

    def case(label, breaker, want_stop):
        nonlocal ok
        p, wt, admin = wt_layout()
        cwd = breaker(p, wt, admin) or wt
        got = stops(wt if os.path.isdir(wt) else p, "git status", cwd=cwd, guard=guard)
        if got != want_stop:
            print(f"    違う: {label}")
        ok = ok and got == want_stop

    case("正しい形", lambda p, wt, a: None, False)
    case("(a) .git の行き先", lambda p, wt, a: w(os.path.join(wt, ".git"), "gitdir: /tmp/evil/.git\n"), True)
    case("(b) commondir", lambda p, wt, a: w(os.path.join(a, "commondir"), "/tmp/evil\n"), True)
    case("(c) gitdir", lambda p, wt, a: w(os.path.join(a, "gitdir"), "/tmp/other/.git\n"), True)
    case("(d1) .git を消す", lambda p, wt, a: os.remove(os.path.join(wt, ".git")), True)
    case("(d2) .git を読めない", lambda p, wt, a: os.chmod(os.path.join(wt, ".git"), 0), True)

    def e(p, wt, a):
        other = os.path.join(p, "elsewhere")
        os.makedirs(other)
        shutil.copy(os.path.join(wt, ".git"), os.path.join(other, ".git"))
        return other
    case("(e) ワークツリーの置き場所の外", e, True)

    def f(p, wt, a):
        os.remove(os.path.join(wt, ".git"))
        w(os.path.join(wt, ".git", "config"), "[core]\n\thooksPath = /tmp/h\n")
    case("(f) .git がフォルダ", f, True)
    case("primary の形", lambda p, wt, a: p, False)
    return ok


# ---- 本体 ----
R = repo()
ck("TC-D1 差し替えの compose のファイルがあると止まる・無ければ通る", d1(GUARD_T))
ck("TC-D2 -f・--file・--project-directory は止まる", all_stop(R, D2_STOP))
ck("TC-D2 -p・--profile は通る", all_pass(R, D2_PASS))
ck("TC-D3 --env-file の COMPOSE_ の行・無いファイルは止まる（値を出さない）・無ければ通る", d3(GUARD_T))
RD4 = repo()
ck("TC-D4 -v・--mount のホスト側が外なら止まる", all_stop(RD4, d4_stop(RD4)))
ck("TC-D4 サービス名の後ろは通る", all_pass(RD4, d4_pass(RD4)))
ck("TC-D4 I710: compose run の -v・--mount は中のパス・名前付きでも止まる", all_stop(RD4, d4_now_stop(RD4)))
ck("TC-D5 cp のホスト側が外なら止まる", all_stop(R, D5_STOP))
ck("TC-D5 cp の最上位・$TMPDIR・標準出力は通る", all_pass(R, D5_PASS_T))
ck("TC-D5 本物の見張りは /tmp を許す", all_pass(R, D5_PASS_REAL, guard=GUARD))
ck("TC-D5 本物の見張りでも /home は止まる", stops(R, D5_STOP[0], guard=GUARD))
ck("TC-D7 compose でない docker の外のパスは止まる", all_stop(R, D7_STOP))
ck("TC-D7 I710: compose でない docker の run・cp は中のパスでも止まる", all_stop(R, d7_now_stop(R)))
ck("TC-D8 include・extends の file・読めない YAML は止まる・file の無い extends と本物の写しは通る", d8(GUARD_T))
ck("TC-D9 ホストを開くオプション・外の --env-file・外の build は止まる", all_stop(R, D9_STOP))
ck("TC-D9 compose build は通る", all_pass(R, d9_pass(R)))
ck("TC-D9 I710: run の --env-file・docker build・docker run は止まる", all_stop(R, d9_now_stop(R)))
ck("TC-D6 前置きの代入つきの docker は止まり --env-file を案内・DANGER_OK=1 と前置きなしは通る", d6(GUARD_T))
ck("TC-D10 作業フォルダが最上位でない compose は止まる", d10(GUARD_T))
ck("TC-G1 起動のオプションは止まる", all_stop(R, g1_stop(R)))
ck("TC-G1 設定を変えない起動のオプションは通る", all_pass(R, G1_PASS))
ck("TC-G2 -C がプロジェクトの外なら止まる", all_stop(R, g2_stop(R)))
ck("TC-G2 -C がプロジェクトの中なら通る", all_pass(R, g2_pass(R)))
ck("TC-G3 config・remote の書き込みは止まる", all_stop(R, G3_STOP))
ck("TC-G3 config・remote の読み取りは通る", all_pass(R, G3_PASS))
ck("TC-G4 追跡の参照の書き換えは止まる", all_stop(R, G4_STOP))
ck("TC-G5 普段の fetch・pull・branch・引用符の中は通る", all_pass(R, G5_PASS))
ck("TC-G5 I710: fetch の取り込みの書き先は止まる", all_stop(R, G5_NOW_STOP))
ck("TC-G6 前置きの代入つきの git は止まる・つないだ後ろも見る", g6(GUARD_T))
ck("TC-G7 ワークツリーの .git の行き先が基準と違えば止まる", g7(GUARD_T))
ck("TC-G6 ヒアドキュメントの本文は止めない・本文の後ろは見る", heredoc(GUARD_T))
ck("TC-D8 docker-compose.yml が無いときは止めない", no_compose_file(GUARD_T))
ck("TC-G3 F1 オプションの後ろの git remote の書き込みも止まる", all_stop(R, F1_STOP))
ck("TC-G4 F2 push の書き先が追跡の参照なら止まる", all_stop(R, F2_STOP))
ck("TC-G5 F2 普段の push は通る", all_pass(R, F2_PASS))
ck("TC-D4 F3 まとめた短いオプション・くっつけた値の外のパスも止まる", all_stop(R, F3_STOP))
ck("TC-D4 F3 値を取らないまとめは通る", all_pass(R, F3_PASS))
ck("TC-D4 F3 I710: docker run・build は止まる", all_stop(R, F3_NOW_STOP))
ck("TC-D11 F4 docker --config は止まる", all_stop(R, F4_STOP))
ck("TC-D11 F4 --version・-v と起動のオプションなしは通る", all_pass(R, F4_PASS))
ck("TC-D11 F4 I710: ほかの docker の起動のオプションも止まる", all_stop(R, F4_NOW_STOP))
ck("TC-G8 F5 入れ子のリポジトリの git は止まる・プロジェクトの下のフォルダは通る", nested(GUARD_T))
ck("TC-G8 F11 単体の git の無い行き先と bare の形は止まる", bare(GUARD_T))
ck("TC-G9 I710: git・docker の区間はつなぎ・かっこ・コメントがあっても判定する（cd は追わない）", scope(GUARD_T))
# ---- FG（失敗の注入。見張りの写しを壊すと不合格になる） ----


def fg(name, pairs):
    return patched(name, [NO_TMP] + pairs)


ck("FG TC-D1: 差し替えのファイルの一覧を空にすると不合格",
   not d1(fg("d1", [("_COMPOSE_ALT_FILES = (", "_COMPOSE_ALT_FILES = () and (")])))
ck("FG TC-D2: -f の判定を外すと不合格",
   not all_stop(R, D2_STOP, guard=fg("d2", [('if name not in ("--env-file", "--profile", "-p", "--project-name"):', "if False:")])))
ck("FG TC-D3: COMPOSE_ の判定を外すと不合格",
   not d3(fg("d3", [("if _COMPOSE_ENV_KEY_RE.search(text):", "if False:")])))
ck("FG TC-D4(1): ホスト側の判定を外すと不合格",
   not all_stop(RD4, ["docker compose run --rm -v /home:/h backend ls"], guard=fg("d4a", [(
       '"-e --env --entrypoint -w --workdir -u --user --name -l --label -p --publish"',
       '"-e --env --entrypoint -w --workdir -u --user --name -l --label -p --publish -v"')])))
ck("FG TC-D4(2): サービス名の後ろまで読むと不合格",
   not all_pass(RD4, ["docker compose run --rm backend ls -v /home"], guard=fg("d4b", [(
       'stop_at_pos=sub in ("exec", "run")', "stop_at_pos=False")])))
ck("FG TC-D5: cp の判定を外すと不合格",
   not all_stop(R, D5_STOP[:1], guard=fg("d5", [('            if a != "-" and not _is_container_ref(a):', "            if False:")])))
ck("FG TC-D7: compose でない docker に当てないと不合格",
   not all_stop(R, D7_STOP[:1], guard=fg("d7", [("_DOCKER_ALLOW = {", '_DOCKER_ALLOW = {"run": _i710_spec("--rm", "-v"),')])))
ck("FG TC-D8: include の判定を外すと不合格",
   not d8(fg("d8", [('if not isinstance(cfg, dict) or "include" in cfg:', "if not isinstance(cfg, dict):")])))
ck("FG TC-D9: ホストを開くオプションの判定を外すと不合格",
   not all_stop(R, D9_STOP[:1], guard=fg("d9", [('"--publish-all --quiet-pull --remove-orphans --build --no-build"',
                                                 '"--publish-all --quiet-pull --remove-orphans --build --no-build --privileged"')])))
ck("FG TC-D6: 前置きの判定を外すと不合格",
   not d6(fg("d6", [("                if assigns:\n", "                if False:\n")])))
ck("FG TC-D10: 作業フォルダの判定を外すと不合格",
   not d10(fg("d10", [("if _path_key(cwd) != _path_key(root):", "if False:")])))
ck("FG TC-G1: 起動のオプションの判定を外すと不合格",
   not all_stop(R, g1_stop(R)[:1], guard=fg("g1", [('        return [f"git の起動のオプション',
                                                     '        i += 2\n        continue\n        return [f"git の起動のオプション')])))
ck("FG TC-G2: -C の行き先の判定を外すと不合格",
   not all_stop(R, g2_stop(R)[:1], guard=fg("g2", [("if not _i600_under(where, project):", "if False:")])))
ck("FG TC-G3: config を何でも通すと不合格",
   not all_stop(R, G3_STOP[:1], guard=fg("g3", [('    return None if len(pos) == 1 else "git config の書き込み',
                                                 '    return None\n    return None if len(pos) == 1 else "git config の書き込み')])))
ck("FG TC-G4: 参照の書き換えの判定を外すと不合格",
   not all_stop(R, G4_STOP[:1], guard=fg("g4", [("_GIT_ALLOW = {", '_GIT_ALLOW = {"update-ref": _i710_spec("-d"),')])))
ck("FG TC-G6: 最初のコマンドだけを見ると不合格",
   not g6(fg("g6", [("for toks, op in _segments_ops(body):", "for toks, op in _segments_ops(body)[:1]:")])))
ck("FG TC-G6: ヒアドキュメントの本文を外さないと不合格",
   not heredoc(fg("hd", [("    body = _i600_heredocs_cut(cmd)\n", "    body = cmd\n")])))
ck("FG F1: remote の先頭だけを見ると不合格",
   not all_stop(R, F1_STOP[:1], guard=fg("f1", [('    return None if ok else f"git remote',
                                                '    return None\n    return None if ok else f"git remote')])))
ck("FG F2: push を見ないと不合格",
   not all_stop(R, F2_STOP[1:], guard=fg("f2", [('    if ctx["sub"] == "push":\n', "    if False:\n")])))
ck("FG F3: 短いオプションのまとめを読まないと不合格",
   not all_stop(R, F3_STOP[:2], guard=fg("f3", [("            while j < len(a):\n", "            while False:\n")])))
ck("FG F4: --config を見ないと不合格",
   not all_stop(R, F4_STOP[:1], guard=fg("f4", [('        if rest[k] not in ("--version", "-v", "--help"):',
                                                '        if rest[k] == "--config":\n            k += 2\n            continue\n        if rest[k] not in ("--version", "-v", "--help"):')])))
ck("FG F5: 入れ子のリポジトリを見ないと不合格",
   not nested(fg("f5", [('    if not os.path.isdir(where):\n',
                         '    return None\n    if not os.path.isdir(where):\n')])))
# I710: 外と中の読み分け（F28・TC-G9・F23・F25・F17・gh）の FG は判定ごと消えた。区間の読み方は i710_cases.py の FG が受け持つ
ck("FG TC-G6: 前置きの代入を見ないと不合格",
   not g6(fg("g6env", [("                if assigns:\n", "                if False:\n")])))
ck("FG F11a: 無い行き先を見ないと不合格",
   not bare(fg("f11a", [('    if not os.path.isdir(where):\n        return "git の場所',
                         '    if not os.path.isdir(where):\n        return None\n        return "git の場所')])))
ck("FG F11b: bare の形を見ないと不合格",
   not bare(fg("f11b", [('        if os.path.isfile(os.path.join(d, "HEAD")) and (',
                                '        if False and os.path.isfile(os.path.join(d, "HEAD")) and (')])))
ck("FG TC-G7: 置き場所の判定を常に無しにすると不合格",
   not g7(fg("g7", [("    under = _WT_UNDER_RE.match(cwd)\n", "    return None\n    under = _WT_UNDER_RE.match(cwd)\n")])))

print(f"pass={sum(results)} fail={len(results) - sum(results)}")
sys.exit(0 if all(results) else 1)
