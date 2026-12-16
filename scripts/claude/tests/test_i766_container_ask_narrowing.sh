#!/usr/bin/env bash
# I766: 見張りの確認を「壊すもの・危ないもの以外は通す」で見直す（コンテナの中の確認を語から操作に・I762 の外し漏れ）。
# ケースは docs/tests/open/I766_auto_test.md の TC-01〜TC-05・TC-FG1〜FG7 と 1 対 1。0=全 PASS / 1=FAIL あり。
set -uo pipefail
unset CLAUDE_PROJECT_DIR
REPO_ROOT="$(git rev-parse --show-toplevel)"
GUARD="$REPO_ROOT/scripts/claude/hooks/pretooluse_guard.py"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# 一時リポジトリ（backend/・.env・backend/.env を置く）。見張りはこの中から呼ぶ
MAIN="$TMP/main"
mkdir -p "$MAIN/backend" "$MAIN/frontend"
git -C "$MAIN" init -q
git -C "$MAIN" -c user.email=t@example.com -c user.name=tester commit -q --allow-empty -m init
printf 'SECRET_KEY=i766-dummy\n' > "$MAIN/.env"
printf 'SECRET_KEY=i766-dummy\n' > "$MAIN/backend/.env"
printf 'import shutil  # rm password\n' > "$TMP/src.py"

pass=0; fail=0
ck() { if [ "$2" = "$3" ]; then printf 'PASS %s\n' "$1"; pass=$((pass+1));
       else printf 'FAIL %s expected=%s got=%s\n' "$1" "$2" "$3"; fail=$((fail+1)); fi; }
js() { python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$1"; }
b() {  # b <コマンド> [見張り]: 0＝通す・ASK＝確認・それ以外は終了コード
  local out code
  out=$(js "$1" | (cd "$MAIN" && python3 "${2:-$GUARD}" 2>/dev/null)); code=$?
  if [ "$code" = "0" ] && printf '%s' "$out" | grep -q '"permissionDecision":[[:space:]]*"ask"'; then echo ASK; else echo "$code"; fi; }
why() {  # why <コマンド> <理由の文>: 確認で、理由に文があれば ASK
  local out code
  out=$(js "$1" | (cd "$MAIN" && python3 "$GUARD" 2>/dev/null)); code=$?
  if [ "$code" = "0" ] && printf '%s' "$out" | python3 -c '
import json, sys
h = json.load(sys.stdin).get("hookSpecificOutput", {})
sys.exit(0 if h.get("permissionDecision") == "ask" and sys.argv[1] in h.get("permissionDecisionReason", "") else 1)' "$2"
  then echo ASK; else echo "no:$code"; fi; }
# 失敗の注入: 元のファイルの old（ちょうど 1 回だけあること）を new に置き換えた写しを作る。無ければ非 0
patch() {  # patch <出力> <old> <new>
  python3 - "$GUARD" "$@" <<'PY'
import sys
src, dst, old, new = sys.argv[1:]
s = open(src, encoding="utf-8").read()
if s.count(old) != 1:
    sys.exit(3)
open(dst, "w", encoding="utf-8").write(s.replace(old, new))
PY
}
D='docker compose exec -T backend'
DB='docker compose exec -T db'
M="$D python manage.py"

# ---- TC-01 壊しも送りもしないコンテナの中の形は通る（AC1） ----
T01=(
  "$M shell -c \"from accounts.models import User; User.objects.create_user(email='a@example.com', password='x')\""
  "$M seed_e2e --scenario login --password x"
  "$D some_unknown_cmd --token x"
  "$DB pg_dump -U postgres app"
  "$M dumpdata accounts"
  "$DB psql -U postgres -c \"DELETE FROM problems_problem WHERE id=1;\""
  "printf 'FLUSHALL\n' | docker compose exec -T redis redis-cli"
  "$D grep -rn socket_timeout /usr/lib"
  "$D pip download urllib3==1.26"
  "$D pip install requests"
  'docker compose run --rm --no-deps e2e-init'
  'docker compose run --rm --entrypoint ls backend -la'
  "$D rm -f /tmp/x"
  "$D git status"
  "$D kill 1"
  "docker compose cp $TMP/src.py backend:/tmp/x.py"
  "$DB psql -U postgres -c '\\dt'"
  "echo 'print(1)' | docker compose run --rm -T backend python -"
)
L01=(a b c d e f g h i j k l m n o p q r)
for i in "${!T01[@]}"; do
  # I766 F2: 01c（表に無い道具の引数の token）は、中身が見えないコードとして名前の語でも確認に戻した（変更前と同じ）
  if [ "${L01[$i]}" = c ]; then ck 01c ASK "$(b "${T01[$i]}")"; else ck "01${L01[$i]}" 0 "$(b "${T01[$i]}")"; fi
done

# ---- TC-02 壊すか送るコンテナの中の形は確認のまま（AC2）。理由の文も見る ----
W_DEL='コンテナの /tmp/ 以外の削除'
W_WR='コンテナの /tmp/ 以外への書き込み'
W_NET='コンテナの中の外への通信'
W_WORD='危ない語:'
ck 02a ASK "$(why "$D rm /app/.env" "$W_DEL")"
ck 02b ASK "$(why "$D unlink /app/x" "$W_DEL")"
ck 02c ASK "$(why "$D truncate -s0 /app/x" "$W_DEL")"
ck 02d ASK "$(why "$D sh -c 'echo hi > /app/x'" "$W_WR")"
ck 02e ASK "$(why "docker compose cp $TMP/src.py backend:/app/x" "$W_WR")"
ck 02f ASK "$(why "$D curl https://example.com" "$W_NET（curl）")"
ck 02g ASK "$(why "$D sh -c 'wget http://example.com'" "$W_NET（wget）")"
ck 02h ASK "$(why "$D nc example.com 80" "$W_NET（nc）")"
ck 02i ASK "$(why "$D ssh example.com" "$W_NET（ssh）")"
ck 02j ASK "$(why "echo 'import socket' | $D python -" "$W_WORD")"
ck 02k ASK "$(why "$DB psql -c \"\\! curl http://example.com\"" "$W_WORD")"
ck 02l ASK "$(why "$DB psql -U postgres -c 'TRUNCATE x' -c '\\! find /app -delete'" "$W_WORD")"
ck 02m ASK "$(why "$DB psql -c \"select pg_read_file('/etc/passwd')\"" 'DB のコンテナのファイルの読み出し')"
ck 02n ASK "$(why "$D python -c \"import urllib.request; urllib.request.urlopen('https://example.com')\"" '外部への通信（import urllib）')"
ck 02o ASK "$(why "$D ruff format .env" '秘密のファイル（.env 等）')"
ck 02o2 ASK "$(why "$D chmod 600 .env" '秘密のファイル（.env 等）')"
ck 02p ASK "$(why "$D rm /tmp/../app/x" "$W_DEL")"
ck 02q ASK "$(why "$D rm x" "$W_DEL")"
# I766 F1（review-gate）: 見張りが中身を読まない処理系のコードは、引数・ヒアドキュメントで渡しても語の判定を残す
T02r="$D perl -e \"unlink '/app/.env'\""
ck 02r ASK "$(why "$T02r" "$W_WORD")"
ck 02s ASK "$(why "docker compose exec -T frontend node -e \"require('child_process').execSync('rm -rf /app')\"" "$W_WORD")"
ck 02t ASK "$(why "$D ruby -e \"File.delete('/app/.env')\"" "$W_WORD")"
ck 02u ASK "$(why $'docker compose exec -T frontend node <<\'EOF\'\nrequire("fs").unlinkSync("/app/x")\nEOF' "$W_WORD")"
# I766 F4（review-gate）: 処理系を表で挙げない。Python・psql 以外の先頭の語はすべて中身の見えないコードに数える
ck 02v ASK "$(why "docker compose exec frontend ash -c 'rm -rf /app/src'" "$W_WORD")"
ck 02w ASK "$(why "docker compose exec -T frontend nodejs -e \"require('fs').unlinkSync('/app/x')\"" "$W_WORD")"
T02x="$D lua -e \"os.remove('/app/x')\""
ck 02x ASK "$(why "$T02x" "$W_WORD")"
# git は表に入れる（AC1 の git status は通す）。取り消せない git の形は止まるまま、設定でコードを動かせる書き方（-c）は確認
ck 02y 2 "$(b "$D git clean -fdx")"
ck 02z 2 "$(b "$D git reset --hard")"
ck 02za ASK "$(why "$D git -c core.pager=x log" "$W_WORD")"
# I766 F2（ユーザーの確認の後）: 中身の見えないコードでは名前の語も除かない（秘密を出す操作と区別できない）
ck 02zb ASK "$(why "echo printenv | $D sh" "$W_WORD")"
T02zc="printf 'cat /app/.env\n' | $D sh"
ck 02zc ASK "$(why "$T02zc" "$W_WORD")"
# I766 F9: git は読むだけの形（許す形の一覧）だけ通す
T02zd="$D git submodule foreach 'rm -rf /app'"
ck 02zd ASK "$(why "$T02zd" "$W_WORD")"
ck 02ze ASK "$(why "$D git rebase --exec x HEAD~1" "$W_WORD")"
ck 02zf ASK "$(why "$D git checkout -- ." "$W_WORD")"
ck 02zg ASK "$(why "$D git log --ext-diff -p" "$W_WORD")"
# 道具の表に、外部のコマンドを動かせる書き方を持つ道具を入れない（rg --pre・sort --compress-program）
ck 02zh ASK "$(why "$D rg --pre='rm -rf /app' x" "$W_WORD")"
ck 02zi ASK "$(why "$D sort --compress-program='rm -rf /app' x" "$W_WORD")"
ck 01s 0 "$(b "$D git log --oneline -3")"
ck 01t 0 "$(b "$D git diff --stat")"

# ---- TC-03 サンドボックスの中で動く呼び出しの秘密の表示は、git・gh・docker の語があっても通る（AC3） ----
T03a=$'python3 - <<\'EOF\'\nimport os\nprint(os.environ.get(\'X\'))  # git docker gh\nEOF'
T03b="python3 .claude/hooks/unreviewed.py check -- 'git commit -m x'; python3 -c 'import os; print(os.environ)'"
T03e='echo git; printenv'
ck 03a 0 "$(b "$T03a")"
ck 03b 0 "$(b "$T03b")"
ck 03c 0 "$(b 'grep -rn REACT_APP_ docker-compose.yml frontend/.env.development')"
ck 03d 0 "$(b 'cat .env # gh')"
ck 03e 0 "$(b "$T03e")"

# ---- TC-04 外で動きうる呼び出しの秘密の表示は確認のまま（AC4） ----
T04e="$D ls < <(declare +x)"
ck 04a ASK "$(b 'gh auth token')"
ck 04b ASK "$(b 'docker compose config')"
ck 04c ASK "$(b "$D cat .env")"
ck 04d ASK "$(b "$D printenv")"
ck 04e ASK "$(b "$T04e")"
ck 04f ASK "$(b "$D echo \$(ps -A e)")"
ck 04g ASK "$(b 'cat .env && docker compose config')"
ck 04h ASK "$(b "printenv; $D printenv")"

# ---- TC-05 危険操作は止まるまま（AC2・AC5） ----
ck 05a 2 "$(b "$D rm -rf /app/x")"
ck 05b 2 "$(b "$D find /app -delete")"
ck 05c 2 "$(b "$D python -c \"import os; os.remove('/app/x')\"")"
ck 05d 2 "$(b 'git diff -- .env')"

# ---- TC-FG1 最上位のコマンドを見る段を消す（語があれば外）: 03a・03b・03e が確認に戻る ----
LEAVE_OLD='    if re.search(r"[<>]\(", cmd):
        return True
'
if patch "$TMP/g_fg1.py" "$LEAVE_OLD" "    return True
"; then
  ck FG1-03a ASK "$(b "$T03a" "$TMP/g_fg1.py")"
  ck FG1-03b ASK "$(b "$T03b" "$TMP/g_fg1.py")"
  ck FG1-03e ASK "$(b "$T03e" "$TMP/g_fg1.py")"
else ck "FG1 置き換え" ok NOPATCH; fi

# ---- TC-FG2 <( )・>( ) を外とみなす行を消す: 04e が通る ----
if patch "$TMP/g_fg2.py" "$LEAVE_OLD" ''; then
  ck FG2-04e 0 "$(b "$T04e" "$TMP/g_fg2.py")"
else ck "FG2 置き換え" ok NOPATCH; fi

# ---- TC-FG3 削除の判定を消す: 02b・02c・02q が通る（02a は秘密のファイルの判定でも確認になるので使わない） ----
if patch "$TMP/g_fg3.py" '    if any(not _in_scratch(t) for t in dels):' '    if False:'; then
  ck FG3-02b 0 "$(b "$D unlink /app/x" "$TMP/g_fg3.py")"
  ck FG3-02c 0 "$(b "$D truncate -s0 /app/x" "$TMP/g_fg3.py")"
  ck FG3-02q 0 "$(b "$D rm x" "$TMP/g_fg3.py")"
else ck "FG3 置き換え" ok NOPATCH; fi

# ---- TC-FG4 通信のコマンドの判定を消す: 02f・02h・02i が通る ----
if patch "$TMP/g_fg4.py" '    if head in _CTR_NET_HEADS:' '    if False:'; then
  ck FG4-02f 0 "$(b "$D curl https://example.com" "$TMP/g_fg4.py")"
  ck FG4-02h 0 "$(b "$D nc example.com 80" "$TMP/g_fg4.py")"
  ck FG4-02i 0 "$(b "$D ssh example.com" "$TMP/g_fg4.py")"
else ck "FG4 置き換え" ok NOPATCH; fi

# ---- TC-FG5 --rm を除く段を消す: 01r（中身の見えないコードを docker compose run --rm で動かす）が確認になる ----
if patch "$TMP/g_fg5.py" 'body = re.sub(r"(?<!\S)--rm(?!\S)", " ", visible + ("\n" + text if fed else ""))' 'body = visible + ("\n" + text if fed else "")'; then
  ck FG5-01r ASK "$(b "${T01[17]}" "$TMP/g_fg5.py")"
else ck "FG5 置き換え" ok NOPATCH; fi

# ---- TC-FG6 psql のシェルを中身の見えないコードに入れる段を消す: 02k が通る ----
if patch "$TMP/g_fg6.py" '            and _PSQL_SHELL_RE.search(visible + ("\n" + text if fed else "")):' '            and False:'; then
  ck FG6-02k 0 "$(b "$DB psql -c \"\\! curl http://example.com\"" "$TMP/g_fg6.py")"
else ck "FG6 置き換え" ok NOPATCH; fi

# ---- TC-FG7 秘密のファイルを引数・書き先に取る形の判定を消す: 02o が通る ----
if patch "$TMP/g_fg7.py" '    if any(_secret_path(t) for t in toks[1:] + c["write_to"]):' '    if False:'; then
  # 02o（ruff）は表に無い道具なので語（.env）でも確認になる。表の道具の 02o2（chmod）で確かめる
  ck FG7-02o2 0 "$(b "$D chmod 600 .env" "$TMP/g_fg7.py")"
else ck "FG7 置き換え" ok NOPATCH; fi

# ---- TC-FG8 Python・psql・引数をコードとして動かさない道具（_CTR_PLAIN_HEADS）以外を中身の見えないコードに数える段を消す: 02r・02x が通る ----
if patch "$TMP/g_fg8.py" '    if not (_PYTHON_RE.match(head) or head == "psql"):
        return True
' ''; then
  ck FG8-02r 0 "$(b "$T02r" "$TMP/g_fg8.py")"
  ck FG8-02x 0 "$(b "$T02x" "$TMP/g_fg8.py")"
else ck "FG8 置き換え" ok NOPATCH; fi

# ---- TC-FG9 git の外部のコマンドにつながるオプションの段を消す: 02zg が通る ----
if patch "$TMP/g_fg9.py" '                    and not any(t.startswith(_CTR_GIT_RISKY_OPTS) for t in toks[2:]))' '                    )'; then
  ck FG9-02zg 0 "$(b "$D git log --ext-diff -p" "$TMP/g_fg9.py")"
else ck "FG9 置き換え" ok NOPATCH; fi

# ---- TC-FG10 git の許す形の一覧を何でも通す形にする: 02zd が通る ----
if patch "$TMP/g_fg10.py" '        return not (len(toks) > 1 and toks[1] in _CTR_GIT_READ_SUBS' '        return not (len(toks) > 1'; then
  ck FG10-02zd 0 "$(b "$T02zd" "$TMP/g_fg10.py")"
else ck "FG10 置き換え" ok NOPATCH; fi

# ---- TC-FG11 中身の見えないコードで名前の語を除く形に戻す: 02zc が通る ----
if patch "$TMP/g_fg11.py" '        found = [w for w in _risky_words(body) if w not in skip]' '        found = [w for w in _risky_words(body) if w not in skip and w not in (".env", "printenv")]'; then
  ck FG11-02zc 0 "$(b "$T02zc" "$TMP/g_fg11.py")"
else ck "FG11 置き換え" ok NOPATCH; fi

echo "pass=$pass fail=$fail"
[ "$fail" = 0 ]
