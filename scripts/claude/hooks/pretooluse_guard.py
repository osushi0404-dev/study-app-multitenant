#!/usr/bin/env python3
import ast
import fnmatch
import functools
import json
import os
import posixpath
import re
import resource
import shlex
import subprocess
import stat
import sys
import textwrap
import time

_INPUT = {}   # I200: 見張りが失敗したとき（_fail_safe）に、Bash のコマンドを語の判定にかけるため取っておく
# I599: `bash scripts/claude/<一覧の名前> …` を付け替えた起動役の形（python3 .claude/hooks/unreviewed.py run …）。
# None なら付け替えない。_ask()・_pass() はこれがあれば updatedInput を付けて返す
_REWRITE = None


def _load():
    global _INPUT
    try:
        _INPUT = json.load(sys.stdin)
        return _INPUT
    except Exception as e:
        print(f"[guard] invalid hook input: {e}", file=sys.stderr)
        return {}

def _block(msg: str, raw: str):
    print(f"[guard] {msg}\ncommand: {raw}", file=sys.stderr)
    sys.exit(2)

def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip())

# --- git checkout/restore on a file with uncommitted worktree changes 防止 ---
# トークナイズは shlex.split()（クォート対応）で行う。素朴な str.split() だと
# `git checkout -- "my file.py"` のような空白パスを取りこぼし黙って素通し（データ消失）する。
_SHELL_OPS = ("&&", "||", "|", ";")

def _segments_ops(cmd: str) -> list:
    """_segments と同じ区切り方で、(トークン列, その後ろの演算子) の列を返す（最後は ""）。
    リダイレクトの一部（`2>&1`・`&>`・`>&2`）は区切りとして数えない（_segments と同じ扱い）。"""
    try:
        # 改行は引用符の外のものだけを区切りにする（コミットメッセージの中の改行で区切らない）
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|\n")
        lex.whitespace_split = True
        lex.commenters = ""
        lex.whitespace = " \t\r"
        toks = list(lex)
    except ValueError:
        toks = cmd.split()
    out, seg, glue = [], [], False
    for t in toks:
        if seg and t in ("|", "&") and seg[-1].endswith((">", "<")):
            seg[-1] += t
            glue = t == "&"
            continue
        if glue:
            seg[-1] += t
            glue = False
            continue
        if t and set(t) <= set(";&|\n"):
            # 改行だけ・`;` を含む区切りは `;`、それ以外（&&・||・|・&）はそのまま
            out.append((seg, t if t in _SHELL_OPS and t != ";" else (";" if set(t) <= set(";\n") else t)))
            seg = []
        else:
            seg.append(t)
    out.append((seg, ""))
    return [(sg, op) for sg, op in out if sg]

def _segments(cmd: str) -> list:
    """コマンドをクォート対応で分割し、shell 演算子区切りごとのトークン列リストを返す。
    クォート不整合（実シェルでもエラー）の場合は素朴分割にフォールバック。
    語にくっついた演算子（`git checkout feat; git log -- x`）も区切る（I174: 区切らないと後ろの `-- x` を
    checkout の対象と誤読する）。"""
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|")
        lex.whitespace_split = True
        lex.commenters = ""
        toks = list(lex)
    except ValueError:
        toks = cmd.split()
    segs, seg, glue = [], [], False
    for t in toks:
        # リダイレクトの一部（`>|`・`2>&1`・`>&2`）は区切りではないので、直前の語に戻す
        if seg and t in ("|", "&") and seg[-1].endswith((">", "<")):
            seg[-1] += t
            glue = t == "&"
            continue
        if glue:
            seg[-1] += t
            glue = False
            continue
        if t in _SHELL_OPS or (t and set(t) <= set(";&|")):
            if seg:
                segs.append(seg)
                seg = []
        else:
            seg.append(t)
    if seg:
        segs.append(seg)
    return segs

# --- 見張りが判定のために実行する git（I174 security-review の Blocker） ---
# git は設定（core.fsmonitor・フィルタ等）や、実行した場所のリポジトリの .git/config でコマンドを実行する。
# 見張りが人の承認より前にコマンドを実行しないよう、git を実行してよい場所を「このリポジトリとその worktree」
# に一致で限り、判定対象のコマンドの -c・環境変数は渡さない。git の探索（近い .git）も使わず、git-dir を明示する。
_GIT_SAFE_OPTS = ("-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-c", "submodule.recurse=false")

def _clean_git_env() -> dict:
    """見張りの環境から GIT_ で始まる変数を除いたもの（紛れ込んだ GIT_DIR・GIT_CONFIG_* 等の影響を受けない）。"""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

@functools.lru_cache(maxsize=1)
def _trusted_repos() -> tuple:
    """信頼する (最上位, git-dir) の組。プロジェクト（Claude Code が渡す CLAUDE_PROJECT_DIR。無ければ見張りの
    作業ディレクトリ）の `git worktree list` から得る。Bash の作業ディレクトリが入れ子のリポジトリに移っていても、
    そこを信頼しないため（作業ディレクトリは入れ子の判定〔_nested_git〕で外れる）。"""
    env = _clean_git_env()
    anchor = os.environ.get("CLAUDE_PROJECT_DIR") or None
    try:
        out = subprocess.run(["git", *_GIT_SAFE_OPTS, "worktree", "list", "--porcelain"],
                             capture_output=True, text=True, env=env, cwd=anchor).stdout
        res = []
        for line in out.splitlines():
            if not line.startswith("worktree "):
                continue
            root = os.path.realpath(line[len("worktree "):])
            gd = subprocess.run(["git", "-C", root, *_GIT_SAFE_OPTS, "rev-parse", "--absolute-git-dir"],
                                capture_output=True, text=True, env=env).stdout.strip()
            if gd:
                res.append((root, os.path.realpath(gd)))
        return tuple(res)
    except Exception:
        return ()

def _under(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip("/") + "/")

def _nested_git(cur: str, root: str) -> bool:
    """cur から root（含まない）までのあいだに別の .git（入れ子のリポジトリ）があるなら True。"""
    p = cur
    while _under(p, root) and p != root:
        if os.path.lexists(os.path.join(p, ".git")):
            return True
        p = os.path.dirname(p)
    return False

def _git_resolve(loc, need_worktree: bool = True):
    """判定する場所を、信頼する (作業ディレクトリ, 最上位, git-dir) に解決する。信頼しない場所は None。
    --git-dir・--work-tree・GIT_DIR・GIT_WORK_TREE は信頼する値と一致するときだけ受け入れる（リポジトリの中に
    作った偽の git-dir は一致しない）。指定が無ければ、信頼する最上位の配下で入れ子のリポジトリの外のときだけ。"""
    cwd, opts, env = loc or (None, [], {})
    # cd の先は bash（cd -L・既定）と同じく、文字の上で `..` を畳んでからシンボリックリンクを解決する
    # （`cd link/..` は元の場所に戻る）。-C は git が chdir するので、そのまま realpath で解決する
    cur = os.path.realpath(os.path.normpath(os.path.join(os.getcwd(), cwd))) if cwd else os.getcwd()
    gd = wt = None
    i = 0
    while i < len(opts):
        o = opts[i]
        v = opts[i + 1] if i + 1 < len(opts) else ""
        if o == "-C":
            cur = os.path.realpath(os.path.join(cur, v))
        elif o == "--git-dir":
            gd = os.path.realpath(os.path.join(cur, v))
        elif o == "--work-tree":
            wt = os.path.realpath(os.path.join(cur, v))
        elif o.startswith("--git-dir="):
            gd = os.path.realpath(os.path.join(cur, o.split("=", 1)[1]))
        elif o.startswith("--work-tree="):
            wt = os.path.realpath(os.path.join(cur, o.split("=", 1)[1]))
        i += 2 if o in ("-C", "--git-dir", "--work-tree", "-c") else 1
    if gd is None and env.get("GIT_DIR"):
        gd = os.path.realpath(os.path.join(cur, env["GIT_DIR"]))
    if gd is not None and os.path.isfile(gd):
        # worktree の .git は「gitdir: <置き場所>」を書いたファイル（読むだけで実行はしない）
        try:
            with open(gd, encoding="utf-8") as f:
                line = f.readline().strip()
            if line.startswith("gitdir:"):
                gd = os.path.realpath(os.path.join(os.path.dirname(gd), line[len("gitdir:"):].strip()))
        except OSError:
            return None
    if wt is None and env.get("GIT_WORK_TREE"):
        wt = os.path.realpath(os.path.join(cur, env["GIT_WORK_TREE"]))
    for root, rgd in _trusted_repos():
        if wt is not None and wt != root:
            continue
        if gd is not None:
            # --git-dir だけで --work-tree が無いとき、本物の git は作業ディレクトリを作業ツリーとして扱う。
            # ファイルの変更を調べるとき（need_worktree）、作業ディレクトリがその git-dir の最上位と一致しなければ
            # 調べる場所がずれるので信頼しない。今のブランチ（HEAD）は git-dir だけで決まるので問わない
            if gd == rgd and (wt is not None or cur == root or not need_worktree):
                return (cur, root, rgd)
            continue
        if _under(cur, root) and not _nested_git(cur, root):
            return (cur, root, rgd)
    return None

def _git_loc_trusted(loc, need_worktree: bool = True) -> bool:
    return _git_resolve(loc, need_worktree) is not None

def _git_run(loc, args, need_worktree: bool = True):
    """git を判定対象のコマンドと同じ場所で、信頼する git-dir と最上位を明示して実行する（コマンドの -c・環境変数は
    渡さない）。loc は _git_loc の結果（None は見張りの作業ディレクトリ）。信頼しない場所・失敗は None。"""
    r = _git_resolve(loc, need_worktree)
    if r is None:
        return None
    cur, root, gd = r
    try:
        p = subprocess.run(["git", f"--git-dir={gd}", f"--work-tree={root}", *_GIT_SAFE_OPTS] + args,
                           capture_output=True, text=True, cwd=cur, env=_clean_git_env())
        return p.stdout if p.returncode == 0 else None
    except Exception:
        return None

def _worktree_dirty(path: str, loc=None, staged: bool = False) -> bool:
    """<path>（'.' 可）にワークツリー変更があれば True。untracked('??')は除外。
    staged=True（コミットから戻す形）はステージ済みの変更も数える（I174）。
    git 不在/失敗は False（fail-open＝既存方針と同じ）。"""
    # サブモジュール（索引に入った入れ子のリポジトリ）の中には入らない。中の設定の clean フィルタが判定中に動くうえ、
    # checkout / restore はサブモジュールの中身を戻さない（code-review 20261021_1509 第 2 周）
    out = _git_run(loc, ["status", "--porcelain", "--no-renames", "--untracked-files=no", "--ignore-submodules=all",
                         "--", path])
    if out is None:
        return False
    for line in out.splitlines():
        if len(line) >= 2 and line[:2] != "??" and (line[1] != " " or (staged and line[0] != " ")):
            return True
    return False

def _revert_targets(sub: str, args: list) -> list:
    """checkout/restore のうちワークツリーを破壊し得る pathspec を返す。破壊しない形は []。"""
    if sub == "checkout" and any(a in ("-b", "-B", "--orphan") or _has_short([a], "b") or _has_short([a], "B")
                                 for a in args):
        return []  # ブランチ作成（`-qb` のようにまとめて書いた形も）
    if sub == "restore":
        has_staged = ("--staged" in args) or ("-S" in args)
        has_worktree = ("--worktree" in args) or ("-W" in args)
        if has_staged and not has_worktree:
            return []  # index のみ・ワークツリー非破壊
    cand = args[args.index("--") + 1:] if "--" in args else args
    return [a for a in cand if not a.startswith("-")]

def _revert_from_commit(sub: str, args: list) -> bool:
    """コミットから戻す形（ステージ済みの変更も消える）なら True。
    `git checkout <コミット> -- <file>`・`git restore -s/--source …`・`git restore -S -W …`。"""
    if sub == "checkout":
        if "--" in args:
            return any(not a.startswith("-") for a in args[:args.index("--")])
        # `git checkout HEAD <path>`（-- なし）も、位置引数が 2 つ以上なら先頭はコミット（I174）
        return len([a for a in args if not a.startswith("-")]) >= 2
    has_staged = ("--staged" in args) or ("-S" in args) or any(
        a.startswith("-") and not a.startswith("--") and "S" in a for a in args)
    return has_staged or any(a in ("-s", "--source") or a.startswith("--source=") for a in args)

_DYN_MARKS = ("$", "`", "__SUBST_")
_BRACE_RE = re.compile(r"\{[^{}]*(,|\.\.)[^{}]*\}")

_CHDIR_OPT = {"env": re.compile(r"-[A-Za-z0-9]*C|--chdir"), "sudo": re.compile(r"-[A-Za-z]*D|--chdir")}
_ENV_VALUE = ("-u", "--unset", "-C", "--chdir", "-S", "--split-string")
_GIT_LOC_ASSIGN = re.compile(r"GIT_(DIR|WORK_TREE)=")

def _other_chdir(segs) -> bool:
    """cd 以外で場所を変える書き方があれば True: 前置きの `env -C`／`--chdir`・`sudo -D`／`--chdir`（値をくっつけた
    `-Cwt`・まとめた `-vC` も）と、GIT_DIR / GIT_WORK_TREE の代入（前置き・export 等・前に別の代入があっても）。
    区切りごとの語で見るので、引用符の中の文字（コミットメッセージ・検索語）には当たらない。前置き（timeout 60・
    nice -n 5 など）の外し方は、中のコマンドを読む `_wrap_skip` と同じものを使う（読み方を二重にしない）。"""
    for toks, _ in segs:
        toks = list(toks)
        while toks:
            if toks[0] in ("export", "declare", "typeset", "readonly", "local"):
                if any(_GIT_LOC_ASSIGN.match(t) for t in toks[1:]):
                    return True
                break
            if _ENV_ASSIGN_RE.match(toks[0]):
                if _GIT_LOC_ASSIGN.match(toks[0]):
                    return True
                toks = toks[1:]
                continue
            head, rest = toks[0], toks[1:]
            if head == "env":
                j = _skip_opts(rest, _ENV_VALUE)
                inner = rest[j:]
            else:
                inner = _wrap_skip(head, rest)
                if inner is None:
                    break
            opts = rest[:len(rest) - len(inner)]
            if head in _CHDIR_OPT and any(_CHDIR_OPT[head].match(t) for t in opts):
                return True
            toks = inner
    return False

def _loc_ambiguous(text: str, cmds=None) -> bool:
    """git を実行する場所が 1 つに決まらないなら True（I174 0-15。決まらないときは確認。ただし呼び出し側は、書かれた
    とおりに cd が成功した「いちばんありそうな場所」で当たれば止める＝停止を確認に格下げしない）。
    「1 つに決まる」と言い切れる形だけを許可リストで決める（決まらない書き方の列挙は終わらないため）。
    一意: cd / pushd / popd が無い。または、最後の cd までの区切りが `&&`／`;`（引用符の外の改行）だけで、区切りの
    単純コマンドが読み解いた列に順に対応し（対応しない分は置換・ヒアドキュメントの中で、外の場所を変えない）、cd は
    すべて `cd [--] <文字どおりの実在する場所>` で、`cd X && …`（成功したときだけ後ろが動く）か最後の cd であり、
    CDPATH・`set -P`／physical を使っていないとき。"""
    cmds = _parse(text) if cmds is None else cmds
    segs = _segments_ops(text)
    # cd 以外で場所を変える書き方（env -C・sudo -D・GIT_DIR / GIT_WORK_TREE の代入）は場所を読まないので一意でない
    if _other_chdir(segs):
        return True
    if not any(c["toks"] and c["toks"][0] in ("cd", "pushd", "popd") for c in cmds):
        return False
    if os.environ.get("CDPATH") or re.search(r"\bCDPATH\b|\bset\s+(-\w*P|-o\s+physical)", text):
        return True
    # 最後の cd までの区切りが `&&`／`;`（改行）だけ。最後の cd より後ろの `||`・`|`（`git push || true`・
    # `git push 2>&1 | tail`）は git を実行する場所に関係しない
    cd_idx = [i for i, (sg, _) in enumerate(segs) if _strip_env(sg)[:1] in (["cd"], ["pushd"], ["popd"])]
    if not cd_idx:
        return True
    first_cd, last_cd = cd_idx[0], cd_idx[-1]
    # 最初の cd より前は `&&`／`;` だけ（`A || cd X`・`A | cd X` は cd が条件付き・サブシェル）。後ろの cd も直前は
    # `&&`／`;` だけ（`cd a && ls | cd b && git …` の cd b はサブシェル）
    if any(op not in ("&&", ";") for _, op in segs[:first_cd]) or any(segs[i - 1][1] not in ("&&", ";") for i in cd_idx[1:]):
        return True
    # 飛ばされうる cd（同じつながり〔`;`・`&` で切る〕の中で、前に cd 以外のコマンドか `||` がある: `A && cd x`・
    # `A || cd x`）があり、最初の cd より後ろに `;`・`||`・`&` があってその後ろにさらに git があると、cd が飛ばされた
    # まま、その git が別の場所で動きうる（`A && cd x && ls; cd .. && git …`）。行頭の cd（`cd <repo> && git commit …
    # | grep …; git push`）は飛ばされない（実在する場所への cd の失敗＝権限・同じ行での削除は残余リスク）
    is_git = [_git_find(_strip_env(sg)) is not None for sg, _ in segs]
    skippable, cond = False, False
    for i, (sg, op) in enumerate(segs):
        if i in cd_idx and cond:
            skippable = True
        if i not in cd_idx or op == "||":
            cond = True
        if op in (";", "&", ""):
            cond = False
    if skippable and any(segs[i][1] in (";", "||", "&") and any(is_git[i + 1:]) for i in range(first_cd, len(segs))):
        return True
    # 区切りごとの単純コマンドを、読み解いた列の先頭から順に突き合わせる。読み解いた列の残り（後ろ）は置換・
    # ヒアドキュメントの中（`$(cat <<'EOF' … EOF)` 等。_parse は外側の後ろに並べる）で、その中の cd は外の場所を
    # 変えない。突き合わない（入れ子のシェル・制御構文・`{ }`・関数定義）なら一意でない
    if len(cmds) < len(segs):
        return True
    pairs = list(zip([sg for sg, _ in segs], [op for _, op in segs], cmds))
    if any(c["ctr"] or c["toks"][:1] != _strip_env(sg)[:1] for sg, _, c in pairs):
        return True
    base, prev = None, ";"
    for seg, op, c in pairs:
        t = c["toks"]
        if not t:
            return True
        if t[0] in ("pushd", "popd"):
            return True
        if t[0] == "cd":
            arg = t[1:]
            if arg[:1] == ["--"]:
                arg = arg[1:]
            if len(arg) != 1 or arg[0].startswith(("-", "~")) or any(m in arg[0] for m in _DYN_MARKS):
                return True
            # `cd X; …` は cd が失敗しても（同じ行で先に消した・権限が無い）後ろが元の場所で動く。`A && cd X; …` は
            # A が失敗すると cd されない。一意なのは `cd X && …`（成功したときだけ後ろが動く）と最後の cd だけ
            if op == ";":
                return True
            # `cd X | …`・`cd X |& …`・`cd X || …`・`cd X & …` の cd は別のシェル（または失敗したときだけ後ろが動く）で、
            # 元の場所を変えない。場所が変わるのは `&&` の前と、行の最後の cd だけ（code-review 20261021_1559 第 3 周）
            if op not in ("&&", ""):
                return True
            base = _join_dir(base, arg[0])
            if not os.path.isdir(base):
                return True
        prev = op
    return False

def _git_revert_check(cmd: str, opaque: bool = False, ambiguous: bool = False):
    """複合コマンドを分割し、未コミットの変更を消しうる git の操作（checkout/restore のファイル指定・git rm -f・
    checkout-index -f・read-tree -u --reset・mv -f）を判定する。
    ("block", パス): 文字どおりの対象に変更がある（停止）。("ask", 理由): 場所が 1 つに決まらない（ambiguous）、
    または対象が読めず（`$(…)`・変数・xargs／find〔opaque〕・中かっこ・--pathspec-from-file）その場所に変更がある（確認）。
    I174 0-15: 場所や対象を推測して通す・止めるをしない。"""
    cd_dir = None
    for toks in _segments(cmd):
        d = _cd_target(toks)
        if d is not None:
            cd_dir = _join_dir(cd_dir, d)
            continue
        g = _git_find(toks)
        if not g:
            continue
        gi, si = g
        sub, args = toks[si], toks[si + 1:]
        loc = _git_loc(toks, gi, si, cd_dir)
        pos = [a for a in args if not a.startswith("-")]
        unreadable = opaque
        if sub in ("checkout", "restore"):
            staged = _revert_from_commit(sub, args)
            targets = _revert_targets(sub, args)
            unreadable = unreadable or any(a.startswith("--pathspec-from-file") for a in args)
        elif sub == "rm" and _has_short(args, "f", "--force") and "--cached" not in args:
            staged, targets = True, pos
        elif sub == "checkout-index" and _has_short(args, "f", "--force"):
            staged, targets = False, [":/"] if _has_short(args, "a", "--all") else pos
        elif sub == "read-tree" and _has_short(args, "u") and "--reset" in args:
            staged, targets = True, [":/"]                       # -m は変更を残す（消えるのは --reset）
        elif sub == "mv" and _has_short(args, "f", "--force") and len(pos) >= 2:
            dst = pos[-1]
            base = os.path.join(loc[0] or ".", dst)
            # 移動先がディレクトリなら、その中の同じ名前のファイルが上書きされる
            staged, targets = True, [os.path.join(dst, os.path.basename(x)) for x in pos[:-1]] \
                if os.path.isdir(base) else [dst]
        else:
            continue
        if not targets and not unreadable:
            continue
        # 場所が 1 つに決まらない・読めない・信頼しない場所（このリポジトリと worktree の外・入れ子のリポジトリ・
        # 偽の git-dir）では git を実行せず確認（security-review の Blocker）
        if _git_loc_dynamic(loc) or not _git_loc_trusted(loc):
            return ("ask", f"git {sub} を実行する場所が 1 つに決まらない（-C・cd 等の先が読めない・信頼しない場所）")
        if ambiguous:
            # 場所が 1 つに決まらなくても、書かれたとおりに cd が成功した場所（いちばんありそうな場所）で当たれば止める
            # （停止を確認に格下げしない）。当たらなければ、場所を推測で通さず確認
            if not unreadable and not any(m in t for t in targets for m in _DYN_MARKS) and \
                    not any(_BRACE_RE.search(t) for t in targets):
                hit = next((t for t in targets if _worktree_dirty(t, loc, staged)), None)
                if hit:
                    return ("block", hit)
            return ("ask", f"git {sub} を実行する場所が 1 つに決まらない（cd の範囲・戻り先・失敗しうる cd）")
        # 中かっこ（sub/{b,c}.py）は bash が展開するので、文字どおりの名前では調べられない
        unreadable = unreadable or any(m in t for t in targets for m in _DYN_MARKS) or \
            any(_BRACE_RE.search(t) for t in targets)
        if unreadable:
            if _worktree_dirty(":/", loc, staged):
                return ("ask", f"git {sub} で戻す対象が読めない（コマンド・変数・xargs 等で渡している）うえ、変更のあるファイルがある")
            continue
        for t in targets:
            if _worktree_dirty(t, loc, staged):
                return ("block", t)
    return None

def _git_revert_target_on_dirty(cmd: str, opaque: bool = False, ambiguous: bool = False):
    """_git_revert_check のうち停止するもの（文字どおりの対象に変更がある）の対象のパスを返す。無ければ None。"""
    r = _git_revert_check(cmd, opaque, ambiguous)
    return r[1] if r and r[0] == "block" else None

# --- git の場所と push の宛先の読み方（force・削除・push の設定の判定で使う。保護ブランチへの push は I430 から GitHub が止める） ---
PROTECTED_BRANCHES = ("develop", "main")

# I174: git の前に書く、実行場所・設定を変えるオプション（値を 1 つ取る）
_GIT_GLOBAL_VALUE = ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env")

def _git_find(toks):
    """単純コマンドの git の位置とサブコマンドの位置 (gi, si) を返す。git でなければ None。
    git は絶対パス・git.exe（WSL）でも同じ（basename で判定）。前置きの環境変数（GIT_DIR=…）は飛ばす。"""
    gi = 0
    while gi < len(toks) and _ENV_ASSIGN_RE.match(toks[gi]):
        gi += 1
    if gi >= len(toks) or os.path.basename(toks[gi]) not in ("git", "git.exe"):
        return None
    si = gi + 1 + _skip_opts(toks[gi + 1:], _GIT_GLOBAL_VALUE)
    return (gi, si) if si < len(toks) else None

def _git_loc(toks, gi, si, cd_dir, genv=None):
    """git の実行場所 (cwd, 前置きオプション, 環境変数) を返す（_git_run に渡す）。
    genv は読み解きの途中で外した前置きの GIT_DIR= / GIT_WORK_TREE=（入れ子の外側の分を含む）。"""
    opts, i = [], gi + 1
    while i < si:
        t = toks[i]
        if t in ("-C", "--git-dir", "--work-tree", "-c") and i + 1 < si:
            opts += [t, toks[i + 1]]
            i += 2
            continue
        if t.startswith(("--git-dir=", "--work-tree=")):
            opts.append(t)
        i += 1
    env = dict(genv or {})
    env.update(a.split("=", 1) for a in toks[:gi] if a.split("=", 1)[0] in ("GIT_DIR", "GIT_WORK_TREE"))
    return cd_dir, opts, env

def _git_loc_dynamic(loc) -> bool:
    """実行場所に変数・置換が入っていて、どこで動くか確かめられないなら True。"""
    cwd, opts, env = loc
    return any(ch in v for v in [cwd or ""] + opts + list(env.values()) for ch in ("$", "`", "__SUBST_"))

def _cd_target(toks):
    """cd / pushd なら移動先（オプション・-- を除く。引数なしは ~）を返す。それ以外は None。"""
    if not toks or toks[0] not in ("cd", "pushd"):
        return None
    pos = toks[1 + _skip_opts(toks[1:], ()):]
    return os.path.expanduser(pos[0] if pos else "~")

def _join_dir(base, d):
    return os.path.join(base, d) if base else d

def _norm_push_dest(token: str):
    """push 宛先トークン（remote.*.push の値）を正規化して宛先ブランチ名を返す（判定不能は None）。
    'src:dst' なら dst 採用 → force-shorthand '+'（先頭/dst 側いずれも）除去 →
    'refs/heads/' 接頭辞除去 → glob（refs/heads/*）は保護ブランチに一致すればその名前。"""
    t = token
    if ":" in t:
        t = t.split(":", 1)[1]          # 'src:dst' の dst を採用
    t = t.lstrip("+")                    # force-shorthand '+'（先頭 / dst 側）を除去
    if t.startswith("refs/heads/"):
        t = t[len("refs/heads/"):]
    if any(ch in t for ch in "*?["):
        return next((b for b in PROTECTED_BRANCHES if fnmatch.fnmatchcase(b, t)), None)
    return t or None

# I174: 値を取る push のオプション（値を remote と読み違えないため）
_PUSH_VALUE_OPTS = ("-o", "--push-option", "--receive-pack", "--exec", "--repo")

def _git_push_parts(toks):
    """単純コマンドが git push なら (git の位置, push の位置) を返す。非該当は None。
    git は絶対パス・git.exe（WSL）でも同じ（basename で判定）。"""
    gi = next((i for i, t in enumerate(toks) if os.path.basename(t) in ("git", "git.exe")), None)
    if gi is None or "push" not in toks[gi + 1:]:
        return None
    return gi, toks.index("push", gi + 1)

def _push_positionals(after):
    """push 以降の位置引数（[0]=remote、以降=refspec）。値を取るオプションの値は除く。"""
    out, skip = [], False
    for a in after:
        if skip:
            skip = False
        elif a in _PUSH_VALUE_OPTS:
            skip = True
        elif not a.startswith("-"):
            out.append(a)
    return out

def _push_deletes(args: list) -> bool:
    """git push がリモートのブランチを消す形（--delete・-d・--prune・<remote> :<ブランチ>）なら True（I182）。"""
    if "--delete" in args or "--prune" in args or _has_short([a for a in args if not a.startswith("--")], "d"):
        return True
    return any(r.lstrip("+").startswith(":") and r.lstrip("+") != ":" for r in _push_positionals(args)[1:])

# --- git commit --no-verify / -n（秘密情報の検査〔pre-commit〕を飛ばす）の判定（I182） ---
_COMMIT_VALUE_SHORT = "mFCct"    # git commit で値を取る短いオプション（-m msg・-F file・-C/-c commit・-t file）
_COMMIT_OPTVAL_SHORT = "Su"      # 値を省略できる短いオプション（-S<keyid>・-u<mode>）: くっつけた分だけが値で、次の語は値にしない
_COMMIT_VALUE_LONG = ("--message", "--file", "--reuse-message", "--reedit-message", "--author", "--date",
                      "--template", "--fixup", "--squash", "--trailer", "--cleanup", "--pathspec-from-file")

def _commit_no_verify(args: list) -> bool:
    """git commit の引数に --no-verify / -n（まとめた短縮形 -an も）があれば True。値（-m の本文など）は見ない。"""
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            return False
        if a == "--no-verify":
            return True
        if a in _COMMIT_VALUE_LONG:
            i += 2
            continue
        step = 1
        if a.startswith("-") and not a.startswith("--") and len(a) > 1:
            for k, ch in enumerate(a[1:], 1):
                if ch == "n":
                    return True
                if ch in _COMMIT_OPTVAL_SHORT:
                    break                # 残りは値（-uno の n は -n ではない）。次の語は 1 語として見る
                if ch in _COMMIT_VALUE_SHORT:
                    # getopt と同じ: 値を取る文字の後ろに文字が残ればそれが値、残らなければ次の語が値
                    step = 1 if k < len(a) - 1 else 2
                    break
        i += step                        # 進めるのはここ 1 か所だけ（-a -n のように分けて書いた形も 1 語ずつ見る）
    return False

# --- git push force フラグ判定（_segments ベース・I083 欠陥2/F1） ---
_FORCE_LONG = ("--force", "--force-with-lease", "--force-if-includes")

def _is_force_flag(tok: str) -> bool:
    """push の force 系フラグなら True。--push-option=force 等の非 force 用法は False。"""
    if tok.startswith("--"):
        return tok.split("=", 1)[0] in _FORCE_LONG
    if tok.startswith("-") and len(tok) > 1:          # 単一ダッシュ短縮クラスタ（-f/-uf/-fu）
        # 単一ダッシュで 'f' を含む全クラスタを force として扱う（git push の短縮フラグで 'f' は -f のみ）。
        # 注: '-rf' 等の非実在フラグも True になるが、push セグメント内で '-rf' は無効構文＝実害なし。
        return "f" in tok[1:]
    return False

def _push_has_force(cmd: str) -> bool:
    """push を含むセグメントの push 以降トークンに force 系フラグがあれば True。
    複合コマンド・短縮結合形に頑健（_segments でセグメント分割）。宛先によらず force は止める
    （I430: 保護ブランチへの push の判定は消し、GitHub のブランチ保護に任せた）。"""
    for toks in _segments(cmd):
        parts = _git_push_parts(toks)
        if parts:
            after = toks[parts[1] + 1:]
            if any(_is_force_flag(t) for t in after):
                return True
            # 宛先の前の + も force（git push origin +feature/x・+HEAD:x）。[0] は remote
            if any(rs.startswith("+") or ":+" in rs for rs in _push_positionals(after)[1:]):
                return True
    return False

# 入れ子のシェルとして読むコマンド（sh -c など）
_WRAP_SHELLS = ("sh", "bash", "dash", "zsh")

# --- ワークツリーの境界（Edit／Write の別ワークツリーへの書き込みの停止・I095） ---
def _worktree_roots():
    """全 worktree ルート（realpath 正規化）のリストを返す。git 失敗/非ゼロは None（fail-safe 対象）。"""
    try:
        r = subprocess.run(
            ["git", "worktree", "list", "--porcelain"],
            capture_output=True, text=True
        )
        if r.returncode != 0:
            return None
        roots = []
        for line in r.stdout.splitlines():
            if line.startswith("worktree "):
                roots.append(os.path.realpath(line[len("worktree "):].strip()))
        return roots
    except Exception:
        return None

def _current_worktree_root():
    """現 worktree ルート（realpath 正規化）。失敗は None。"""
    try:
        r = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True, text=True
        )
        return os.path.realpath(r.stdout.strip()) if r.returncode == 0 else None
    except Exception:
        return None

def _path_key(p: str) -> str:
    """パス比較用のキー。/mnt/<ドライブ>/ 配下（drvfs）は大文字小文字を区別しないため小文字にそろえる（I179）。"""
    return p.lower() if re.match(r"^/mnt/[A-Za-z]/", p) else p

def _owning_root(ap, roots):
    """ap を含むワークツリー root のうち最も内側（最長一致）を返す。どれにも含まれなければ None。
    入れ子ワークツリー（<primary>/.claude/worktrees/<name>）では、親 root より入れ子 root が優先される（I179）。"""
    best = None
    k = _path_key(ap)
    for root in roots:
        rk = _path_key(root)
        if k == rk or k.startswith(rk + os.sep):
            if best is None or len(root) > len(best):
                best = root
    return best

def _cross_worktree(path):
    """path を所有する（最も内側の）worktree が現 worktree 以外なら True / 現 worktree 所有か
    どの worktree 配下でもなければ False / 境界を確定できなければ None（fail-safe 対象）。
    境界一致は realpath＋末尾 os.sep 接頭辞で行い、兄弟ディレクトリ名の部分一致（<root>-foo）を誤判定しない。"""
    if not path or not isinstance(path, str):
        return None
    roots = _worktree_roots()
    cur = _current_worktree_root()
    if roots is None or cur is None:
        return None
    ap = os.path.realpath(os.path.abspath(path))
    owner = _owning_root(ap, roots)
    return owner is not None and _path_key(owner) != _path_key(cur)

def _edit_path(data: dict) -> str:
    """書込ツールの対象パス（Edit/Write/MultiEdit=file_path, NotebookEdit=notebook_path）。"""
    ti = data.get("tool_input") or {}
    p = ti.get("file_path") or ti.get("notebook_path") or ""
    return p if isinstance(p, str) else ""


_COPY_CMDS = ("cp", "mv", "install", "ln", "rsync")


def _write_targets(toks: list) -> list:
    """リダイレクト以外でファイルに書き込むコマンドの書き先（同じコマンドの中で書くファイルの記録・コンテナの /tmp/ 以外の判定で
    共通。I430: Bash の別ワークツリーへの書き込みはサンドボックスが止めるので、見張りの停止には使わない）。tee・sed -i（-e／-f で式を渡すときは位置引数がすべてファイル）・cp／mv／install／ln／
    rsync の書き先（最後の位置引数か -t／--target-directory。-vt/x のようなまとめ書きも）と mv の移動元。install -d は作るだけ。
    `--opt=/絶対パス` の値は、コンテナの判定だけが _OPT_PATH_RE で足す（停止の範囲は広げない・_container_risky）。"""
    if not toks:
        return []
    head, args = os.path.basename(toks[0]), toks[1:]
    if head == "tee":
        return [a for a in args if not a.startswith("-")]
    if head == "sed":                          # 値を取る文字の表で読む（-e's/print/…' の i を -i と読まない・I463 F4）
        opts, pos = _getopt("sed", args)
        names = {n for n, _v in opts}
        if not names & {"-i", "--in-place"}:
            return []
        return pos if names & {"-e", "-f", "--expression", "--file"} else pos[1:]   # -e／-f があれば位置引数はすべてファイル
    if head not in _COPY_CMDS:
        return []
    if head == "rsync":                        # rsync の -t は時刻を保つ。値を取る文字は表に入れない（I463）
        pos = [a for a in args if not a.startswith("-")]
        return pos[-1:] if len(pos) >= 2 else []
    opts, pos = _getopt(head, args)            # -vt/x・-S .bak を表で読む（I463 F18・I444 F7）
    if head == "install" and {n for n, _v in opts} & {"-d", "--directory"}:
        return []                              # install -d は作るだけ
    tdir = [v for n, v in opts if n in ("-t", "--target-directory") and v]
    if head == "mv":                           # 移動元も消える（I444）
        return tdir + pos
    return tdir or (pos[-1:] if len(pos) >= 2 else [])


def _block_cross_worktree(kind: str, path: str):
    """別 worktree への書込／判定不能を exit 2 でブロックする（DANGER_OK でも解除しない）。"""
    roots = _worktree_roots()
    cur = _current_worktree_root()
    if not path or roots is None or cur is None:
        reason = "対象パスを取得できない" if not path else "worktree 境界を確定できない"
        print(f"[guard] {reason}ため{kind}をブロックしました（fail-safe）。"
              f"git の状態/入力を確認してください: {path!r}", file=sys.stderr)
        sys.exit(2)
    ap = os.path.realpath(os.path.abspath(path))
    x_root = _owning_root(ap, roots)
    if x_root == cur:
        x_root = None
    where = f"別 worktree（{x_root}）" if x_root else "別 worktree"
    print(f"[guard] {where}への{kind}は禁止です。"
          f"トラック境界を越える変更は worktree.md §9 のファイル経由で引き継いでください"
          f"（ワークツリーの撤去は bash scripts/claude/wt-remove.sh <パス>）: {path}",
          file=sys.stderr)
    sys.exit(2)

def _updated_input() -> dict:
    """I599: 書き換えたコマンドで、元の道具の入力（timeout・description など）を保ったもの。"""
    ti = dict(_INPUT.get("tool_input") or {})
    ti["command"] = _REWRITE
    return ti

def _ask(reason: str):
    """PreToolUse の permissionDecision=ask を返す（プロンプト化）。I599: 起動役への付け替えがあれば updatedInput も付ける。"""
    out = {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": reason,
    }
    if _REWRITE:
        out["updatedInput"] = _updated_input()
    print(json.dumps({"hookSpecificOutput": out}))
    sys.exit(0)

def _pass():
    """Bash を通す。I599: 起動役への付け替えがあれば、許可の判定を変えずに updatedInput だけを返す
    （permissionDecision を返さない。plan_I599.md 調査結果 7 のスパイク C）。"""
    if _REWRITE:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                 "updatedInput": _updated_input()}}))
    sys.exit(0)

# --- I599（第 2 版）: scripts/claude/ のスクリプトは既定でサンドボックスの中。外に出すのは起動役
# （python3 .claude/hooks/unreviewed.py run）だけで、起動役がレビュー前の中身が無いときに一覧のスクリプトを動かす。
# 見張りは、単体の形の `bash scripts/claude/<一覧の名前> …` を起動役の形に付け替え、起動役の形（単体・最上位の cwd）と
# test-session.sh の引数を確かめるだけ（判定の本体は .claude/hooks/unreviewed.py の route） ---
def _route(command: str):
    """(付け替え後のコマンド | None, 承認の理由 | None, 止める理由 | None, 判定にかける同じ意味の形 | None)。"""
    if "scripts/claude/" not in command and "unreviewed.py" not in command:   # 当たらないコマンドは読み込まない
        return None, None, None, None
    root = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_i599_unreviewed", os.path.join(root, ".claude", "hooks", "unreviewed.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod   # dataclass が型の名前を引くのに要る
        spec.loader.exec_module(mod)
        r = mod.route(command, root, _INPUT.get("cwd"))
    except Exception:  # noqa: BLE001 — 読み込めないときは、起動役の形だけ止める（ほかは既定で中なので安全）
        if re.search(r"unreviewed\.py['\"]?\s+['\"]?run\b", command):
            return None, None, "起動役の判定（.claude/hooks/unreviewed.py）を読み込めないので、起動役は流せません（I599）", None
        return None, None, None, None
    return r.new_command, r.ask_reason, r.block_reason, r.analyze_as

# --- I615: 作業ツリーを書き換える git の操作を、サンドボックスの中で動く形で流すのを止める（I586 の事故） ---
# 外に出るのは、1 回の呼び出しの命令がすべて外に出す型（.claude/settings.json の excludedCommands の git・gh・docker・
# docker-compose）に当たるときだけ（公式。docs/runbooks/danger-ops.md「外に出すコマンドの書き方」）。中で動いた git の
# 更新は、中から書けない場所（.claude/settings.json・.claude/hooks など）で途中で止まり、戻すのに人の `!` が要る。
# 単独（git どうしのつなぎを含む）で流せば外で動くので、流す前に止めて案内する。脅威モデルは事故（変数・eval で組み立てた
# git は見ない）。DANGER_OK=1 の前置きは危険操作の承認の流れなので見ない（plan_I615.md R5）。
# ほかの判定がすべて通すとしたコマンドにだけかける（危険操作の停止・確認の判定と理由を先に返し、上書きしない）。git の命令は
# 見張りの読み解き（_analyze の git_update。ヒアドキュメントの本文・引数の文を命令と取り違えない）から受け取る
_GIT_UPDATE_SUBS = frozenset({"am", "apply", "checkout", "cherry-pick", "merge", "pull", "rebase", "reset",
                              "restore", "revert", "stash", "switch"})
_GIT_STASH_READ = ("list", "show")
_INSIDE_OPS = ("|", "&", "|&")
_REDIRECT_RE = re.compile(r"\d*(?:>|<|&>)")


def _git_update_subs(toks: list) -> list:
    """単純コマンド（読み解きで timeout・env などの包みを外したもの）が作業ツリーを書き換える git の命令なら、その名前。"""
    f = _git_find(toks)
    if f is None:
        return []
    sub, args = toks[f[1]], toks[f[1] + 1:]
    if sub not in _GIT_UPDATE_SUBS or (sub == "stash" and args[:1] and args[0] in _GIT_STASH_READ):
        return []
    return [sub]


def _git_update_inside(cmd: str, subs: list):
    """止める理由（I615）。subs（作業ツリーを書き換える git の命令）があり、呼び出しがサンドボックスの中で動く形なら文を返す。"""
    if not subs or re.match(r"\s*DANGER_OK=1[ \t]", cmd):
        return None
    segs = _segments_ops(cmd)
    inside = "$(" in cmd or "`" in cmd or any(op in _INSIDE_OPS for _t, op in segs) or any(
        toks[0] not in ("git", "gh", *_DOCKER_CLIS) or any(_REDIRECT_RE.match(t) for t in toks) for toks, _op in segs)
    if not inside:
        return None
    return (f"作業ツリーを書き換える git の操作（{', '.join(sorted(set(subs)))}）を、ほかのコマンドとのつなぎ・振り向け・"
            "前置きつきで流すと、サンドボックスの中で動いて途中で止まります。git を単体で（git どうしのつなぎは可）"
            "流してください（docs/runbooks/danger-ops.md「外に出すコマンドの書き方」・I615）")

# --- I710: git・docker のコマンドは、すべて許す形の一覧に照らす（I600 のファイルの中身を見る判定は残す） ---
# git・docker・docker-compose はサンドボックスの外で動く（.claude/settings.json の excludedCommands）。I600 の「外で動くかを
# 読み分けて、危ない形を止める」は読み違い（かっこ・コメント・\;・包みの語・cd）で判定が飛んだので、読み分けをやめ、
# 中で動く呼び出しの git・docker も一覧に照らす（普段の形は一覧に入っている・plan_I710.md 調査結果 3）。
# 判定は語が増えても緩くならない（単調）。一覧に無い形・読めない形は止め（fail-closed）、DANGER_OK=1 でも外さない。
# 危険操作・確認の判定が受け持つ形（push --force・reset --hard など）は一覧に入れ、続く判定（_cmd_danger など）に任せる
_I710_DOC = "（docs/runbooks/danger-ops.md「外で動く git・docker・gh の守り」・I710・I712）"
_I600_TAG = "（I600）"   # ファイルの中身を見る判定（I600 から残すもの）の理由に付ける
# git の起動のオプションのうち、設定・リポジトリの場所・動かすプログラムを変えないもの（-C は行き先を別に見る）
_GIT_SAFE_GLOBAL = frozenset({"-p", "-P", "--paginate", "--no-pager", "--no-replace-objects", "--literal-pathspecs",
                              "--glob-pathspecs", "--noglob-pathspecs", "--icase-pathspecs", "--no-optional-locks",
                              "--version", "--help", "-v", "-h", "--no-lazy-fetch", "--no-advice"})
# compose が docker-compose.yml より先に探す・重ねて読むファイル（まだ無いので denyWrite が効かない・plan_I600.md 調査結果 3）
_COMPOSE_ALT_FILES = ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.override.yml",
                      "docker-compose.override.yaml", "compose.override.yml", "compose.override.yaml")
_COMPOSE_ENV_KEY_RE = re.compile(r"^\s*(?:export\s+)?COMPOSE_[A-Za-z0-9_]*\s*=", re.M)
# 4-2b D2: 外で動く git・docker が書いてはいけない、作業ツリーの最上位のファイルと、下を守るフォルダ（小文字で照らす）
_I710_PROTECTED_TOP = frozenset(f.lower() for f in (".pre-commit-config.yaml", "docker-compose.yml", ".env",
                                                    *_COMPOSE_ALT_FILES))
_I710_PROTECTED_DIRS = (".git", ".claude")
_I710_GIT_HEADS = ("git", "git.exe")
_I710_HEADS = (*_I710_GIT_HEADS, "docker", "docker-compose", "gh")   # I712: gh も外で動く（excludedCommands）
# 包みの語（後ろの git・docker は止める。中で動くか外で動くかを読み分けない・F23・F25・F30）
_I710_WRAPPERS = frozenset({"time", "nice", "nohup", "timeout", "env", "command", "builtin", "exec", "stdbuf",
                            "ionice", "sudo", "xargs", "setsid", "watch", "flock", "parallel", "strace", "ltrace",
                            "busybox", "chroot", "unshare", "nsenter", "su", "doas", "runuser", "script", "faketime"})
# 区間の先頭で外すシェルの書き方の語（後ろはコマンド・F22。coproc は I712 F17）
_I710_SHELL_WORDS = frozenset({"(", "{", "!", "if", "then", "elif", "else", "do", "while", "until", "coproc"})
# I712 F15: 命令の位置の代入（NAME=値・NAME+=値）。全体の _ENV_ASSIGN_RE（I174 の読み解きで使う）は変えない
_I710_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\+?=")
_I710_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# 区間が実際より多く分かれる印のうち、引用符で囲んだ区切りの文字だけの語（';'・"&&"・$'|'。_segments_ops が区切りと
# 読む・F35）。引用符の外のバックスラッシュの後ろの区切り（\;）は _i710_split_marks が引用符をたどって見る
_I710_QUOTED_SEP_RE = re.compile(r"(?:^|[\s;&|(])\$?(['\"])[;&|<>()]+\1(?=$|[\s;&|()<>])")
_I710_HEAD_RE = re.compile(r"(?:^|[\s/;&|(){}!`$])(?:git|git\.exe|docker|docker-compose|gh)(?=$|[\s;&|()<>])")
_I710_REDIR_RE = re.compile(r"^(\d*|&)(>>|>\||>&|>|<&|<<<|<>|<)(.*)$", re.S)
_I710_WILD_RE = re.compile(r"[*?\[]")
_I710_NUM_RE = re.compile(r"^-\d+$")


def _i710_split_marks(body: str) -> bool:
    """区間が実際より多く分かれる印があるか（git の引数が見張りから消えうる・F35）: 引用符の外のバックスラッシュの後ろの
    区切りの文字（\\;・\\&・\\| など）と、引用符で囲んだ区切りの文字だけの語。引用符の中の \\|（grep のパターンなど）は
    区間を分けないので数えない。"""
    if _I710_QUOTED_SEP_RE.search(body):
        return True
    i, n, q = 0, len(body), None
    while i < n:
        c = body[i]
        if q == "'":
            q = None if c == "'" else q
        elif q == '"':
            if c == "\\":
                i += 1
            elif c == '"':
                q = None
        elif c == "\\":
            if i + 1 < n and body[i + 1] in ";&|<>()":
                return True
            i += 1
        elif c in "'\"":
            q = c
        i += 1
    return False


_I710_RAW_REDIR_RE = re.compile(r"^(\d*|&)[<>]")
_I710_QUOTE_CHARS_RE = re.compile(r"[\\'\"]")
# 前の区間で設定すると、後ろの git・docker の動きを変える環境変数（F6）
_I710_ENV_NAME_RE = re.compile(r"^(?:GIT_|DOCKER_|COMPOSE_|BUILDKIT_|BUILDX_|SSH_|LD_|XDG_|LESS|HOME$|PATH$|PAGER$|"
                               r"EDITOR$|VISUAL$|CDPATH$|IFS$|BASH_ENV$|ENV$|PROMPT_COMMAND$|GH_|BROWSER$)")
_I710_FUNC_PAREN_RE = re.compile(r"[ \t]*\)")   # f() と f () の ( の後ろ（I712 F12）


def _i710_assign_name(t: str) -> str:
    """代入の語（NAME=値・NAME+=値）の名前。"""
    return t.split("=", 1)[0].rstrip("+")


def _i710_cmd_pos(toks: list):
    """命令の位置（I712 4-1・F15・F16）: 区間の頭の代入（NAME=値・NAME+=値）と振り向けを外し、
    (命令の語の位置, 代入の語, 振り向け〔(r|w, 行き先)〕) を返す。シェルの書き方の語は呼び出し側が先に外す。"""
    k, assigns, reds = 0, [], []
    while k < len(toks):
        m = _I710_REDIR_RE.match(toks[k])
        if m:
            k = _i710_redirect(toks, k, m, reds)
        elif _I710_ASSIGN_RE.match(toks[k]):
            assigns.append(toks[k])
            k += 1
        else:
            break
    return k, assigns, reds


def _i710_strip_shell(toks: list) -> list:
    """区間の頭のかっこ・シェルの書き方の語（F22）と coproc の名前（coproc N { … }・I712 F17）を外した語。"""
    toks = list(toks)
    while toks:
        if toks[0] == "coproc" and len(toks) > 2 and _I710_NAME_RE.match(toks[1]) and toks[2][:1] in ("{", "("):
            toks = toks[2:]
        elif toks[0] in _I710_SHELL_WORDS:
            toks = toks[1:]
        elif toks[0].startswith("(") and len(toks[0]) > 1:
            toks[0] = toks[0].lstrip("(")
        else:
            break
    return toks


_I710_ENV_SETTERS = frozenset({"export", "declare", "typeset", "local", "readonly"})


def _i710_raw_marks(body: str) -> list:
    """引用符をたどってコマンドの元の字を読み、語に分けた後では見分けられない形の理由を返す: 語の途中のリダイレクト
    （HEAD>x・F1）・引用符で包んだリダイレクトの印（"0<"。語に分けた後にリダイレクトと読み違える・F3）・ブレース展開
    （{a,b}・{1..3}。bash が別の語に広げる・F5）・命令の位置の case・function と関数の定義（F7）・引用符・\\ で綴った
    命令の位置の git・docker・gh の名前（F8。$'…' は入口の _join_continuations が "…" に書き換え済み・I712 F13）。振り向けの行き先の語は
    命令の位置を変えない（>/dev/null 'g'it・I712 F16）。"""
    out = set()
    i, n, q = 0, len(body), None
    word, quoted, braces = [], [], []
    head = [True]                                     # 今の語が命令の位置か（区切りの後・代入とシェルの語の後ろ）
    redir = [False]                                   # 次の語が振り向けの行き先か（I712 F16）
    coproc = [False]                                  # 前の命令の位置の語が coproc か（後ろの名前も命令の位置・I712 F17）

    def end_word():
        w = "".join(word)
        m = _I710_RAW_REDIR_RE.match(w)
        if m and quoted[len(m.group(1))]:
            out.add("引用符で包んだリダイレクトの印（語に分けた後に読み違える・F3）")
        if w and redir[0]:
            redir[0] = False                          # 振り向けの行き先（命令の位置を変えない）
        elif w and head[0]:
            if any(quoted) and os.path.basename(w) in _I710_HEADS:
                out.add("引用符・\\ で綴った git・docker・gh の名前（F8・I712 F13）")
            if w in ("case", "function") and not any(quoted):
                out.add(f"シェルの {w}（中のコマンドの先頭を読めない・F7）")
            head[0] = (w in _I710_SHELL_WORDS or w in _I710_WRAPPERS or bool(_I710_ASSIGN_RE.match(w))
                       or coproc[0])
            coproc[0] = w == "coproc"
        word.clear()
        quoted.clear()
        braces.clear()

    while i < n:
        c = body[i]
        if q == "'":
            if c == "'":
                q = None
            else:
                word.append(c)
                quoted.append(True)
        elif q == '"':
            if c == "\\" and i + 1 < n:
                i += 1
                word.append(body[i])
                quoted.append(True)
            elif c == '"':
                q = None
            else:
                word.append(c)
                quoted.append(True)
        elif c == "\\":
            if i + 1 < n:
                i += 1
                word.append(body[i])
                quoted.append(True)
        elif c in "'\"":
            q = c
        elif c == "#" and not word:
            while i < n and body[i] != "\n":
                i += 1
            continue
        elif c.isspace() or c in ";&|()":
            if c == "(" and _I710_FUNC_PAREN_RE.match(body, i + 1):   # f() と f () の両方（I712 F12）
                out.add("関数の定義（中のコマンドの先頭を読めない・F7・F12）")
            end_word()
            if c in ";&|()\n":
                head[0] = True
        elif c in "<>":
            w = "".join(word)
            fd = w.isdigit() and not any(quoted)
            if w and not fd:
                out.add("語の途中のリダイレクト（空白を空けずに書いた > や <・F1）")
            if fd:                                    # 2> の 2 は命令の位置の語でない
                word.clear()
                quoted.clear()
                braces.clear()
            else:
                end_word()
            redir[0] = True
        elif c == "{" and not (i and body[i - 1] == "$"):
            braces.append(False)
            word.append(c)
            quoted.append(False)
        elif braces and (c == "," or (c == "." and body[i + 1:i + 2] == ".")):
            braces[-1] = True
            word.append(c)
            quoted.append(False)
        elif c == "}" and braces:
            if braces.pop():
                out.add("ブレース展開（{a,b}・{1..3}。bash が別の語に広げる・F5）")
            word.append(c)
            quoted.append(False)
        else:
            word.append(c)
            quoted.append(False)
        i += 1
    end_word()
    return sorted(out)


def _i710_env_set(toks: list):
    """区間 toks が、後ろの git・docker の動きを変える環境変数を設定するときの名前（F6）。source・. は何を設定するか
    読めないので、その語を返す。命令の位置は _i710_cmd_pos で読み（頭の振り向け・NAME+=値）、builtin・command の後ろと
    eval の中身（語をつないで読み直す）も見る（I712 F14・F15）。"""
    toks = _i710_strip_shell(toks)
    k, assigns, _reds = _i710_cmd_pos(toks)
    names = [_i710_assign_name(t) for t in assigns]
    toks = toks[k:]
    while toks and toks[0] in ("builtin", "command"):   # 後ろのオプションは包みの語と同じに外す
        toks = _wrap_skip(toks[0], toks[1:])
    k = 0
    head = toks[0] if toks else None
    if head == "eval":
        try:
            inner = shlex.split(" ".join(toks[k + 1:]), comments=True)
        except ValueError:
            return "eval（中身を読めない）"
        found = _i710_env_set(inner) if inner != toks else None
        return found or next((x for x in names if _I710_ENV_NAME_RE.match(x)), None)
    if head in ("source", "."):
        return head
    if head in _I710_ENV_SETTERS:
        names = [_i710_assign_name(t) for t in toks[k + 1:] if not t.startswith("-")]
    elif head is not None:
        return None                                   # 前置きの代入だけの命令（X=1 cmd）は前の区間の設定でない
    return next((x for x in names if _I710_ENV_NAME_RE.match(x)), None)


def _i710_spec(flags: str = "", values: str = "", pos=None, kind: str = "r") -> dict:
    """サブコマンドの許す形。flags は値を取らないオプション、values は値を取るオプション（名前の後ろに = を付けたものは
    `--名前=値`・`-x値` のくっつけた形だけ値を取り、次の語を値にしない。値を取るかが確かでないものはこちらにする〔次の語を
    位置引数として確かめる側＝止める側に倒れる〕）。pos は位置引数を確かめる関数 (pos, after, used, ctx) -> 理由 or None。
    kind は r（読み取り）・w（書き込み）・wp（パスを取る書き込み・4-2b D2 で位置引数のパスを確かめる）・wi（パスを取るが
    インデックスだけを書く add・reset。作業ツリーのファイルは書かないので、守っているパスは止めず、秘密のパス〔D1〕・変数・
    ワイルドカードだけを確かめる）。"""
    vals = values.split()
    return {"flags": frozenset(flags.split()), "req": frozenset(v for v in vals if not v.endswith("=")),
            "opt": frozenset(v[:-1] for v in vals if v.endswith("=")), "pos": pos, "kind": kind}


# --- ファイルの中身を見る判定（I600 から残す。理由には _I600_TAG を付ける） ---
def _i600_cwd() -> str:
    return os.path.realpath(_INPUT.get("cwd") or os.getcwd())


@functools.lru_cache(maxsize=None)   # 1 回の起動の中で同じ場所を何度もたどらない（ファイルは判定の間に変わらない）
def _i600_root(cwd: str):
    """作業フォルダから上へたどり、最初に .git（フォルダかファイル）がある場所。無ければ None。"""
    d = cwd
    while True:
        if os.path.lexists(os.path.join(d, ".git")):
            return d
        # git と同じく、その場所そのものがリポジトリ（bare: HEAD・objects/・refs/、ワークツリーの管理フォルダ:
        # HEAD・commondir）の形も最上位とみなす（F11・F21）
        if os.path.isfile(os.path.join(d, "HEAD")) and (
                os.path.isfile(os.path.join(d, "commondir"))
                or (os.path.isdir(os.path.join(d, "objects")) and os.path.isdir(os.path.join(d, "refs")))):
            return d
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up


_WT_RE = re.compile(r"^(?P<p>/.+)/\.claude/worktrees/(?P<name>[^/]+)$")
_WT_UNDER_RE = re.compile(r"^(?P<w>/.+/\.claude/worktrees/[^/]+)(?:/|$)")
_I600_TMP_ROOTS = ("/tmp",)   # ホストのパスとして許す一時フォルダ（$TMPDIR は別に足す）


def _i600_project(root: str) -> str:
    """プロジェクトの最上位（primary）。ワークツリー（<primary>/.claude/worktrees/<名前>）なら <primary>。"""
    m = _WT_RE.match(root)
    return m.group("p") if m else root


def _i600_under(path: str, base: str) -> bool:
    k, b = _path_key(path), _path_key(base)
    return k == b or k.startswith(b.rstrip("/") + "/")


def _i600_read(path: str):
    return _read_limited(path, _MAX_SCRIPT_BYTES)


def _git_layout_stop(cwd: str, root):
    """ワークツリーの .git の行き先・管理フォルダの commondir・gitdir が信頼の基準（primary の .git フォルダ）と違えば理由。"""
    under = _WT_UNDER_RE.match(cwd)
    if under and (root is None or _path_key(root) != _path_key(under.group("w"))):
        return "ワークツリーの .git が無い・読めない（上の primary の設定で動く）"
    if root is None:
        return None                                   # リポジトリの外（git は失敗する）
    dot = os.path.join(root, ".git")
    m = _WT_RE.match(root)
    if os.path.isdir(dot) and not os.path.islink(dot):
        return "ワークツリーの .git がフォルダになっている（中の設定・フックが外で動く）" if m else None
    if not m or os.path.islink(dot):
        return "ワークツリーの置き場所（<primary>/.claude/worktrees/<名前>）でない・.git がリンク"
    common = os.path.join(m.group("p"), ".git")
    text = _i600_read(dot)
    mm = re.fullmatch(r"gitdir: (?P<g>[^\n]+)\n?", text or "")
    if not mm or not os.path.isdir(common):
        return "ワークツリーの .git の中身が gitdir: の 1 行でない・primary の .git フォルダが無い"
    admin = mm.group("g")
    if not os.path.isabs(admin):                      # 相対の gitdir: はワークツリーの最上位から解く（F9）
        admin = os.path.join(root, admin)
    name = os.path.basename(os.path.normpath(admin))
    if (not name or name in (".", "..")
            or _path_key(os.path.realpath(admin)) != _path_key(os.path.realpath(os.path.join(common, "worktrees", name)))):
        return "ワークツリーの .git が primary の .git/worktrees/ の外を指している"
    cd = _i600_read(os.path.join(admin, "commondir"))
    gd = _i600_read(os.path.join(admin, "gitdir"))
    if (cd or "").strip() != "../..":
        return "ワークツリーの管理フォルダの commondir が ../.. でない"
    gdp = (gd or "").strip()
    if gdp and not os.path.isabs(gdp):
        gdp = os.path.join(admin, gdp)
    if gd is None or _path_key(os.path.realpath(gdp)) != _path_key(os.path.realpath(dot)):
        return "ワークツリーの管理フォルダの gitdir がこのワークツリーを指していない"
    return None


def _git_repo_stop(where: str, project: str):
    """git が実際に使うリポジトリ（where から上へ探した最上位）が、プロジェクトの primary か、その
    .claude/worktrees/<名前> のワークツリー（置き場所の確かめを当てる）でなければ理由（F5: 入れ子のリポジトリの
    .git/config は中から書けて外で効く）。where が無いときは、同じコマンドの前の区間で作れるので止める（F11）。"""
    if not os.path.isdir(where):
        return "git の場所（-C の行き先・作業フォルダ）が今は無い（同じコマンドで作るリポジトリの設定を確かめられない）"
    root = _i600_root(where)
    why = _git_layout_stop(where, root)
    if why or root is None:
        return why
    if _path_key(_i600_project(root)) != _path_key(project):
        return "git が使うリポジトリが、プロジェクトの primary・そのワークツリーでない（入れ子のリポジトリの設定が外で動く）"
    return None


def _i600_tmp_roots() -> list:
    return [*_I600_TMP_ROOTS] + ([os.path.realpath(os.environ["TMPDIR"])] if os.environ.get("TMPDIR") else [])


def _i600_outside(p: str, cwd: str, root: str) -> bool:
    """ホストのパスが作業ツリーの最上位と一時フォルダ（/tmp・$TMPDIR）の外か。確かめられない値も外とみなす。"""
    if not p or "~" in p or "$" in p or "`" in p:
        return True
    ap = os.path.realpath(os.path.join(cwd, p))
    return not any(_i600_under(ap, a) for a in [root, *_i600_tmp_roots()] if a)


def _compose_extends_file(text: str) -> bool:
    """compose の設定に、別のファイルを読む include（最上位）・extends の file があるか。YAML として読めない・
    PyYAML が無い・形が思ったものでないときも True（止める側）。"""
    try:
        import yaml
        cfg = yaml.load(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))  # noqa: S506 — 安全な読み方だけ
    except Exception:  # noqa: BLE001 — 読めなければ止める
        return True
    if not isinstance(cfg, dict) or "include" in cfg:
        return True
    services = cfg.get("services") or {}
    if not isinstance(services, dict):
        return True
    for svc in services.values():
        ext = svc.get("extends") if isinstance(svc, dict) else None
        if ext is None:
            continue
        if not isinstance(ext, (dict, str)) or (isinstance(ext, dict) and "file" in ext):
            return True
    return False


def _compose_files_stop(env_files: list, cwd: str, root: str) -> list:
    """docker compose が読む設定ファイル・.env の確かめ（作業フォルダ・最上位の別のファイル・include・COMPOSE_）。"""
    out = []
    if _path_key(cwd) != _path_key(root):
        out.append("作業フォルダが作業ツリーの最上位でない（compose は下のフォルダの設定ファイルを先に読む）")
    try:
        names = set(os.listdir(root))
    except OSError:
        names = set(_COMPOSE_ALT_FILES)                # 一覧を読めなければ止める側
    for f in _COMPOSE_ALT_FILES:
        if f in names:
            out.append(f"最上位に {f} がある（docker-compose.yml の代わり・重ねて読まれる）")
    # 無いときは見ない（compose は上のフォルダの設定を探す。上はサンドボックスから書けない）
    main_path = os.path.join(root, "docker-compose.yml")
    main_yml = _i600_read(main_path)
    if os.path.lexists(main_path) and (main_yml is None or _compose_extends_file(main_yml)):
        out.append("docker-compose.yml が読めない・別のファイルを読む include・extends の file がある")
    for ef in env_files or [".env"]:
        p = os.path.join(cwd, ef)
        if env_files and _i600_outside(ef, cwd, root):
            out.append(f"--env-file が作業ツリーと一時フォルダの外（{ef}）")
            continue
        text = _i600_read(p)
        if text is None:
            if env_files:
                out.append(f"--env-file のファイルを読めない（{ef}）")
            continue
        if _COMPOSE_ENV_KEY_RE.search(text):
            out.append(f"{'--env-file のファイル' if env_files else '最上位の .env'}に COMPOSE_ で始まる変数がある"
                       f"（compose の設定の場所・名前を変える）: {ef}")
    return [r + _I600_TAG for r in out]


def _i600_heredocs_cut(cmd: str) -> str:
    """ヒアドキュメントの本文を外したコマンド（本文はコマンドでない。読み方は _cut_heredocs と同じ）。"""
    return re.sub(r"__HEREDOC_\d+__", " ", _cut_heredocs(cmd))


# --- パスの確かめ（4-2・4-2b D1〜D3） ---
def _i710_expand(p: str, base: str):
    """パスの語を base から解いた実際のパス。先頭の $TMPDIR・${TMPDIR} だけは環境の値に置き換え、ほかの変数・~・
    バッククォートを含むものは行き先を決められないので None。"""
    tmp = os.environ.get("TMPDIR")
    for pre in ("${TMPDIR}", "$TMPDIR"):
        if tmp and p.startswith(pre) and (len(p) == len(pre) or p[len(pre)] == "/"):
            p = tmp + p[len(pre):]
            break
    if not p or "$" in p or "`" in p or p.startswith("~"):
        return None
    return os.path.realpath(os.path.join(base, p))


def _i710_protected(ap: str, root: str) -> bool:
    """4-2b D2: 実際のパス ap が、作業ツリー root の守っているファイル・フォルダ（の下）か。秘密のパスも含める。"""
    if not _i600_under(ap, root):
        return _secret_path(ap)
    rel = ap[len(root.rstrip("/")) + 1:] if _path_key(ap) != _path_key(root) else ""
    low = rel.lower()
    return bool(rel) and (low in _I710_PROTECTED_TOP or low.split("/", 1)[0] in _I710_PROTECTED_DIRS
                          or _secret_path(rel))


def _i710_path_bad(p: str, where: str, root: str, whole: bool = False, index_only: bool = False):
    """4-2b D2: パスを取る書き込みの命令の位置引数 p の理由（無ければ None）。whole は作業ツリーの最上位そのもの
    （と上）を指す形も止める（パスを取る書き込みの全部・F4）。index_only（add・reset）は守っているパスの代わりに秘密のパスだけを止める（D1）。"""
    if "$" in p or "`" in p or p.startswith(("~", ":")):
        return f"パス {p} の行き先を決められない（変数・~・:(…) の指定・4-2b D2）"
    m = _I710_WILD_RE.search(p)
    if m:
        prefix = p[:m.start()]
        d = os.path.realpath(os.path.join(where, prefix.rsplit("/", 1)[0] or "/")) if "/" in prefix else root
        if (not _i600_under(d, root) or _path_key(d) == _path_key(root) or _i710_protected(d, root)):
            return f"ワイルドカードのパス {p}（作業ツリーの最上位・守っているフォルダで広がりうる・4-2b D2）"
        return None
    ap = os.path.realpath(os.path.join(where, p))
    if index_only:
        return f"秘密のファイル {p}（4-2b D1）" if (_secret_path(p) or _secret_path(ap)) else None
    if _i710_protected(ap, root):
        return f"守っているパス {p}（4-2b D2）"
    if whole and _i600_under(root, ap):
        return f"作業ツリーの最上位を含むパス {p}"
    return None


def _i710_out_bad(v: str, base: str, root: str, read: bool = False):
    """4-2 の書き出す先・4-2b D3 の振り向けの行き先・cp のホスト側の理由（read=True は読み込みの元・D1）。
    作業ツリー root の最上位か一時フォルダの中で、守っているパス（読み込みは秘密のパス）でないものだけ通す。"""
    if v in ("/dev/null", "-", "/dev/stdout", "/dev/stderr", "/dev/stdin"):
        return None
    if _I710_WILD_RE.search(v):
        return f"{v} にワイルドカード（bash がほかのパスに広げる）"
    ap = _i710_expand(v, base)
    if ap is None:
        return f"{v} の行き先を決められない（変数・~）"
    if not (_i600_under(ap, root) or any(_i600_under(ap, t) for t in _i600_tmp_roots())):
        return f"{v} が作業ツリーと一時フォルダの外"
    if read:
        return f"{v} は秘密のファイル（4-2b D1）" if (_secret_path(ap) or _secret_path(v)) else None
    if _i600_under(ap, root) and _i710_protected(ap, root):
        return f"{v} は守っているパス（4-2b D3）"
    return None


def _i710_redirect(args: list, k: int, m, reds: list) -> int:
    """args[k] の振り向け（m は _I710_REDIR_RE の当たり）を reds に足し、次の位置を返す。fd への振り向け
    （2>&1・>&2）・ヒア文字列（<<<）は行き先に数えない。"""
    op, rest = m.group(2), m.group(3)
    if not rest:
        k += 1
        rest = args[k] if k < len(args) else ""
    if op == "<<<" or (op in (">&", "<&") and (rest.isdigit() or rest == "-")):
        return k + 1
    reds.append(("r" if op in ("<", "<&") else "w", rest))
    return k + 1


def _i710_parse(args: list, spec: dict, reds: list, stop_at_pos: bool = False):
    """オプションを一覧に照らす。(理由, 位置引数〔-- より前〕, 値〔(名前, 値)〕, -- の後ろ, 残り, 使った名前) を返す。
    長い形は完全一致（略した書き方は止まる・F31）。短い形はまとめた形・くっつけた値・数の形（-3）を読む。次の語を値に
    取るとき、その語が - で始まれば（オプションと読み違えうる）止める。stop_at_pos は最初の位置引数で読み終え、そこから
    後ろを残りとして返す（compose run・exec のサービス名の後ろはコンテナの中のコマンド）。振り向けは reds に足す。"""
    flags, req, opt = spec["flags"], spec["req"], spec["opt"]
    pos, vals, used, k = [], [], set(), 0

    def take(name, k):
        if k + 1 >= len(args):
            return None, k + 1                        # 最後の語（値を省いた形）。git・docker が受け持つ
        nv = args[k + 1]
        if nv.startswith("-") and nv != "-":
            return f"{name} の値 {nv} が - で始まる（--名前=値 の形で書く）", k
        vals.append((name, nv))
        return None, k + 2

    while k < len(args):
        a = args[k]
        m = _I710_REDIR_RE.match(a)
        if m:
            k = _i710_redirect(args, k, m, reds)
            continue
        if a == "--":
            after, k = [], k + 1
            while k < len(args):
                m = _I710_REDIR_RE.match(args[k])
                if m:
                    k = _i710_redirect(args, k, m, reds)
                else:
                    after.append(args[k])
                    k += 1
            return None, pos, vals, after, [], used
        if a.startswith("--"):
            name, eq, v = a.partition("=")
            used.add(name)
            if name in req:
                if eq:
                    vals.append((name, v))
                    k += 1
                    continue
                why, k = take(name, k)
                if why:
                    return why, pos, vals, [], [], used
                continue
            if name in opt:
                if eq:
                    vals.append((name, v))
                k += 1
                continue
            if not eq and name in flags:
                k += 1
                continue
            return f"オプション {name}（一覧に無い）", pos, vals, [], [], used
        if a.startswith("-") and a != "-":
            if a in flags or _I710_NUM_RE.match(a):
                used.add(a)
                k += 1
                continue
            j, nk = 1, k + 1
            while j < len(a):
                ch = "-" + a[j]
                used.add(ch)
                if ch in req or ch in opt:
                    rest = a[j + 1:]
                    if rest:
                        vals.append((ch, rest))
                    elif ch in req:
                        why, nk = take(ch, k)
                        if why:
                            return why, pos, vals, [], [], used
                    break
                if ch in flags:
                    j += 1
                    continue
                if j > 1 and a[j:].isdigit():          # -M50・-C3 のような、前の文字に付いた数
                    break
                return f"オプション {a}（一覧に無い）", pos, vals, [], [], used
            k = nk
            continue
        if stop_at_pos:
            return None, pos, vals, [], args[k:], used
        pos.append(a)
        k += 1
    return None, pos, vals, [], [], used


def _i710_pos_common(pos: list) -> list:
    """全サブコマンド共通の位置引数（-- より前）の規則: 変数（$・バッククォート）は中身がオプションになりうるので止め、
    ワイルドカードの語は最初の文字が * ? [ のとき（広げた結果が - で始まりうる）だけ止める（R6）。"""
    out = []
    for p in pos:
        if "$" in p or "`" in p:
            out.append(f"位置引数に変数（{p}。値はそのまま書く・パスは -- の後ろに書く）")
        elif p[:1] in ("*", "?", "["):
            out.append(f"位置引数が {p[:1]} で始まるワイルドカード（{p}）")
    return out


def _i710_reds_bad(reds: list, cwd: str, sess_root: str) -> list:
    """4-2b D1・D3: 振り向けの行き先（書く）・元（読む）の理由。"""
    out = []
    for d, tgt in reds:
        why = _i710_out_bad(tgt, cwd, sess_root, read=(d == "r"))
        if why:
            out.append("振り向けの" + ("元 " if d == "r" else "行き先 ") + why)
    return out


# --- git の位置引数の確かめ（4-2） ---
def _git_pos_remote(pos, after, used, ctx):
    """fetch・pull・push・ls-remote: 最初の位置引数は origin だけ（URL・パス・ext::・ほかの名前は止める・V8）。
    fetch・pull の 2 つ目以降に : があれば止める（取り込みの書き先・F12）。push の送り先は refs/heads/ だけ（F12）。
    -- の後ろもリモート名・refspec として同じに確かめる（F2）。"""
    pos = list(pos) + list(after)
    if pos and pos[0] != "origin":
        return f"リモート {pos[0]}（origin だけ）"
    if ctx["sub"] in ("fetch", "pull") and any(":" in p for p in pos[1:]):
        return "取り込みの書き先（<元>:<先>）"
    if ctx["sub"] == "push":
        for p in pos[1:]:
            dst = p.split(":", 1)[1] if ":" in p else ""
            if dst.startswith(("remotes/", "origin/")) or (dst.startswith("refs/") and not dst.startswith("refs/heads/")):
                return f"送り先 {dst}（refs/heads/ だけ）"
    return None


def _git_pos_config(pos, after, used, ctx):
    """config は読み取りの形だけ（get <名前>・list・--get 系と位置引数 1〜2 個・--list と 0 個・モードなしの 1 個）。"""
    if after:
        return "git config の -- の後ろ"
    if pos[:1] == ["get"]:
        return None if len(pos) == 2 else "git config get の形"
    if pos[:1] == ["list"]:
        return None if len(pos) == 1 else "git config list の形"
    if used & {"--get", "--get-all", "--get-regexp", "--get-urlmatch"}:
        return None if 1 <= len(pos) <= 2 else "git config --get の位置引数の数"
    if used & {"--list", "-l"}:
        return None if not pos else "git config --list の位置引数"
    return None if len(pos) == 1 else "git config の書き込み（値を書く形）"


def _git_pos_remote_cmd(pos, after, used, ctx):
    ok = (not pos and not after) or (pos[:1] == ["show"] and len(pos) <= 2 and pos[1:] in ([], ["origin"])) \
        or pos == ["get-url", "origin"]
    return None if ok else f"git remote {' '.join(pos[:1])}（-v・show・get-url origin だけ）"


_GIT_BRANCH_WRITE = frozenset({"-d", "-D", "--delete", "-m", "-M", "--move", "-c", "-C", "--copy", "-f", "--force"})


def _git_pos_branch(pos, after, used, ctx):
    if used & {"-r", "--remotes", "-a", "--all"} and used & _GIT_BRANCH_WRITE:
        return "git branch -r の消す・名前を変える・強制（追跡の参照の書き換え）"
    return None


def _git_pos_symref(pos, after, used, ctx):
    return None if len(pos) <= 1 and not after else "git symbolic-ref の書き込み"


def _git_pos_worktree(pos, after, used, ctx):
    return None if pos == ["list"] and not after else f"git worktree {' '.join(pos[:1])}（list だけ）"


def _git_pos_stash(pos, after, used, ctx):
    if pos[:1] and pos[0] not in ("list", "show", "push", "apply", "drop", "pop"):
        return f"git stash {pos[0]}（list・show・push・apply・drop・pop だけ）"
    if not pos or pos[0] == "push":                   # push のパス（-- の後ろを含む・4-2b D2）
        for p in pos[1:] + after:
            why = _i710_path_bad(p, ctx["where"], ctx["root"])
            if why:
                return why
    return None


def _git_pos_tag(pos, after, used, ctx):
    return None if not (pos or after) or used & {"-l", "--list"} else "git tag の作る・消す（一覧だけ）"


def _git_pos_reflog(pos, after, used, ctx):
    return f"git reflog {pos[0]}（書き換え）" if pos[:1] and pos[0] in ("expire", "delete", "drop") else None


def _git_pos_outside(pos, after, used, ctx):
    """diff・grep: 作業ツリーの外のパス（git diff は 2 つのパスの片方が外なら外のファイルを読む）と秘密のパスは止める（D1）。"""
    for p in pos + after:
        if _secret_path(p) or (ctx["sub"] == "diff" and not _i600_under(os.path.realpath(os.path.join(ctx["where"], p)),
                                                                          ctx["root"])):
            return f"git {ctx['sub']} が作業ツリーの外・秘密のファイルを読む（{p}・4-2b D1）"
    return None


# 差分の出し方のオプション（diff・show・log・diff-tree で共通）。値を取るかが確かでないものは = の形だけにする
_GIT_DIFF_FLAGS = (
    "-p --patch -s --no-patch --raw --stat --numstat --shortstat --summary --name-only --name-status --compact-summary "
    "--dirstat --check --exit-code --quiet -w --ignore-all-space -b --ignore-space-change --ignore-space-at-eol "
    "--ignore-cr-at-eol --ignore-blank-lines -R --no-renames --find-renames --find-copies --full-index --binary "
    "--no-color --color --word-diff --color-words --patience --histogram --minimal --no-ext-diff --no-textconv -a --text "
    "--full-diff --cc -m -c --no-prefix --function-context -W --no-indent-heuristic --indent-heuristic -z --relative "
    "--no-relative --merge-base --combined-all-paths")
_GIT_DIFF_VALUES = (
    "--output --diff-filter -U --unified -G -S --word-diff-regex --src-prefix --dst-prefix --stat= --relative= "
    "--word-diff= --color-moved= --color= --dirstat= -M= -C= --find-renames= --find-copies= --abbrev= --diff-merges= "
    "--submodule= --ignore-submodules= --stat-width= --stat-count= --stat-name-width= --line-prefix")
_GIT_LOG_FLAGS = _GIT_DIFF_FLAGS + (
    " --oneline --all --first-parent --merges --no-merges --graph --decorate --no-decorate --reverse --follow "
    "--abbrev-commit --no-abbrev-commit --date-order --topo-order --author-date-order --left-right --cherry-pick "
    "--cherry-mark --cherry --boundary --source --full-history --simplify-by-decoration --walk-reflogs -g --no-walk "
    "--regexp-ignore-case -i --all-match --invert-grep -E -F --fixed-strings --extended-regexp --basic-regexp -P "
    "--perl-regexp --branches --remotes --tags --ancestry-path --left-only --right-only --parents --children --not "
    "--log-size --show-pulls --use-mailmap --no-use-mailmap --no-notes --no-min-parents --no-max-parents "
    "--relative-date --exclude-first-parent-only")
_GIT_LOG_VALUES = _GIT_DIFF_VALUES + (
    " --grep --since --until --after --before --date --author --committer -n --max-count --skip -L --exclude "
    "--format= --pretty= --branches= --remotes= --tags= --glob= --decorate= --min-parents= --max-parents= "
    "--since-as-filter= --encoding= --decorate-refs= --decorate-refs-exclude= --no-walk=")
_GIT_ALLOW = {
    "add": _i710_spec("-u --update -A --all --no-all --ignore-removal --no-ignore-removal -N --intent-to-add -v "
                      "--verbose -n --dry-run --renormalize -p --patch --refresh --ignore-errors --ignore-missing "
                      "--sparse", "--chmod", kind="wi"),
    "archive": _i710_spec("-v --verbose -l --list", "-o --output --format --prefix", kind="w"),
    "blame": _i710_spec("-s -w -e -l -t -n -c -p --porcelain --line-porcelain --show-name --show-number --show-email "
                        "--root --incremental -f -b --minimal --progress --no-progress",
                        "-L --date --since -M= -C= --abbrev="),
    "branch": _i710_spec("-r --remotes -a --all --list -l --show-current -v -vv --verbose -q --quiet -d -D --delete -m "
                         "-M --move -c -C --copy -f --force --no-color --color --ignore-case --omit-empty --no-track "
                         "--track -t --no-column", "--contains --no-contains --merged --no-merged --points-at --format "
                         "--sort --abbrev= --column=", pos=_git_pos_branch, kind="w"),
    "cat-file": _i710_spec("-t -s -p -e --batch-all-objects --unordered --buffer -Z --allow-unknown-type",
                           "--batch= --batch-check= --batch-command="),
    "check-ignore": _i710_spec("-v --verbose -n --non-matching -q --quiet --no-index --stdin -z"),
    "checkout": _i710_spec("--no-track --track -t --detach -q --quiet -f --force --ours --theirs -m --merge "
                           "--progress --no-progress --overlay --no-overlay --guess --no-guess",
                           "-b -B --conflict=", kind="wp"),
    "cherry-pick": _i710_spec("-n --no-commit --no-edit --edit -e --abort --continue --skip --quit -x --ff "
                              "--allow-empty --allow-empty-message --keep-redundant-commits -s --signoff",
                              "-m --mainline", kind="w"),
    "clean": _i710_spec("-f --force -d -x -X -n --dry-run -q --quiet", "-e --exclude", kind="wp"),
    "commit": _i710_spec("-q --quiet --no-edit -e --edit -a --all --amend --allow-empty --allow-empty-message -n "
                         "--no-verify --verify -v --verbose --signoff -s --no-signoff --dry-run --short --porcelain "
                         "--no-status --status --reset-author --only -o --include -i -z --null --no-gpg-sign",
                         "-m --message -F --file --author --date --fixup --squash -C -c --reuse-message "
                         "--reedit-message --cleanup", kind="w"),
    "config": _i710_spec("--get --get-all --get-regexp --get-urlmatch --list -l --show-origin --show-scope --local "
                         "--global --system --worktree --name-only -z --null --includes --no-includes --bool --int "
                         "--path --bool-or-int --expiry-date --all --regexp",
                         "--type --default --url= --value=", pos=_git_pos_config),
    "count-objects": _i710_spec("-v --verbose -H --human-readable"),
    "describe": _i710_spec("--tags --all --always --long --dirty --exact-match --contains --first-parent --broken",
                           "--abbrev= --match --exclude --dirty= --candidates="),
    "diff": _i710_spec(_GIT_DIFF_FLAGS + " --cached --staged", _GIT_DIFF_VALUES, pos=_git_pos_outside),
    "diff-tree": _i710_spec(_GIT_DIFF_FLAGS + " -r -t --root --no-commit-id --stdin -v --always",
                            _GIT_DIFF_VALUES + " --format= --pretty="),
    "fetch": _i710_spec("-q --quiet --dry-run --prune -p --all --tags -t --no-tags -n -v --verbose --unshallow "
                        "--prune-tags -P --force -f --no-write-fetch-head --write-fetch-head --keep -k --append -a "
                        "--atomic --no-recurse-submodules --progress --no-progress --porcelain",
                        "--depth --deepen --shallow-since --shallow-exclude -j= --jobs=", pos=_git_pos_remote, kind="w"),
    "for-each-ref": _i710_spec("-s --shell -p --perl --python --tcl --ignore-case --omit-empty --include-root-refs",
                               "--format --sort --count --points-at --contains --no-contains --merged --no-merged "
                               "--exclude"),
    "grep": _i710_spec("-n --line-number -i --ignore-case -I -w --word-regexp -v --invert-match -l "
                       "--files-with-matches --name-only -L --files-without-match -c --count -E --extended-regexp -G "
                       "--basic-regexp -F --fixed-strings -P --perl-regexp --cached --untracked -h -H --full-name "
                       "--heading --break -o --only-matching -q --quiet --all-match --and --or --not --no-color "
                       "--color -z --null -a --text --column -W --function-context -p --show-function --recursive -r "
                       "--no-recursive --exclude-standard", "-e -A -B -C --context --after-context --before-context "
                       "-m --max-count --max-depth --threads", pos=_git_pos_outside),
    "help": _i710_spec("-a --all -g --guides --no-external-commands --no-aliases"),
    "log": _i710_spec(_GIT_LOG_FLAGS, _GIT_LOG_VALUES),
    "ls-files": _i710_spec("-s --stage --eol --others -o --ignored -i --exclude-standard --directory "
                           "--no-empty-directory -c --cached -d --deleted -m --modified -u --unmerged -k --killed -z "
                           "--full-name --error-unmatch -t -v -f --debug --deduplicate --sparse",
                           "--exclude -x --format --abbrev="),
    "ls-remote": _i710_spec("--heads --branches --tags -h -b -t --refs -q --quiet --exit-code --symref --get-url",
                            "--sort", pos=_git_pos_remote),
    "ls-tree": _i710_spec("--name-only --name-status --object-only -r -d -t -l --long --full-name --full-tree -z",
                          "--format --abbrev="),
    "merge": _i710_spec("--no-edit --edit -e --no-commit --commit --ff-only --ff --no-ff --abort --continue --quit "
                        "--squash --no-squash -q --quiet --stat --no-stat -n -v --verbose --no-verify --verify "
                        "--allow-unrelated-histories --log --no-log --autostash --no-autostash --signoff --no-signoff",
                        "-m --message --log=", kind="w"),
    "merge-base": _i710_spec("--is-ancestor --all -a --octopus --independent --fork-point"),
    "merge-tree": _i710_spec("--write-tree --name-only --messages --no-messages -z --trivial-merge "
                             "--allow-unrelated-histories --quiet", "--merge-base", kind="w"),
    "mv": _i710_spec("-f --force -k -v --verbose -n --dry-run --sparse", kind="wp"),
    "name-rev": _i710_spec("--name-only --tags --always --all --annotate-stdin --undefined --no-undefined",
                           "--refs --exclude"),
    "pull": _i710_spec("--ff-only --no-rebase --rebase --ff --no-ff -q --quiet --no-edit --edit -v --verbose "
                       "--no-commit --commit --autostash --no-autostash --stat --no-stat -n --prune -p --tags --no-tags "
                       "--progress --no-progress", "--rebase= --depth", pos=_git_pos_remote, kind="w"),
    "push": _i710_spec("-u --set-upstream -q --quiet --dry-run -n -f --force --force-if-includes "
                       "--no-force-if-includes -d --delete --no-verify --verify --tags --follow-tags --no-follow-tags "
                       "--porcelain -v --verbose --atomic --no-atomic --prune --all --mirror --progress --no-progress",
                       "--force-with-lease=", pos=_git_pos_remote, kind="w"),
    "rebase": _i710_spec("--abort --continue --skip --quit -q --quiet -v --verbose --autosquash --no-autosquash "
                         "--autostash --no-autostash --no-verify --verify --fork-point --no-fork-point --keep-empty "
                         "--no-keep-empty --root --update-refs --no-update-refs --committer-date-is-author-date "
                         "--ignore-date --reset-author-date --reapply-cherry-picks --no-reapply-cherry-picks "
                         "--keep-base --no-ff -f --force-rebase --stat -n --no-stat --signoff",
                         "--onto --empty=", kind="w"),
    "reflog": _i710_spec("--all --oneline --stat --date-order --relative-date --abbrev-commit",
                         "--date --format= --pretty= -n --max-count", pos=_git_pos_reflog),
    "remote": _i710_spec("-v --verbose -n --push --all", pos=_git_pos_remote_cmd),
    "reset": _i710_spec("--soft --hard --mixed --merge --keep -q --quiet -p --patch -N --intent-to-add --no-refresh "
                        "--refresh", kind="wi"),
    "restore": _i710_spec("--staged -S --worktree -W -q --quiet --ours --theirs -p --patch -m --merge --overlay "
                          "--no-overlay --progress --no-progress", "-s --source --conflict=", kind="wp"),
    "rev-list": _i710_spec("--count --all --first-parent --merges --no-merges --left-right --reverse --objects "
                           "--objects-edge --no-walk --boundary --cherry-pick --cherry-mark --left-only --right-only "
                           "--topo-order --date-order --ancestry-path --branches --tags --remotes --parents --children "
                           "--quiet --header --timestamp --abbrev-commit --oneline",
                           "--since --until -n --max-count --skip --author --grep --format= --max-parents= "
                           "--min-parents= --abbrev="),
    "rev-parse": _i710_spec("--show-toplevel --git-dir --git-common-dir --show-prefix --show-cdup "
                            "--is-inside-work-tree --is-inside-git-dir --is-bare-repository --is-shallow-repository "
                            "--verify -q --quiet --symbolic --symbolic-full-name --absolute-git-dir "
                            "--show-superproject-working-tree --sq-quote --sq --revs-only --no-revs --flags --no-flags "
                            "--all --branches --tags --remotes --local-env-vars --not --shared-index-path "
                            "--show-ref-format --end-of-options",
                            "--short= --abbrev-ref= --git-path --default --prefix --path-format= --since= --until= "
                            "--show-object-format="),
    "revert": _i710_spec("-n --no-commit --no-edit --edit -e --abort --continue --skip --quit -s --signoff",
                         "-m --mainline", kind="w"),
    "rm": _i710_spec("-q --quiet -r --cached -n --dry-run -f --force --ignore-unmatch --sparse", kind="wp"),
    "shortlog": _i710_spec("-s --summary -n --numbered -e --email --all --no-merges --merges",
                           "--since --until --group --format="),
    "show": _i710_spec(_GIT_LOG_FLAGS, _GIT_LOG_VALUES),
    "show-ref": _i710_spec("--heads --branches --tags --verify -q --quiet -s --hash -d --dereference --head --exists",
                           "--hash= --abbrev="),
    "stash": _i710_spec("-u --include-untracked --no-include-untracked -q --quiet -k --keep-index --no-keep-index "
                        "--staged -S -p --patch --stat --name-only --name-status --index --oneline",
                        "-m --message --format= --pretty= --date=", pos=_git_pos_stash, kind="w"),
    "status": _i710_spec("--short -s --porcelain --branch -b --long -v --verbose --show-stash --ahead-behind "
                         "--no-ahead-behind -z --null --no-renames --renames",
                         "--porcelain= --untracked-files= -u= --ignored= --ignore-submodules= --find-renames="),
    "switch": _i710_spec("--detach -q --quiet --no-track --track -t --discard-changes -f --force -m --merge --guess "
                         "--no-guess -d --progress --no-progress", "-c -C --create --force-create --conflict=",
                         kind="w"),
    "symbolic-ref": _i710_spec("--short -q --quiet --no-recurse --recurse", pos=_git_pos_symref),
    "tag": _i710_spec("-l --list --ignore-case -i --no-column", "--sort --contains --no-contains --points-at --merged "
                      "--no-merged --format -n=", pos=_git_pos_tag),
    "version": _i710_spec("--build-options"),
    "worktree": _i710_spec("--porcelain -v --verbose -z", pos=_git_pos_worktree),
}
# 4-2b D4: セッションの作業ツリーでないリポジトリ（primary・ほかのワークツリー）で通す読み取りの命令
_GIT_READ_SUBS = frozenset({"status", "diff", "log", "show", "rev-parse", "ls-files", "ls-tree", "merge-base",
                            "rev-list", "reflog", "cat-file", "blame", "describe", "for-each-ref", "show-ref", "grep",
                            "shortlog", "diff-tree", "name-rev", "check-ignore", "count-objects", "version", "help",
                            "config", "remote", "tag", "symbolic-ref", "worktree"})


def _git_is_read(sub: str, pos: list, used: set, after=()) -> bool:
    if sub in _GIT_READ_SUBS:
        return True
    if sub == "stash":
        return pos[:1] in (["list"], ["show"])
    if sub == "branch":
        return not pos and not after and not used & _GIT_BRANCH_WRITE   # -- の後ろの名前も作る形（F9）
    return False


def _i710_git(t: list, cwd: str, sess_root: str, project: str, repo_done: set) -> list:
    """git の区間（t[0] が git）の理由。"""
    i, where = 1, cwd
    while i < len(t) and t[i].startswith("-"):
        a = t[i]
        if a == "-C" or (a.startswith("-C") and len(a) > 2):
            v = a[2:] if len(a) > 2 else (t[i + 1] if i + 1 < len(t) else "")
            if not v or "~" in v or "$" in v or "`" in v:
                return [f"git -C の行き先を確かめられない（{v or '値なし'}）"]
            where = os.path.realpath(os.path.join(where, v))
            if not _i600_under(where, project):
                return ["git -C がプロジェクトの外を指している（一時のリポジトリの git はスクリプトの中で）"]
            i += 1 if len(a) > 2 else 2
            continue
        if a in _GIT_SAFE_GLOBAL:
            i += 1
            continue
        return [f"git の起動のオプション {a.split('=', 1)[0]}（一覧に無い）"]
    if where not in repo_done:
        repo_done.add(where)
        why = _git_repo_stop(where, project)
        if why:
            return [why + _I600_TAG]
    if i >= len(t):
        return []
    sub = t[i]
    spec = _GIT_ALLOW.get(sub)
    if spec is None:
        return [f"git {sub}（一覧に無いサブコマンド）"]
    reds = []
    why, pos, vals, after, _rest, used = _i710_parse(t[i + 1:], spec, reds)
    if why:
        return [f"git {sub} の{why}"]
    root = _i600_root(where) or where
    ctx = {"sub": sub, "where": where, "root": root}
    out = _i710_pos_common(pos) + _i710_reds_bad(reds, cwd, sess_root)
    if spec["pos"]:
        why = spec["pos"](pos, after, used, ctx)
        if why:
            out.append(why)
    if spec["kind"] in ("wp", "wi"):
        for p in pos + after:
            why = _i710_path_bad(p, where, root, whole=True, index_only=spec["kind"] == "wi")
            if why:
                out.append(f"git {sub} の{why}")
    for name, v in vals:
        if (name == "--output" or (sub == "archive" and name == "-o")):
            why = _i710_out_bad(v, where, sess_root)
            if why:
                out.append(f"git {sub} {name} の行き先 {why}")
        if sub == "commit" and name in ("-F", "--file"):
            why = _i710_out_bad(v, where, sess_root, read=True)
            if why:
                out.append(f"git commit {name} の {why}")
    if _path_key(root) != _path_key(sess_root) and not _git_is_read(sub, pos, used, after):
        out.append(f"セッションの作業ツリーでないリポジトリ（{root}）への git {sub}（読み取りだけ・4-2b D4）")
    return out


# --- docker の一覧（4-3） ---
def _docker_pos_sub(*subs):
    def f(pos, after, used, ctx):
        return None if pos[:1] and pos[0] in subs else f"docker {ctx['sub']} {' '.join(pos[:1])}（{'・'.join(subs)} だけ）"
    return f


_COMPOSE_ALLOW = {
    "exec": _i710_spec("-T --no-TTY -d --detach", "-e --env -u --user -w --workdir --index"),
    "run": _i710_spec("--rm --no-deps -T --no-TTY -d --detach --use-aliases --service-ports -i --interactive -P "
                      "--publish-all --quiet-pull --remove-orphans --build --no-build",
                      "-e --env --entrypoint -w --workdir -u --user --name -l --label -p --publish"),
    "ps": _i710_spec("-a --all -q --quiet --services --no-trunc --orphans --no-orphans", "--format --status --filter"),
    "cp": _i710_spec("-a --archive -L --follow-link", "--index"),
    "up": _i710_spec("-d --detach --wait --build --no-build --renew-anon-volumes -V --no-deps --force-recreate "
                     "--no-recreate --remove-orphans --quiet-pull --no-start --abort-on-container-exit "
                     "--abort-on-container-failure --always-recreate-deps --no-color --no-log-prefix --timestamps",
                     "--wait-timeout --scale -t --timeout --pull --exit-code-from --attach --no-attach"),
    "logs": _i710_spec("--no-log-prefix --timestamps -t --no-color -f --follow", "--since --tail -n --until --index"),
    "port": _i710_spec("", "--index --protocol"),
    "restart": _i710_spec("--no-deps", "-t --timeout"),
    "stop": _i710_spec("", "-t --timeout"),
    "start": _i710_spec("--wait", "--wait-timeout"),
    "build": _i710_spec("--no-cache --pull -q --quiet --with-dependencies", "--progress"),
    "config": _i710_spec("--quiet -q --services --volumes --images --profiles --no-interpolate "
                         "--resolve-image-digests --no-path-resolution --no-normalize --no-consistency", "--format"),
    "version": _i710_spec("--short", "--format"),
    "down": _i710_spec("-v --volumes --remove-orphans", "--rmi -t --timeout"),
    "ls": _i710_spec("-a --all -q --quiet", "--format --filter"),
    "images": _i710_spec("-q --quiet", "--format"),
    "top": _i710_spec(),
    "pause": _i710_spec(),
    "unpause": _i710_spec(),
    "kill": _i710_spec("--remove-orphans", "-s --signal"),
    "rm": _i710_spec("-f --force -s --stop -v --volumes"),
}
# compose でない docker（読み取りと、危険操作の判定が受け持つ形だけ。run・exec・build・cp などは止める・grill-me）
_DOCKER_ALLOW = {
    "ps": _i710_spec("-a --all -q --quiet --no-trunc -s --size -l --latest", "--format -f --filter -n --last"),
    "inspect": _i710_spec("-s --size", "--format -f --type"),
    "images": _i710_spec("-a --all -q --quiet --digests --no-trunc", "--format -f --filter"),
    "version": _i710_spec("", "--format -f"),
    "info": _i710_spec("", "--format -f"),
    "logs": _i710_spec("--timestamps -t -f --follow --details", "--since --tail -n --until"),
    "volume": _i710_spec("-q --quiet -f --force -a --all", "--format --filter",
                         pos=_docker_pos_sub("ls", "inspect", "rm", "prune")),
    "image": _i710_spec("-a --all -q --quiet --no-trunc --digests", "--format -f --filter",
                        pos=_docker_pos_sub("ls", "inspect")),
    "network": _i710_spec("-q --quiet --no-trunc", "--format -f --filter", pos=_docker_pos_sub("ls", "inspect")),
    "system": _i710_spec("-a --all --volumes -f --force -v --verbose", "--format --filter",
                         pos=_docker_pos_sub("df", "prune")),
}
_COMPOSE_PROJECT_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def _i710_compose(rest: list, cwd: str, sess_root: str) -> list:
    """docker compose・docker-compose の区間（rest は compose の後ろの語）の理由。"""
    env_files, k = [], 0
    while k < len(rest) and rest[k].startswith("-"):
        name, eq, v = rest[k].partition("=")
        if name not in ("--env-file", "--profile", "-p", "--project-name"):
            return [f"docker compose の起動のオプション {name}（一覧に無い・人の見ていない設定ファイル・場所を読みうる）"]
        if not eq:
            if k + 1 >= len(rest):
                return [f"docker compose {name} の値が無い"]
            v = rest[k + 1]
        k += 1 if eq else 2
        if name in ("-p", "--project-name") and not _COMPOSE_PROJECT_RE.match(v):
            return [f"docker compose {name} の名前 {v}（小文字・数字・_・- だけ）"]
        if name == "--env-file":
            env_files.append(v)
    out = _compose_files_stop(env_files, cwd, _i600_root(cwd) or cwd)
    if k >= len(rest):
        return out
    sub = rest[k]
    spec = _COMPOSE_ALLOW.get(sub)
    if spec is None:
        return out + [f"docker compose {sub}（一覧に無いサブコマンド）"]
    reds = []
    why, pos, _vals, after, remain, _used = _i710_parse(rest[k + 1:], spec, reds, stop_at_pos=sub in ("exec", "run"))
    if why:
        return out + [f"docker compose {sub} の{why}"]
    if remain:                                        # サービス名と、その後ろのコンテナの中のコマンドの振り向け
        pos = remain[:1]
        j = 1
        while j < len(remain):
            m = _I710_REDIR_RE.match(remain[j])
            j = _i710_redirect(remain, j, m, reds) if m else j + 1
    out += _i710_pos_common(pos) + _i710_reds_bad(reds, cwd, sess_root)
    if sub == "cp":
        for a in pos + after:
            if a != "-" and not _is_container_ref(a):
                why = _i710_out_bad(a, cwd, sess_root)
                if why:
                    out.append(f"docker compose cp のホスト側 {why}")
    return out


def _i710_docker(rest: list, cwd: str, sess_root: str) -> list:
    """docker の区間（rest は docker の後ろの語）の理由。"""
    k, info = 0, None
    while k < len(rest) and rest[k].startswith("-"):
        if rest[k] not in ("--version", "-v", "--help"):
            return [f"docker の起動のオプション {rest[k].split('=', 1)[0]}（一覧に無い・F13）"]
        info = info or rest[k]
        k += 1
    if info:                                          # --version などの後ろは振り向けだけ（位置引数は止める）
        reds = []
        why, pos, _vals, after, _remain, _used = _i710_parse(rest[k:], _i710_spec(), reds)
        if why or pos or after:
            return [f"docker {info} の後ろの語（振り向けだけ）"]
        return _i710_reds_bad(reds, cwd, sess_root)
    if k >= len(rest):
        return []
    if rest[k] == "compose":
        return _i710_compose(rest[k + 1:], cwd, sess_root)
    sub = rest[k]
    spec = _DOCKER_ALLOW.get(sub)
    if spec is None:
        return [f"docker {sub}（一覧に無い。docker を直接使う形は読み取りと危険操作の判定が受け持つ形だけ）"]
    reds = []
    why, pos, _vals, after, _remain, used = _i710_parse(rest[k + 1:], spec, reds)
    if why:
        return [f"docker {sub} の{why}"]
    out = _i710_pos_common(pos) + _i710_reds_bad(reds, cwd, sess_root)
    if spec["pos"]:
        why = spec["pos"](pos, after, used, {"sub": sub})
        if why:
            out.append(why)
    return out


# --- I712: gh の一覧（plan_I712.md 4-2・4-2b） ---
# gh は外で動く（excludedCommands の gh *）。gh は設定の別名（alias set --shell・!）・拡張（extension install）・
# ブラウザの設定（config set browser と --web・browse）で外のコマンドを動かす（plan_I712.md 調査結果 2 で実測）。
# 一覧はサブコマンドごとの使ってよいオプション（gh 2.88.1 の --help と突き合わせた）。外のコマンドを動かす
# （--web・-w・--editor・-e）・作業ツリーを書き換える（--delete-branch・-d）・別のファイルを読む（create の --template・
# --recover）・通信の行き先を変える（--hostname）・中身を出す（api --verbose）オプションは入れない。GitHub の権限で守る
# 操作（pr merge・pr review・api の書き込み）は入れる（設計確認メモ）
_I712_TAG = "（I712）"
_GH_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_GH_JQ_ENV_RE = re.compile(r"\$ENV|\benv\b")     # 4-2b G2: gh の jq は環境変数（入口が渡す GH_TOKEN）を読める
_GH_FMT = " -q --jq --json -t --template"        # 出力の形（view・list の -t は --template）
_GH_BODY = " -b --body -F --body-file"           # 本文（-F は --body-file。値のファイルを確かめる）


def _gh(flags: str = "", values: str = "", pos=None, repo: bool = True) -> dict:
    return _i710_spec(flags + " --help", values + (" -R --repo" if repo else ""), pos=pos)


def _gh_pos_repo(pos, after, used, ctx):
    """repo view の位置引数は OWNER/REPO だけ（ホストの付いた形・URL は止める）。"""
    bad = [p for p in pos + after if not _GH_REPO_RE.match(p)]
    return f"gh repo view の位置引数 {bad[0]}（OWNER/REPO だけ）" if bad else None


def _gh_pos_api(pos, after, used, ctx):
    """api の位置引数（エンドポイント）は 1 個まで・URL（://）は止める（外の行き先への通信・調査結果 4）。"""
    pos = pos + after
    if len(pos) > 1:
        return f"gh api の位置引数が {len(pos)} 個（エンドポイント 1 個だけ）"
    if pos and "://" in pos[0]:
        return f"gh api の URL {pos[0]}（外の行き先への通信。パスか graphql だけ）"
    return None


_GH_ALLOW = {
    "issue": {
        "view": _gh("-c --comments", _GH_FMT),
        "list": _gh("", "--app -a --assignee -A --author -l --label -L --limit --mention -m --milestone -S --search "
                        "-s --state" + _GH_FMT),
        "create": _gh("", "-a --assignee -l --label -m --milestone -p --project -t --title" + _GH_BODY),
        "edit": _gh("--remove-milestone", "--add-assignee --add-label --add-project -m --milestone --remove-assignee "
                                          "--remove-label --remove-project -t --title" + _GH_BODY),
        "comment": _gh("--edit-last --create-if-none", _GH_BODY),
        "close": _gh("", "-c --comment --duplicate-of -r --reason"),
        "reopen": _gh("", "-c --comment"),
        "status": _gh("", _GH_FMT),
    },
    "pr": {
        "view": _gh("-c --comments", _GH_FMT),
        "list": _gh("-d --draft", "--app -a --assignee -A --author -B --base -H --head -l --label -L --limit -S --search "
                                  "-s --state" + _GH_FMT),
        "create": _gh("-d --draft --dry-run -f --fill --fill-first --fill-verbose --no-maintainer-edit",
                      "-a --assignee -B --base -H --head -l --label -m --milestone -p --project -r --reviewer "
                      "-t --title" + _GH_BODY),
        "edit": _gh("--remove-milestone", "--add-assignee --add-label --add-project --add-reviewer -B --base -m "
                                          "--milestone --remove-assignee --remove-label --remove-project "
                                          "--remove-reviewer -t --title" + _GH_BODY),
        "comment": _gh("--edit-last --create-if-none", _GH_BODY),
        "review": _gh("-a --approve -c --comment -r --request-changes", _GH_BODY),
        "ready": _gh("--undo"),
        "checks": _gh("--fail-fast --required --watch", "-i --interval" + _GH_FMT),
        "diff": _gh("--name-only --patch", "--color -e --exclude"),
        "merge": _gh("--admin --auto --disable-auto -m --merge -r --rebase -s --squash",
                     "-A --author-email --match-head-commit -t --subject" + _GH_BODY),
        "close": _gh("", "-c --comment"),
        "reopen": _gh("", "-c --comment"),
        "update-branch": _gh("--rebase"),
        "status": _gh("-c --conflict-status", _GH_FMT),
    },
    "run": {
        "list": _gh("-a --all", "-b --branch -c --commit --created -e --event -L --limit -s --status -u --user "
                                "-w --workflow" + _GH_FMT),
        "view": _gh("--exit-status --log --log-failed -v --verbose", "-a --attempt -j --job" + _GH_FMT),
        "watch": _gh("--compact --exit-status", "-i --interval"),
        "rerun": _gh("-d --debug --failed", "-j --job"),
    },
    "label": {
        "list": _gh("", "-L --limit --order -S --search --sort" + _GH_FMT),
        "create": _gh("-f --force", "-c --color -d --description"),
        "edit": _gh("", "-c --color -d --description -n --name"),
    },
    "repo": {"view": _gh("", "-b --branch" + _GH_FMT, pos=_gh_pos_repo, repo=False)},
    "search": {
        "issues": _gh("--archived --include-prs --locked --no-assignee --no-label --no-milestone --no-project",
                      "--app --assignee --author --closed --commenter --comments --created --interactions --involves "
                      "--label --language -L --limit --match --mentions --milestone --order --owner --project "
                      "--reactions --sort --state --team-mentions --updated --visibility" + _GH_FMT),
        "prs": _gh("--archived --draft --locked --merged --no-assignee --no-label --no-milestone --no-project",
                   "--app --assignee --author -B --base --checks --closed --commenter --comments --created -H --head "
                   "--interactions --involves --label --language -L --limit --match --mentions --merged-at "
                   "--milestone --order --owner --project --reactions --review --review-requested --reviewed-by "
                   "--sort --state --team-mentions --updated --visibility" + _GH_FMT),
    },
    # auth は確認の判定（_cmd_external）が受け持つ形（token・status -t）を入れる。-h は --hostname なので入れない
    "auth": {"status": _i710_spec("-a --active -t --show-token --help", "--jq --json --template"),
             "token": _i710_spec("--help", "-u --user")},
    "secret": {"list": _gh("-u --user", "-a --app -e --env -o --org" + _GH_FMT)},
    "alias": {"list": _i710_spec("--help")},
}
_GH_TOP = {
    "api": _i710_spec("-i --include --paginate --silent --slurp --help",
                      "--cache -F --field -H --header --input -q --jq -X --method -p --preview -f --raw-field "
                      "-t --template", pos=_gh_pos_api),
    "version": _i710_spec("--help"),
}


def _i712_gh_values(sub: str, vals: list, cwd: str, sess_root: str) -> list:
    """4-2・4-2b G1・G2: 値の確かめ（読み込むファイル・-R の形・--jq の env）。"""
    out = []
    for name, v in vals:
        if not name.startswith("--") and v.startswith("="):
            v = v[1:]                                 # gh（pflag）は短い形の -F=値 の = を外して読む（git と違う）
        if name in ("-R", "--repo") and not all(_GH_REPO_RE.match(x) for x in v.split(",")):
            out.append(f"gh {sub} {name} {v}（OWNER/REPO だけ。ホストの付いた形は別の行き先に通信する）")
        if name in ("-q", "--jq") and _GH_JQ_ENV_RE.search(v):
            out.append(f"gh {sub} {name} の式に env・$ENV（外で動く gh の環境変数〔App の鍵〕を出す・4-2b G2）")
        path = None
        if name in ("--body-file", "--input") or (name == "-F" and sub != "api"):
            path = v
        elif sub == "api" and name in ("-F", "--field"):
            fv = v.split("=", 1)[1] if "=" in v else ""
            path = fv[1:] if fv.startswith("@") else None
        if path is not None:
            why = _i710_out_bad(path, cwd, sess_root, read=True)
            if why:
                out.append(f"gh {sub} {name} の {why}（外で動く gh が読んで GitHub に出す・4-2b G1）")
    return out


def _i712_gh(rest: list, cwd: str, sess_root: str, project: str, repo_done: set) -> list:
    """gh の区間（rest は gh の後ろの語）の理由。リポジトリの確かめ（I600）のほかは I712 の印を付ける。"""
    return [r if _I600_TAG in r else r + _I712_TAG for r in _i712_gh_reasons(rest, cwd, sess_root, project, repo_done)]


def _i712_gh_reasons(rest: list, cwd: str, sess_root: str, project: str, repo_done: set) -> list:
    out = []
    if cwd not in repo_done:                          # 4-2b G3: gh は作業フォルダで git を外で動かす
        repo_done.add(cwd)
        why = _git_repo_stop(cwd, project)
        if why:
            out.append(why + "（gh が作業フォルダで外で動かす git）" + _I600_TAG)
    k, info = 0, None
    while k < len(rest) and rest[k].startswith("-"):
        if rest[k] not in ("--version", "--help", "-h"):
            return out + [f"gh の起動のオプション {rest[k].split('=', 1)[0]}（一覧に無い）"]
        info = info or rest[k]
        k += 1
    if info or (k < len(rest) and rest[k] == "help"):   # --version・--help・help <名前> の後ろは名前と振り向けだけ
        reds = []
        why, pos, _vals, after, _remain, _used = _i710_parse(rest[k if info else k + 1:], _i710_spec(), reds)
        if info and (why or pos or after):
            return out + [f"gh {info} の後ろの語（振り向けだけ）"]
        if why:
            return out + ["gh help の後ろの語（サブコマンドの名前だけ）"]
        return out + _i710_pos_common(pos + after) + _i710_reds_bad(reds, cwd, sess_root)
    if k >= len(rest):
        return out
    group = rest[k]
    if group in _GH_TOP:
        sub, spec, args = group, _GH_TOP[group], rest[k + 1:]
    elif group in _GH_ALLOW:
        if k + 1 >= len(rest):
            return out
        if rest[k + 1] == "--help":                   # gh <グループ> --help の後ろは振り向けだけ（行き先を確かめる）
            reds = []
            why, pos, _vals, after, _remain, _used = _i710_parse(rest[k + 2:], _i710_spec(), reds)
            if why or pos or after:
                return out + [f"gh {group} --help の後ろの語（振り向けだけ）"]
            return out + _i710_reds_bad(reds, cwd, sess_root)
        sub = f"{group} {rest[k + 1]}"
        spec = _GH_ALLOW[group].get(rest[k + 1])
        if spec is None:
            return out + [f"gh {sub}（一覧に無いサブコマンド）"]
        args = rest[k + 2:]
    else:
        return out + [f"gh {group}（一覧に無いサブコマンド・別名・拡張の名前）"]
    reds = []
    why, pos, vals, after, _remain, used = _i710_parse(args, spec, reds)
    if why:
        return out + [f"gh {sub} の{why}"]
    out += _i710_pos_common(pos + after) + _i710_reds_bad(reds, cwd, sess_root)
    if spec["pos"]:
        why = spec["pos"](pos, after, used, {"sub": sub})
        if why:
            out.append(why)
    return out + _i712_gh_values(sub, vals, cwd, sess_root)


def _allow_reasons(cmd: str) -> list:
    """I710・I712 の止める理由の一覧（無ければ []）。最上位の区切り（_segments_ops）ごとに、git・docker・gh の区間を
    一覧に照らす（ヒアドキュメントの本文は外す）。"""
    plain = _I710_QUOTE_CHARS_RE.sub("", cmd)         # 引用符・\ で綴った名前（'g'it・g\it）も見る（F8）
    # 判定の名前（basename）は必ずこの語を含む（$'\x67it' は入口で "git" に書き換え済み・I712 F13）
    if "git" not in plain and "docker" not in plain and "gh" not in plain:
        return []
    cwd = _i600_cwd()
    sess = os.environ.get("CLAUDE_PROJECT_DIR")       # 入れ子のリポジトリに cd していても、基準はセッションの最上位
    sess = os.path.realpath(sess) if sess else cwd
    sess_root = _i600_root(sess) or sess
    project = _i600_project(sess_root)
    body = _i600_heredocs_cut(cmd)
    out = []
    has_gd = bool(_I710_HEAD_RE.search(body) or _I710_HEAD_RE.search(_I710_QUOTE_CHARS_RE.sub("", body)))
    if has_gd and _i710_split_marks(body):
        out.append("区切りの印（\\; などや、引用符で囲んだ ; & |）と git・docker・gh が同じ呼び出しにある（区間を読み違えうる・F35）")
    if has_gd:
        out += [f"{why}と git・docker・gh が同じ呼び出しにある" for why in _i710_raw_marks(body)]
    repo_done, prev_gd = set(), False
    for toks, op in _segments_ops(body):
        toks = _i710_strip_shell(toks)                # 先頭のかっこ・シェルの書き方の語（F22・I712 F17）
        while toks and toks[-1] in (")", "}"):
            toks = toks[:-1]
        if toks and toks[-1].endswith(")"):
            toks[-1] = toks[-1].rstrip(")")
        gd = False
        env = _i710_env_set(toks) if has_gd else None
        if env:
            out.append(f"git・docker・gh と同じ呼び出しで {env} を設定している（環境変数は git・docker・gh の動きを変える・"
                       "別の呼び出しにする・F6）")
        if toks and prev_gd and _I710_REDIR_RE.match(toks[0]):   # git … &> 行き先（& で区間が分かれる）
            reds = []
            _i710_redirect(toks, 0, _I710_REDIR_RE.match(toks[0]), reds)
            out += _i710_reds_bad(reds, cwd, sess_root)
        k, assigns, pre_reds = _i710_cmd_pos(toks)    # 頭の代入（+= を含む）と振り向け（I712 F15・F16）
        if k < len(toks):
            head = os.path.basename(toks[k])
            if head in _I710_WRAPPERS:
                inner = _wrap_skip(head, toks[k + 1:])
                if inner:   # time GIT_DIR=x git・time >/dev/null git（包みの語の後ろの代入・振り向け・F30・I712）
                    inner = inner[_i710_cmd_pos(inner)[0]:]
                heads = [os.path.basename(inner[0])] if inner else [os.path.basename(x) for x in toks[k + 1:]]
                if any(h in _I710_HEADS for h in heads):
                    out.append(f"{head} の後ろの git・docker・gh（包みの語を付けずに単体で流す）")
            elif head in _I710_HEADS:
                gd = op == "&"
                out += _i710_reds_bad(pre_reds, cwd, sess_root)
                if assigns:
                    first = _i710_assign_name(assigns[0])
                    out.append("前置きの代入つきの docker は使わない。値は前置きでなく、上書きのファイルを "
                               "--env-file .env --env-file <ファイル> で重ねて渡す" if head in _DOCKER_CLIS else
                               f"前置きの代入（{first}）つきの gh（中で動いて鍵を読めない。値は引数で渡す）{_I712_TAG}"
                               if head == "gh" else
                               f"前置きの代入（{first}）つきの git（環境変数は git の起動のオプションと同じ働き）")
                elif head in _I710_GIT_HEADS:
                    out += _i710_git(toks[k:], cwd, sess_root, project, repo_done)
                elif head == "docker-compose":
                    out += _i710_compose(toks[k + 1:], cwd, sess_root)
                elif head == "gh":
                    out += _i712_gh(toks[k + 1:], cwd, sess_root, project, repo_done)
                else:
                    out += _i710_docker(toks[k + 1:], cwd, sess_root)
        prev_gd = gd
    return list(dict.fromkeys(out))

# --- I174: 危険操作・外部送信・秘密情報・コンテナ内操作の判定 ---
# 方針（plan_I174.md 0 章・0-9）:
#   - コマンドを「単純コマンド」の列に読み解いてから判定する（付着した ; && | ( )・$(...)・`...`・
#     ヒアドキュメント・リダイレクト・包むコマンド〔sh -c・eval・env・timeout・sudo 等〕を展開する）。
#   - 危険操作・外部送信・秘密情報は列挙で判定し、ホスト・コンテナの両方に当てる。
#   - docker compose exec|run（docker-compose も同じ）の中の操作は、危ない語が当たっても通す形（_container_safe）に入るものは通し、
#     それ以外は危ない語・/tmp/ 以外への書き込みがあるときだけ確認（I200）。素の docker exec|run は列挙だけで判定する。
#   - 脅威モデルは「事故」（Claude が普段書くコマンドでの事故を防ぐ。意図的な回避は対象外）。
_MAX_WRAP_DEPTH = 4                 # sh -c・eval・$(...) の入れ子を展開する深さの上限
_MAX_SCRIPT_BYTES = 1_000_000       # 中身を読む実行ファイルの大きさの上限
# コンテナ内パス → リポジトリ相対パス（docker-compose.yml の backend/celery の volumes に合わせる。
# マウントを変えたらここも更新する）。長い接頭辞から順に照合する。
_CONTAINER_MOUNTS = (("/app/docs/", "docs/"), ("/app/", "backend/"))
_FRONTEND_MOUNTS = (("/app/", "frontend/"),)   # frontend サービスは ./frontend:/app をマウントする
_CONTAINER_WORKDIR = "/app/"
_DOCKER_CLIS = ("docker", "docker-compose")
_PYTHON_RE = re.compile(r"^python(\d+(\.\d+)?)?$")
_ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_OPS = ("&&", "||", "|&", ">>", "<<<", ">&", "&>", "<&", ">|", "<>", ";", "&", "|", "(", ")", "<", ">", "\n")
_SEPARATORS = {"&&", "||", ";", "&", "\n", "(", ")", "|", "|&"}
_HEREDOC_RE = re.compile(r"<<(-?)[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_.-]*)\2")   # 区切り語は EOF-PR・END.SQL も可
_HEREDOC_STORE = []                 # ヒアドキュメント本文（$(...) の中から参照されても失われないよう共有する）
_SUBST_STORE = []                   # $(...) / `...` の中身（-c "$(cat <<EOF ...)" のコードを取り出すために共有する）

# Python コード（manage.py shell / python -c / ヒアドキュメント本文 / 実行ファイル）の判定は、構文木（ast）で行う
# （_code_ast）。下の正規表現は、構文として読めないコードのときだけ使う予備（fix-loop 2026-10-17・案 C）。
_CODE_DANGER = (
    (r"(?<!cache)\.\s*delete\s*\(|\b_raw_delete\s*\(", "データ削除（.delete()）"),
    (r"\bobjects\b[^;\n]*?\.update\s*\(", "QuerySet の一括更新（.update()）"),
    (r"\b(qs|queryset|\w+_qs)\s*\.\s*update\s*\(", "QuerySet の一括更新（.update()）"),
    (r"\.\s*bulk_update\s*\(", "一括更新（bulk_update）"),
    (r"call_command\(\s*['\"](flush|sqlflush|reset_db|loaddata)['\"]", "管理コマンドによる DB 全消去・上書き"),
    (r"call_command\(\s*['\"]migrate['\"][^)]*['\"]zero['\"]", "管理コマンドによるマイグレーション巻き戻し"),
    (r"\bshutil\s*\.\s*rmtree\b|\bos\s*\.\s*(remove|unlink|rmdir|removedirs)\s*\(|\.\s*(unlink|rmdir)\s*\(",
     "ファイルの削除（shutil.rmtree / os.remove 等）"),
    (r"\bcache\s*\.\s*clear\s*\(|\.\s*flush(all|db)\s*\(", "キャッシュ（Redis）の全消去"),
)
_CODE_EXTERNAL = (
    (r"\b(send_mail|send_mass_mail|mail_admins|mail_managers)\b", "メール送信"),
    (r"\bdjango\.core\.mail\b", "メール送信（django.core.mail）"),
    (r"\bEmail(Message|MultiAlternatives)\b", "メール送信"),
    (r"\.email_user\(|\bsend_verification_email\b|\bPasswordResetForm\b", "メール送信"),
    (r"\.(delay|apply_async)\(", "celery タスクの起動"),
    (r"\b\w+_task\s*\(", "celery タスク関数の直接実行"),
    (r"\bsend_study_reminders_task\b", "学習リマインダー送信タスク"),
    (r"auth/register/|reverse\(\s*(viewname\s*=\s*)?['\"](\w+:)?register", "登録 API（確認メールを送信）"),
    (r"auth/password-reset/|reverse\(\s*(viewname\s*=\s*)?['\"](\w+:)?password_reset['\"]",
     "パスワード再設定依頼 API（メールを送信）"),
    (r"\bAIQuestionGenerator\b|problems/generate_(ai|adaptive)/|\bopenai\.|['\"](\w+:)?problem-generate-(ai|adaptive)['\"]",
     "OpenAI への送信"),
    (r"\b(smtplib|socket|requests|urllib|httpx|http\.client)\b", "外部への通信"),
    (r"\bsubprocess\b|\bos\s*\.\s*(system|popen|exec\w*|spawn\w*)\s*\(", "外部コマンドの実行"),
    (r"\bos\s*\.\s*environ\b(?!\s*\.\s*setdefault)|\bgetenv\s*\(|/proc/|['\"][^'\"]*\.env['\"]|"
     r"\b(SECRET_KEY|DATABASES|EMAIL_HOST_PASSWORD|OPENAI_API_KEY|SENDGRID_API_KEY|SIMPLE_JWT|SIGNING_KEY|"
     r"settings_dict|_wrapped)\b",
     "秘密情報（環境変数・.env・設定の鍵）の参照"),
)
_DJANGO_CTX_RE = re.compile(r"\bdjango\b|\bmanage\.py\b|\.models\b|DJANGO_SETTINGS_MODULE|\bconnection\b|"
                            r"\bsettings\.|\bopenai\b|\bsmtplib\b")   # 予備（構文として読めないホストのコード）だけで使う

# --- 構文木（ast）による Python コードの判定 ---
_APP_MODULES = ("django", "rest_framework", "problems", "accounts", "studylogs", "core", "celery", "openai")
_SAFE_IMPORT_ROOTS = ("django", "rest_framework", "problems", "accounts", "studylogs", "core", "json",
                      "datetime", "collections", "pprint", "math", "re", "decimal", "uuid", "itertools",
                      "functools", "statistics", "time", "zoneinfo", "os", "sys", "textwrap", "string",
                      "inspect", "importlib", "secrets", "logging", "glob", "hashlib")
_NET_IMPORT_ROOTS = ("smtplib", "socket", "requests", "urllib", "urllib3", "httpx", "http", "ftplib",
                     "telnetlib", "paramiko", "boto3", "aiohttp", "openai")
_EXEC_IMPORT_ROOTS = ("subprocess", "pty", "multiprocessing")
_ORM_QS_METHODS = ("filter", "exclude", "all", "order_by", "select_related", "prefetch_related", "annotate",
                   "only", "defer", "distinct", "none", "using", "values", "values_list", "reverse")
_MAIL_FUNCS = ("send_mail", "send_mass_mail", "mail_admins", "mail_managers")
_MAIL_CLASSES = ("EmailMessage", "EmailMultiAlternatives", "PasswordResetForm")
# 秘密を含む設定の名前（SIMPLE_JWT は SIGNING_KEY に SECRET_KEY を持つ）。属性・文字列・import のどの形でも確認に回す
_SECRET_SETTINGS = ("SECRET_KEY", "DATABASES", "EMAIL_HOST_PASSWORD", "OPENAI_API_KEY", "SENDGRID_API_KEY",
                    "SIMPLE_JWT")
_SECRET_NAMES = _SECRET_SETTINGS + ("SIGNING_KEY", "PASSWORD", "DB_PASSWORD")
_SECRET_ATTRS = ("settings_dict", "_wrapped")   # DB 接続情報（パスワードを含む）・設定の全体
# メール送信・OpenAI への送信を伴う API のルート名（reverse で指定されたとき。名前空間 accounts: 等は外して比べる）
_EXTERNAL_ROUTES = ("register", "register_with_org", "password_reset", "problem-generate-ai",
                    "problem-generate-adaptive")
_DANGER_MANAGE = ("flush", "sqlflush", "reset_db", "loaddata")
# compose の中で素通しにしてよい呼び出しの名前（関数名・メソッド名）。ここに無い呼び出しがあれば確認に回す
_SAFE_CALLS = frozenset((
    # 組み込み・表示・変換
    "print", "len", "list", "dict", "set", "tuple", "str", "int", "float", "bool", "sorted", "reversed",
    "range", "enumerate", "zip", "min", "max", "sum", "any", "all", "isinstance", "type", "repr", "round",
    "abs", "hasattr", "getattr", "format", "next", "iter", "divmod", "chr", "ord", "pprint", "vars", "id",
    "defaultdict", "most_common", "ceil", "floor", "load",
    # 文字列・辞書・リスト（読み取りか、コードの中だけの変更）
    "items", "keys", "values", "get", "append", "extend", "join", "split", "rsplit", "strip", "lstrip",
    "rstrip", "startswith", "endswith", "lower", "upper", "replace", "count", "index", "find",
    "splitlines", "encode", "decode", "copy", "setdefault", "sort", "add", "title", "zfill", "ljust", "rjust",
    # ORM の読み取り
    "filter", "exclude", "order_by", "select_related", "prefetch_related", "annotate", "aggregate", "only",
    "defer", "distinct", "exists", "first", "last", "latest", "earliest", "in_bulk", "values_list", "using",
    "none", "iterator", "explain", "get_user_model", "get_model", "Q", "F", "Count", "Sum", "Avg", "Max",
    "Min", "Value", "Coalesce", "Subquery", "OuterRef", "Exists", "TruncDate", "Cast", "ExpressionWrapper",
    "dates", "datetimes", "get_fields", "get_field", "get_models", "get_app_config", "model_to_dict",
    "get_full_name", "get_short_name", "get_username", "has_usable_password",
    # 1 件だけの書き込み（ループの中のものは危険操作として先に止める）
    "save", "create", "get_or_create", "set_password", "check_password", "refresh_from_db", "full_clean",
    "has_perm", "has_perms",
    # テスト用クライアント
    "force_authenticate", "force_login", "login", "logout", "credentials", "post", "put", "patch", "head",
    "options", "json", "reverse", "resolve",
    # キャッシュの読み取り・1 件の削除
    "get_many", "has_key", "ttl",
    # 日時・JSON・設定
    "now", "today", "timedelta", "date", "datetime", "isoformat", "strftime", "strptime", "astimezone",
    "localdate", "weekday", "isoweekday", "timestamp", "total_seconds",
    "localtime", "make_aware", "dumps", "loads", "setup", "override_settings", "dedent",
    "time", "perf_counter", "monotonic", "process_time",
    # 標準ライブラリの読み取り（ソース・版・ファイル名の一覧・ハッシュ・乱数の文字列・ログの抑止）
    "getsource", "getsourcefile", "getfile", "getdoc", "getmembers", "signature", "version",
    "glob", "iglob", "token_urlsafe", "token_hex", "get_hasher", "make_password", "hexdigest", "sha256",
    "md5", "getLogger", "disable", "sqrt",
    # DB の読み取り（execute の SQL は別に判定する）
    "cursor", "fetchall", "fetchone", "fetchmany",
))

def _ast_dotted(node) -> str:
    """属性の連鎖を 'a.b.c' の文字列にする（呼び出しを含む部分は '()' を付ける）。"""
    parts = []
    while True:
        if isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        elif isinstance(node, ast.Call):
            parts.append("()")
            node = node.func
        elif isinstance(node, ast.Name):
            parts.append(node.id)
            break
        else:
            parts.append("?")
            break
    return ".".join(reversed(parts))

def _ast_str(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None

def _is_cache_ref(node, cache_names=()) -> bool:
    """node が Django のキャッシュ（cache・caches['x']・それを代入した変数）を指すか。"""
    if isinstance(node, ast.Subscript):
        return _ast_dotted(node.value).split(".")[-1] == "caches"
    if isinstance(node, ast.Name) and node.id in cache_names:
        return True
    return _ast_dotted(node).split(".")[-1] == "cache"

class _CodeVisitor(ast.NodeVisitor):
    """Python コードの呼び出し・import・属性の参照を、書き方の揺れに関係なく調べる。"""

    def __init__(self):
        self.danger, self.external, self.unknown = [], [], []
        self.imports_app = False
        self.loop = 0
        self.dict_names, self.qs_names, self.cache_names = set(), set(), set()
        self.orm_names = set()                                # QuerySet・モデルのインスタンスを入れた変数（_orm_recv）
        self.setdefault_environ = set()
        self.aliases = {}                        # from x import y as z の z → y（別名の呼び出しを元の名前で判定する）
        self.settings_names = {"settings"}       # django.conf の settings とその別名
        self.environ_names = set()               # from os import environ（as 別名）

    # --- ループ（中の save / delete は一括操作） ---
    def _loop(self, node):
        self.loop += 1
        self.generic_visit(node)
        self.loop -= 1
    visit_For = visit_AsyncFor = visit_While = _loop
    visit_ListComp = visit_SetComp = visit_DictComp = visit_GeneratorExp = _loop

    def _orm_recv(self, recv) -> bool:
        """.delete() の受け手が QuerySet・モデルのインスタンスと読めるか。読めるのは、<モデル>.objects（・関連の _set）から
        QuerySet の作り方か 1 件の取り出しの呼び出しだけでつないだ式と、その式を入れた変数だけ。属性をたどった先
        （.image.delete() など）・それ以外は偽（I725 の fix-loop の F7）。"""
        if isinstance(recv, ast.Name):
            return recv.id in self.orm_names
        if not (isinstance(recv, ast.Call) and isinstance(recv.func, ast.Attribute)
                and recv.func.attr in _ORM_QS_METHODS + ("get", "first", "last", "latest", "earliest")):
            return False
        inner = recv.func.value
        if isinstance(inner, ast.Attribute) and (inner.attr == "objects" or inner.attr.endswith("_set")):
            return isinstance(inner.value, (ast.Name, ast.Attribute))
        return self._orm_recv(inner)

    # --- 代入（辞書の変数・QuerySet の変数を覚える） ---
    def visit_Assign(self, node):
        v = node.value
        names = [t.id for t in node.targets if isinstance(t, ast.Name)]
        if isinstance(v, ast.Call) and self._orm_recv(v):
            self.orm_names.update(names)
        else:
            self.orm_names.difference_update(names)           # 別の値を入れ直した変数は外す
        if isinstance(v, (ast.Dict, ast.DictComp)) or (isinstance(v, ast.Call) and _ast_dotted(v.func) == "dict"):
            self.dict_names.update(names)
        elif "objects" in _ast_dotted(v).split(".") or (
                isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and v.func.attr in _ORM_QS_METHODS):
            self.qs_names.update(names)
        elif _is_cache_ref(v, self.cache_names):
            self.cache_names.update(names)
        self.generic_visit(node)

    # --- import ---
    def _import(self, mod: str, names=()):
        root = (mod or "").split(".")[0]
        if root in _APP_MODULES:
            self.imports_app = True
        if root in _NET_IMPORT_ROOTS:
            self.external.append(f"外部への通信（import {root}）")
        if root in _EXEC_IMPORT_ROOTS:
            self.external.append(f"外部コマンドの実行（import {root}）")
        if (mod or "").startswith("django.core.mail") or any(n in _MAIL_FUNCS + _MAIL_CLASSES for n in names):
            self.external.append("メール送信（django.core.mail）")
        if root not in _SAFE_IMPORT_ROOTS:
            self.unknown.append(f"import {mod}")

    def visit_Import(self, node):
        for a in node.names:
            self._import(a.name)
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        mod = node.module or ""
        self._import(mod, [a.name for a in node.names])
        for a in node.names:
            if a.asname:
                self.aliases[a.asname] = a.name
            if a.name in _SECRET_NAMES:
                self.external.append(f"秘密情報（import {a.name}）の参照")
            if mod == "django.conf" and a.name == "settings":
                self.settings_names.add(a.asname or a.name)
        self.generic_visit(node)

    # --- 属性・名前の参照（秘密情報） ---
    def visit_Attribute(self, node):
        d = _ast_dotted(node)
        if d.endswith("os.environ") and id(node) not in self.setdefault_environ:
            self.external.append("秘密情報（os.environ）の参照")
        if node.attr in _SECRET_SETTINGS or node.attr in _SECRET_ATTRS or \
                (node.attr == "__dict__" and d.split(".")[-2:-1] and d.split(".")[-2] in self.settings_names):
            self.external.append(f"秘密情報（{node.attr}）の参照")
        self.generic_visit(node)

    def visit_Name(self, node):
        if node.id in self.environ_names and id(node) not in self.setdefault_environ:
            self.external.append("秘密情報（environ）の参照")

    def visit_Constant(self, node):
        if isinstance(node.value, str):
            if _URL_EXTERNAL_RE.search(node.value):
                self.external.append("メール送信・OpenAI への送信を伴う API のパス")
            if "/proc/" in node.value and "environ" in node.value:
                self.external.append("秘密情報（/proc/*/environ）の参照")
            if node.value in _SECRET_NAMES:
                self.external.append(f"秘密情報（'{node.value}'）の参照")
            # open() 以外（Path(...).read_text()・dotenv_values(...) 等）で読む .env も、パスの文字列で捕まえる。
            # Python の文字列は glob として展開されないので、glob の記号を含む文字列（'*'・r'.*' 等）は対象外
            if not re.search(r"[*?\[]", node.value) and _secret_path(node.value):
                self.external.append(f"秘密情報（{node.value}）の参照")

    # --- 呼び出し ---
    def visit_Call(self, node):
        f = node.func
        name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
        if isinstance(f, ast.Name):
            name = self.aliases.get(name, name)               # 別名で import した関数は元の名前で判定する
        recv = f.value if isinstance(f, ast.Attribute) else None
        rd = _ast_dotted(recv) if recv is not None else ""
        args = [_ast_str(a) for a in node.args]
        kws = {k.arg: k.value for k in node.keywords}
        handled = False
        # 危険操作
        if name in ("delete", "_raw_delete"):
            if recv is not None and _is_cache_ref(recv, self.cache_names):
                handled = True                                # cache.delete('k') / caches['x'].delete('k') は 1 件の削除
            elif recv is not None and self._orm_recv(recv):
                self.danger.append("データ削除（.delete()）")
            else:                                             # ストレージ・ファイルなど（開発の DB の印を付けない・I725 F7）
                self.danger.append("削除（.delete()・受け手が QuerySet・モデルと読めない）")
        if name == "update" and recv is not None:
            parts = rd.split(".")
            is_qs = (isinstance(recv, ast.Call) and isinstance(recv.func, ast.Attribute)
                     and recv.func.attr in _ORM_QS_METHODS) or "objects" in parts or rd.endswith("_set") or \
                (isinstance(recv, ast.Attribute) and isinstance(recv.value, (ast.Name, ast.Attribute))
                 and "()" not in parts and len(parts) >= 2 and parts[0] not in ("os", "sys", "self")) or \
                (isinstance(recv, ast.Name) and (recv.id in self.qs_names or recv.id in ("qs", "queryset")
                                                 or recv.id.endswith("_qs")))
            if is_qs:
                self.danger.append("QuerySet の一括更新（.update()）")
            elif isinstance(recv, ast.Name) and recv.id in self.dict_names:
                handled = True                                # 辞書の update
        if name == "bulk_update":
            self.danger.append("一括更新（bulk_update）")
        if (name == "clear" and recv is not None and (_is_cache_ref(recv, self.cache_names) or "caches" in rd)) \
                or name in ("flushall", "flushdb"):
            self.danger.append("キャッシュ（Redis）の全消去（sessions・celery・レート制限と共有）")
        if self.loop and name in ("save", "delete", "update", "set_password", "create"):
            self.danger.append(f"ループでの一括操作（.{name}()）")
        if name == "call_command" and args and args[0]:
            sub = args[0]
            if sub in _DANGER_MANAGE:
                self.danger.append(f"管理コマンドによる DB 全消去・上書き（{sub}）")
            elif sub == "seed_e2e" and ("--flush" in args or (isinstance(kws.get("flush"), ast.Constant)
                                                             and kws["flush"].value)):
                self.danger.append("管理コマンドによる DB 全消去（seed_e2e flush）")
            elif sub == "migrate" and (len([a for a in args[1:] if a and not a.startswith("-")]) >= 2
                                       or "migration_name" in kws):
                self.danger.append("管理コマンドによるマイグレーションの巻き戻し")
            elif sub in _SAFE_MANAGE or sub in ("migrate", "makemigrations"):
                handled = True
        if name == "rmtree" or (rd.endswith("os") and name in ("remove", "unlink", "rmdir", "removedirs")) or \
                (name in ("unlink", "rmdir") and recv is not None):
            self.danger.append("ファイルの削除（shutil.rmtree / os.remove 等）")
        if name == "execute" and node.args:
            sql = _ast_str(node.args[0])
            if sql is not None and _sql_is_destructive(sql):
                self.danger.append("文字列中の破壊的 SQL（execute）")
            elif sql is not None and _sql_is_safe_read(sql):
                handled = True
        # 外部送信・秘密情報
        if name in _MAIL_FUNCS or name in _MAIL_CLASSES or name in ("email_user", "send_verification_email"):
            self.external.append(f"メール送信（{name}）")
        if name in ("delay", "apply_async"):
            self.external.append("celery タスクの起動")
        # タスクを起点にした呼び出し（t()・t.apply()・t.run()・t.s().apply() 等。別名は元の名前に戻す）
        task = next((p for p in (self.aliases.get(q, q) for q in _ast_dotted(f).split(".")) if p.endswith("_task")),
                    None)
        if task:
            self.external.append(f"celery タスクの実行（{task}）")
        if name in ("system", "popen") and rd.endswith("os") or name.startswith(("exec", "spawn")) and rd.endswith("os"):
            self.external.append("外部コマンドの実行（os.system 等）")
        if name == "AIQuestionGenerator" or rd.startswith("openai"):
            self.external.append("OpenAI への送信")
        if name in ("reverse", "reverse_lazy"):
            view = args[0] if args else _ast_str(kws.get("viewname"))
            if view and view.split(":")[-1] in _EXTERNAL_ROUTES:
                self.external.append(f"メール送信・OpenAI への送信を伴う API（reverse('{view}')）")
        if name in ("getattr", "vars") and node.args and _ast_dotted(node.args[0]).split(".")[-1] in self.settings_names:
            if name == "vars" or len(node.args) < 2 or _ast_str(node.args[1]) is None:
                self.external.append(f"秘密情報（{name}(settings, ...) で設定をまとめて参照）")
        if name == "getenv":
            self.external.append("秘密情報（getenv）の参照")
        if name == "setdefault" and recv is not None and rd.endswith("os.environ"):
            self.setdefault_environ.add(id(recv))             # 書き込みなので秘密情報の参照ではない
            handled = True
        if name == "open":
            path = args[0] if args else None
            mode = args[1] if len(args) > 1 else _ast_str(next((k.value for k in node.keywords if k.arg == "mode"),
                                                                 ast.Constant(value="r")))
            if path and _secret_path(path):
                self.external.append("秘密情報ファイル（.env 等）の読み出し")
            if mode is not None and not any(ch in mode for ch in "wax+"):
                handled = True                                # 読み取りの open
        # compose の許可リスト（一覧に無い呼び出し）
        # .set() は組み込みの set() と同名だが、多対多の関係を置き換える（外す）書き込みなので一覧外として扱う
        safe = (name in _SAFE_CALLS and not (name == "set" and recv is not None)) or \
            (name.startswith("get_") and name.endswith("_display"))
        if not handled and not safe and not (isinstance(f, ast.Name) and name[:1].isupper()):
            self.unknown.append(f"{name or _ast_dotted(f)}()")
        self.generic_visit(node)

@functools.lru_cache(maxsize=64)
def _code_ast(code: str):
    """Python コードを構文木で調べる。(読めたか, 危険操作, 外部送信・秘密情報, 一覧外の呼び出し, アプリを import するか)。"""
    try:
        tree = ast.parse(textwrap.dedent(code))
    except (SyntaxError, ValueError):
        return False, (), (), (), False
    v = _CodeVisitor()
    # environ の別名と setdefault の受け手を先に覚えるため、import と呼び出しを先に見てから全体を見る
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "os":
            v.environ_names.update(a.asname or a.name for a in node.names if a.name == "environ")
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "setdefault" \
                and (_ast_dotted(node.func.value).endswith("os.environ")
                     or _ast_dotted(node.func.value) in v.environ_names):
            v.setdefault_environ.add(id(node.func.value))
    v.visit(tree)
    uniq = lambda xs: tuple(dict.fromkeys(xs))
    return True, uniq(v.danger), uniq(v.external), uniq(v.unknown), v.imports_app
_SQL_VERB_RE = re.compile(r"^\s*(drop|truncate|alter|update|delete|insert|create|grant|revoke|with|merge)\b", re.I)
_SECRET_PATH_RE = re.compile(r"(^|/)(\.env(\.[^/]*)?|secrets/.*|[^/]*\.(pem|key))$|^/proc/(\d+|self)/environ$")

def _secret_path(arg: str) -> bool:
    """引数が秘密情報のファイル（.env・鍵・/proc の environ）を指し得るなら True。.example は除く。
    ブレース展開（{.env,x}）と glob（.env*・.e*・/proc/*/environ）で書いたものも、当たり得れば True。"""
    alts = [arg]
    m = re.search(r"\{([^{}]*,[^{}]*)\}", arg)
    if m:
        alts = [arg[:m.start()] + a + arg[m.end():] for a in m.group(1).split(",")]
    for a in alts:
        if a.endswith(".example"):
            continue
        if a.startswith("/proc/") and a.endswith("environ"):
            return True
        base = a.rsplit("/", 1)[-1]
        if re.search(r"[*?\[]", base):
            # glob: シェルの * は . で始まるファイルに当たらないので、. で始まる glob だけを .env 系と見る。
            # glob の記号の前までが .env の頭（.・.e・.en）か .env で始まれば当たり得る（.env.e2* 等）。
            # 鍵ファイルは拡張子を書いたもの（*.pem・*.key）、secrets/ の下はすべて（docs/* などは秘密扱いしない）
            prefix = re.split(r"[*?\[]", base, maxsplit=1)[0]
            dot_env = base.startswith(".") and (".env".startswith(prefix) or prefix.startswith(".env")) \
                and not prefix.startswith(".env.example")
            if dot_env or base.endswith((".pem", ".key")) or re.search(r"(^|/)secrets/", a):
                return True
        elif _SECRET_PATH_RE.search(a):
            return True
    return False
_SECRET_VAR_RE = re.compile(r"\$\{?[A-Za-z_]*(KEY|SECRET|PASSWORD|TOKEN|PASS)[A-Za-z_]*\}?")
_SECRET_READERS = ("cat", "less", "more", "head", "tail", "grep", "rg", "sed", "awk", "strings", "cp",
                   "base64", "xxd", "od", "tac", "nl", "bat", "vi", "vim", "nano", "sort", "uniq", "diff",
                   "cmp", "jq", "wc", "cut", "tr", "file")
_PATTERN_FIRST = ("grep", "rg", "sed", "awk")   # 最初の位置引数がパターン（パスではない）コマンド
# 中身を読むファイルを値に取るオプション（I469 F3）。grep・sed は値を取る文字の表で、表に無い rg・awk は _opt_values の
# 既定（-fX・-f X・--file=X）で読む。除く指定（--exclude=.env）・パターン（-e.env）の値は入れない（止める対象を増やさない）
_FILE_VALUE_OPTS = {"grep": ("-f", "--file", "--exclude-from"), "sed": ("-f", "--file"),
                    "rg": ("-f", "--file"), "awk": ("-f", "--file")}
# .env に並ぶ設定名に当たりうる検索語（grep -r で .env の行が表示されうるもの）
_ENV_NAME_HINT_RE = re.compile(r"(?i)key|secret|pass|token|api|email|smtp|db_|database|dsn|sendgrid|openai|"
                               r"redis|_url|host|user|=|\.\*|^\.$|^\^")
# curl の引数に当てる外部送信の列挙（_CODE_EXTERNAL のうち API のパスで判定するもの）
_URL_EXTERNAL_RE = re.compile(r"auth/register/|auth/password-reset/|problems/generate_(ai|adaptive)/")

# docker compose exec|run の中の、危ない語が当たっても通す形（_container_safe・plan_I174.md 0-5・0-9・I444）
_SAFE_MANAGE = ("test", "check", "showmigrations", "sqlmigrate", "help", "version")
_SAFE_SQL_RE = re.compile(r"^\s*(select|show|explain(?!\s*\(|\s+analy[sz]e)|create\s+database|with)\b", re.I)
_UNSAFE_SQL_RE = re.compile(r"\b(lo_export|lo_import|pg_read_file|pg_read_binary_file|pg_write\w*|"
                            r"pg_terminate_backend|pg_cancel_backend|pg_reload_conf|dblink\w*|set_config|"
                            r"copy|insert|update|delete|merge|truncate|drop|alter|grant|revoke|nextval|setval)\b", re.I)
_SAFE_META_RE = re.compile(r"^\\(d[a-zA-Z+]*|l\+?|conninfo|x|timing|pset|echo|q)$")
_PIPE_FILTERS = ("grep", "head", "tail", "wc", "sort", "cut", "tr", "jq", "uniq", "cat")
_SAFE_COMPOSE_DEFAULT = ("e2e",)    # コンテナ内のコマンドを書かず既定コマンドで動かしてよいサービス
# I187: e2e サービスの `npx playwright test` で使ってよい選択肢（値を取るもの・取らないもの）
_PW_TEST_VALUE_OPTS = ("--retries", "--reporter", "--grep", "-g", "--grep-invert", "--project", "--workers", "-j",
                       "--max-failures", "--timeout")
_PW_TEST_FLAGS = ("-x", "--list")
_CURL_FLAGS = set("sSfIiLkv")
_CURL_VALUE_OPTS = ("-H", "--header", "-w", "--write-out", "-m", "--max-time", "--connect-timeout", "-o",
                    "--output", "-X", "--request", "-A", "--user-agent", "-e", "--referer")
_CURL_BAD_RE = re.compile(r"^(-d|--data.*|-F|--form.*|-T|--upload-file|-x|--proxy.*|--resolve|--connect-to|"
                          r"-K|--config|-O|--remote-name.*|--json|-b|--cookie|-c|--cookie-jar|-u|--user)$")
_COMPOSE_EXEC_BOOL = ("-T", "-d", "-i", "-t", "-it", "-ti", "--rm", "--no-deps", "--service-ports",
                      "--use-aliases", "--build", "--quiet-pull", "--detach", "--interactive", "--tty",
                      "--no-TTY", "--privileged", "--remove-orphans")

def _strip_env(toks: list) -> list:
    """先頭の環境変数の代入（`FOO=1 cmd ...` の `FOO=1`）を除いたトークン列を返す。"""
    i = 0
    while i < len(toks) and _ENV_ASSIGN_RE.match(toks[i]):
        i += 1
    return toks[i:]

def _split_ops(tok: str) -> list:
    """shlex が連結した記号トークン（例 ';('）を演算子ごとに分ける。記号だけでない語はそのまま。"""
    if not tok or any(ch not in ";&|()<>\n" for ch in tok):
        return [tok]
    out, i = [], 0
    while i < len(tok):
        for op in _OPS:
            if tok.startswith(op, i):
                out.append(op)
                i += len(op)
                break
        else:
            out.append(tok[i])
            i += 1
    return out

_COMMENT_PREV = " \t;&|()<>"     # この文字の直後の # は語の始まり＝コメント（bash と同じ）

def _is_comment_start(s: str, i: int) -> bool:
    """s[i] の # がコメントの始まりなら True（行頭か、空白・; & | ( ) < > の直後）。引用符の判定は呼び出し側。"""
    return s[i] == "#" and (i == 0 or s[i - 1] in _COMMENT_PREV)

def _scan_quotes(s: str, state=None):
    """s を読み終えた時点の (引用符の状態〔None / "'" / '"'〕, 行末までコメントの中か) を返す。
    引用符の外の `#`（行頭か、空白・; & | ( ) < > の直後＝_is_comment_start）から行末まではコメントとして飛ばす
    （`# don't` の ' を数えない）。"""
    i, in_comment = 0, False
    while i < len(s):
        ch = s[i]
        if state == "'":
            state = None if ch == "'" else state
        elif ch == "\\" and state != "'":
            i += 1
        elif ch == "#" and state is None and _is_comment_start(s, i):
            nl = s.find("\n", i)
            if nl == -1:
                in_comment = True
                break
            i = nl
        elif ch in ("'", '"'):
            state = ch if state is None else (None if state == ch else state)
        i += 1
    return state, in_comment

def _quote_state(s: str, state=None):
    """s を読み終えた時点の引用符の状態（None / "'" / '"'）を返す（コメントは飛ばす）。"""
    return _scan_quotes(s, state)[0]

def _strip_comments(text: str) -> str:
    """引用符の外のコメント（# から行末）を取り除き、改行は残す（shlex に任せると改行ごと消えて
    次の行のコマンドが前の行の引数としてつながるため）。"""
    out, state = [], None
    for line in text.split("\n"):
        q, i, cut = state, 0, len(line)
        while i < len(line):
            ch = line[i]
            if q == "'":
                q = None if ch == "'" else q
            elif ch == "\\" and q != "'":
                i += 1
            elif ch == "#" and q is None and _is_comment_start(line, i):
                cut = i
                break
            elif ch in ("'", '"'):
                q = ch if q is None else (None if q == ch else q)
            i += 1
        out.append(line[:cut])
        state = q
    return "\n".join(out)

def _cut_heredocs(text: str) -> str:
    """ヒアドキュメントの本文を _HEREDOC_STORE に移し、演算子の位置に __HEREDOC_n__ を置いたテキストを返す。
    引用符の中の `<<`（例: bash -c "cat <<EOF ..."）と、コメントの中の `<<`（例: # 例: cat <<EOF）は
    ヒアドキュメントとして扱わない（次の行の本当のコマンドを本文として飲み込まないため）。"""
    lines = text.split("\n")
    out, i, state = [], 0, None
    while i < len(lines):
        line = lines[i]
        pending = []
        start_state = state

        def repl(m):
            q, in_comment = _scan_quotes(line[:m.start()], start_state)
            if q is not None or in_comment:
                return m.group(0)                    # 引用符の中・コメントの中（# 例: cat <<EOF）
            pending.append((m.group(3), m.group(1) == "-"))
            return f" __HEREDOC_{len(_HEREDOC_STORE) + len(pending) - 1}__ "
        if "<<<" not in line:
            line = _HEREDOC_RE.sub(repl, line)
        state = _quote_state(line, start_state)
        out.append(line)
        i += 1
        for word, strip_tabs in pending:
            body = []
            while i < len(lines):
                cur = lines[i].lstrip("\t") if strip_tabs else lines[i]
                i += 1
                if cur.strip() == word:
                    break
                body.append(lines[i - 1])
            _HEREDOC_STORE.append("\n".join(body))
    return "\n".join(out)

def _subst_mark(body: str, quote) -> str:
    """$(...) の中身を _SUBST_STORE に入れ、位置の目印 __SUBST_n__ を返す（引用符の外なら前後に空白）。"""
    _SUBST_STORE.append(body)
    mark = f"__SUBST_{len(_SUBST_STORE) - 1}__"
    return mark if quote == '"' else f" {mark} "

def _subst_content(k: int):
    """目印 k の $(...) が `cat <<EOF ... EOF` か `cat <ファイル>` なら、その中身（コードや SQL）を返す。"""
    try:
        cmds, _subs = _raw_commands(_SUBST_STORE[k], False, False)
    except Exception:
        return None
    if len(cmds) != 1:
        return None
    c = cmds[0]
    t = _strip_env(c["toks"])
    if t[:1] != ["cat"]:
        return None
    args = [a for a in t[1:] if not a.startswith("-")]
    if c["heredoc"] is not None and not args:
        return c["heredoc"]
    if len(args) == 1 and c["heredoc"] is None:
        return _read_exec_file(args[0], False)
    return None

def _resolve_marks(tok: str) -> str:
    """トークンの中の __SUBST_n__ を、中身が分かるものだけ置き換える（分からないものは目印のまま）。"""
    def repl(m):
        body = _subst_content(int(m.group(1)))
        return body if body is not None else m.group(0)
    return re.sub(r"__SUBST_(\d+)__", repl, tok) if "__SUBST_" in tok else tok

def _cut_substitutions(text: str):
    """$(...) と `...` の中身を取り出し、その位置を目印に置き換える（単一引用符の中は対象外）。"""
    out, subs, i, n, quote = [], [], 0, len(text), None
    while i < n:
        ch = text[i]
        if quote == "'":
            out.append(ch)
            if ch == "'":
                quote = None
            i += 1
            continue
        if ch == "'" and quote is None:
            quote = "'"
            out.append(ch)
            i += 1
            continue
        if ch == '"':
            quote = None if quote == '"' else '"'
            out.append(ch)
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            out.append(text[i:i + 2])
            i += 2
            continue
        if text.startswith("$(", i) and not text.startswith("$((", i):
            depth, j = 1, i + 2
            while j < n and depth:
                if text[j] == "(":
                    depth += 1
                elif text[j] == ")":
                    depth -= 1
                j += 1
            subs.append(text[i + 2:j - 1])
            out.append(_subst_mark(text[i + 2:j - 1], quote))
            i = j
            continue
        if ch == "`":
            j = text.find("`", i + 1)
            j = n if j == -1 else j
            subs.append(text[i + 1:j])
            out.append(_subst_mark(text[i + 1:j], quote))
            i = j + 1
            continue
        out.append(ch)
        i += 1
    return "".join(out), subs

def _new_cmd(toks: list, ctr: bool, compose: bool = False) -> dict:
    return {"toks": toks, "ctr": ctr, "compose": compose, "piped": False, "stdin": None, "stdin_ctr": ctr,
            "heredoc": None, "herestr": None, "write_to": [], "note": None, "workdir": None,
            "service": None}

# 同じコマンドの中で書き込まれるファイル（ファイル名 → 書き込む中身の列。中身が見えない書き込みは None）。
# 判定の時点のディスクには書き込む前の古い中身があるため、実行ファイルの判定ではこちらも合わせて見る。
_WRITTEN = {}

def _record_writes(c: dict):
    """単純コマンド c が書き込むファイルを _WRITTEN に記録する（cat/tee のヒアドキュメントは中身も）。"""
    toks = c["toks"]
    head = os.path.basename(toks[0]) if toks else ""
    # コピー系は位置引数をすべて記録する（cp a /dir/・cp -t /dir a は元の名前〔a〕で書く・I454）
    targets = c["write_to"] + ([a for a in toks[1:] if not a.startswith("-")] if head in _COPY_CMDS else _write_targets(toks))
    body = c["heredoc"] if c["heredoc"] is not None else c["herestr"]
    for t in targets:
        _WRITTEN.setdefault(os.path.basename(t), []).append(body if head in ("cat", "tee") else None)

def _raw_commands(text: str, ctr: bool, compose: bool, loc=(None, None)):
    """テキストを単純コマンド（dict）の列と、$(...) の中身の列に分ける（包むコマンドの展開はしない）。"""
    text = _strip_comments(_cut_heredocs(text))      # ヒアドキュメント本文を抜いてからコメントを除く
    text, subs = _cut_substitutions(text)
    lex = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""                               # コメントは _strip_comments で処理済み（a#b・URL の # は語の一部）
    try:
        toks = []
        for t in lex:
            toks += _split_ops(t)
    except ValueError:
        c = dict(_new_cmd(text.split(), ctr, compose), workdir=loc[0], service=loc[1])
        c["note"] = "引用符が閉じていない"
        return [c], subs
    cmds, cur, i = [], dict(_new_cmd([], ctr, compose), workdir=loc[0], service=loc[1]), 0

    def flush():
        nonlocal cur
        if cur["toks"] or cur["heredoc"] is not None or cur["stdin"] or cur["herestr"] is not None:
            _record_writes(cur)
            cmds.append(cur)
        cur = dict(_new_cmd([], ctr, compose), workdir=loc[0], service=loc[1])
    while i < len(toks):
        t = toks[i]
        if t in _SEPARATORS:
            flush()
            cur["piped"] = t in ("|", "|&")
            i += 1
            continue
        m = re.fullmatch(r"__HEREDOC_(\d+)__", t)
        if m:
            k = int(m.group(1))
            cur["heredoc"] = _HEREDOC_STORE[k] if k < len(_HEREDOC_STORE) else ""
            i += 1
            continue
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if t.isdigit() and nxt is not None and nxt[:1] in ("<", ">"):
            i += 1                                   # 2>&1 の 2（fd 番号）
            continue
        if t == "<":
            cur["stdin"] = nxt
            i += 2
            continue
        if t == "<<<":
            cur["herestr"] = nxt or ""
            i += 2
            continue
        if t in (">", ">>", ">&", "&>", "<&", ">|", "<>"):
            if t != "<&" and nxt is not None and not nxt.isdigit() and nxt not in ("/dev/null", "-"):
                cur["write_to"].append(nxt)          # ファイルへの書き込み（fd の複製・/dev/null は除く）
            i += 2                                   # 出力先は引数に入れない
            continue
        cur["toks"].append(_resolve_marks(t))       # -c "$(cat <<EOF ...)" の中身をコードとして戻す
        i += 1
    flush()
    return cmds, subs

def _skip_opts(toks: list, value_opts: tuple) -> int:
    """toks の先頭からオプションを読み飛ばした位置を返す（value_opts は値を 1 つ取るオプション）。"""
    i = 0
    while i < len(toks) and toks[i].startswith("-") and toks[i] != "-":
        if toks[i] == "--":
            return i + 1
        i += 2 if (toks[i] in value_opts or _short_bundle_takes_next(toks[i], value_opts)) else 1
    return i

def _short_bundle_takes_next(tok: str, value_opts: tuple) -> bool:
    """まとめた短いオプション（`-vC`）が次の語を値に取るか（getopt と同じ: 値を取る文字の後ろに文字が残れば
    それが値〔`-uC`・`-Cwt`〕、残らなければ次の語が値）。"""
    if tok.startswith("--") or len(tok) < 3:
        return False
    for k, ch in enumerate(tok[1:], 1):
        if "-" + ch in value_opts:
            return k == len(tok) - 1
    return False

_DOCKER_GLOBAL_VALUE = ("--context", "-c", "-H", "--host", "--config", "-l", "--log-level")
_COMPOSE_GLOBAL_VALUE = ("-f", "--file", "-p", "--project-name", "--project-directory", "--env-file",
                         "--profile", "--ansi", "--progress", "--parallel")
_EXEC_VALUE = ("-e", "--env", "-u", "--user", "-w", "--workdir", "--index", "--env-file", "-v", "--volume",
               "--name", "--entrypoint", "-p", "--publish", "-l", "--label", "--network", "--pull", "--mount",
               "--platform", "--cap-add", "--cap-drop", "--add-host", "--hostname", "-h", "--memory", "-m",
               "--cpus", "--restart", "--gpus", "--ipc", "--pid", "--security-opt", "--tmpfs", "--ulimit",
               "--volumes-from", "--detach-keys", "--device", "--dns", "--expose", "--link", "--log-driver",
               "--log-opt", "--runtime", "--shm-size", "--stop-signal", "--user", "--group-add")

def _docker_parts(toks: list) -> dict:
    """docker / docker-compose のコマンドを分解する（subs・args・inner・compose・entrypoint・workdir・unknown）。"""
    head = os.path.basename(toks[0])
    rest = toks[1:]
    compose = head == "docker-compose"
    if head == "docker":
        rest = rest[_skip_opts(rest, _DOCKER_GLOBAL_VALUE):]
        if rest[:1] == ["compose"]:
            compose, rest = True, rest[1:]
    if compose:
        rest = rest[_skip_opts(rest, _COMPOSE_GLOBAL_VALUE):]
    if not compose and rest[:1] == ["container"] and rest[1:2] in (["exec"], ["run"], ["inspect"], ["cp"]):
        rest = rest[1:]                              # docker container exec|run|inspect|cp
    subs = (["compose"] if compose else []) + rest[:1]
    res = {"subs": subs, "args": rest[1:], "inner": None, "compose": compose, "entrypoint": None,
           "workdir": None, "unknown": False}
    if subs[-1:] in (["exec"], ["run"]):
        args, j = rest[1:], 0
        while j < len(args) and args[j].startswith("-") and args[j] != "-":
            a = args[j]
            name, _eq, val = a.partition("=")
            if name in _EXEC_VALUE:
                v = val if _eq else (args[j + 1] if j + 1 < len(args) else "")
                if name == "--entrypoint":
                    res["entrypoint"] = v
                if name in ("-w", "--workdir"):
                    res["workdir"] = v
                if name in ("-e", "--env", "--env-file"):
                    res["env"] = True                    # I725: 接続先を環境変数で変えうる（開発の DB の印を付けない）
                j += 1 if _eq else 2
                continue
            if a not in _COMPOSE_EXEC_BOOL:
                res["unknown"] = True                # 知らないオプション（値の有無が分からない）
            j += 1
        res["service"] = args[j] if j < len(args) else ""
        res["inner"] = args[j + 1:]
    return res

def _resolve_exec_file(path: str, in_container: bool, workdir=None, service=None):
    """実行ファイルのホスト上のパスを返す。読み替えできなければ None。"""
    root = _current_worktree_root()
    if in_container:
        base = (workdir.rstrip("/") + "/") if workdir else _CONTAINER_WORKDIR
        p = posixpath.normpath(path if path.startswith("/") else base + path)   # -w と .. を考える
        mounts = _FRONTEND_MOUNTS if service and "frontend" in service else _CONTAINER_MOUNTS
        for cpre, hpre in mounts:
            if root and (p == cpre.rstrip("/") or p.startswith(cpre)):
                return os.path.join(root, hpre + p[len(cpre):]) if p.startswith(cpre) else os.path.join(root, hpre)
        return None
    return os.path.abspath(path)

def _read_exec_file(path: str, in_container: bool, workdir=None, service=None):
    """実行ファイルの中身を返す。読めなければ None（stderr に通知）。
    同じコマンドの中で書き込まれるファイルは、ディスクの中身と書き込む中身をすべて合わせて判定する
    （どれが実行されても見逃さないため）。書き込む中身が見えなければ None（確認に回す）。"""
    written = _WRITTEN.get(os.path.basename(path))
    if written is None:
        return _read_exec_file_disk(path, in_container, workdir, service)
    if any(b is None for b in written):
        print(f"[guard] 同じコマンドの中で書き換えるファイルの中身を確認できませんでした: {path}", file=sys.stderr)
        return None
    disk = _read_exec_file_disk(path, in_container, workdir, service, quiet=True)
    return "\n".join(([disk] if disk else []) + written)

@functools.lru_cache(maxsize=256)
def _read_exec_file_disk(path: str, in_container: bool, workdir=None, service=None, quiet=False):
    """ディスク上の実行ファイルの中身を返す。ハーネス自身のコードは ""（判定しない）。読めなければ None。"""
    host = _resolve_exec_file(path, in_container, workdir, service)
    root = _current_worktree_root()
    if host and root and os.path.realpath(host).startswith(
            os.path.join(os.path.realpath(root), "scripts", "claude") + os.sep):
        return ""                                    # 判定パターンを文字列で含むため対象外
    try:
        # 普通のファイルだけを読む（/dev/zero 等の終わりの無いファイルで固まらないため）
        if not host or not os.path.isfile(host) or os.path.getsize(host) > _MAX_SCRIPT_BYTES:
            raise OSError("unresolvable, not a regular file, or too large")
        with open(host, encoding="utf-8") as fh:
            return fh.read()
    except (OSError, UnicodeDecodeError):
        if not quiet:
            print(f"[guard] 実行ファイルの中身を確認できませんでした（判定を省略）: {path}", file=sys.stderr)
        return None

def _unknown(c: dict, note: str, toks=None) -> dict:
    d = dict(c)
    d["toks"] = list(toks or [])
    d["note"] = note
    return d

# 値を 1 つ取るオプション（値を中のコマンドと読み違えないため・I174）
_XARGS_VALUE = ("-I", "-n", "-L", "-P", "-d", "-a", "-E", "-s", "--arg-file", "--delimiter", "--max-args",
                "--max-lines", "--max-procs", "--max-chars", "--eof", "--process-slot-var")
_PARALLEL_VALUE = ("-j", "--jobs", "-S", "--sshlogin", "-a", "--arg-file", "--halt", "--colsep", "-C", "-I",
                   "-n", "-N", "--max-args", "-L", "--max-lines", "--delay", "--timeout", "--results", "--joblog",
                   "--tmpdir", "--workdir", "--wd", "-d", "--delimiter", "-E", "--retries", "--memfree", "--load",
                   "--tagstring", "--tag-string", "--basefile", "--return", "--sshloginfile", "--slf", "--env",
                   "--shebang", "-P", "--max-procs", "--block", "--recstart", "--recend", "--header")

def _wrap_skip(head: str, rest: list):
    """包むコマンド（sudo・nice・timeout 等）の後ろの、中のコマンドのトークン列を返す。包むコマンドでなければ None。"""
    if head in ("time", "nohup", "command", "builtin", "setsid", "busybox", "{", "}", "!", "strace", "ltrace",
                # シェルの予約語の後ろ（if X; then Y; fi の Y・while X; do Y; done の Y）もコマンド
                "if", "then", "elif", "else", "while", "until", "do"):
        return rest[_skip_opts(rest, ()):]
    if head == "parallel":                       # parallel cmd ::: 引数（:::: ファイル・:::+ も同じ区切り）
        inner = rest[_skip_opts(rest, _PARALLEL_VALUE):]
        k = next((i for i, t in enumerate(inner) if t.startswith(":::")), len(inner))
        return inner[:k]
    if head == "exec":
        return rest[_skip_opts(rest, ("-a",)):]
    if head == "sudo":
        # -D / --chdir（場所）・-R（chroot）・-T（時間）も値を取る。値を中のコマンドと読み違えない（I174）
        return rest[_skip_opts(rest, ("-u", "-g", "-C", "-h", "-p", "-U", "-r", "-t", "-D", "--chdir", "-R",
                                      "--chroot", "-T", "--command-timeout", "--user", "--group", "--host")):]
    if head == "nice":
        return rest[_skip_opts(rest, ("-n", "--adjustment")):]
    if head == "ionice":
        return rest[_skip_opts(rest, ("-c", "-n", "-p", "--class", "--classdata")):]
    if head == "stdbuf":
        return rest[_skip_opts(rest, ("-i", "-o", "-e")):]
    if head == "watch":
        return rest[_skip_opts(rest, ("-n", "--interval", "-d")):]
    if head == "timeout":
        j = _skip_opts(rest, ("-s", "--signal", "-k", "--kill-after"))
        return rest[j + 1:]
    if head == "xargs":
        return rest[_skip_opts(rest, _XARGS_VALUE):]
    if head == "flock":
        j = _skip_opts(rest, _value_opts("flock"))
        return rest[j + 1:]
    return None

def _with_genv(c: dict, assigns: list) -> dict:
    """代入の列（`GIT_DIR=x` 等）のうち git の実行場所を変えるものを c["genv"] に足した c を返す。"""
    g = {k: v for k, v in (a.split("=", 1) for a in assigns if "=" in a) if k in ("GIT_DIR", "GIT_WORK_TREE")}
    return dict(c, genv={**c.get("genv", {}), **g}) if g else c

def _expand(c: dict, depth: int) -> list:
    """包むコマンドを外し、sh -c / eval / スクリプト / docker exec の中身を単純コマンドの列に展開する。"""
    toks = _strip_env(c["toks"])
    # 前置きの GIT_DIR= / GIT_WORK_TREE= は、git の実行場所の判定に使うので控えておく（中のコマンドにも引き継ぐ・I174）
    c = _with_genv(c, c["toks"][:len(c["toks"]) - len(toks)])
    if depth > _MAX_WRAP_DEPTH:
        return [_unknown(c, "入れ子が深すぎる", toks)]
    if not toks:
        return [c] if (c["heredoc"] is not None or c["stdin"] or c["herestr"] is not None) else []
    head = os.path.basename(toks[0])
    rest = toks[1:]

    def again(new_toks):
        d = dict(c)
        d["toks"] = new_toks
        return _expand(d, depth + 1)

    def sub(text, **kw):
        out = list(_parse(text, kw.get("ctr", c["ctr"]), depth + 1, kw.get("compose", c["compose"]),
                          (c.get("workdir"), c.get("service"))))
        return [dict(e, genv={**c["genv"], **e.get("genv", {})}) for e in out] if c.get("genv") else out
    inner = _wrap_skip(head, rest)
    if inner is not None and head in ("parallel", "watch"):
        # parallel / watch は後ろの語をつないでシェルで実行する（`parallel 'rm -rf {}' ::: x`・`watch 'git reset --hard'`）。
        # 引用符で 1 語に包んだ形もあるので、eval と同じくつないだ文字列を読み直す（I174）
        out = sub(" ".join(inner)) if inner else []
        return [dict(e, via_xargs=True) for e in out] if head == "parallel" else out
    if inner is not None and head == "xargs":
        # xargs は標準入力の語を後ろに足して実行する（push の宛先・rm の対象が見えない）
        return [dict(e, via_xargs=True) for e in again(inner)] if inner else []
    if inner is not None:
        flock_cmd = _opt_values(rest, ("-c", "--command"), cmd="flock") if head == "flock" else []
        return (again(inner) if inner else []) + [e for s in flock_cmd for e in sub(s)]
    if head == "env":
        j = _skip_opts(rest, _ENV_VALUE)
        k = j
        while k < len(rest) and _ENV_ASSIGN_RE.match(rest[k]):
            k += 1
        c = _with_genv(c, rest[j:k])
        return again(rest[k:]) if k < len(rest) else [dict(c, toks=toks)]   # 引数なしの env は表示
    if head == "eval":
        return sub(" ".join(rest))
    if head in ("su", "script"):
        return [e for s in _opt_values(rest, ("-c", "--command", "--session-command"), cmd=head) for e in sub(s)] \
            or [dict(c, toks=toks)]
    if head == "find":
        out, base, k = [], [], 0
        while k < len(rest):
            if rest[k] in ("-exec", "-execdir", "-ok", "-okdir"):
                j = k + 1
                while j < len(rest) and rest[j] not in (";", "+", "\\;"):
                    j += 1
                out += [dict(e, via_find=True) for e in again(rest[k + 1:j])]
                base.append(rest[k])
                k = j + 1
                continue
            base.append(rest[k])
            k += 1
        return [dict(c, toks=[toks[0]] + base)] + out
    if head in _WRAP_SHELLS:
        flags, pos, k = [], [], 0
        while k < len(rest):                                        # -o/-O は値を 1 つ取る
            a = rest[k]
            if a in ("-o", "+o", "-O", "+O"):
                k += 2
                continue
            if a.startswith(("-", "+")) and not a.startswith("--") and not pos:
                flags.append(a)
            elif not a.startswith("--") or pos:
                pos.append(a)
            k += 1
        if any("c" in f[1:] for f in flags) and pos:
            return sub(pos[0])
        if pos and not any("s" in f[1:] for f in flags):            # sh <スクリプト>
            if not c["ctr"]:
                return [dict(c, toks=toks)]                         # ホストのシェルスクリプトは見ない
            body = _read_exec_file(pos[0], True, c["workdir"], c.get("service"))
            if body is None:
                return [_unknown(c, f"スクリプトを読めない: {pos[0]}", toks)]
            return sub(body)
        if c["heredoc"] is not None:                                # bash -s <<EOF
            return sub(c["heredoc"])
        if c["stdin"]:
            body = _read_exec_file(c["stdin"], c.get("stdin_ctr", False), c["workdir"], c.get("service"))
            if body is None:
                return [_unknown(c, f"スクリプトを読めない: {c['stdin']}", toks)]
            return sub(body)
        return [_unknown(c, "中身の見えないシェル（パイプ等）", toks)]
    if head in _DOCKER_CLIS:
        dp = _docker_parts(toks)
        if dp["inner"] is None:
            return [dict(c, toks=toks, docker=dp)]
        inner_toks = list(dp["inner"])
        if dp["entrypoint"]:
            try:
                inner_toks = shlex.split(dp["entrypoint"]) + inner_toks
            except ValueError:
                inner_toks = dp["entrypoint"].split() + inner_toks
        # ホスト側のリダイレクト（docker ... > /tmp/log）はコンテナ内の書き込みではないので引き継がない
        # I725: outer は外側の docker のコマンド（接続先・プロジェクトの指定を、開発の DB の判定〔_dev_conn_override〕が見る）
        d = dict(c, toks=inner_toks, ctr=True, compose=dp["compose"], workdir=dp["workdir"], write_to=[],
                 service=dp.get("service") or (toks[1] if head == "docker" and len(toks) > 1 else None),
                 outer=list(toks))
        if dp["compose"] and (dp["unknown"] or dp["entrypoint"]):
            return [_unknown(d, "読めない docker compose のオプション（未知のオプション・--entrypoint）",
                             inner_toks)] + _expand(dict(d, compose=False), depth + 1)
        if not inner_toks:
            if dp["compose"] and dp["subs"][-1] == "run" and dp.get("service") in _SAFE_COMPOSE_DEFAULT:
                return []                                           # 既定コマンドで動かす e2e
            return [_unknown(d, "コンテナ内のコマンドが無い", [])]
        return _expand(d, depth + 1)
    return [dict(c, toks=toks)]

@functools.lru_cache(maxsize=64)
def _parse(text: str, ctr: bool = False, depth: int = 0, compose: bool = False, loc=(None, None)) -> tuple:
    """コマンド文字列を、包むコマンドを外した単純コマンド（dict）のタプルに読み解く。"""
    if depth > _MAX_WRAP_DEPTH:
        return (_unknown(_new_cmd([], ctr, compose), "入れ子が深すぎる"),)
    # 入れ子のシェル（sh -c '…'・bash <<'EOF' の本文）も、内側のシェルが行の継続をつなぐので同じ規則でつなぐ
    text = _join_continuations(text)
    cmds, subs = _raw_commands(text, ctr, compose, loc)
    out = []
    for c in cmds:
        out += _expand(c, depth)
    for s in subs:
        out += list(_parse(s, ctr, depth + 1, compose, loc))
    return tuple(out)

# I463: 見張りが中を読むコマンドの「値を取る短いオプションの文字」と「値を取る長いオプション」（各コマンドの --help・
# psql は PostgreSQL 15 の文書。2026-11-12 に確認）。まとめ書き（-tAc X・-vt/x・-Xf/x）を getopt と同じに読む。
# 表に無いコマンドは _opt_values の既定（-c X・-cX・まとめ書きの最後）のまま。止める対象は変えない（読み違いを減らすだけ）
_CP_LONG = ("--target-directory", "--suffix")
_OPTSPEC = {
    "psql": ("cdfFhLopPRTUv", ("--command", "--dbname", "--file", "--field-separator", "--host", "--log-file",
                               "--output", "--port", "--pset", "--record-separator", "--table-attr", "--username",
                               "--variable")),
    "python": ("cmWX", ("--check-hash-based-pycs",)),   # -c・-m・最初の位置引数（スクリプト名）で読み終える
    "django-shell": ("civ", ("--command", "--interface", "--settings", "--pythonpath", "--verbosity")),
    "sed": ("efl", ("--expression", "--file", "--line-length")),
    "grep": ("ABCDdefm", ("--regexp", "--file", "--max-count", "--directories", "--devices",
                          "--before-context", "--after-context", "--context", "--label", "--binary-files",
                          "--include", "--exclude", "--exclude-from", "--exclude-dir", "--group-separator")),
    "cp": ("St", _CP_LONG), "mv": ("St", _CP_LONG), "ln": ("St", _CP_LONG),
    "install": ("gmoSt", _CP_LONG + ("--group", "--mode", "--owner")),
    # su の --session-command は短い形が無い（-C はどの版の su にも無い・I469 F2）
    "su": ("cgGsw", ("--command", "--session-command", "--group", "--supp-group", "--shell",
                     "--whitelist-environment")),
    "flock": ("cEw", ("--command", "--timeout", "--conflict-exit-code")),
    "script": ("BcEImOoT", ("--command", "--log-in", "--log-out", "--log-io", "--log-timing", "--logging-format",
                            "--echo", "--output-limit")),
}
_OPTSPEC_OPTIONAL = {"sed": "i", "script": "t"}   # 値をくっつけたときだけ取る（sed -i.bak・sed -ie は接尾辞 e・script -t<file>）
# 最初の位置引数と、ここに挙げた文字の値で読み終えるコマンド（後ろはスクリプトの引数。python -c・-m・スクリプト名）
_OPTSPEC_STOP = {"python": "cm"}


def _value_opts(cmd: str) -> tuple:
    """_OPTSPEC の値を取るオプションを ("-w", "--timeout", …) の形で返す（_skip_opts に渡す用）。"""
    short, longs = _OPTSPEC[cmd]
    return tuple("-" + ch for ch in short) + longs


def _getopt(cmd: str, args: list) -> tuple:
    """args を getopt と同じに読み、([(オプション, 値 or None)], 位置引数) を返す（I463）。オプションは "-c"・"--command" の形。
    GNU と同じく位置引数の後ろのオプションも読む。_OPTSPEC_STOP のコマンドは、最初の位置引数とその文字の値で読み終える。"""
    short, longs = _OPTSPEC[cmd]
    optional = _OPTSPEC_OPTIONAL.get(cmd, "")
    stop = _OPTSPEC_STOP.get(cmd)
    opts, pos, i = [], [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            return opts, pos + args[i + 1:]
        if a.startswith("--"):
            name, eq, val = a.partition("=")
            if not eq and name in longs and i + 1 < len(args):
                i, val = i + 1, args[i + 1]
            opts.append((name, val if (eq or name in longs) else None))
        elif a.startswith("-") and a != "-":
            body = a[1:]
            for j, ch in enumerate(body):
                if ch in short or ch in optional:
                    val = body[j + 1:] or None
                    if val is None and ch in short and i + 1 < len(args):
                        i, val = i + 1, args[i + 1]
                    opts.append(("-" + ch, val))
                    break
                opts.append(("-" + ch, None))
        else:
            pos.append(a)
        if stop is not None and (pos or (opts and opts[-1][0][1:] in stop)):
            return opts, pos + args[i + 1:]
        i += 1
    return opts, pos


def _opt_values(toks: list, names: tuple, cmd: str = "") -> list:
    """toks の中の names の値をすべて返す。cmd が _OPTSPEC にあれば getopt と同じに読む（I463）。
    無ければ `-c X`・`-cX`・`-tAc X`（まとめ書きの最後）・`--command X`・`--command=X` を読む（値を取る文字を知らないので
    まとめ書きの途中の文字は読まない）。"""
    if cmd in _OPTSPEC:
        return [v for n, v in _getopt(cmd, toks)[0] if n in names and v is not None]
    vals, i = [], 0
    shorts = [n[1] for n in names if not n.startswith("--") and len(n) == 2]
    while i < len(toks):
        t = toks[i]
        hit = False
        for n in names:
            if t == n and i + 1 < len(toks):
                vals.append(toks[i + 1])
                i += 2
                hit = True
                break
            if n.startswith("--") and t.startswith(n + "="):
                vals.append(t[len(n) + 1:])
                i += 1
                hit = True
                break
        if hit:
            continue
        if t.startswith("-") and not t.startswith("--") and len(t) > 2:
            body = t[1:]
            if body[-1] in shorts and body[:-1].isalpha() and i + 1 < len(toks):
                vals.append(toks[i + 1])             # -tAc X
                i += 2
                continue
            if body[0] in shorts:
                vals.append(body[1:])                # -cX（付着形）
        i += 1
    return vals

def _has_short(toks: list, letter: str, long_name: str = "") -> bool:
    """短いオプションのまとめ書き（-cd・-sfv 等）を含めて、letter のオプションがあれば True。"""
    for t in toks:
        if long_name and (t == long_name or t.startswith(long_name + "=")):
            return True
        if t.startswith("-") and not t.startswith("--") and letter in t[1:]:
            return True
    return False

def _strip_sql_literals(sql: str) -> str:
    return re.sub(r"'(?:[^']|'')*'", "''", sql)

def _strip_sql_comments(sql: str) -> str:
    return re.sub(r"--[^\n]*", " ", re.sub(r"/\*.*?\*/", " ", sql, flags=re.S))

def _sql_is_destructive(sql: str) -> bool:
    """SQL（; 区切りの複数文可）に DROP/TRUNCATE/ALTER TABLE/WHERE なし UPDATE・DELETE があれば True。
    SQL の文字列リテラル（'...'）とコメントの中身は判定しない。"""
    for stmt in _strip_sql_comments(_strip_sql_literals(sql)).split(";"):
        s = stmt.lower()
        if re.search(r"\b(drop|truncate)\b", s) or re.search(r"\balter\s+table\b", s):
            return True
        has_where = re.search(r"\bwhere\b", s)
        if re.search(r"\bupdate\b", s) and re.search(r"\bset\b", s) and not has_where:
            return True
        if re.search(r"\bdelete\s+from\b", s) and not has_where:
            return True
    return False

def _sql_is_safe_read(sql: str) -> bool:
    """SQL の全文が読み取り（SELECT 等）と安全なメタコマンド（\\d 等）だけなら True。"""
    text = _strip_sql_comments(_strip_sql_literals(sql))
    metas = re.findall(r"\\[A-Za-z!?+]+", text)
    if not all(_SAFE_META_RE.match(m) for m in metas):
        return False                                 # \! \gexec \copy \i \o などを行のどこにあっても不可
    body = re.sub(r"\\[A-Za-z!?+]+[^\n;]*", " ", text)
    if _UNSAFE_SQL_RE.search(body):
        return False
    stmts = [s for s in body.split(";") if s.strip()]
    return bool(metas or stmts) and all(_SAFE_SQL_RE.match(s) for s in stmts)

def _code_regex(code: str) -> tuple:
    """予備: 構文として読めないコードを正規表現で調べる (危険操作の理由, 外部送信・秘密情報の理由)。"""
    danger = [why for pat, why in _CODE_DANGER if re.search(pat, code)]
    lits = [lit for _q, lit in re.findall(r"(['\"])(.*?)\1", code, re.S)]
    if any(_SQL_VERB_RE.match(_strip_sql_comments(lit)) and _sql_is_destructive(lit) for lit in lits):
        danger.append("文字列中の破壊的 SQL")
    external = [why for pat, why in _CODE_EXTERNAL if re.search(pat, code)]
    return danger, external

def _code_findings(c: dict):
    """コマンドが実行する Python コードの判定結果を返す。Python でなければ None。
    戻り値: (見えるか, 危険操作, 外部送信・秘密情報, compose の一覧外の呼び出し)。
    - manage.py shell と、コンテナ内の Python のコードは、すべての判定を当てる。
    - ホストの素の python のコードは、アプリ（django 等）を import するときだけ危険操作を判定し、
      秘密情報と、メール送信・AI を伴う API のパスはいつも判定する（文書の書き換え等で止めないため）。"""
    code = _python_code_raw(c)
    if code is False:
        return None
    if code is None or "__SUBST_" in code:
        return False, [], [], ["中身の見えないコード"]
    manage = bool(_django_sub(c["toks"]))
    parsed, danger, external, unknown, imports_app = _code_ast(code)
    if not parsed:
        danger, external = _code_regex(code)
        unknown = ("構文として読めないコード",)
        imports_app = bool(_DJANGO_CTX_RE.search(code))
    danger, external, unknown = list(danger), list(external), list(unknown)
    if not c["ctr"] and not manage:
        if not imports_app:
            danger = []
            external = [x for x in external if "秘密情報" in x or "API" in x]
    return True, danger, external, unknown

def _django_sub(toks: list):
    """Django の管理コマンド呼び出しなら (サブコマンド, 引数) を返す。manage.py / django-admin / python -m django。"""
    for i, t in enumerate(toks):
        b = os.path.basename(t)
        if b == "manage.py" or b == "django-admin":
            return (toks[i + 1], toks[i + 2:]) if i + 1 < len(toks) else ("", [])
        if _PYTHON_RE.match(b):
            opts, pos = _getopt("python", toks[i + 1:])   # python の読み方は表で 1 つに（I463）
            if opts[-1:] == [("-m", "django")]:
                return (pos[0], pos[1:]) if pos else ("", [])
    return None

def _python_code_raw(c: dict):
    """コマンドが実行する Python コード（文字列）を返す。見えないなら None、Python でないなら False。"""
    toks = c["toks"]
    dj = _django_sub(toks)
    if dj and dj[0] == "shell":
        codes = _opt_values(dj[1], ("-c", "--command"), cmd="django-shell")
        if codes:
            return "\n".join(codes)
        if c["heredoc"] is not None:
            return c["heredoc"]
        if c["stdin"]:
            return _read_exec_file(c["stdin"], c.get("stdin_ctr", False), c["workdir"], c.get("service"))
        return None
    head = os.path.basename(toks[0]) if toks else ""
    if _PYTHON_RE.match(head) and not dj:
        # python 自身と同じく -c・-m・スクリプト名で読み終える（後ろのスクリプトの引数の c を -c と読まない・I463 F15）
        opts, pos = _getopt("python", toks[1:])
        codes = [v for n, v in opts if n == "-c" and v is not None]
        if codes:
            return "\n".join(codes)
        if any(n == "-m" for n, _v in opts):
            return False
        first = pos[0] if pos else None              # 最初の位置引数（- を含む）
        stdin_code = first is None or first == "-" or first.startswith(("/dev/stdin", "/dev/fd/0", "/proc/self/fd/0"))
        if c["stdin"] and stdin_code:              # python3 - < f.py / python3 /dev/stdin < f.py
            return _read_exec_file(c["stdin"], c.get("stdin_ctr", False), c["workdir"], c.get("service"))
        if pos and pos[0].endswith(".py"):
            return _read_exec_file(pos[0], c["ctr"], c["workdir"], c.get("service"))
        if c["heredoc"] is not None:
            return c["heredoc"]
        return None
    return False

def _sql_of(c: dict):
    """psql / dbshell に渡る SQL（文字列）を返す。見えないなら None。"""
    toks = c["toks"]
    dj = _django_sub(toks)
    args = toks[1:]
    if dj and dj[0] == "dbshell":
        args = dj[1][dj[1].index("--") + 1:] if "--" in dj[1] else []
    # -c の値（psql の表で読む・I463）とヒアドキュメント・here-string を合わせて見る（-c があってもヒアドキュメントの SQL を
    # 見落とさない・I454 fix-loop 2）
    sqls = _opt_values(args, ("-c", "--command"), cmd="psql")
    if "__SUBST_" in "".join(sqls):
        return None                                          # $(...) を解決できなかった SQL は見えない扱い
    parts = sqls + [s for s in (c["heredoc"], c["herestr"]) if s is not None]
    return ";\n".join(parts) if parts else None

def _is_rm_rf(toks: list) -> bool:
    if not toks or os.path.basename(toks[0]) != "rm":
        return False
    args = toks[1:]
    # I174: -f が無くても、端末につながっていない実行では確認が出ずにすべて消える
    return _has_short(args, "r", "--recursive") or _has_short(args, "R")

def _cmd_hard(c: dict) -> str:
    """解除不可で止めるコマンドなら理由を返す（ルートの rm -rf・mkfs・dd・shred）。該当なしは ""。
    コマンド名で判定する（grep のパターンや YYYY-MM-DD などの引数の中の語では止めない）。"""
    toks = c["toks"]
    if _is_rm_rf(toks) and any(t in ("/", "/*") for t in toks[1:]):
        return "rm -rf / is forbidden"
    head = os.path.basename(toks[0]).lower() if toks else ""
    if head in ("dd", "shred") or head == "mkfs" or head.startswith("mkfs."):
        return f"{head} is forbidden"
    return ""

def _git_sub(toks: list):
    rest = toks[1:]
    j = _skip_opts(rest, ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"))
    return (rest[j], rest[j + 1:]) if j < len(rest) else ("", [])

def _risky_git_cfg(key: str, val: str) -> bool:
    """push の宛先を保護ブランチ・全ブランチに向ける設定、強制 push になる設定、clean の確認を外す設定なら True。
    安全な値（push.default=simple/current/upstream・保護ブランチ以外への remote.*.push）は通す（I174）。"""
    k, v = key.lower(), val.strip().lower()
    if k == "push.default":
        # matching は同名の全ブランチ、upstream / tracking は上流（origin/develop から作ったブランチなら develop）へ push する
        return v in ("matching", "upstream", "tracking")
    if re.match(r"remote\.[^.]+\.push$", k):
        dst = _norm_push_dest(val.strip())
        return v.startswith("+") or v.lstrip("+") == ":" or dst in PROTECTED_BRANCHES or \
            ":" not in v and v in ("main", "develop")
    if re.match(r"remote\.[^.]+\.mirror$", k):
        return v in ("true", "yes", "on", "1")
    if k == "clean.requireforce":
        return v in ("false", "no", "off", "0", "")             # 空の値も偽
    return False

# --- I725: 今いるワークツリーの開発の DB・Redis の操作は、直近の控えがあれば承認なしで通す（plan_I725.md 4-1〜4-5） ---
# 決まりの正は docs/runbooks/danger-ops.md「開発の DB の操作（承認なし・I725）」。許す形（条件がすべてそろったときだけ通す）
# で、読めない・例外は「そろわない」に倒す。守るのは primary・勉強用の環境（study）・ほかのワークツリーの DB
_DEV_DB_BACKUP_MAX_AGE = 3600                    # 控えの古さの上限（秒・設計確認メモ 3）
_DEV_DB_BACKUP_DONE = b"-- PostgreSQL database dump complete"   # db-backup.sh が確かめる完了の行
_PROTECTED_WORKTREES = ("study",)                # 承認なしにしないワークツリーの名前（勉強用の環境）
_DEV_DB_BLOCK_ENV = ("COMPOSE_PROJECT_NAME", "COMPOSE_FILE", "DOCKER_HOST", "DOCKER_CONTEXT")
_COMPOSE_FILE_NAMES = ("docker-compose.yml", *_COMPOSE_ALT_FILES)
# DB・Redis のコマンドで、開発の DB の印を付けてよい形（許す一覧・I725 の fix-loop の F3・F5）。ここに無いオプション（接続先・
# 接続文字列・-f・出力先など）、まとめ書き（-Upostgres）、`--` があれば印を付けない（今までどおり承認制）。
# 値: (値を取るオプション → 値の形, 値を取らないオプション, 位置引数の形〔None は問わない〕)
_DEV_DB_NAME_RE = re.compile(r"[A-Za-z0-9_]+\Z")           # DB の名前・利用者の名前（接続文字列にならない形）
_DEV_DB_INT_RE = re.compile(r"[0-9]{1,3}\Z")
_DEV_DB_ANY = re.compile(r"[^\\]*\Z", re.S)              # psql -c の SQL（\ の命令〔\connect・\! など〕を含まない）
_DEV_DB_CLI = {
    "psql": ({"-U": _DEV_DB_NAME_RE, "--username": _DEV_DB_NAME_RE, "-d": _DEV_DB_NAME_RE, "--dbname": _DEV_DB_NAME_RE,
              "-c": _DEV_DB_ANY, "--command": _DEV_DB_ANY,
              "-v": re.compile(r"ON_ERROR_STOP=(1|on)\Z"), "--set": re.compile(r"ON_ERROR_STOP=(1|on)\Z")},
             ("-t", "-A", "-q", "-X", "-1", "-e", "-a", "--tuples-only", "--no-align", "--quiet", "--no-psqlrc",
              "--single-transaction", "--echo-all", "--echo-queries"),
             _DEV_DB_NAME_RE),
    "dropdb": ({"-U": _DEV_DB_NAME_RE, "--username": _DEV_DB_NAME_RE},
               ("--if-exists", "-f", "--force", "-e", "--echo"), _DEV_DB_NAME_RE),
    "redis-cli": ({"-n": _DEV_DB_INT_RE}, (), re.compile(r"(?i)(flushall|flushdb|async|sync)\Z")),
}
# pg_restore は読むファイルの中身（独自の形式）を見られないので、ここに入れない（承認制のまま・F9 の再診断）
# psql が標準入力から読む控え（db-backup.sh の pg_dump の出力）で、\ で始まってよい行（COPY のデータの外）
_DEV_DB_DUMP_META_RE = re.compile(r"\\(restrict|unrestrict) [A-Za-z0-9]+\Z")
# 生の SQL で、ほかの宛先に届く機能（外のプログラム・dblink・FDW・論理レプリケーション）と動的な実行の入口（I725 の F9）。
# 書き方をならしてから（_dev_sql_ok）照らす。当たれば開発の DB の印を付けない
_DEV_DB_SQL_OUT_RE = re.compile(
    r"\b(program|dblink\w*|server|subscription|foreign data|foreign table|import foreign|user mapping|do|execute)\b")
# DANGER_OK=1 を外して実行させてよい最初の語（.claude/settings.json の sandbox.excludedCommands の docker・git・gh。
# DANGER_OK を読まない）。excludedCommands を変えるときは、ここも見直す
_DANGER_OK_STRIP_HEADS = ("docker", "docker-compose", "git", "gh")
# Python のコードの判定（_code_findings）の理由のうち、DB・Redis の操作のもの（文の頭）。ここに無い理由（ファイルの削除など・
# 将来足される理由）には開発の DB の印を付けない（許す一覧・I725 の fix-loop 2026-12-10 の F1）
_DEV_DB_CODE_KINDS = ("データ削除", "QuerySet の一括更新", "一括更新", "キャッシュ（Redis）の全消去", "ループでの一括操作",
                      "管理コマンドによる")   # 文字列の SQL（execute）は中身を確かめないので印なし（F9）
_DEV_DB_NO_BACKUP = ("開発の DB の操作です。先に `bash scripts/claude/db-backup.sh <イシュー番号>_before` で控えを取ってから"
                     "流し直してください（今いるワークツリーの直下に、直近 60 分以内の控えが要ります。"
                     "docs/runbooks/danger-ops.md「開発の DB の操作（承認なし・I725）」）")


def _dev_conn_override(c: dict) -> bool:
    """コンテナの中の DB・Redis の操作が、接続先・設定を指定しているか（指定していれば開発の DB の印を付けない・R5）。
    外側の docker のコマンド（outer）が無い（sh -c の中など。入れ子の読み解きは outer を受け継がない）ときも、指定ありと
    みなす（読めないものは止める側）。"""
    outer = c.get("outer")
    if not outer:
        return True
    try:
        dp = _docker_parts(outer)
        toks = c["toks"]
        # 包みの語（env X=…・前置きの代入・timeout・nice など）や --entrypoint が外れて中身が変わった形は、外した中身
        # （接続先の環境変数など）が見えないので、指定ありとみなす（包みの語を列挙しない・fix-loop の F2）
        if dp.get("env") or dp.get("entrypoint") or list(dp.get("inner") or []) != list(toks):
            return True
        head = os.path.basename(toks[0]) if toks else ""
        dj = _django_sub(toks)
        # 印を付けてよいのは、許す一覧の DB・Redis のコマンド・Django の管理コマンド・Python のコードだけ（pg_restore など
        # 中身を確かめられないコマンドは印なし・F9 の再診断）
        if head not in _DEV_DB_CLI and not dj and not _PYTHON_RE.match(head):
            return True
        if head in _DEV_DB_CLI and not _dev_cli_plain(c, head):
            return True
        if dj and _opt_values(dj[1], ("--database", "--settings")):
            return True
        if dj and dj[0] == "dbshell":
            texts = [t for t in (c.get("heredoc"), c.get("herestr")) if t is not None]
            if dj[1] or c.get("piped") or c.get("stdin") is not None or c.get("stdin_ctr") or not texts \
                    or not all(_dev_sql_ok(t) for t in texts):
                return True
    except Exception:  # noqa: BLE001 — 読めないときは指定ありとみなす（止める側）
        return True
    return False


def _dev_cli_plain(c: dict, head: str) -> bool:
    """DB・Redis のコマンドが _DEV_DB_CLI の許す形だけでできていて、psql は流す SQL がすべて見え、\\ の命令を含まないか。
    psql の SQL の出どころは -c・ヒアドキュメント・ヒア文字列・このワークツリーの直下の控え（< backup_*.sql）だけ。
    パイプ・コンテナの中のファイル・-f は中身が見えないので偽（I725 の fix-loop の F3・F5）。"""
    vals, flags, pos_re = _DEV_DB_CLI[head]
    args, k, has_c, stop_on_err = c["toks"][1:], 0, False, False
    while k < len(args):
        a = args[k]
        if a == "--":
            return False
        if a.startswith("-") and len(a) > 1:
            name, eq, v = a.partition("=") if a.startswith("--") else (a, "", "")
            if name in vals:
                if not eq:
                    k += 1
                    if k >= len(args):
                        return False
                    v = args[k]
                if not vals[name].match(v):
                    return False
                if name in ("-c", "--command") and not _dev_sql_ok(v):
                    return False
                has_c = has_c or name in ("-c", "--command")
                stop_on_err = stop_on_err or name in ("-v", "--set")
            elif eq or a not in flags:
                return False
        elif pos_re is not None and not pos_re.match(a):
            return False
        k += 1
    if head != "psql":
        return True
    if c.get("piped") or c.get("stdin_ctr"):
        return False
    texts = [t for t in (c.get("heredoc"), c.get("herestr")) if t is not None]
    if not all(_dev_sql_ok(t) for t in texts):
        return False
    if c.get("stdin") is not None:
        # 控えを流すときは ON_ERROR_STOP が要る（COPY が失敗しても、続くデータの行を命令として動かさない・F8）
        return stop_on_err and _dev_dump_plain(c["stdin"])
    return has_c or bool(texts)


def _dev_sql_ok(text: str) -> bool:
    """生の SQL が、\\ の命令を含まず、書き方をならした後に _DEV_DB_SQL_OUT_RE の語を含まないか（I725 の F8・F9）。
    コメントの記号は消さずに空白にする（文字列の中の -- で後ろを隠されない）。文字列の中の語に当たって止まるのは、止める側。"""
    if "\\" in text:
        return False
    norm = " ".join(text.replace("/*", " ").replace("*/", " ").replace("--", " ").replace('"', "").lower().split())
    return not _DEV_DB_SQL_OUT_RE.search(norm)


def _dev_dump_plain(name: str) -> bool:
    """psql に流す控えのファイルが、今いるワークツリーの直下の backup_*.sql（リンクでない普通のファイル）で、COPY のデータの
    外の \\ で始まる行が pg_dump の \\restrict・\\unrestrict だけか（\\connect などで接続先を変えない）。読めないときは偽。"""
    try:
        cwd = os.path.realpath(_INPUT.get("cwd") or "")
        f = os.path.join(cwd, name)
        base = os.path.basename(f)
        if os.path.dirname(os.path.realpath(f)) != cwd or os.path.islink(f) or not stat.S_ISREG(os.lstat(f).st_mode):
            return False
        if not (base.startswith("backup_") and base.endswith(".sql")) or base.startswith("backup_partial_"):
            return False
        in_copy, sql = False, []
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.rstrip("\n")
                if in_copy:
                    in_copy = line != "\\."
                elif _DEV_DB_DUMP_META_RE.match(line):
                    continue
                else:
                    # COPY のデータの外は、\\ が行のどこにあっても不可（psql は行の途中の \\ の命令も動かす・F8）
                    sql.append(line)
                    in_copy = line.startswith("COPY ") and line.endswith(" FROM stdin;")
        return not in_copy and _dev_sql_ok("\n".join(sql))
    except Exception:  # noqa: BLE001 — 読めないときは印を付けない（止める側）
        return False


def _compose_globals_used(outer: list) -> bool:
    """docker / docker-compose のコマンドに、行き先を変えうる起動のオプションがあるか。docker は `docker compose` の間に
    何も無いこと、compose は副命令の前にオプションが無いことを求める（どの起動のオプションも、ほかの DB を指しうるとみなす）。"""
    head = os.path.basename(outer[0]) if outer else ""
    if head == "docker":
        if outer[1:2] != ["compose"]:
            return True
        rest = outer[2:]
    elif head == "docker-compose":
        rest = outer[1:]
    else:
        return True
    return bool(rest) and rest[0].startswith("-")


def _compose_name(name: str) -> str:
    """Compose がフォルダの名前から作るプロジェクトの名前の形（小文字にし、[a-z0-9_-] 以外を消す）。"""
    return re.sub(r"[^a-z0-9_-]", "", name.lower())


@functools.lru_cache(maxsize=None)
def _own_dev_db(pcmd: str):
    """今いるワークツリーの開発の DB だけに届く呼び出しなら、そのワークツリーの最上位（実体のパス）を返す。違えば None。
    条件は plan_I725.md 4-2 の C1〜C8。安い確かめを先にし、git を呼ぶ確かめ（_trusted_repos）は最後。
    読めない・例外は None（止める側）。1 回の起動の中では環境・入力が変わらないので結果を使い回す。"""
    try:
        proj = os.environ.get("CLAUDE_PROJECT_DIR")
        cwd = _INPUT.get("cwd")
        if not proj or not isinstance(cwd, str) or not cwd:
            return None
        P = os.path.realpath(proj)
        if os.path.realpath(cwd) != P:
            return None
        if any(os.environ.get(k) for k in _DEV_DB_BLOCK_ENV) or "COMPOSE_" in pcmd or "DOCKER_" in pcmd:
            return None
        for c in _parse(pcmd):
            if c["ctr"]:
                outer = c.get("outer")
                if not outer or _compose_globals_used(outer):
                    return None
                continue
            toks = c["toks"]
            if not toks:
                continue
            if _cd_target(toks) is not None or os.path.basename(toks[0]) == "popd":
                return None
            if os.path.basename(toks[0]) in _DOCKER_CLIS and _compose_globals_used(toks):
                return None
        envf = os.path.join(P, ".env")
        if os.path.lexists(envf):
            text = _i600_read(envf)
            if text is None or _COMPOSE_ENV_KEY_RE.search(text):
                return None
        for fn in _COMPOSE_FILE_NAMES:
            f = os.path.join(P, fn)
            if os.path.lexists(f):
                text = _i600_read(f)
                if text is None or re.search(r"^[\"']?name[\"']?\s*:", text, re.M):
                    return None
        roots = [r for r, _g in _trusted_repos()]
        if not roots:
            return None
        primary, name = roots[0], os.path.basename(P)
        if P not in roots or os.path.join(primary, ".claude", "worktrees", name) != P:
            return None
        # primary の名前の形は、下の「ほかのワークツリーと同じ形」でも止まるが、守る相手として明示しておく
        cn = _compose_name(name)
        guarded = {_compose_name(x) for x in _PROTECTED_WORKTREES} | {_compose_name(os.path.basename(primary))}
        if not cn or cn in guarded or [_compose_name(os.path.basename(r)) for r in roots].count(cn) != 1:
            return None
        return P
    except Exception:  # noqa: BLE001 — 読めないときは承認なしにしない
        return None


@functools.lru_cache(maxsize=None)
def _recent_backup(P: str) -> bool:
    """P の直下に、直近 _DEV_DB_BACKUP_MAX_AGE 秒以内の控え（backup_*.sql・backup_partial_* を除く・リンクでない普通の
    ファイル・空でない・末尾に完了の行）があるか。決まりの正は scripts/claude/db-backup.sh（置き場所・名前・完了の行）。
    読めないときは偽。"""
    try:
        now = time.time()
        for n in os.listdir(P):
            if not (n.startswith("backup_") and n.endswith(".sql")) or n.startswith("backup_partial_"):
                continue
            f = os.path.join(P, n)
            st = os.lstat(f)
            if not stat.S_ISREG(st.st_mode) or st.st_size == 0:
                continue
            if not (now - st.st_mtime <= _DEV_DB_BACKUP_MAX_AGE and st.st_mtime <= now + 300):
                continue
            with open(f, "rb") as fh:
                fh.seek(max(0, st.st_size - 4096))
                if _DEV_DB_BACKUP_DONE in fh.read():
                    return True
        return False
    except Exception:  # noqa: BLE001
        return False


def _dev_db_verdict(pcmd: str, reasons: list, net: dict):
    """危険な操作の理由が、すべて今いるワークツリーの開発の DB の操作か。候補でなければ None、候補で控えがあれば True、
    控えが無ければ False。net は _analyze か _safety_net の結果（devdata・danger_other・danger を持つ）。
    danger_other（印なし）と devdata（印つき）の 2 つで確かめるのは、わざとの二重の守り（TC-08 (b)・TC-FG4）。"""
    if not reasons or net["danger_other"] or any(x not in net["danger"] for x in reasons):
        return None
    if any(x not in net["devdata"] for x in reasons):
        return None
    P = _own_dev_db(pcmd)
    if not P:
        return None
    return _recent_backup(P)


def _rewritable_danger_ok(pcmd: str) -> bool:
    """DANGER_OK=1 を外したコマンド pcmd を、そのまま実行させてよいか（最初の語が _DANGER_OK_STRIP_HEADS のとき）。
    DANGER_OK を自分で読むもの（wt-remove.sh など）は外さない。"""
    m = re.match(r"\s*(\S+)", pcmd)
    return bool(m) and os.path.basename(m.group(1)) in _DANGER_OK_STRIP_HEADS


def _danger_gate(pcmd: str, raw: str, reasons: list, net: dict, danger_ok: bool):
    """危険な操作の理由があるときの扱い（精密判定と安全網で共通・I174・I725）。今いるワークツリーの開発の DB の操作は、
    控えがあれば戻る（通す）・無ければ控えを案内して止める。ほかは DANGER_OK=1 なら確認、無ければ止める。
    DANGER_OK=1 のときは、docker・git・gh の前置きを外した形を実行させる（外に出す型に当てる・I725）。"""
    global _REWRITE
    if not reasons:
        return
    dev = _dev_db_verdict(pcmd, reasons, net)
    if dev is False:
        _block(_DEV_DB_NO_BACKUP, raw)
    if danger_ok and _REWRITE is None and _rewritable_danger_ok(pcmd):
        _REWRITE = pcmd
    if dev is None:
        if danger_ok:
            _ask("DANGER_OK=1 付きの危険操作です。内容を確認して承認してください: " + " / ".join(reasons))
        _block(reasons[0], raw)


def _cmd_danger(c: dict) -> list:
    """単純コマンドの危険操作の理由（DANGER_OK=1 で人の承認）。"""
    toks = c["toks"]
    if not toks:
        return []
    head = os.path.basename(toks[0])
    r = []
    if _is_rm_rf(toks):
        r.append("rm -rf requires DANGER_OK=1")
    elif head == "rm" and (c.get("via_find") or c.get("via_xargs")):
        r.append("find -exec rm / xargs rm（find -delete と同じ一括削除）requires DANGER_OK=1")
    if head in ("git", "git.exe"):
        sub, args = _git_sub(toks)
        if sub == "reset" and "--hard" in args:
            r.append("git reset --hard requires DANGER_OK=1")
        # push は最上位の文字列でも判定しているが、入れ子のシェル（bash <<'X' … X・bash -c '…'）の中の push も
        # 単純コマンドごとに同じ判定を当てる（0-13 の bash との差分テストで見つかった見逃し）
        seg = shlex.join(toks)
        if c.get("genv"):
            seg = " ".join(f"{k}={shlex.quote(v)}" for k, v in c["genv"].items()) + " " + seg
        amb = bool(c.get("loc_ambiguous"))
        if c.get("cd"):
            seg = f"cd {shlex.quote(c['cd'])} ; {seg}"      # いちばんありそうな場所（書かれたとおりの cd の先）
        gopts = toks[1:toks.index(sub)] if sub in toks else []
        cfg = [gopts[i + 1] for i, t in enumerate(gopts[:-1]) if t == "-c"]
        if sub in ("checkout", "restore", "rm", "checkout-index", "read-tree", "mv"):
            chk = _git_revert_check(seg, bool(c.get("via_xargs") or c.get("via_find")), amb)
            if chk and chk[0] == "block":
                r.append(_revert_reason(chk[1]))
            elif chk:
                c["git_ask"] = chk[1]                        # 確認にする理由（_analyze が "git_unsure" に集める）
        # 設定で保護ブランチへの push・強制 push・確認なしの clean を起こす形
        pos = args[_skip_opts(args, ("-f", "--file", "--blob", "--type", "--default", "--comment"))
                    if sub == "config" else 0:]
        pos = [a for a in pos if not a.startswith("-")]
        if sub == "config" and len(pos) >= 2 and pos[0] in ("set",):
            pos = pos[1:]
        if sub == "config" and len(pos) >= 2 and _risky_git_cfg(pos[0], pos[1]):
            r.append(f"push の宛先・clean の確認を変える設定（{pos[0]}）requires DANGER_OK=1")
        # `-c remote.origin.mirror`（= を省くと真）も同じに読む
        if sub in ("push", "clean") and any(_risky_git_cfg(*(x.split("=", 1) if "=" in x else (x, "true"))) for x in cfg):
            r.append(f"push の宛先・clean の確認を変える設定（-c）付きの git {sub} requires DANGER_OK=1")
        if sub == "push":
            if _push_has_force(seg):
                r.append("force push requires DANGER_OK=1")
            if "--no-verify" in args:
                r.append("git push --no-verify requires DANGER_OK=1")
            if _push_deletes(args):
                # 確認にする理由（_analyze が "remote_ask" に集める）。手元に無いブランチの push 済みの作業は戻せない
                c["remote_ask"] = "リモートブランチの削除（git push --delete / -d / :<ブランチ> / --prune）"
        if sub == "commit" and _commit_no_verify(args):
            r.append("秘密情報の検査（pre-commit）を飛ばす git commit --no-verify / -n requires DANGER_OK=1")
        # -d / -x が無くても、追跡済みのディレクトリの中の追跡されていないファイル（未コミットの記録等）は消える
        if sub == "clean" and _has_short(args, "f", "--force") and not _has_short(args, "n", "--dry-run"):
            r.append("追跡されていないファイルの削除（git clean -f）requires DANGER_OK=1")
    # I725: 今いるワークツリーの開発の DB・Redis だけに効く理由（開発の DB の印）。ホストの compose の down -v・rm -v と、
    # compose のコンテナの中の DB・Redis の理由（接続先を指定する書き方は除く）だけに付ける。rm・git などには付けない
    dev = []
    dp = c.get("docker")
    if dp:
        subs, args = dp["subs"], dp["args"]
        if subs[:2] == ["compose", "down"] and _has_short(args, "v", "--volumes"):
            r.append("docker compose down -v/--volumes requires DANGER_OK=1")
            if not c["ctr"]:
                dev.append(r[-1])
        if subs[:2] == ["compose", "rm"] and _has_short(args, "v", "--volumes"):
            r.append("ボリュームごと削除（docker compose rm -v）requires DANGER_OK=1")
            if not c["ctr"]:
                dev.append(r[-1])
        if subs[:1] == ["volume"] and args[:1] and args[0] in ("rm", "remove", "prune"):   # remove は rm の別名
            r.append(f"ボリュームの削除（docker volume {args[0]}）requires DANGER_OK=1")
        if subs[:1] == ["system"] and args[:1] == ["prune"] and "--volumes" in args:
            r.append("ボリュームの削除（docker system prune --volumes）requires DANGER_OK=1")
    n_db = len(r)
    dj = _django_sub(toks)
    if dj:
        sub, args = dj
        pos = [a for a in args if not a.startswith("-")]
        if sub in ("flush", "sqlflush", "reset_db"):
            r.append(f"DB 全消去（{sub}）requires DANGER_OK=1")
        elif sub == "loaddata":
            r.append("既存データの上書き（loaddata）requires DANGER_OK=1")
        elif sub == "migrate":
            vals = {args[k + 1] for k, a in enumerate(args[:-1]) if a in ("--database", "--settings",
                                                                          "--pythonpath", "-v", "--verbosity")}
            if len([a for a in pos if a not in vals]) >= 2:
                r.append("マイグレーションの巻き戻し（migrate <app> <移動先>）requires DANGER_OK=1")
        elif sub == "seed_e2e" and "--flush" in args:
            r.append("DB 全消去（seed_e2e --flush）requires DANGER_OK=1")
        elif sub == "dbshell":
            sql = _sql_of(c)
            if (sql is not None and _sql_is_destructive(sql)) or c["stdin"] or c["piped"]:
                r.append("dbshell での破壊的 SQL・流し込み requires DANGER_OK=1")
    if head == "psql":
        sql = _sql_of(c)
        if sql is not None and _sql_is_destructive(sql):
            r.append("destructive SQL requires DANGER_OK=1")
        if _opt_values(toks[1:], ("-f", "--file"), cmd="psql") or c["stdin"] or c["piped"]:
            r.append("ダンプ・SQL ファイルの流し込み（psql -f / < / パイプ）requires DANGER_OK=1")
    if head == "dropdb":
        r.append("データベースの削除（dropdb）requires DANGER_OK=1")
    if head == "pg_restore" and _has_short(toks[1:], "c", "--clean"):
        r.append("既存データを消して復元（pg_restore --clean）requires DANGER_OK=1")
    if head == "redis-cli":
        text = " ".join(toks[1:] + [c["heredoc"] or "", c["herestr"] or ""])
        if re.search(r"\bflush(all|db)\b", text, re.I):
            r.append("Redis の全消去（FLUSHALL/FLUSHDB）requires DANGER_OK=1")
    db = r[n_db:]
    if head == "find" and "-delete" in toks:
        r.append("find -delete requires DANGER_OK=1")
    f = _code_findings(c)
    if f:
        r += [f"{why} requires DANGER_OK=1" for why in f[1]]
        if f[0] and "構文として読めないコード" not in f[3]:   # 正規表現の予備の判定は粗いので印を付けない（F7）
            db += [f"{why} requires DANGER_OK=1" for why in f[1] if why.startswith(_DEV_DB_CODE_KINDS)]
    # 接続先の指定の確かめ（_dev_conn_override）は、DB・Redis の理由があるときだけ行う
    if db and c["ctr"] and c["compose"] and not _dev_conn_override(c):
        dev += db
    c["devdata"] = dev
    return r

def _grep_recursive_secret(c: dict) -> bool:
    """grep -r が --include なしで .env を含むディレクトリを読むなら True（rg は .gitignore を守るので対象外）。"""
    args = c["toks"][1:]
    opts, pos = _getopt("grep", args)                # オプション・パターン・ディレクトリを表で 1 回に読む（I463）
    names = {n for n, _v in opts}
    if not names & {"-r", "--recursive", "-R", "--dereference-recursive"}:
        return False
    if "--include" in names:                         # --include も表で読む（I469）
        return False
    patterns = [v for n, v in opts if n in ("-e", "-f", "--regexp", "--file") and v is not None]
    if not patterns:
        patterns, pos = pos[:1], pos[1:]
    if not any(_ENV_NAME_HINT_RE.search(p) for p in patterns):
        return False                                 # .env の設定名に当たらない検索語なら秘密は出ない
    for d in (pos or ["."]):
        host = _resolve_exec_file(d, True, c["workdir"]) if c["ctr"] else os.path.abspath(d)
        if not host or not os.path.isdir(host):
            continue
        for _dirpath, _dirs, files in _walk_shallow(host, 2):
            if any(_SECRET_PATH_RE.search(f) and not f.endswith(".example") for f in files):
                return True
    return False

def _walk_shallow(top: str, depth: int):
    base = top.rstrip(os.sep).count(os.sep)
    for dirpath, dirs, files in os.walk(top):
        if dirpath.count(os.sep) - base >= depth:
            dirs[:] = []
        dirs[:] = [d for d in dirs if d not in ("node_modules", ".git", ".venv", "__pycache__")]
        yield dirpath, dirs, files

# ps の値を取るオプション（procps の短い形とまとめ書きの最後〔-eo〕・BSD 形式の 1 文字・長い形。BSD 形式のまとめ書き〔axo〕は
# 値の語〈root〉と見分けられないので見ない＝確認側・I454）
_PS_VALUE_OPT_RE = re.compile(r"-[A-Za-z]*[CGOUgopqstu]|[OUopqt]|--(sort|format|pid|ppid|user|group|tty|sid|cols|rows)")


def _cmd_external(c: dict) -> list:
    """単純コマンドの外部送信・秘密情報の理由（人の確認）。"""
    toks = c["toks"]
    if not toks:
        return []
    head = os.path.basename(toks[0])
    r = []
    dj = _django_sub(toks)
    if dj and dj[0] == "generate_ai_problems":
        r.append("OpenAI への送信（generate_ai_problems）")
    if dj and dj[0] == "sendtestemail":
        r.append("メール送信（sendtestemail）")
    if dj and dj[0] == "diffsettings":
        r.append("設定の表示（diffsettings は秘密情報を含む）")
    if head == "celery" and "call" in toks:
        r.append("celery タスクの起動（celery call）")
    if head == "curl" and any(_URL_EXTERNAL_RE.search(a) for a in toks[1:]):
        r.append("メール送信・OpenAI への送信を伴う API の呼び出し（curl）")
    f = _code_findings(c)
    if f:
        r += f[2]
        # 実行するものを指定した python（スクリプト名・-c・-m）では、パイプで流れるのはデータでコードではない。
        # 値を取るオプション（-W ignore・--check-hash-based-pycs default）の値はスクリプト名ではない（表で読む・I469 F7）。
        # ただし `python - 引数` と `python /dev/stdin` は標準入力（パイプの中身）をコードとして実行する
        script_arg = False
        if _PYTHON_RE.match(head) and not dj:
            opts, pos = _getopt("python", toks[1:])
            first = pos[0] if pos else None
            script_arg = any(n in ("-c", "-m") for n, _v in opts) \
                or (first is not None and first != "-" and not first.startswith(("/dev/", "/proc/")))
        if not f[0] and c["piped"] and not c["compose"] and not script_arg:
            r.append("パイプで流し込むコード（中身が見えない）")
    # 秘密のファイルを探す paths は位置引数に絞らない（grep -f .env x の .env を落とさない・I463）。パターンの有無だけ表で読む
    paths = [a for a in toks[1:] if not a.startswith("-")]
    if head in _PATTERN_FIRST and not _opt_values(toks[1:], ("-e", "-f", "--regexp", "--file"), cmd=head):
        paths = paths[1:]
    if head in _FILE_VALUE_OPTS:                     # くっつけた値（grep -f.env・--file=.env）も離した形と同じに探す（I469 F3）
        paths += _opt_values(toks[1:], _FILE_VALUE_OPTS[head], cmd=head)
    secret_path = any(_secret_path(a) for a in paths)
    if head in _SECRET_READERS and secret_path:
        r.append("秘密情報ファイルの読み出し")
    if head == "git" and _git_sub(toks)[0] in ("diff", "show", "blame", "cat-file", "grep") and secret_path:
        r.append("秘密情報ファイルの表示（git）")
    if c["stdin"] and _secret_path(c["stdin"]):
        r.append("秘密情報ファイルの読み出し（< で流し込み）")
    if head in ("grep",) and _grep_recursive_secret(c):
        r.append("秘密情報ファイルを含むディレクトリの再帰検索（grep -r。--include で絞るか rg を使う）")
    # 環境変数をまとめて表示する形（I444。ホストとコンテナで同じ）。env はコマンドを包むときは読み解きで外れるので、
    # 先頭に残った env は引数によらず表示（env -u X・env FOO=1・env -0）。ps は BSD 形式の e（英字だけの引数で、
    # 値を取るオプション〔-C node・-o etime・o etime・--sort etime〕の値は見ない・I454）。declare -x FOO=1 のような代入は表示ではない
    if head in ("printenv", "env") or (head == "set" and len(toks) == 1) \
            or (head == "ps" and any(re.fullmatch(r"[A-Za-z]*e[A-Za-z]*", a) and not _PS_VALUE_OPT_RE.fullmatch(p)
                                     for p, a in zip(toks, toks[1:]))) \
            or (head in ("export", "declare", "typeset")
                and (all(a.startswith(("-", "+")) for a in toks[1:]) or any(a in ("-p", "-px", "-xp") for a in toks[1:]))):
        r.append("環境変数（秘密情報を含む）の表示")
    if (c["ctr"] or head in ("echo", "printf")) and any(_SECRET_VAR_RE.search(a) for a in toks[1:]):
        r.append("秘密の環境変数の展開")
    if head == "gh" and (toks[1:3] == ["auth", "token"] or "--show-token" in toks
                         or (toks[1:3] == ["auth", "status"] and _has_short(toks[3:], "t"))):
        r.append("GitHub のトークンの表示")
    dp = c.get("docker")
    if dp:
        subs, args = dp["subs"], dp["args"]
        if subs[:2] == ["compose", "config"] and not any(
                a in ("--services", "--volumes", "--profiles", "--images", "--hash", "-q", "--quiet") for a in args):
            r.append("環境変数（秘密情報を含む）の表示（docker compose config）")
        if subs[-1:] == ["inspect"]:
            fmt = _opt_values(args, ("-f", "--format"))
            if not fmt or any(re.search(r"\bEnv\b|json\s+\.\s*\}\}|json\s+\.Config\s*\}\}", x) for x in fmt):
                r.append("環境変数（秘密情報を含む）の表示（docker inspect）")
        if subs[-1:] == ["cp"]:
            # I200 5-3: 取り出しはコピー元がコンテナ側のときだけ（ホスト→コンテナは _docker_cp_in_risky が見る）
            pos = _docker_cp_positional(args)
            if not pos or _is_container_ref(pos[0]):
                r.append("コンテナからのファイルの取り出し（docker cp）")
    return r

def _code_safe(c: dict) -> bool:
    """compose の中の Python コードが、見えていて、すべての呼び出しと import が一覧に入るなら True。"""
    f = _code_findings(c)
    return bool(f) and f[0] and not f[1] and not f[2] and not f[3]

def _playwright_test_args_safe(args: list) -> bool:
    """`npx playwright test` の後ろが、位置引数（ファイル・絞り込み）と範囲・表示だけを変える選択肢なら True（I187）。
    別のコード・書き先を指定する選択肢（--config・--output・--update-snapshots 等）や一覧外は False。"""
    k = 0
    while k < len(args):
        a = args[k]
        if not a.startswith("-"):
            k += 1
            continue
        name, eq, val = a.partition("=")
        if name in _PW_TEST_FLAGS and not eq:
            k += 1
            continue
        if name not in _PW_TEST_VALUE_OPTS:
            return False
        if not eq:
            if k + 1 >= len(args):
                return False
            val = args[k + 1]
            k += 1
        if name == "--reporter" and not re.fullmatch(r"[a-z,]+", val):   # 組み込みの reporter 名だけ
            return False
        k += 1
    return True

# --- I200: 危ない語の判定（docs/plans/open/plan_I200.md 5-1） ---
# 「安全と確認できない」だけを理由に一律で確認するのをやめ、(A) GitHub の破壊・(B) 復旧できない状態・(C) 秘密や
# 個人情報の流出につながる語が文字列のどこかにあるときだけ確認にする。粗い文字の一致で、シェルの動きは読まない
# （I179 の教訓）。脅威モデルは「事故」（意図的な回避は対象外・danger-ops.md）。語を足すのは事故の例が出たときだけ。
_RISKY_WORDS = (
    # (B) 消す・壊す（後ろ 4 つは、見張りの例外の経路で docker compose down -v 等を取りこぼさないため）
    "rm", "rmdir", "unlink", "rmtree", "remove(", "truncate", "drop", "delete", "flush", "destroy", "wipe",
    "shred", "mkfs", "dd", ".update(", "bulk_update", "down", "volume", "prune", "kill",
    # (A) GitHub
    "git", "gh", "push",
    # (C) 外部への送信・秘密情報
    "curl", "wget", "nc", "ncat", "ssh", "scp", "rsync", "requests", "urllib", "http.client", "httpx", "socket",
    "smtplib", "send_mail", "mail_admins", "email_user", "emailmessage", ".delay(", "apply_async", "openai",
    ".env", "environ", "printenv", "secret", "password", "token", "api_key",
    "dumpdata", "pg_dump", "pg_read",   # DB の中身をまとめて出す・DB のコンテナのファイルを読む（(C) 個人情報・秘密）
)
# 英数字で終わる短い語は、後ろも語の切れ目のときだけ当たる（dd が add に、git が digit に当たらないように）
_RISKY_SHORT = frozenset(("rm", "dd", "git", "gh", "nc", "ssh", "scp", "down", "kill"))


def _word_re(w: str, short: bool) -> str:
    """語の正規表現。英数字で始まる語は前が語の切れ目のときだけ、short なら後ろも切れ目のときだけ当たる。"""
    pre = r"(?<![A-Za-z0-9_])" if w[0].isalnum() else ""
    post = r"(?![A-Za-z0-9_])" if short else ""
    return pre + re.escape(w) + post


_RISKY_RE = [(w, re.compile(_word_re(w, w in _RISKY_SHORT), re.IGNORECASE)) for w in _RISKY_WORDS]


def _risky_words(text) -> list:
    """text に当たった危ない語の一覧（大文字・小文字を区別しない。引用符の中・本文・コメントも見る）。"""
    if not isinstance(text, str) or not text:
        return []
    return [w for w, rx in _RISKY_RE if rx.search(text)]


def _ask_if_risky(text: str, why: str):
    """I200: 読みきれない・判定に失敗したときの共通の扱い。危ない語があれば確認（_ask は戻らない）、無ければ戻る。"""
    found = _risky_words(text)
    if found:
        _ask(f"{why}。危ない語（" + "・".join(found) + "）があるので、内容を確認してください。")


def _read_limited(path: str, limit: int):
    """普通のファイルで limit 以下なら中身（utf-8・読めない文字は置き換え）。それ以外・読めなければ None。"""
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > limit:
            return None
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


_CTR_SCRATCH = "/tmp/"   # コンテナの中で書いてよい場所（/app/ は手元の backend/・frontend/ に bind mount されている）
_CP_READ_LIMIT = 1024 * 1024
# 書き出し先を値で受ける形（pytest --junitxml=/app/r.xml）。粗い判定で、よく使う読む場所の指定だけ除く（I454・I463 F6）
_OPT_READ_PATH = ("rootdir", "confcutdir", "cov", "cov-config", "ignore", "ignore-glob", "deselect")
_OPT_PATH_RE = re.compile(r"--(?!(?:" + "|".join(map(re.escape, _OPT_READ_PATH)) + r")=)[\w-]+=/")


def _container_risky(c: dict, text: str) -> list:
    """I200: コンテナ内の単純コマンドを確認にする理由（無ければ []）。環境変数の表示は _cmd_external が見る（I444）。
    /tmp/ 以外へ書き込むとき（リダイレクト・_write_targets・`--opt=/絶対パス` の値）は常に確認（I454）。危ない語が当たっても
    通す形（_container_safe）でなければ、コマンドの語・ヒアドキュメント・here-string・読める Python コードの危ない語も見る。
    パイプ・標準入力・読みきれない書き方では、流し込まれる中身が見えないので、コマンド全体の文字列も見る。"""
    reasons = []
    vals = [a.split("=", 1)[1] for a in c["toks"][1:] if _OPT_PATH_RE.match(a)]
    if any(not _in_scratch(t) for t in c["write_to"] + _write_targets(c["toks"]) + vals):
        reasons.append("コンテナの /tmp/ 以外への書き込み")
    if _container_safe(c):
        return reasons
    parts = [" ".join(c["toks"]), c["heredoc"] or "", c["herestr"] or ""]
    try:
        code = _python_code_raw(c)
    except Exception:  # noqa: BLE001 — 読めなければ語の判定だけにする（コード全体の文字列は parts に入っている）
        code = None
    if isinstance(code, str):
        parts.append(code)
    if c["piped"] or c["stdin"] or c["note"]:
        parts.append(text)
    found = _risky_words("\n".join(parts))
    return reasons + (["危ない語: " + "・".join(found)] if found else [])


def _in_scratch(path: str) -> bool:
    """コンテナのパスが /tmp/ の下か（.. を正規化してから見る。/tmp/../app/x は /tmp/ の外・コードレビューの F4）。"""
    return posixpath.normpath(path).startswith(_CTR_SCRATCH)


def _docker_cp_positional(args: list) -> list:
    return [a for a in args if not a.startswith("-")]


def _is_container_ref(arg: str) -> bool:
    """docker cp の <コンテナかサービス>:<パス> の形か（Windows のドライブ C:\\ は除く）。"""
    return ":" in arg and not re.match(r"^[A-Za-z]:[\\/]", arg)


def _docker_cp_in_risky(args: list) -> list:
    """I200 5-3: ホスト→コンテナの docker cp を確認にする理由（無ければ []）。取り出し（コンテナ→ホスト）は
    _cmd_external が扱うのでここでは見ない。コピー先が /tmp/ 以外・コピー元の中身に危ない語・中身を読めないとき。"""
    pos = _docker_cp_positional(args)
    if len(pos) < 2:
        return ["コピーの向きを読めない"]
    src, dst = pos[0], pos[-1]
    if _is_container_ref(src):
        return []
    reasons = []
    dst_path = dst.split(":", 1)[1] if _is_container_ref(dst) else dst
    if not _in_scratch(dst_path):
        reasons.append("コンテナの /tmp/ 以外への書き込み")
    body = _read_limited(src, _CP_READ_LIMIT)
    if body is None:
        reasons.append("コピー元の中身を読めない")
    elif _risky_words(body):
        reasons.append("コピー元の中身の危ない語: " + "・".join(_risky_words(body)))
    return reasons


# --- I200 5-4: ワークフローと pre-commit の設定の編集は、前と後の中身を比べて、語が増えた（減った）ときだけ確認 ---
_EDIT_READ_LIMIT = 2 * 1024 * 1024
_WF_WORDS = ("secrets", "write", "id-token", "pull_request_target", "workflow_run", "curl", "wget", "nc",
             "github.event.", "github.head_ref")
_WF_SHORT = frozenset(("nc", "curl", "wget", "secrets"))
_PC_MORE = ("exclude", "skip", "stages", "files:", "types")


def _count(word: str, text: str, short: bool = False) -> int:
    return len(re.findall(_word_re(word, short), text or "", re.IGNORECASE))


def _edit_kind(path: str):
    """'wf'（.github/workflows/ の yml）・'pc'（.pre-commit-config.yaml）・None。パスは realpath で正規化し、
    小文字にそろえて照合する（/mnt/c の上は大文字・小文字を区別しないので、.GitHub/Workflows/ci.YML でも同じファイル。
    区別するファイルシステムでは確認が少し増えるだけ＝安全側）。"""
    ap = os.path.realpath(os.path.abspath(path)).replace(os.sep, "/").lower()
    if "/.github/workflows/" in ap and ap.endswith((".yml", ".yaml")):
        return "wf"
    if posixpath.basename(ap) == ".pre-commit-config.yaml":
        return "pc"
    return None


def _edit_before_after(tool: str, ti: dict, path: str):
    """書き換えの前と後の中身。今の中身を読めない・置き換えの前の文字が見つからないときは、
    前を空・後を書き足す文字だけにする（語が新しく出れば確認＝安全側）。"""
    cur = "" if not os.path.lexists(path) else _read_limited(path, _EDIT_READ_LIMIT)
    if tool == "Write":
        content = ti.get("content") if isinstance(ti.get("content"), str) else ""
        return cur or "", content
    if tool == "MultiEdit":
        edits = ti.get("edits") if isinstance(ti.get("edits"), list) else []
    else:
        edits = [ti]
    news = "\n".join(str(e.get("new_string") or "") for e in edits if isinstance(e, dict))
    if cur is None:
        return "", news
    after = cur
    for e in edits:
        old, new = (e.get("old_string"), e.get("new_string")) if isinstance(e, dict) else (None, None)
        if not isinstance(old, str) or not isinstance(new, str) or (old and old not in after):
            return "", news
        after = after.replace(old, new) if e.get("replace_all") else after.replace(old, new, 1)
    return cur, after


def _edit_risky(tool: str, ti: dict, path: str):
    """I200 5-4: 確認にする理由（無ければ None）。"""
    kind = _edit_kind(path)
    if kind is None:
        return None
    before, after = _edit_before_after(tool, ti, path)
    if kind == "wf":
        more = [w for w in _WF_WORDS if _count(w, after, w in _WF_SHORT) > _count(w, before, w in _WF_SHORT)]
        if more:
            return ("ワークフローの書き換えで、秘密情報・権限・外部送信・外から入る値に関わる語が増えました（"
                    + "・".join(more) + "）。秘密情報が外に出うる書き換えか確認してください（I200）。")
        return None
    reasons = []
    if _count("detect-secrets", after) < _count("detect-secrets", before):
        reasons.append("detect-secrets が減った")
    reasons += [f"{w} が増えた" for w in _PC_MORE if _count(w, after) > _count(w, before)]
    if _count(".secrets.baseline", after) != _count(".secrets.baseline", before):
        reasons.append(".secrets.baseline の指定が変わった")
    if reasons:
        return ("pre-commit の設定の書き換えで、秘密の検査を弱めうる変更があります（" + "・".join(reasons)
                + "）。確認してください（I200）。")
    return None


def _container_safe(c: dict) -> bool:
    """I444: 危ない語が当たっても通す docker compose exec|run の中の形（引数に語が出やすい、(A)〜(C) を起こさない操作）。
    テスト・lint・依存の情報・読み取りの manage.py・中身が見えて危険のない Python・読み取りの SQL・ローカル宛ての curl・
    パイプの受け手の絞り込み。打ち消すのは危ない語の理由だけで、/tmp/ 以外への書き込みは _container_risky が常に見る（I454）。"""
    toks = c["toks"]
    if c["note"] or c["herestr"] is not None or not toks:
        return False
    head, rest = os.path.basename(toks[0]), toks[1:]
    if c["piped"]:                             # パイプの受け手は読むだけの絞り込みだけ（pytest … | tail）
        return head in _PIPE_FILTERS and not (head == "sort" and any(a.startswith(("-o", "--output")) for a in rest)) \
            and not (head == "uniq" and len([a for a in rest if not a.startswith("-")]) > 1)
    dj = _django_sub(toks)
    if dj:
        if dj[0] == "dbshell":
            sql = _sql_of(c)
            return sql is not None and _sql_is_safe_read(sql)
        return _code_safe(c) if dj[0] == "shell" else dj[0] in _SAFE_MANAGE
    if c["heredoc"] is not None and head != "psql" and not _PYTHON_RE.match(head):
        return False
    fix = any(a.startswith(("--fix", "--unsafe-fixes", "--basetemp")) for a in rest)
    if head in ("pytest", "flake8", "bandit", "pip-audit", "mypy", "eslint", "tsc", "jest"):
        return not fix
    if head == "ruff":                         # format は書き換えないとき（--check・--diff）だけ
        return (rest[:1] == ["check"] and not fix) or (rest[:1] == ["format"] and ("--check" in rest or "--diff" in rest))
    if _PYTHON_RE.match(head):
        opts = _getopt("python", rest)[0]              # -m より前のインタプリタのオプションは表で読み飛ばす（I463）
        if opts[-1:] in ([("-m", "pytest")], [("-m", "flake8")], [("-m", "mypy")]):
            return True
        if rest[:1] in (["--version"], ["-V"]):
            return True
        return _code_safe(c)
    if head == "pip":
        return rest[:1] in (["freeze"], ["list"], ["show"], ["check"]) or rest[:2] == ["index", "versions"]
    if head == "npm":
        return rest[:1] in (["test"], ["ls"], ["outdated"], ["view"]) or rest[:2] in (["run", "lint"], ["run", "test"]) \
            or (rest[:1] == ["audit"] and "fix" not in rest)
    if head == "npx":
        if rest[:2] == ["playwright", "test"]:          # I187: e2e サービスで範囲・表示だけを変えて流す E2E
            return c["compose"] and c.get("service") in _SAFE_COMPOSE_DEFAULT and _playwright_test_args_safe(rest[2:])
        return rest[:1] in (["tsc"], ["eslint"], ["jest"]) and not fix
    if head == "psql":
        if _opt_values(rest, ("-o", "--output", "-L", "--log-file", "-f", "--file"), cmd="psql") or c["stdin"]:
            return False
        sql = _sql_of(c)
        return sql is not None and _sql_is_safe_read(sql)
    if head == "curl":
        k, urls = 0, []
        while k < len(rest):
            a = rest[k]
            if _CURL_BAD_RE.match(a.split("=", 1)[0]):
                return False
            if a in _CURL_VALUE_OPTS:
                v = rest[k + 1] if k + 1 < len(rest) else ""
                if a in ("-o", "--output") and v != "/dev/null":
                    return False
                if a in ("-X", "--request") and v.upper() not in ("GET", "HEAD"):
                    return False
                k += 2
                continue
            if a.startswith("--"):
                if a not in ("--silent", "--show-error", "--fail", "--head", "--include", "--location",
                             "--insecure", "--verbose"):
                    return False
            elif a.startswith("-"):
                if not set(a[1:]) <= _CURL_FLAGS:
                    return False
            else:
                urls.append(a)
            k += 1
        return bool(urls) and all(re.match(r"https?://(localhost|127\.0\.0\.1|backend)(:\d+)?(/|$)", u) for u in urls)
    return False

def _describe(c: dict) -> str:
    s = " ".join(c["toks"])[:80]
    return f"{s}（{c['note']}）" if c["note"] else (s or "（コマンドなし）")

# 判定結果の一覧の欄（_analyze・_sn_judge・_safety_net で共通。_analyze だけは "unsure" も持つ）
# I725: devdata は危険な操作の理由のうち開発の DB の印の付いたもの、danger_other は印の無いもの（同じ文の理由が印つき・
# 印なしの両方から出ても、印なしが 1 つでもあれば承認なしにしない）
_NET_KEYS = ("danger", "external", "container", "git_unsure", "remote_ask", "devdata", "danger_other")

def _empty_net() -> dict:
    """安全網（_sn_judge・_safety_net）の空の判定結果。"""
    return {"hard": "", **{k: [] for k in _NET_KEYS}}

def _analyze(text: str) -> dict:
    """コマンド文字列の判定結果をまとめて返す（main から使う）。"""
    cmds = _parse(text)
    res = {**_empty_net(), "unsure": [], "git_update": []}
    # git を実行する場所が 1 つに決まるか（I174 0-15）。決まらなければ、場所に依存する git の判定は確認にする
    amb = _loc_ambiguous(text, cmds)
    cd = None
    for c in cmds:
        t = c["toks"]
        if not c["ctr"]:   # I615: ホストの git の更新（コンテナの中の git は対象外）
            res["git_update"] += _git_update_subs(t)
        d = None if c["ctr"] else _cd_target(t)
        if d is not None:
            cd = _join_dir(cd, d)
        c["cd"] = cd
        c["loc_ambiguous"] = amb
        res["hard"] = res["hard"] or _cmd_hard(c)
        d, e = _cmd_danger(c), _cmd_external(c)
        if c.get("git_ask"):
            res["git_unsure"].append(c["git_ask"])
        if c.get("remote_ask"):
            res["remote_ask"].append(c["remote_ask"])
        res["danger"] += d
        res["external"] += e
        dev = c.get("devdata") or []
        res["devdata"] += dev
        res["danger_other"] += [x for x in d if x not in dev]
        # I200: コンテナ内の操作は、/tmp/ 以外への書き込みと、危ない語が当たっても通す形（_container_safe）以外の危ない語で確認
        if c["compose"] and not d and not e:
            why = _container_risky(c, text)
            if why:
                res["container"].append(_describe(c) + "（" + "／".join(why) + "）")
        dp = c.get("docker")
        if not c["ctr"] and dp and dp["subs"][-1:] == ["cp"] and not e:
            why = _docker_cp_in_risky(dp["args"])
            if why:
                res["container"].append(_describe(c) + "（" + "／".join(why) + "）")
        # I200: 読み取りが代替経路に落ちた形（0-13）は、危ない語があるときだけ確認
        if c["note"] == "引用符が閉じていない":
            found = _risky_words(text)
            if found:
                res["unsure"].append("引用符が閉じていない・危ない語: " + "・".join(found))
    for k in _NET_KEYS + ("unsure",):
        res[k] = list(dict.fromkeys(res[k]))
    return res

# --- 安全網（plan_I174.md 0-12）: 精密判定が何も返さなかったコマンドの最後の層（確認に回すだけで止めない） ---
_SN_SEPS = frozenset((";", "&", "|", "&&", "||", "|&", ";;", "(", ")", "{", "}", "\n", "!", "`", "$"))
_SN_KEYWORDS = frozenset(("if", "then", "elif", "else", "while", "until", "do", "time", "coproc"))
_SN_WRAPPERS = frozenset(("sudo", "nohup", "env", "nice", "timeout", "xargs", "exec", "command", "builtin", "stdbuf",
                          "ionice", "setsid", "strace", "ltrace", "parallel", "watch", "flock", "busybox"))
_SN_KEYWORDS_EXTRA = ("function",)              # function f { ... } の f はコマンドではないが、{ で位置が戻る

def _sn_judge(seg: list, cds: tuple = ()) -> dict:
    """コマンドの位置から始まる 1 つのコマンドを、精密判定にかけ直した結果（_analyze と同じ形。独自の見分け方は持たない）。
    引用符の中の $( )・`...`・ヒアドキュメントを含むコマンドは、組み直すと意味が変わる（中身が見えない扱いになる）うえ、
    精密判定が中身を読んで判定済みなので、かけ直さない。"""
    if any("$(" in t or "`" in t or "__HEREDOC_" in t for t in seg):
        return _empty_net()
    # 手前の cd を付けて、git の場所の判定に引き継ぐ（場所が 1 つに決まらなければ _analyze が確認側に倒す）
    # `&&` でつなぐ（`;` だと、組み立て直した文字列が「cd が条件付き」の形に見えて余計な確認になる）
    return _analyze(" && ".join([shlex.join(c) for c in cds] + [shlex.join(seg)]))

def _safety_net(text: str) -> dict:
    """文法に依存しない区切り（区切り記号・予約語・包むコマンド）でコマンドの位置を見つけ、そこから始まる各コマンドを
    精密判定にかけ直した結果を、_analyze と同じ形（hard / danger / external / container）でまとめて返す。
    精密判定が読み落とした文法（function の本体・coproc・プロセス置換 <( ) の中 等）を素通しにしないための最後の層。
    ヒアドキュメントの本文・引用符の中・コメントは見ない。"""
    body = _strip_comments(_cut_heredocs(text))
    lex = shlex.shlex(body, posix=True, punctuation_chars=";&|()<>\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        toks = []
        for t in lex:
            toks += _split_ops(t)
    except ValueError:
        toks = body.split()
    # git_unsure（確認）も集める。捨てると、確認に回した形が安全網の経路で素通しになる（I174 0-15）
    res, i, at_cmd = _empty_net(), 0, True
    cds = []
    while i < len(toks):
        t = toks[i]
        if t in ("<", ">") and i + 1 < len(toks) and toks[i + 1] == "(":
            i += 2                                          # プロセス置換 <( ) / >( ) の中はコマンド
            at_cmd = True
            continue
        if t in _SN_SEPS or t.startswith("$("):
            at_cmd = True
            i += 1
            continue
        if t[:1] in ("<", ">") or (t[:-1].isdigit() and t[-1:] in ("<", ">")) or re.fullmatch(r"\d*[<>]+&?\d*", t):
            i += 2                                          # リダイレクトと宛先は飛ばす
            continue
        if not at_cmd:
            at_cmd = t in ("-exec", "-execdir", "-ok", "-okdir")   # find -exec の後ろはコマンド
            i += 1
            continue
        base = os.path.basename(t)
        if _ENV_ASSIGN_RE.match(t) or base in _SN_KEYWORDS:
            i += 1                                          # コマンドの位置のまま
            continue
        if base in _SN_KEYWORDS_EXTRA:
            i += 2                                          # function と関数名
            continue
        if base in _SN_WRAPPERS:
            i += 1
            while i < len(toks) and (toks[i].startswith("-") or toks[i].isdigit() or _ENV_ASSIGN_RE.match(toks[i])):
                i += 1                                      # 包むコマンドのオプション・数値・VAR=値
            continue
        j = i
        while j < len(toks) and toks[j] not in _SN_SEPS:
            j += 1
        if _cd_target(toks[i:j]) is not None:
            cds.append(toks[i:j])
        an = _sn_judge(toks[i:j], tuple(cds))
        res["hard"] = res["hard"] or an["hard"]
        for k in _NET_KEYS:
            res[k] += an.get(k, [])
        at_cmd = False
        i += 1
    for k in _NET_KEYS:
        res[k] = list(dict.fromkeys(res[k]))
    return res

def _revert_reason(target: str) -> str:
    return (f"git checkout/restore would discard uncommitted changes in '{target}'. "
            f"Edit で戻すか、どうしても必要なら DANGER_OK=1 を前置してください。")

def _danger_reasons(pcmd: str) -> list:
    """DANGER_OK=1 で人の承認に切り替わる危険操作の理由を集める（該当なしは []）。
    pcmd は DANGER_OK=1 を外し、改行を保ったコマンド（読み解き用）。
    push 系の既存判定は、ヒアドキュメントの本文を除き、改行を区切りにしたテキストで行う（本文の誤反応を防ぐ）。"""
    cmd = _norm(re.sub(r"__HEREDOC_\d+__", " ", _strip_comments(_cut_heredocs(pcmd))).replace("\n", " ; "))
    reasons = []
    amb = _loc_ambiguous(pcmd)
    # I430: 保護ブランチ（develop/main）への push は GitHub のブランチ保護が止める（見張りの判定を消した）。
    # --all/--mirror は作業ブランチ（別のワークツリー・別のセッションの push 済みの作業）も上書き・削除しうるので残す
    if re.search(r"\bgit\b.*\bpush\b.*\s(--all|--mirror)\b", cmd, re.I):
        reasons.append("git push --all/--mirror pushes all refs incl. protected; requires DANGER_OK=1")
    # I083: pure _segments ベース
    if _push_has_force(cmd):
        reasons.append("force push requires DANGER_OK=1")
    target = _git_revert_target_on_dirty(cmd, ambiguous=amb)
    if target:
        reasons.append(_revert_reason(target))
    reasons += _analyze(pcmd)["danger"]
    return list(dict.fromkeys(reasons))

_ANSI_C_SIMPLE = {"n": "\n", "t": "\t", "r": "\r", "a": "\a", "b": "\b", "f": "\f", "v": "\v", "e": "\x1b",
                  "E": "\x1b", "\\": "\\", "'": "'", '"': '"', "?": "?"}

def _ansi_c_decode(text: str, j: int):
    """text[j:] を $'…' の中身として bash と同じ規則で展開し、(展開した文字列, 閉じの ' の位置) を返す。
    \\xHH・\\NNN（8 進）・\\uHHHH・\\UHHHHHHHH・\\n 等を展開する。知らないエスケープは bash と同じく \\ ごと残す。"""
    n, out = len(text), []
    while j < n and text[j] != "'":
        ch = text[j]
        if ch != "\\" or j + 1 >= n:
            out.append(ch)
            j += 1
            continue
        e = text[j + 1]
        if e in _ANSI_C_SIMPLE:
            out.append(_ANSI_C_SIMPLE[e])
            j += 2
        elif e in "xuU":
            width = {"x": 2, "u": 4, "U": 8}[e]
            m = re.match(r"[0-9A-Fa-f]{1,%d}" % width, text[j + 2:])
            if m:
                out.append(chr(int(m.group(0), 16)))
                j += 2 + len(m.group(0))
            else:
                out.append("\\" + e)
                j += 2
        elif e in "01234567":
            m = re.match(r"[0-7]{1,3}", text[j + 1:])
            out.append(chr(int(m.group(0), 8) & 0xFF))
            j += 1 + len(m.group(0))
        elif e == "c" and j + 2 < n:
            out.append(chr(ord(text[j + 2]) & 0x1F))  # \cX（制御文字）
            j += 3
        else:
            out.append("\\" + e)
            j += 2
    return "".join(out), j

def _second_of_pid(text: str, i: int) -> bool:
    """text[i] の $ が `$$`（プロセス番号）の 2 文字目か。そのときの直後の ' は $'…' の始まりではなく、普通の単一引用符
    （bash と同じ。`echo $$'x\\' ; …` を $'…' と読むと \\' で閉じないと誤解し、後ろのコマンドを引用の中と読み飛ばす）。
    直前に続く $ の数で決める（\\ でエスケープされた $ は数えない）。"""
    k = i
    while k > 0 and text[k - 1] == "$":
        k -= 1
    run = i - k
    b = k
    while b > 0 and text[b - 1] == "\\":
        b -= 1
    if run and (k - b) % 2 == 1:                     # 先頭の $ がエスケープされている（\$ は文字の $）
        run -= 1
    return run % 2 == 1

def _join_continuations(text: str) -> str:
    """bash と同じ規則で行の継続（\\ と改行）を取り除く（前後をそのままつなげる）。
    単一引用符の中・ヒアドキュメントの本文・コメントの中の \\ は継続ではないので残す
    （残さないと、本文の最後の行の \\ で終わりの行が吸収され、後ろのコマンドを本文として読み飛ばす）。"""
    out, i, n = [], 0, len(text)
    sq = dq = comment = False
    pending = []                                     # この行で始まるヒアドキュメント（タブを除くか, 終わりの語）
    while i < n:
        c = text[i]
        if c == "\n":
            out.append(c)
            i += 1
            comment = False
            if pending and not sq and not dq:
                for strip_tabs, delim in pending:    # 本文は終わりの行までそのまま写す
                    while i < n:
                        j = text.find("\n", i)
                        end = n if j < 0 else j + 1
                        line = text[i:end].rstrip("\r\n")
                        out.append(text[i:end])
                        i = end
                        if (line.lstrip("\t") if strip_tabs else line) == delim:
                            break
                pending = []
            continue
        if comment:
            out.append(c)
            i += 1
            continue
        if c == "\\" and not sq:
            if text.startswith("\n", i + 1):
                i += 2                                # 行の継続: \ と改行を取り除く
                continue
            if text.startswith("\r\n", i + 1):
                i += 2                                # bash では \ が CR だけを打ち消し、LF は区切りのまま
                continue
            out.append(text[i:i + 2])
            i += 2
            continue
        if c == "$" and not sq and not dq and text.startswith("$'", i) and not _second_of_pid(text, i):
            # ANSI-C 引用 $'…' は、bash と同じ規則でエスケープ（\x6d・\055・\n 等）を展開し、同じ文字列の "…" に
            # 書き換える（ほかの読み取りの処理が $'…' を知らず、\' で閉じたと読み違えて後ろを飲み込むため。
            # 展開しないと $'\x6dain'〔= main〕のような宛先や引数を別の文字列と読み違える）
            s, j = _ansi_c_decode(text, i + 2)
            for ch in ("\\", '"', "$", "`"):
                s = s.replace(ch, "\\" + ch)
            out.append('"' + s + '"')
            i = j + 1
            continue
        if c == "'" and not dq:
            sq = not sq
        elif c == '"' and not sq:
            dq = not dq
        elif c == "#" and not sq and not dq and (i == 0 or text[i - 1] in " \t\n;&|()<>"):
            comment = True
        elif c == "<" and not sq and not dq and text.startswith("<<<", i):
            out.append("<<<")                         # ヒアストリング（1 文字ずらして << と読み違えない）
            i += 3
            continue
        elif c == "<" and not sq and not dq and text.startswith("<<", i):
            m = _HEREDOC_RE.match(text, i)
            if m:
                pending.append((m.group(1) == "-", m.group(3)))
                out.append(m.group(0))
                i += len(m.group(0))
                continue
        out.append(c)
        i += 1
    return "".join(out)

_EVIDENCE_FILE_RE = re.compile(r"\.evidence/I[0-9]{3,}/[A-Za-z0-9._-]+")   # I187: Playwright MCP の書き先（I569: 番号は 3 桁以上）


def main():
    data = _load()
    tool_name = data.get("tool_name")
    if tool_name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        # I095: 別 worktree 配下への書込は禁止（パス未取得/境界不能も fail-safe で block）
        path = _edit_path(data)
        x = _cross_worktree(path) if path else None
        if x is True or x is None:
            _block_cross_worktree("編集", path)
        # I200: ワークフローと pre-commit の設定は、前と後の中身を比べて、秘密が外に出うる語・検査を弱める語が
        # 増えた（減った）ときだけ確認（設定の ask の一律の確認から移した）。.secrets.baseline は settings.json の ask
        why = _edit_risky(tool_name, data.get("tool_input") or {}, path) if path else None
        if why:
            _ask(why)
        sys.exit(0)
    # I187: Playwright MCP の保存（filename）はワークスペース内のどこにでも書け、Edit/Write の deny も効かない。
    # git に無い秘密情報（backend/.env 等）を上書きで失わないよう、書き先を .evidence/I###/ の直下に限る
    if str(tool_name or "").startswith("mcp__playwright__"):
        fname = (data.get("tool_input") or {}).get("filename")
        if fname is not None and (not isinstance(fname, str) or ".." in fname
                                  or not _EVIDENCE_FILE_RE.fullmatch(fname)):
            _block("Playwright MCP がファイルを書けるのは .evidence/I###/<名前> だけです"
                   "（docs/runbooks/frontend-verify.md）。", f"{tool_name} filename={fname!r}")
        sys.exit(0)
    if tool_name != "Bash":
        sys.exit(0)
    tool_input = data.get("tool_input") or {}
    raw = tool_input.get("command") or ""
    if not isinstance(raw, str) or not raw.strip():
        sys.exit(0)
    # I599: 先に起動役への付け替えを決めておき、下の確認（_ask）にも付ける。起動役の形の誤りは止め、
    # 承認の理由（test-session.sh）は最後に返す
    global _REWRITE
    _REWRITE, unreviewed_ask, unreviewed_block, analyze_as = _route(raw)
    if unreviewed_block:
        _block(unreviewed_block, raw)
    if analyze_as:      # 起動役の形は、同じ意味の `bash scripts/claude/<名前> …` として下の判定にかける
        raw = analyze_as

    # I174: 行の継続（\ の直後の改行）は、bash と同じく 1 つのコマンドとして読む（区切りの改行と取り違えると、
    # `git reset \⏎ --hard` が 2 つのコマンドに分かれて素通りする）
    raw = _join_continuations(raw)
    danger_ok = raw.lstrip().startswith("DANGER_OK=1 ")
    # I174: 判定は DANGER_OK=1 を外したコマンドで行う（先頭トークンで判定する eval / sh -c 等を
    # DANGER_OK=1 の前置で見逃さないため。DANGER_OK=1 の扱いは danger_ok で別に決める）。
    # 読み解き（_analyze）は改行を保ったコマンドで行う（ヒアドキュメントの本文と区切りを失わないため）。
    pcmd = re.sub(r"^\s*DANGER_OK=1[ \t]+", "", raw)
    # I710・I712: git・docker・gh のコマンドは、すべて許す形の一覧に照らす（I600 のファイルの中身を見る判定を含む。
    # DANGER_OK=1 でも外さない）。判定に失敗したときは、git・docker・gh の語があれば止める側に倒す
    try:
        i710 = _allow_reasons(pcmd)
    except Exception as e:  # noqa: BLE001
        i710 = [f"判定に失敗した（{type(e).__name__}）"] if re.search(r"\b(git|docker|docker-compose|gh)\b", pcmd) else []
    if i710:
        _block("許す形の一覧に無い git・docker・gh の形です" + _I710_DOC + ": " + " / ".join(i710)
               + "。値は変数でなくそのまま書く・パスは -- の後ろに書く・git・docker・gh は単体で流す（前置きの代入・time などの"
               "包みの語を付けない）。一時のリポジトリの git はスクリプトの中（bash <ファイル>）で、一覧に無い操作が要るときは"
               "人が ! で流してください", raw)
    # I430: Bash での別のワークツリー・primary への書き込みは、公式のサンドボックス（.claude/settings.json の sandbox。
    # 作業ディレクトリの外と .claude/worktrees/ には書けない）が止める。見張りの判定は消した（docs/runbooks/danger-ops.md）

    try:
        an = _analyze(pcmd)
    except Exception as e:                       # I200: 読み解けないときは、危ない語があるときだけ確認
        _ask_if_risky(raw, f"見張りがコマンドを読み解けませんでした（{type(e).__name__}）")
        _pass()

    # hard-block（DANGER_OK=1 でも解除しない）。I174: rm -rf はルート（/・/*）だけをここで止め、
    # それ以外の rm -rf は下の危険操作（DANGER_OK=1 で人の承認）で扱う。mkfs・dd・shred はコマンド名で判定する。
    if an["hard"]:
        _block(an["hard"], raw)

    # 危険操作（danger-ops.md）。I174: DANGER_OK=1 は素通しではなく人の承認（ask）に切り替える。
    # settings.json の ask ルールに頼らず、決定論的に人の承認を求める（CLAUDE.md 絶対ルール 4）。
    # I725: 理由がすべて今いるワークツリーの開発の DB の操作なら、控えがあれば通す（無ければ控えを案内して止める）。
    # DANGER_OK=1 の承認・通すときは、docker・git・gh の前置きを外した形を実行させる（外に出す型に当てる）
    _danger_gate(pcmd, raw, _danger_reasons(pcmd), an, danger_ok)

    # I430: fork の PR の取り込み（gh pr checkout・gh co）は .claude/settings.json の deny が、マージ・承認は GitHub の
    # ブランチ保護が止める。見張りの判定は消した

    # I174: 外部送信（メール・celery の起動・OpenAI）と秘密情報の表示は、データを壊さないが外へ出るため人の確認にする。
    external = an["external"]
    if external:
        _ask("外部への送信・秘密情報の表示を伴う操作です。確認してください: " + " / ".join(external))

    # I174→I200: コンテナ内の操作は、危ない語が当たっても通す形（_container_safe）に入らず、危ない語か /tmp/ 以外への書き込みがあるときだけ確認
    # （docker compose cp のホスト→コンテナも同じ基準）
    if an["container"]:
        _ask("コンテナ内の操作・コンテナへのコピーに、危ない語か /tmp/ 以外への書き込みがあります。"
             "確認してください: " + " / ".join(an["container"]))

    # I174 0-15: 場所・対象が 1 つに決まらない、未コミットの変更を消しうる git の操作は確認
    if an["git_unsure"]:
        _ask("未コミットの変更を消すかもしれない git の操作です（" + " / ".join(an["git_unsure"]) + "）。確認してください。")
    # I182: リモートブランチの削除は、手元に無いブランチの push 済みの作業を戻せないことがあるので確認
    if an["remote_ask"]:
        _ask("GitHub から戻せないことがある操作です（" + " / ".join(an["remote_ask"]) + "）。確認してください。")

    # I174 0-12: 安全網。上の精密判定がすべて素通しにしたコマンドでも、コマンドの位置ごとに精密判定をかけ直し、
    # 精密判定と同じ扱いにする（解除不可は停止・危険操作は停止〔DANGER_OK=1 なら確認〕・外部送信等は確認）。
    try:
        net = _safety_net(pcmd)
    except Exception as e:                       # I200: 安全網が読めないときは、危ない語があるときだけ確認
        # 語が無ければここで通す（下の an["unsure"] も危ない語があるときだけ入るので、見落としは無い）
        _ask_if_risky(raw, f"見張りが内容を読み切れませんでした（安全網の読み取りに失敗: {type(e).__name__}）")
        _pass()
    if net["hard"]:
        _block(net["hard"], raw)
    _danger_gate(pcmd, raw, net["danger"], net, danger_ok)
    if net["external"] or net["container"] or net["git_unsure"] or net["remote_ask"]:
        _ask("見張りが読み落としかけた書き方の中に、確認が必要な操作があります: "
             + " / ".join(net["external"] + net["container"] + net["git_unsure"] + net["remote_ask"]))
    # I174 0-13→I200: 読み取りが代替経路に落ちた形（引用符が閉じていない等）は、危ない語があるときだけ確認
    if an["unsure"]:
        _ask("見張りがコマンドを読みきれませんでした（" + " / ".join(an["unsure"]) + "）。確認してください。")

    # I599: test-session.sh に許可の表に無い引数を渡すときは承認。書き換えだけのときは許可の判定を変えずに
    # updatedInput だけを返す（permissionDecision を返さない。plan_I599.md 調査結果 6 のスパイク C）
    if unreviewed_ask:
        _ask(unreviewed_ask)
    git_inside = _git_update_inside(raw, an["git_update"])
    if git_inside:
        _block(git_inside, raw)
    _pass()

# --- 見張りの失敗を素通しにしない（I182 plan_I182.md 4-2） ---
# 時間切れ・起動失敗・異常終了（exit 0/2 以外）は、settings.json のフック設定（"timeout": 20・"onFailure": "block"）で
# Claude Code が止める（公式の仕組み）。ここでは、公式に同等の機能が無いメモリの上限と、例外を確認に倒す包みだけを持つ。
_MEM_LIMIT_BYTES = 512 * 1024 * 1024  # データ領域の上限（計測の最大 41MB の 10 倍以上）

def _install_limits():
    try:
        # RLIMIT_AS は使わない（I182 では見張りが呼ぶ gh〔Go〕が起動できなくなった。I430 で gh は呼ばなくなったが、
        # git などの子プロセスの仮想メモリの上限も締めつけるので RLIMIT_DATA のままにする）
        _, hard = resource.getrlimit(resource.RLIMIT_DATA)
        resource.setrlimit(resource.RLIMIT_DATA, (_MEM_LIMIT_BYTES, hard))
    except (ValueError, OSError):
        pass

def _fail_safe(e: BaseException):
    """判定中の例外を確認にする。理由は型名だけ（例外のメッセージにはコマンドの中身＝秘密情報が入りうる）。
    停止にしないのは、見張りの不具合で Edit まで止まり、Claude が見張りを直せなくなるのを避けるため。"""
    if isinstance(e, MemoryError):
        why = f"メモリの上限（{_MEM_LIMIT_BYTES // 1024 // 1024}MB）を超えた"
    else:
        why = f"判定中に失敗した（{type(e).__name__}）"
    # I200: Bash のコマンドが取り出せれば、危ない語が無いときは通す（読みきれないときと同じ基準）。
    # Edit 系・MCP・取り出せないとき・語の判定自体の失敗は、今までどおり確認（別 worktree への書き込みを素通しにしない）
    try:
        cmd = (_INPUT.get("tool_input") or {}).get("command") if _INPUT.get("tool_name") == "Bash" else None
        if isinstance(cmd, str) and cmd.strip():
            # I599: 付け替えを決める前に失敗したときは付け替えない（既定で中）。起動役の形の誤りは止める
            if _route(cmd)[2]:
                _block("起動役の形が正しくありません（I599）", cmd)
            _ask_if_risky(cmd, f"見張りが{why}ため、判定できませんでした")
            _pass()
    except SystemExit:
        raise
    except BaseException:  # noqa: BLE001 — 語の判定が失敗したら確認
        pass
    _ask(f"見張りが{why}ため、判定できませんでした。内容を確認してください。")

if __name__ == "__main__":
    _install_limits()
    try:
        main()
    except SystemExit:
        raise
    except BaseException as e:   # 例外・メモリ不足を素通し（exit 0/2 以外）にしない
        _fail_safe(e)
