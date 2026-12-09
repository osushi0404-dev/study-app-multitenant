#!/usr/bin/env bash
# I733（plan_I733.md 4-7・4-8・auto_test TC-03）: 見張りの差分テスト（guard_bash_oracle.py）を 2 つの part に分けても、
# 調べる組み合わせが欠けない・重ならないことを確かめる（--list は bash も見張りも起こさないので速い）。
#   TC-03a --part 1/2 と 2/2 の --list の和が --list（全体）と同じ・重なりが無い・どちらも空でない
#   TC-03b 壊れた --part の値（0/2・3/2・a/2・1/0・2）は終了コード 2 で、組み合わせを 1 行も出さない
#   FG: 選び方を壊した写し（どの part も同じ組み合わせ）・範囲の確かめを外した写しで、対応する判定が不合格になる
# 実行: bash scripts/claude/tests/run-all.sh scripts/claude/tests/test_i733_oracle_parts.sh
set -uo pipefail
REPO_ROOT="$(git rev-parse --show-toplevel)" || exit 1
cd "$REPO_ROOT" || exit 1
ORACLE="scripts/claude/tests/guard_bash_oracle.py"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

pass=0; fail=0
ck() { if [ "$2" = "$3" ]; then printf 'PASS %s\n' "$1"; pass=$((pass+1));
       else printf 'FAIL %s expected=[%s] got=[%s]\n' "$1" "$2" "$3"; fail=$((fail+1)); fi; }

# $1=oracle のパス。和・重なり・空の食い違いがあれば 1、無ければ 0
parts_ok() {
  local o="$1"
  python3 "$o" --list > "$TMP/all" || return 1
  python3 "$o" --list --part 1/2 > "$TMP/p1" || return 1
  python3 "$o" --list --part 2/2 > "$TMP/p2" || return 1
  [ -s "$TMP/all" ] && [ -s "$TMP/p1" ] && [ -s "$TMP/p2" ] || return 1
  # 和が全体と同じ（並びは問わない）
  cmp -s <(sort "$TMP/all") <(sort "$TMP/p1" "$TMP/p2") || return 1
  # 重なりが無い
  [ -z "$(comm -12 <(sort "$TMP/p1") <(sort "$TMP/p2"))" ] || return 1
  return 0
}

# $1=oracle のパス $2=--part の値。終了コードと出た行の数を「rc:行数」で返す
bad_part() {
  local out rc
  out="$(python3 "$1" --list --part "$2" 2>/dev/null)"; rc=$?
  printf '%s:%s' "$rc" "$(printf '%s' "$out" | grep -c .)"
}

# ---------- TC-03a ----------
parts_ok "$ORACLE"; ck "TC-03a 2 つの part の和が全体と同じ・重ならない・空でない" 0 "$?"

# ---------- TC-03b ----------
for v in 0/2 3/2 a/2 1/0 2; do
  ck "TC-03b --part $v は止める（終了コード 2・出力 0 行）" "2:0" "$(bad_part "$ORACLE" "$v")"
done

# ---------- FG（写しを壊す。本物は書き換えない） ----------
python3 - "$ORACLE" "$TMP/fg_select.py" "$TMP/fg_range.py" <<'PY'
import sys
src = open(sys.argv[1], encoding="utf-8").read()
sel = "if i % n == k - 1"
rng = "if not 1 <= k <= n:"
assert src.count(sel) == 1, "選び方の行が見つからない"
assert src.count(rng) == 1, "範囲の確かめの行が見つからない"
open(sys.argv[2], "w", encoding="utf-8").write(src.replace(sel, "if i % n == 0"))
open(sys.argv[3], "w", encoding="utf-8").write(src.replace(rng, "if False:"))
PY
ck "FG 写しを作れた" 0 "$?"
parts_ok "$TMP/fg_select.py"; ck "FG 選び方を壊した写しは不合格" 1 "$?"
fg_range="$(bad_part "$TMP/fg_range.py" 0/2)"
[ "$fg_range" != "2:0" ]; ck "FG 範囲の確かめを外した写しで 0/2 が止まらない（不合格を検出・got=$fg_range）" 0 "$?"

echo "---"
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
