#!/usr/bin/env bash
# shellcheck disable=SC2317,SC2016  # 場面の関数は "$s" "$SRC"・fg から間接に呼ぶ／sed の式の $ は文字そのもの
# I639・I656: scripts/claude/check-plan-followups.sh（計画書の「### 後に回す項目」の表で、行き先の番号の無い行を拾う）を
# 決定論で確かめる（docs/tests/open/I656_auto_test.md の TC-01・TC-02）。
# 守るもの: 計画で後に回すと決めた項目が起票されないまま close まで進む（I466）。ひな形とスクリプトの見出しのずれ（T18）。
# 実行: bash scripts/claude/tests/test_i639_plan_followups.sh（0=全 PASS / 1=FAIL あり）
set -uo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel)"
SRC="$REPO_ROOT/scripts/claude/check-plan-followups.sh"
TEMPLATE="$REPO_ROOT/docs/plans/templates/plan_template.md"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

fail=0
ok()  { printf 'PASS %s\n' "$1"; }
ng()  { printf 'FAIL %s\n' "$1" >&2; fail=1; }
res() { if [ "$2" -eq 0 ]; then ok "$1"; else ng "$1"; fi; }

R="$TMP/repo"
P="docs/plans/open/plan_I777.md"
# 表の見出し・見出しの行・区切りの行。計画書の 4〜6 行目になり、項目の行は 7 行目から
TABLE=$'### 後に回す項目\n| 項目 | 行き先（#番号） | 理由 |\n|---|---|---|'
NONE_ROW='| なし | なし | 無い |'

# plan <open|closed> <本文>: 一時のリポジトリに plan_I777.md だけを置く（1〜3 行目は見出し）
plan() {
  rm -rf "$R"; mkdir -p "$R/docs/plans/$1"; git -C "$R" init -q
  printf '# I777 計画書: x\n\n## 9. 確定事項と自律判断\n%s\n' "$2" > "$R/docs/plans/$1/plan_I777.md"
}
# run <スクリプト> <期待の終了コード> [引数]: 出力は $TMP/out
run() {
  (cd "$R" && bash "$1" "${3-I777}") > "$TMP/out" 2>&1
  [ $? -eq "$2" ]
}
has() { grep -qF -- "$1" "$TMP/out"; }

t1()  { plan open "$TABLE"$'\n| a |  | x |'; run "$1" 1 && has "$P:7: | a |  | x |"; }
t2()  { plan open "$TABLE"$'\n| a | #12 | x |\n| b |  #345  | y |'; run "$1" 0; }
t3()  { plan open "$TABLE"$'\n| a | I593 | x |'; run "$1" 1 && has "$P:7: | a | I593 | x |"; }
t4()  { plan open "$TABLE"$'\n| a | #12 予定 | x |'; run "$1" 1 && has "$P:7:"; }
t5()  { plan open $'- 別イシューで直す\n- I777 の後続'; run "$1" 1 && has "$P: 「### 後に回す項目」の表がありません"; }
t6()  { plan open "$TABLE"; run "$1" 1 && has "$P: 「### 後に回す項目」の表に行がありません"; }
t7()  { plan open "$TABLE"$'\n'"$NONE_ROW"; run "$1" 0; }
t8()  { plan open "$TABLE"$'\n| a | なし | x |'; run "$1" 1 && has "$P:7: | a | なし | x |"; }
t9()  { plan open "$TABLE"$'\n| a | #12 |'; run "$1" 1 && has "$P:7: （列が 3 つでない） | a | #12 |"; }
t10() { plan open $'### 後に回す項目\n| a | #12 | x |'; run "$1" 1 && has "$P:5: （見出しの行が無い） | a | #12 | x |"; }
t11() {
  plan open "$TABLE"$'\n'"$NONE_ROW"$'\n\n## 必ず確かめる項目\n| V1 | 1 | 読んで可 | x |\n- 別イシューで直す\n- I777 の後続'
  run "$1" 0
}
t12() { plan open "$TABLE"$'\n| a \\| b | #12 | x |'; run "$1" 0; }
t13() { plan open $'- 例:\n  ### 後に回す項目\n  | a |  | x |\n'"$TABLE"$'\n'"$NONE_ROW"; run "$1" 0; }
t14() {
  plan open "$TABLE"$'\n'"$NONE_ROW"$'\n\n## 10. x\n'"$TABLE"$'\n| b |  | y |'
  run "$1" 1 && has ':13: | b |  | y |' && ! has ':7:'
}
t15() { plan closed "$TABLE"$'\n| a |  | x |'; run "$1" 1 && has 'docs/plans/closed/plan_I777.md:7:'; }
t16() { # 連番の計画書があれば最新（_2）だけを見る（find_plan_file）
  plan open "$TABLE"$'\n'"$NONE_ROW"
  printf '%s\n| a |  | x |\n' "$TABLE" > "$R/docs/plans/open/plan_I777_2.md"
  run "$1" 1 && has 'docs/plans/open/plan_I777_2.md:4:' && ! has "$P:"
}
t17() {
  plan open "$TABLE"$'\n'"$NONE_ROW"
  local a
  for a in I77 ../I777 "" I888; do run "$1" 2 "$a" || return 1; done
}
t18() { # ひな形をそのまま計画書にすると、空の行で止まる（ひな形とスクリプトの見出しが一致している）
  plan open ''
  cp "$TEMPLATE" "$R/$P"
  run "$1" 1 && has '|  |  |  |' && ! has '表がありません' && ! has '表に行がありません'
}

for s in t{1..18}; do
  "$s" "$SRC"; res "TC-01 ${s^^}" $?
done

# ---- 失敗の注入（TC-02）----
mkdir -p "$TMP/fg"
cp "$REPO_ROOT/scripts/claude/code-review.sh" "$TMP/fg/"   # 壊した写しも find_plan_file を読める（読めないと exit 2 で FG が空振りする）
fg() { # $1=名前 $2=場面 $3=sed 式
  local broken="$TMP/fg/check_$1.sh"
  sed -e "$3" "$SRC" > "$broken"
  if cmp -s "$broken" "$SRC"; then ng "FG-$1（sed が当たらない）"; return; fi
  if "$2" "$broken" >/dev/null 2>&1; then ng "FG-$1（壊しても合格した）"; else ok "FG-$1"; fi
}
fg DEST  t1  's/^    if (dest ~ \/^#\[0-9\]+\$\/) next$/    next/'
fg NONE  t8  's/^    if (item == "なし" \&\& dest == "なし") next$/    if (dest == "なし") next/'
fg FOUND t5  's/^    if (!found) print .*$/    if (!found) found = 0/'
fg EMPTY t6  's/^    else if (!rows) print/    else if (0) print/'
fg COLS  t9  's/^    if (n != 5) {/    if (0) {/'
fg HEAD  t10 's/^      if (trim(col\[2\]) == "項目") next$/      next/'
fg SEPR  t18 's/^    if (row ~ \/^\\|\[-:| \]\*-\[-:| \]\*\\|/    if (row ~ \/^\\|[-:| ]+\\|/'
fg SEC   t11 's/^    insec = (trim(\$0) == heading)$/    if (trim($0) == heading) insec = 1/'

exit "$fail"
