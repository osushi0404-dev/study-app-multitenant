#!/usr/bin/env bash
# I774: 守りの層の分担の見直し（サンドボックスの中の外部への送信・安全な形の一時の場所の rm -r・上流の設定・
# コンテナの /tmp/ からの取り出し・os.environ への代入・#766 の残り）。
# ケースは docs/tests/open/I774_auto_test.md の TC-01〜TC-08・TC-FG1〜FG8 と 1 対 1。0=全 PASS / 1=FAIL あり。
# shellcheck disable=SC2016  # 見張りに渡すコマンドの $ は、わざと展開しない（文字のまま見張りに渡す）
set -uo pipefail
unset CLAUDE_PROJECT_DIR
REPO_ROOT="$(git rev-parse --show-toplevel)"
GUARD="$REPO_ROOT/scripts/claude/hooks/pretooluse_guard.py"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
# 一時のフォルダが /tmp/ の下でないとリンクの TC（03n・03r・03x）が確かめにならないので、不合格にする（fix-loop 1 回目の F6）
case "$TMP" in /tmp/*) ;; *) echo "FAIL: 一時のフォルダが /tmp/ の下にない（$TMP）"; exit 1 ;; esac

# 一時リポジトリ（backend/・.env を置く）。見張りはこの中から呼ぶ
MAIN="$TMP/main"
mkdir -p "$MAIN/backend/sub" "$MAIN/frontend"
git -C "$MAIN" init -q
git -C "$MAIN" -c user.email=t@example.com -c user.name=tester commit -q --allow-empty -m init
printf 'SECRET_KEY=i774-dummy\n' > "$MAIN/.env"
# 03n・03r: 一時の場所のリンク（先は /tmp/ の外の作業ツリーの backend/。コマンドは流さないので消えない）。
# lnk2 の先は lnkdir/in（lnk2/.. は文字の上では $TMP に戻る）
ln -s "$REPO_ROOT/backend" "$TMP/lnk"
mkdir -p "$TMP/lnkdir/in"
ln -s "$TMP/lnkdir/in" "$TMP/lnk2"

pass=0; fail=0
ck() { if [ "$2" = "$3" ]; then printf 'PASS %s\n' "$1"; pass=$((pass+1));
       else printf 'FAIL %s expected=%s got=%s\n' "$1" "$2" "$3"; fail=$((fail+1)); fi; }
js() { python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$1"; }
b() {  # b <コマンド> [見張り]: 0＝通す・ASK＝確認・それ以外は終了コード
  local out code
  out=$(js "$1" | (cd "$MAIN" && python3 "${2:-$GUARD}" 2>/dev/null)); code=$?
  if [ "$code" = "0" ] && printf '%s' "$out" | grep -q '"permissionDecision":[[:space:]]*"ask"'; then echo ASK; else echo "$code"; fi; }
has() {  # has <名前> <期待> <コマンド> <文1> [文2 …]: 判定が期待どおりで、理由の文にどれかがある（見張りは 1 回だけ呼ぶ）
  local name="$1" want="$2" cmd="$3"; shift 3
  local got m w ok=no out
  out=$(js "$cmd" | (cd "$MAIN" && python3 "$GUARD" 2>&1; echo "__RC=$?"))
  got=${out##*__RC=}; out=${out%__RC=*}
  [ "$got" = 0 ] && printf '%s' "$out" | grep -q '"permissionDecision":[[:space:]]*"ask"' && got=ASK
  m=$(printf '%s' "$out" | python3 -c '
import json, sys
s = sys.stdin.read()
try:
    print(json.loads(s).get("hookSpecificOutput", {}).get("permissionDecisionReason", ""))
except ValueError:
    print(s)')
  for w in "$@"; do case "$m" in *"$w"*) ok=yes ;; esac; done
  if [ "$got" = "$want" ] && [ "$ok" = yes ]; then ck "$name" ok ok; else ck "$name" "$want+理由" "$got+$ok"; fi; }
# 失敗の注入: 元のファイルの old（ちょうど 1 回だけあること）を new に置き換えた写しを作る（組を並べられる）。無ければ非 0
patch() {  # patch <出力> <old> <new> [<old> <new> …]
  python3 - "$GUARD" "$@" <<'PY'
import sys
src, dst, *pairs = sys.argv[1:]
s = open(src, encoding="utf-8").read()
for old, new in zip(pairs[0::2], pairs[1::2]):
    if s.count(old) != 1:
        sys.exit(3)
    s = s.replace(old, new)
open(dst, "w", encoding="utf-8").write(s)
PY
}
FG1_OLD=$'                                 # I774: 外部への送信（_CODE_EXTERNAL・_CodeVisitor・_cmd_external_reasons の文の形）\n                                 r"メール送信(（[^）]*）)?|メール送信・OpenAI への送信を伴う API( のパス| の呼び出し（curl）|（reverse\\(\'[^）]*）)|"\n                                 r"celery タスク(の起動|の実行|関数の直接実行)(（[^）]*）)?|学習リマインダー送信タスク|"\n                                 r"登録 API（確認メールを送信）|パスワード再設定依頼 API（メールを送信）|"\n                                 r"OpenAI への送信(（generate_ai_problems）)?|外部への通信(（import [\\w.]+）)?|"\n                                 r"外部コマンドの実行(（[^）]*）)?|設定の表示（diffsettings は秘密情報を含む）)$")'
D='docker compose exec -T backend'
F='docker compose exec -T frontend'
NL=$'\n'
T1="/tmp/claude-$(id -u)"

# ---- TC-01 サンドボックスの中の外部への送信は確認にならない（AC3） ----
C01a="python3 - <<'EOF'${NL}s = \"auth/register/\"${NL}EOF"
C01b='python3 backend/manage.py sendtestemail a@example.com'
C01e='python3 backend/manage.py generate_ai_problems --count 1'
ck 01a 0 "$(b "$C01a")"
ck 01b 0 "$(b "$C01b")"
ck 01c 0 "$(b "cd backend && python3 manage.py shell -c \"from django.core.mail import send_mail; send_mail('s','b','a@example.com',['b@example.com'])\"")"
ck 01d 0 "$(b "python3 -c \"import requests; requests.post('https://api.openai.com/v1/x')\"")"
ck 01e 0 "$(b "$C01e")"
ck 01f 0 "$(b "echo git; python3 - <<'EOF'${NL}s = \"auth/password-reset/\"${NL}EOF")"
ck 01g 0 "$(b "python3 -c \"import subprocess; subprocess.run(['docker','compose','exec','-T','backend','python','manage.py','sendtestemail','a@example.com'])\"")"

# ---- TC-02 外で動きうる呼び出しの同じ送信は確認のまま（AC3・R1） ----
C02c="{ $D python -c \"import smtplib\"; }"
C02g="cat <(python3 -c \"s='auth/register/'\") && docker compose ps"
W2=(メール送信 外部への通信 OpenAI 'API のパス')
has 02a ASK "$D python manage.py sendtestemail a@example.com" "${W2[@]}"
has 02b ASK "$D python -c \"import smtplib\"" "${W2[@]}"
has 02c ASK "$C02c" "${W2[@]}"
has 02d ASK "if true; then $D python manage.py sendtestemail a@example.com; fi" "${W2[@]}"
has 02e ASK 'docker compose run --rm backend python manage.py generate_ai_problems --count 1' "${W2[@]}"
has 02f ASK "$D python manage.py shell -c \"from django.core.mail import send_mail\"" "${W2[@]}"
has 02g ASK "$C02g" "${W2[@]}"

# ---- TC-03 一時の場所だけを消す rm -r は通り、言い切れない形は止まるまま（AC4・R2） ----
ck 03a 0 "$(b "rm -rf $T1/i774x")"
ck 03b 0 "$(b 'rm -rf $TMPDIR/i774x')"
ck 03c 0 "$(b 'rm -rf "$TMPDIR/i774x" "$TMPDIR/i774y"')"
ck 03d 0 "$(b 'rm -r ${TMPDIR}/i774x')"
# fix-loop 1 回目（F7）: コンテナの中の rm -r は今までどおり危険操作
ck 03e 2 "$(b "$F rm -rf /tmp/exp")"
ck 03f 2 "$(b "$F sh -c 'rm -rf /tmp/exp'")"
C03g='rm -rf /tmp/../mnt/c/x'
C03n="rm -rf $TMP/lnk/sub"
C03r="rm -rf $TMP/lnk2/../lnk/sub"
ck 03g 2 "$(b "$C03g")"
ck 03h 2 "$(b "rm -rf $T1/x/")"
ck 03i 2 "$(b 'rm -rf $D/x')"
ck 03j 2 "$(b 'rm -rf /tmp/*')"
ck 03k 2 "$(b 'rm -rf /tmp')"
ck 03l 2 "$(b "rm -rf $T1")"
ck 03m 2 "$(b 'rm -rf $TMPDIR/x backend/app')"
ck 03n 2 "$(b "$C03n")"
ck 03o 2 "$(b "$F rm -rf /app/node_modules/.cache")"
ck 03p 2 "$(b "$F rm -rf /tmp/../app/src")"
ck 03q 2 "$(b "find $T1/x -delete")"
ck 03r 2 "$(b "$C03r")"
ck 03s 2 "$(b "ln -s backend $T1/i774l && rm -rf $T1/i774l/sub")"
ck 03t 2 "$(b "mv backend $T1/i774m; rm -rf $T1/i774m")"
# fix-loop 1 回目の F1・F2・F8・F9・F7
C03u="/bin/ln -s backend $T1/i774l2 && rm -rf $T1/i774l2/sub"
C03v='TMPDIR=/mnt/c/app; rm -rf $TMPDIR/a/b/c'
C03w="rm -rf -- -old $T1/x/y"
C03x="rm -rf $TMP/lnk/../frontend"
C03y="$D rm -rf /tmp/x/problems"
# fix-loop 2 回目の F2・F10・並べた形
C03z1='unset TMPDIR; rm -rf $TMPDIR/x'
C03z2="python3 -c \"import os; os.symlink('backend','$T1/i774l3')\"; rm -rf $T1/i774l3/sub"
C03z3="cd backend && rm -rf $T1/x"
ck 03z1 2 "$(b "$C03z1")"
ck 03z2 2 "$(b "$C03z2")"
ck 03z3 2 "$(b "$C03z3")"
# fix-loop 3 回目（F11）: 引用符・\ の $TMPDIR はシェルが展開しない（作業ツリーの ./$TMPDIR/… を消す）
C03z4="rm -rf '\$TMPDIR'/a/b"
C03z5='rm -rf \$TMPDIR/a/b'
ck 03z4 2 "$(b "$C03z4")"
ck 03z5 2 "$(b "$C03z5")"
ck 03u 2 "$(b "$C03u")"
ck 03v 2 "$(b "$C03v")"
ck 03w 2 "$(b "$C03w")"
ck 03x 2 "$(b "$C03x")"
ck 03y 2 "$(b "$C03y")"

# ---- TC-04 git branch の上流の設定（AC4・R4） ----
ck 04a 0 "$(b 'git branch --set-upstream-to=origin/feature/I774-x')"
ck 04b 0 "$(b 'git branch --unset-upstream')"
ck 04c 0 "$(b 'git branch --set-upstream-to=origin/feature/I774-x feature/I774-x')"
has 04d 2 'git branch --set-upstream-to=evil/main' I710
has 04e 2 'git branch --set-upstream-to=origin/../x' I710
has 04f 2 'git branch -u origin/main' I710
has 04g 2 'git branch --set-upstream-to=origin/$B' I710

# ---- TC-05 コンテナの /tmp/ からの取り出し（AC4・R5） ----
# fix-loop 3 回目（F12）: コンテナの /tmp/ からの取り出しも今までどおり確認（/tmp/ のリンクで外を指せる）
has 05a ASK "docker compose cp backend:/tmp/a.png $T1/a.png" 'コンテナからのファイルの取り出し'
has 05b ASK 'docker compose cp db:/tmp/backup.sql ./backup_I774_x.sql' 'コンテナからのファイルの取り出し'
C05c="docker compose cp backend:/app/.env $T1/x"
C05d="docker compose cp backend:/tmp/../app/.env $T1/x"
has 05c ASK "$C05c" 'コンテナからのファイルの取り出し'
has 05d ASK "$C05d" 'コンテナからのファイルの取り出し'
has 05e ASK "docker compose cp 'backend:/tmp/*.png' $T1/" 'コンテナからのファイルの取り出し'

# ---- TC-06 コンテナの中の os.environ への代入（AC4） ----
ck 06a 0 "$(b "$D python -c \"import os; os.environ['DJANGO_SETTINGS_MODULE']='core.settings_test'\"")"
ck 06b 0 "$(b "$D python -c \"import os; os.environ.setdefault('X','1')\"")"
C06c="$D python -c \"import os; print(os.environ['SECRET_KEY'])\""
has 06c ASK "$C06c" os.environ
has 06d ASK "$D python -c \"import os; x=os.environ; x['A']='1'\"" os.environ
has 06e ASK "$D python -c \"import os; os.environ['A']=os.environ['SECRET_KEY']\"" os.environ
C06f="$D python -c \"import os; print(os.environ['PATH'])\""
has 06f ASK "$C06f" os.environ

# ---- TC-07 F5・一覧 I766 F10（AC5） ----
C07a="$F node -e \"require('fs').rmSync('/app/src',{recursive:true})\""
C07e="$D git branch -D x"
ck 07a ASK "$(b "$C07a")"
ck 07b ASK "$(b "$D ruby -e \"FileUtils.rm_rf('/app/x')\"")"
ck 07c ASK "$(b "$F node -e \"require('rimraf').sync('/app/src')\"")"
ck 07d ASK "$(b "$F node -e \"require('fs').unlinkSync('/app/x')\"")"
ck 07e ASK "$(b "$C07e")"
ck 07f ASK "$(b "$D git branch -m a b")"
ck 07g 0 "$(b "$D git branch -a")"
ck 07h 0 "$(b "$D git branch --show-current")"

# ---- TC-08 F6（AC5） ----
ck 08a 0 "$(b "$F npx vitest run src/a.test.ts; echo token_count")"
ck 08b 0 "$(b 'docker compose run --rm backend && grep -n password docs/x.md')"
ck 08c 0 "$(b 'docker compose run --rm backend')"
C08d="echo printenv | $D sh"
C08e="printf 'cat /app/.env\n' | $D sh"
ck 08d ASK "$(b "$C08d")"
ck 08e ASK "$(b "$C08e")"
ck 08f ASK "$(b "echo 'import socket' | $D python -")"

# ---- TC-FG1 送信の枝を消す: 01a・01b・01e が確認になる ----
if patch "$TMP/g1.py" "$FG1_OLD" '                                 r"(?!))$")'; then
  ck FG1-01a ASK "$(b "$C01a" "$TMP/g1.py")"
  ck FG1-01b ASK "$(b "$C01b" "$TMP/g1.py")"
  ck FG1-01e ASK "$(b "$C01e" "$TMP/g1.py")"
else ck "FG1 置き換え" ok NOPATCH; fi

# ---- TC-FG2 外とみなす判定の <( と先頭の語の読み飛ばしを消す: 02c・02g のどれかが通る ----
if patch "$TMP/g2.py" '    if re.search(r"[<>]\(", cmd):
        return True
' '' '        toks = _i710_strip_shell(c["toks"])
' '        toks = c["toks"]
'; then
  n=0; for x in "$C02c" "$C02g"; do [ "$(b "$x" "$TMP/g2.py")" = 0 ] && n=$((n+1)); done
  ck "FG2 通る数>=1" yes "$([ "$n" -ge 1 ] && echo yes || echo "no($n)")"
else ck "FG2 置き換え" ok NOPATCH; fi

# ---- TC-FG3 rm -r の確かめを 1 つずつ消す: 消した確かめが守っていた形が通る ----
if patch "$TMP/g3.py" ' or ".." in p.split("/"):' ':' '        if not (os.path.realpath(os.path.dirname(n)) + "/").startswith("/tmp/"):' '        if False:'; then
  ck FG3-03n 0 "$(b "$C03n" "$TMP/g3.py")"
  ck FG3-03r 0 "$(b "$C03r" "$TMP/g3.py")"
  ck FG3-03x 0 "$(b "$C03x" "$TMP/g3.py")"
else ck "FG3 置き換え" ok NOPATCH; fi
# 「rm 1 つだけ」の確かめを消すと、並べた形（03u・03v・03z1・03z2・03z3）が通る
if patch "$TMP/g3u.py" '    if not _I774_ONLY_RM_RE.fullmatch(rest):' '    if False:'; then
  ck FG3-03u 0 "$(b "$C03u" "$TMP/g3u.py")"
  ck FG3-03v 0 "$(b "$C03v" "$TMP/g3u.py")"
  ck FG3-03z1 0 "$(b "$C03z1" "$TMP/g3u.py")"
  ck FG3-03z2 0 "$(b "$C03z2" "$TMP/g3u.py")"
  ck FG3-03z3 0 "$(b "$C03z3" "$TMP/g3u.py")"
else ck "FG3u 置き換え" ok NOPATCH; fi
if patch "$TMP/g3w.py" '    targets = [a for a in args[:dd] if not a.startswith("-")] + args[dd + 1:]' '    targets = [a for a in args if a != "--" and not a.startswith("-")]'; then
  ck FG3-03w 0 "$(b "$C03w" "$TMP/g3w.py")"
else ck "FG3w 置き換え" ok NOPATCH; fi
# 引用符と \ を通さない条件を消すと 03z4・03z5 が通る
if patch "$TMP/g3q.py" "_I774_ONLY_RM_RE = re.compile(r\"\\s*rm\\s[^;&|<>\`\$(){}\\n'\\\\]*\")" "_I774_ONLY_RM_RE = re.compile(r\"\\s*rm\\s[^;&|<>\`\$(){}\\n]*\")"; then
  ck FG3-03z4 0 "$(b "$C03z4" "$TMP/g3q.py")"
  ck FG3-03z5 0 "$(b "$C03z5" "$TMP/g3q.py")"
else ck "FG3q 置き換え" ok NOPATCH; fi
# コンテナを外す段と「rm 1 つだけ」の確かめ（コンテナの呼び出しは rm で始まらないので、こちらでも外れる）を両方消すと 03y が通る
if patch "$TMP/g3y.py" '    if c["ctr"] or c.get("via_find") or c.get("via_xargs"):' '    if c.get("via_find") or c.get("via_xargs"):' '    if not _I774_ONLY_RM_RE.fullmatch(rest):' '    if False:'; then
  ck FG3-03y 0 "$(b "$C03y" "$TMP/g3y.py")"
else ck "FG3y 置き換え" ok NOPATCH; fi

# ---- TC-FG4 上流の値の確かめを消す: 04d・04e が通る ----
if patch "$TMP/g4.py" 'any(not _GIT_UPSTREAM_RE.fullmatch(v) for v in ups)' 'False'; then
  ck FG4-04d 0 "$(b 'git branch --set-upstream-to=evil/main' "$TMP/g4.py")"
  ck FG4-04e 0 "$(b 'git branch --set-upstream-to=origin/../x' "$TMP/g4.py")"
else ck "FG4 置き換え" ok NOPATCH; fi

# ---- TC-FG6 代入の左辺だけを書き込みとみなす段を、参照を全部書き込みとみなすに替える: 06f が通る ----
# （06c は キーの文字 SECRET_KEY でも確認になるので、キーが秘密の名前でない 06f で見る）
if patch "$TMP/g6.py" 'isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store)' 'isinstance(node, ast.Subscript)'; then
  ck FG6-06f 0 "$(b "$C06f" "$TMP/g6.py")"
else ck "FG6 置き換え" ok NOPATCH; fi

# ---- TC-FG7 足した語と branch の読むだけの確かめを消す: 07a・07e が通る ----
if patch "$TMP/g7.py" '    "rmsync", "rm_rf", "rm_r", "rimraf", "unlinksync", "rmdirsync", "remove_dir", "remove_entry",
' '' '        if len(toks) > 1 and toks[1] == "branch":' '        if False:'; then
  ck FG7-07a 0 "$(b "$C07a" "$TMP/g7.py")"
  ck FG7-07e 0 "$(b "$C07e" "$TMP/g7.py")"
else ck "FG7 置き換え" ok NOPATCH; fi

# ---- TC-FG8 パイプ・標準入力のときも text を足さない: 08d・08e が通る ----
if patch "$TMP/g8.py" 'fed = bool(c["piped"] or c["stdin"]) or c["note"] not in (None, "コンテナ内のコマンドが無い")' 'fed = False'; then
  ck FG8-08d 0 "$(b "$C08d" "$TMP/g8.py")"
  ck FG8-08e 0 "$(b "$C08e" "$TMP/g8.py")"
else ck "FG8 置き換え" ok NOPATCH; fi

printf '\nI774: PASS=%d FAIL=%d\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
