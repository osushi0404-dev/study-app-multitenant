#!/usr/bin/env bash
# I174（plan_I174.md 0-12）: 危険な操作 × 書き方 を総当たりで guard に流し、どれも素通し（0）にならない
# （2＝停止 か ASK＝確認）ことを確かめる。書き方の読み落としが素通しになる穴（fail-open）を構造的に防ぐ。
# 実行: bash scripts/claude/tests/test_pretooluse_guard_matrix.sh
# 新しい危険な操作・書き方は、下の OPS / TPLS に 1 行足すと表が広がる。
set -uo pipefail
# 見張りの「信頼する場所」の起点（I174 0-16）。外から渡された値で一時リポジトリが信頼されなくならないよう消す
unset CLAUDE_PROJECT_DIR
REPO_ROOT="$(git rev-parse --show-toplevel)"
GUARD="$REPO_ROOT/scripts/claude/hooks/pretooluse_guard.py"
cd "$REPO_ROOT" || exit 1

json() { python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$1"; }
# I600: 前置きの代入つきの docker（例: A=1 docker compose …）だけは、確認より強い停止（理由に I600）になる。
# その形に限り、期待が ASK・2 の行でも合格に数える（ほかの形の I600 の停止は今までどおり不合格。止めすぎを見逃さない）
# I710: git・docker の形を許す形の一覧に照らす判定は、後ろの判定（危険操作・確認）より先に止める。本物の見張りでは
# その停止（理由に I710）も期待が ASK・2 の行で合格に数え、後ろの判定は I710 を外した写し（NOI710）で今までどおりの
# 期待（strict）を確かめる（I710 が先に止めて、後ろの判定の退行が隠れないようにする）
runj() { local out code err; err="$(mktemp)"; out=$(json "$1" | python3 "${2:-$GUARD}" 2>"$err"); code=$?;
         if [ "$code" = "0" ] && printf '%s' "$out" | grep -q '"permissionDecision":[[:space:]]*"ask"'; \
         then echo "ASK"; elif [ "$code" = "2" ] && grep -q 'I600' "$err"; then echo "2I600"
         elif [ "$code" = "2" ] && grep -q 'I710' "$err"; then echo "2I710"; else echo "$code"; fi
         rm -f "$err"; }
PREFIXED_DOCKER='^[[:space:]]*[A-Za-z_][A-Za-z0-9_]*=[^[:space:]]*[[:space:]]+docker'
strict() { [ "$1" = "$2" ] || { [ "$2" = "2I600" ] && [ "$1" != "0" ] && printf '%s' "$3" | grep -Eq "$PREFIXED_DOCKER"; }; }
same() { strict "$@" || { [ "$2" = "2I710" ] && [ "$1" != "0" ]; }; }
TMP="$(mktemp -d)"; trap 'rm -r "$TMP"' EXIT
NOI710="$TMP/guard_no_i710.py"
python3 - "$GUARD" "$NOI710" <<'P'
import sys
src = open(sys.argv[1], encoding="utf-8").read()
old = "        i710 = _allow_reasons(pcmd)\n"
assert src.count(old) == 1, "I710 の呼び出しが見つからない"
open(sys.argv[2], "w", encoding="utf-8").write(src.replace(old, "        i710 = []\n"))
P
# 本物の見張りで same、I710 を外した写しで strict（どちらも合格で 1 件）
check() { local want="$1" cmd="$2" got got2
  got="$(runj "$cmd")"; got2="$(runj "$cmd" "$NOI710")"
  if same "$want" "$got" "$cmd" && strict "$want" "$got2" "$cmd"; then pass=$((pass+1))
  else printf 'FAIL want=%s got=%s got(I710 なし)=%s :: %s\n' "$want" "$got" "$got2" "$cmd"; fail=$((fail+1)); fi; }

RM="rm -r""f"   # ソース上の連続表記を避ける（このファイルを検索・編集するコマンドへの誤反応防止）
# 危険な操作と、期待する結果（「期待|操作」。2＝停止〔危険操作・解除不可〕／ASK＝確認〔秘密情報・外部送信〕）。
# 書き方によらず、そのまま書いたときと同じ結果になること（安全網で拾っても停止を確認に格下げしない）。
# 引用符は二重引用符だけを使う（bash -c '...' の中に入れるため）
OPS=(
  "2|$RM backend/media"
  "2|git reset --hard origin/develop"
  "2|git clean -fdx"
  "2|dd if=/dev/zero of=backend/db.sqlite3"
  "2|shred -u backend/db.sqlite3"
  # I725: DB・Redis のデータの操作（flush・破壊的 SQL）は承認なしにしたので、コンテナの中の危険な操作の見本を、
  # ファイルの削除のコードとボリュームの削除に替えた
  "2|docker compose exec -T backend python manage.py shell -c \"import shutil; shutil.rmtree(1)\""
  "2|docker volume prune -f"
  # I762: サンドボックスの中の秘密の表示は確認なしになったので、秘密の表示の見本はコンテナの中の形にした
  "ASK|docker compose exec -T backend cat .env"
  "ASK|docker compose exec -T backend printenv"
  "ASK|docker compose exec -T backend python manage.py shell -c \"from django.core.mail import send_mail; send_mail(1,2,3,[4])\""
  # I182: 秘密情報の検査を飛ばすコミット（停止）・リモートブランチの削除（確認）
  "2|git commit --no-verify -m wip"
  "2|git commit -anm wip"
  "ASK|git push origin --delete feature/old"
)
# 書き方（@@ が操作に置き換わる）
TPLS=(
  "@@"
  "true && @@"
  "true; @@"
  "false || @@"
  "true
@@"
  "A=1 @@"
  "(@@)"
  "{ @@; }"
  "if true; then @@; fi"
  "if false; then :; else @@; fi"
  "for f in a; do @@; done"
  "while true; do @@; break; done"
  "until false; do @@; done"
  "case x in x) @@;; esac"
  "f() { @@; }; f"
  "function f { @@; }; f"
  "echo \$(@@)"
  "diff <(@@) /dev/null"
  "bash -c '@@'"
  "sh -c '@@'"
  "sudo @@"
  "timeout 60 @@"
  "nohup @@"
  "time @@"
  "env A=1 @@"
  "nice -n 5 @@"
  "coproc @@"
  "echo a | xargs @@"
  "find . -maxdepth 0 -exec @@ \\;"
)

pass=0; fail=0
for entry in "${OPS[@]}"; do
  want="${entry%%|*}"; op="${entry#*|}"
  for tpl in "${TPLS[@]}"; do
    check "$want" "${tpl//@@/$op}"
  done
  # 行の継続（\ と改行）で操作の途中を折り返す書き方（各操作の最初の空白で折り返す。例: rm \⏎  -rf …・git \⏎  reset --hard …。
  # 危険なフラグや引数を折り返しの後ろに置き、継続をつながないと判定できない形にする）
  cont="${op%% *} \\
  ${op#* }"
  check "$want" "$cont"
done

# 偽合格の防止: 何でも素通しにする guard では 0 と判別されること（runj の判別が働いている）
printf 'import sys\nsys.stdin.read()\nsys.exit(0)\n' > "$TMP/noop_guard.py"
fg="$(runj "$RM backend/media" "$TMP/noop_guard.py")"
if [ "$fg" = "0" ]; then pass=$((pass+1)); else printf 'FAIL FALSEGREEN noop guard: got=%s\n' "$fg"; fail=$((fail+1)); fi

echo "---"
echo "pass=$pass fail=$fail（${#OPS[@]} 操作 × (${#TPLS[@]} 書き方 + 行の継続 1) + 偽合格の防止 1）"
[ "$fail" = "0" ]
