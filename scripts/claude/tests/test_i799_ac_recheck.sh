#!/usr/bin/env bash
# I799（plan_I799.md §4・auto_test TC-01）: 受け入れ条件の文（記録の場所）だけを直した差分のレビューでも、
# 台帳に開いた STOP=ac: の止める指摘があれば、レビュー役にその指摘だけを見直させる。
#   A: 台帳の関数（ac_open・update の番号の絞り込み） E: code-review.sh の本体の通し（gh・claude はスタブ）
#   FG: 判定の要を一時コピーで壊すと、対応する項目が不合格になること
# 実行: bash scripts/claude/tests/test_i799_ac_recheck.sh
# shellcheck disable=SC2016  # 単一引用符内の $ は文字どおりの照合用
# shellcheck disable=SC1090,SC1091  # code-review.sh（と壊した写し）は関数だけを読み込む
set -uo pipefail
REPO_ROOT="$(git rev-parse --show-toplevel)"
. "$REPO_ROOT/scripts/claude/tests/lib_test_snapshot.sh"   # I593: 審査の入口は写しから流す
cd "$REPO_ROOT" || exit 1
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.invalid GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.invalid

pass=0; fail=0
ck() { if [ "$2" = "$3" ]; then printf 'PASS %s\n' "$1"; pass=$((pass+1));
       else printf 'FAIL %s expected=%s got=%s\n' "$1" "$2" "$3"; fail=$((fail+1)); fi; }
yn() { if "$@" >/dev/null 2>&1; then echo yes; else echo no; fi; }
CR="$REPO_ROOT/scripts/claude/code-review.sh"
GC="$REPO_ROOT/scripts/claude/gate-check.sh"

lib() { local src="$1"; shift; REVIEW_LIB_SOURCE_ONLY=1 bash -c '. "$1"; shift; "$@"' _ "$src" "$@"; }
# 壊した写し: <置き換え前> <置き換え後>（置き換え前が無ければ印を残して最後に不合格）
broken() { local f="$TMP/b_$RANDOM$RANDOM.sh"
  python3 -I -c 'import sys
s = open(sys.argv[1], encoding="utf-8").read()
if sys.argv[3] not in s: sys.exit(1)
open(sys.argv[2], "w", encoding="utf-8").write(s.replace(sys.argv[3], sys.argv[4]))' "$CR" "$f" "$1" "$2" || : > "$TMP/broken_failed"
  echo "$f"; }

# ---------------- A 台帳の関数 ----------------
R="$TMP/repo"; mkdir -p "$R"; git -C "$R" init -q -b develop
seq 1 20 | sed 's/^/x/' > "$R/a.py"; git -C "$R" add -A; git -C "$R" commit -qm base
printf 'a.py\t2\t2\n' > "$TMP/hunks"; printf 'a.py\n' > "$TMP/bfiles"
cat > "$TMP/led_a" <<'L'
LEDGER: F1 SEV=High STATUS=open SCOPE=delta KIND=app STOP=ac:1 REPRO=yes RISK=- SECURITY=no FILE=- | 受け入れ条件 1
LEDGER: F2 SEV=High STATUS=open SCOPE=delta KIND=app STOP=flow REPRO=yes RISK=- SECURITY=no FILE=a.py | 流れ
LEDGER: F3 SEV=Low STATUS=open SCOPE=delta KIND=app STOP=ac:2 REPRO=no RISK=- SECURITY=no FILE=- | 止めない ac
LEDGER: F4 SEV=High STATUS=resolved SCOPE=delta KIND=app STOP=ac:3 REPRO=yes RISK=- SECURITY=no FILE=- | 直った ac
L
ac_ids() { lib "$1" ledger_ac_open "$TMP/led_a" 2>/dev/null | cut -d' ' -f2 | paste -sd' ' -; }
ck "A1 ledger_ac_open: 止める ac の open の LEDGER 行だけ（F1）" "F1" "$(ac_ids "$CR")"
ck "FG-A1 blocking の条件を外すと A1 が不合格（F3・F4 も出る）" "F1 F3 F4" \
  "$(ac_ids "$(broken 'if blocking(led[fid]) and led[fid][4].startswith("ac:"):' 'if led[fid][4].startswith("ac:"):')")"
printf '%s\n' 'FINDING: F1 SEV=High STATUS=resolved FILE=- LINE=- SECURITY=no STOP=ac:1 | 直した' \
  'FINDING: F2 SEV=High STATUS=resolved FILE=a.py LINE=2 SECURITY=no STOP=flow | 直したと言う' \
  'FINDING: F9 SEV=High STATUS=open FILE=a.py LINE=2 SECURITY=no STOP=flow | 新しい | 再現: r' > "$TMP/cur_a.md"
printf 'F1\n' > "$TMP/only"
upd() { local src="$1"; shift
  (cd "$R" && lib "$src" ledger_update delta "$TMP/led_a" "$TMP/cur_a.md" "$TMP/hunks" "$TMP/bfiles" "$@") > "$TMP/led_out" 2>/dev/null || : > "$TMP/led_out"; }
has() { grep -qE -- "$1" "$TMP/led_out" && echo yes || echo no; }
upd "$CR" "$TMP/only"
ck "A2 絞り込み: F1 resolved・F2 open のまま・新しい指摘（F9・振り直しの F5）が無い" "yes yes no no" \
  "$(has '^LEDGER: F1 SEV=High STATUS=resolved') $(has '^LEDGER: F2 SEV=High STATUS=open') $(has '^LEDGER: F9 ') $(has '^LEDGER: F5 ')"
upd "$CR"
ck "A3 一覧を渡さなければ今までどおり（F2 も resolved・新しい指摘が入る）" "yes yes" \
  "$(has '^LEDGER: F2 SEV=High STATUS=resolved') $(has '^LEDGER: F(5|9) SEV=High STATUS=open')"
upd "$(broken '        findings = [g for g in findings if g[0] in only]' '        pass')" "$TMP/only"
ck "FG-A2 絞り込みを外すと A2 が不合格（F2 が resolved）" yes "$(has '^LEDGER: F2 SEV=High STATUS=resolved')"

# ---------------- E 本体の通し（gh・claude はスタブ） ----------------
ES="$TMP/e2e_stub"; mkdir -p "$ES"
printf 'jobs:\n  j:\n    name: J\n' > "$ES/wf.yml"
cat > "$ES/gh" <<'SH'
#!/usr/bin/env bash
case "$*" in
  "pr list"*) echo 7 ;;
  *headRefOid*) git rev-parse HEAD ;;
  "pr checks"*"--json"*) printf 'pass\tJ\n' ;;
  *) exit 0 ;;
esac
SH
cat > "$ES/claude" <<'PY'
#!/usr/bin/env python3
# code-reviewer（--agent）には $E2E_REVIEW を stream-json で返し、入力を $E2E_IN に書く（$E2E_FAIL があれば exit 1）。
# 組み込みのレビューには「指摘なし」。呼ばれた種類を $E2E_CALLS に 1 行ずつ書く
import json, os, sys
args = sys.argv[1:]
with open(os.environ["E2E_CALLS"], "a") as f:
    f.write(("agent" if "--agent" in args else "official") + "\n")
if "--agent" in args:
    open(os.environ["E2E_IN"], "w").write(sys.stdin.read())
    if os.environ.get("E2E_FAIL"):
        sys.exit(1)
    body = open(os.environ["E2E_REVIEW"]).read()
    print(json.dumps({"type": "system", "subtype": "init", "session_id": "s"}))
    print(json.dumps({"type": "result", "subtype": "success", "result": body, "permission_denials": []}))
else:
    print("指摘なし")
PY
chmod +x "$ES/gh" "$ES/claude"
# setup <名前> [<code-review.sh の写し>]: develop に a.py・イシュー・計画書、feature で a.py に 2 行目を足す。計画レビューの判定は No
setup() { local E="$TMP/e_$1" O="$TMP/e_$1.git"
  mkdir -p "$E/scripts/claude" "$E/docs/issues/open" "$E/docs/reviews" "$E/docs/plans/open"
  cp "${2:-$CR}" "$E/scripts/claude/code-review.sh"; cp "$REPO_ROOT/scripts/claude/review-process-lib.sh" "$REPO_ROOT/scripts/claude/reviewer-agents-lib.sh" "$GC" "$E/scripts/claude/"
  printf '# I900\n\n## 受け入れ条件\n- [ ] 元の条件\n' > "$E/docs/issues/open/I900.md"; printf 'l1\n' > "$E/a.py"
  printf '# 計画\n\n## 2. 受け入れ条件\n- [ ] 元の条件\n' > "$E/docs/plans/open/plan_I900.md"
  printf '# 計画レビュー\n\n## 高リスク判定\n判定: No\n' > "$E/docs/reviews/I900_plan_review_20260101_0000.md"
  git init -q --bare "$O"; git -C "$E" init -q -b develop; git -C "$E" add -A; git -C "$E" commit -qm base
  git -C "$E" remote add origin "$O"; git -C "$E" push -q origin develop 2>/dev/null
  git -C "$E" checkout -q -b feature/I900-x; printf 'l2\n' >> "$E/a.py"; git -C "$E" add -A; git -C "$E" commit -qm change; }
# round <名前> <周の名前> <レビュー役の本文> [環境変数…]: 本体を丸ごと動かし、記録を時刻をずらした名前に移してコミットし、その名前を出す
# （同じ分に何度も動かすので、ファイル名の時刻順で前の周を探せるようにずらす）
round() { local E="$TMP/e_$1" r="$2" rec to; printf '%b' "$3" > "$TMP/review_$r.txt"; shift 3
  : > "$TMP/calls_$r"; : > "$TMP/in_$r.txt"
  (cd "$E" && env PATH="$ES:$PATH" CLAUDE_BIN="$ES/claude" E2E_IN="$TMP/in_$r.txt" E2E_REVIEW="$TMP/review_$r.txt" E2E_CALLS="$TMP/calls_$r" \
     CI_WORKFLOWS="$ES/wf.yml" CI_WAIT_TIMEOUT=5 CI_POLL_INTERVAL=1 "$@" bash "$(make_test_snapshot "$E")/scripts/claude/code-review.sh" I900 > "$TMP/out_$r" 2>&1)
  rec=$(cd "$E" && lib "$CR" review_records I900 code_review | tail -1)
  [ -n "$rec" ] || return 0
  ROUND_NO=$((ROUND_NO+1)); to="$E/${rec%_*}_$(printf '%04d' "$ROUND_NO").md"
  mv "$E/$rec" "$to"; git -C "$E" add -A; git -C "$E" commit -qm "rename $ROUND_NO"; echo "$to"; }
fv() { sed -n 's/^FINAL_VERDICT: //p' "$TMP/out_$1"; }
calls() { grep -c "^$2$" "$TMP/calls_$1"; }
edit_plan() { printf -- '- [ ] 直した条件の文\n' >> "$TMP/e_$1/docs/plans/open/plan_I900.md"; git -C "$TMP/e_$1" add -A; git -C "$TMP/e_$1" commit -qm "ac text"; }
edit_review_doc() { printf 'x\n' >> "$TMP/e_$1/docs/reviews/I900_plan_review_20260101_0000.md"; git -C "$TMP/e_$1" add -A; git -C "$TMP/e_$1" commit -qm "review doc"; }
B_AC_FLOW='# r\n\n## 台帳\nFINDING: F1 SEV=High STATUS=open FILE=- LINE=- SECURITY=no STOP=ac:1 | 受け入れ条件 1 の未達 | 再現: r\nFINDING: F2 SEV=High STATUS=open FILE=a.py LINE=2 SECURITY=no STOP=flow | 流れの穴 | 再現: r\n\nVERDICT: HIGH\n'
B_FLOW='# r\n\n## 台帳\nFINDING: F2 SEV=High STATUS=open FILE=a.py LINE=2 SECURITY=no STOP=flow | 流れの穴 | 再現: r\n\nVERDICT: HIGH\n'
B_RE='# r\n\n## 台帳\nFINDING: F1 SEV=High STATUS=resolved FILE=- LINE=- SECURITY=no STOP=ac:1 | 文を直した\nFINDING: F2 SEV=High STATUS=resolved FILE=a.py LINE=2 SECURITY=no STOP=flow | 直したと言う\nFINDING: F7 SEV=High STATUS=open FILE=a.py LINE=2 SECURITY=no STOP=flow | 新しい | 再現: r\n\nVERDICT: OK\n'

setup m
ROUND_NO=0; round m m1 "$B_AC_FLOW" > /dev/null
ck "E1 1 周目: ac と flow の止める指摘 → HIGH" HIGH "$(fv m1)"
edit_plan m
M2=$(round m m2 "$B_RE")
ck "E2 計画書だけの直し: レビュー役 1 回・組み込み 0 回・F1 resolved・F2 open・F7 無し・HIGH" "1 0 yes yes no HIGH" \
  "$(calls m2 agent) $(calls m2 official) $(yn grep -q '^LEDGER: F1 SEV=High STATUS=resolved' "$M2") $(yn grep -q '^LEDGER: F2 SEV=High STATUS=open' "$M2") $(yn grep -q '^LEDGER: F7 ' "$M2") $(fv m2)"
ck "E3 入力に「受け入れ条件の見直し」・計画書の差分の行があり、止める指摘の節に F2 が無い" "yes yes no" \
  "$(yn grep -qF '受け入れ条件の見直し' "$TMP/in_m2.txt") $(yn grep -qF '+- [ ] 直した条件の文' "$TMP/in_m2.txt") $(yn grep -q '^LEDGER: F2 ' "$TMP/in_m2.txt")"

setup n
ROUND_NO=0; round n n1 "$B_FLOW" > /dev/null
edit_plan n
N2=$(round n n2 '# 呼ばれないはず\n\nVERDICT: OK\n')
ck "E4 開いた ac が無い: 計画書だけの直しでも claude 0 回・台帳を引き継ぐ（F2 open）" "0 yes" \
  "$(grep -c . "$TMP/calls_n2") $(yn grep -q '^LEDGER: F2 SEV=High STATUS=open' "$N2")"

setup p
ROUND_NO=0; round p p1 "$B_AC_FLOW" > /dev/null
edit_review_doc p
round p p2 '# 呼ばれないはず\n\nVERDICT: OK\n' > /dev/null
ck "E5 開いた ac があっても、計画書・イシューが変わらなければ claude 0 回" 0 "$(grep -c . "$TMP/calls_p2")"
edit_plan p
round p p3 x E2E_FAIL=1 > /dev/null
ck "E6 見直しの回でレビュー役が失敗 → BLOCKER" BLOCKER "$(fv p3)"

setup f1 "$(broken 'if [ -n "$AC_LINES" ] && [ -n "$AC_DOCS" ]; then' 'if false; then')"
ROUND_NO=0; round f1 f1a "$B_AC_FLOW" > /dev/null
edit_plan f1
F1R=$(round f1 f1b "$B_RE")
ck "FG-E2 見直しの回にする条件を外すと E2 が不合格（呼び出し 0・F1 open のまま）" "0 yes" \
  "$(grep -c . "$TMP/calls_f1b") $(yn grep -q '^LEDGER: F1 SEV=High STATUS=open' "$F1R")"
setup f2 "$(broken 'LEDGER_ONLY=("$OFFICIAL_DIR/ac_ids")' 'LEDGER_ONLY=()')"
ROUND_NO=0; round f2 f2a "$B_AC_FLOW" > /dev/null
edit_plan f2
F2R=$(round f2 f2b "$B_RE")
ck "FG-E2b 番号の一覧を渡さないと E2 が不合格（F2 が resolved）" yes "$(yn grep -q '^LEDGER: F2 SEV=High STATUS=resolved' "$F2R")"

ck "FG の写しが作れた（置き換え前の文が本体にある）" no "$(yn test -e "$TMP/broken_failed")"
printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
