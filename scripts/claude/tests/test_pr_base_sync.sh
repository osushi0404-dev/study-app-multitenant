#!/bin/bash
# I113 決定論テスト: pr-base-sync.sh の分岐網羅（T1〜T26）。I803: dependabot（D1〜D13）・merged（M1〜M3）・wait_ci の比べる相手（W1）
# 実 GitHub / 実 git に依存せず、gh・git・sleep のスタブを PATH 先頭に挿して全分岐を検証する。
# テスト対象は TARGET_SCRIPT で差し替え可能。失敗の注入 FG1・FG2 は、壊した写しを CASE_SCRIPT で 1 ケースずつ流す。
# I530: final の CI 待ちは code-review.sh の wait_ci（同じフォルダの code-review.sh を読む）。
#   スタブは wait_ci の呼び方（pr checks --json・headRefOid・git rev-parse HEAD）に合わせ、ジョブ名は CI_WORKFLOWS の一時の yml から読む（PyYAML が要る）
set -u

cd "$(git rev-parse --show-toplevel)" || exit 1
TARGET_SCRIPT="${TARGET_SCRIPT:-scripts/claude/pr-base-sync.sh}"

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
STUB_DIR="$WORK/bin"
mkdir -p "$STUB_DIR"

# gh スタブ: mergeStateStatus はキュー（STATE_FILE）から返す（残り1行になったら以後その値を返し続ける）。
# GH_FAIL=1 のときは mergeStateStatus 照会のみ失敗させる（T15/T16）。
# pr checks は --json の有無とも CHECKS_FILE（`<bucket>\t<name>` の行）を返す（wait_ci の --jq の結果と同じ形）
cat > "$STUB_DIR/gh" <<'EOF'
#!/bin/bash
# I803: GH_LOG があれば呼び出しを書く（dependabot・merged のケースだけ）
[ -n "${GH_LOG:-}" ] && echo "gh $*" >> "$GH_LOG"
# I803: キューのファイルから 1 行返す（残り 1 行になったら以後その値を返し続ける）
pop() {
  if [ "$(wc -l < "$1")" -gt 1 ]; then
    head -1 "$1"; tail -n +2 "$1" > "$1.tmp"; mv "$1.tmp" "$1"
  else
    head -1 "$1"
  fi
}
case "$*" in
  "pr update-branch "*) [ "${UPDATE_FAIL:-0}" = "1" ] && exit 1; exit 0 ;;
  *isCrossRepository*)
    # I146: cross-repo 判定。GH_FAIL_CROSS=1 で照会失敗（T19）。
    [ "${GH_FAIL_CROSS:-0}" = "1" ] && exit 1
    # 対象 PR（219）への照会にだけ CROSS_VALUE を返し、それ以外の PR・識別子なしは自前（false）と答える
    # （「別の PR を照会して素通し」を tautology で見逃さないため）。
    if [ "$1 $2 $3" = "pr view 219" ]; then
      printf '%s\n' "${CROSS_VALUE-false}"
    else
      printf 'false\n'
    fi
    ;;
  *mergeStateStatus*)
    [ "${GH_FAIL:-0}" = "1" ] && exit 1
    pop "$STATE_FILE" ;;
  *"--json state "*) pop "$PRSTATE_FILE" ;;
  *"--json author,state "*) printf '%s %s\n' "${AUTHOR_VALUE-app/dependabot}" "$(pop "$PRSTATE_FILE")" ;;
  *baseRefName*) echo "develop" ;;
  *"--json number"*) echo "42" ;;
  *headRefOid*)
    if [ -n "${HEAD_FILE:-}" ]; then pop "$HEAD_FILE"; else printf '%s\n' "${PR_HEAD-$FAKE_HEAD}"; fi ;;
  *checks*) cat "$CHECKS_FILE" ;;
  *) exit 0 ;;
esac
EOF

# git スタブ: 呼び出し引数を GIT_LOG に記録。MERGE_FAIL=1 で merge（--abort 以外）を失敗させる（T11）。
# rev-parse HEAD は FAKE_HEAD（wait_ci が PR の最新のコミットと比べる）
cat > "$STUB_DIR/git" <<'EOF'
#!/bin/bash
echo "$*" >> "$GIT_LOG"
case "$*" in
  "rev-parse HEAD") printf '%s\n' "$FAKE_HEAD" ;;
  "merge --abort"*) exit 0 ;;
  merge\ *) [ "${MERGE_FAIL:-0}" = "1" ] && exit 1; exit 0 ;;
  diff\ *) echo "conflict-file.txt" ;;
esac
exit 0
EOF
printf '#!/bin/bash\nexit 0\n' > "$STUB_DIR/sleep"
chmod +x "$STUB_DIR/gh" "$STUB_DIR/git" "$STUB_DIR/sleep"
WF="$WORK/wf.yml"
printf 'jobs:\n  build:\n    runs-on: x\n  test:\n    runs-on: x\n' > "$WF"
export FAKE_HEAD="fake-local-head"   # wait_ci は文字列の一致だけを見る

PASS=0
NG=0

# run_case <名前> <mode> <状態キュー(カンマ区切り)> <checks内容> <MERGE_FAIL> <GH_FAIL> <LOOP_MAX> <期待exit>
# 実行後、直近の GIT_LOG は $LAST_LOG、出力は $LAST_OUT で参照できる（副作用・出力のアサーション用）
# tally <名前> <実際の exit> <期待の exit>: ケースの合否を数える（run_case・run_dep 共通）
tally() {
  if [ "$2" -eq "$3" ]; then
    echo "OK: $1 (exit=$2)"; PASS=$((PASS+1))
  else
    echo "NG: $1 (expect=$3 actual=$2)"; NG=$((NG+1))
  fi
}

run_case() {
  local name="$1" mode="$2" states="$3" checks="$4" merge_fail="$5" gh_fail="$6" loop_max="$7" expect="$8"
  local state_file="$WORK/state.$name" checks_file="$WORK/checks.$name" rc
  LAST_LOG="$WORK/gitlog.$name"
  LAST_OUT="$WORK/out.$name"
  echo "$states" | tr ',' '\n' > "$state_file"
  if [ -n "$checks" ]; then printf '%b\n' "$checks" > "$checks_file"; else : > "$checks_file"; fi
  : > "$LAST_LOG"
  STATE_FILE="$state_file" CHECKS_FILE="$checks_file" GIT_LOG="$LAST_LOG" \
    MERGE_FAIL="$merge_fail" GH_FAIL="$gh_fail" \
    CROSS_VALUE="${CROSS_VALUE-false}" GH_FAIL_CROSS="${GH_FAIL_CROSS:-0}" \
    PR_HEAD="${PR_HEAD-$FAKE_HEAD}" CI_WORKFLOWS="$WF" \
    PBS_RETRY_INTERVAL=0 CI_WAIT_TIMEOUT=1 CI_POLL_INTERVAL=1 PBS_LOOP_MAX="$loop_max" \
    PATH="$STUB_DIR:$PATH" timeout 60 bash "${CASE_SCRIPT:-$TARGET_SCRIPT}" "$mode" 219 > "$LAST_OUT" 2>&1
  rc=$?
  tally "$name" "$rc" "$expect"
}

# 副作用アサーション: 直近ケースの GIT_LOG（3 つ目の引数でほかのファイル）に対する grep（あり/なし）
log_has() {
  if grep -qF -- "$1" "${3:-$LAST_LOG}"; then
    echo "OK: $2"; PASS=$((PASS+1))
  else
    echo "NG: $2"; NG=$((NG+1))
  fi
}
log_not() {
  if grep -qF -- "$1" "${3:-$LAST_LOG}"; then
    echo "NG: $2"; NG=$((NG+1))
  else
    echo "OK: $2"; PASS=$((PASS+1))
  fi
}
# 出力アサーション: 直近ケースの出力に文字列がある
out_has() {
  if grep -qF -- "$1" "$LAST_OUT"; then
    echo "OK: $2"; PASS=$((PASS+1))
  else
    echo "NG: $2"; NG=$((NG+1))
  fi
}

CHECKS_GREEN='pass\tbuild\npass\ttest'
CHECKS_FAIL='fail\tbuild'
CHECKS_PARTIAL='pass\tbuild'
CHECKS_NONE=''

# --- sync モード ---
run_case "T1 sync CLEAN=続行"                sync  "CLEAN"          "$CHECKS_GREEN" 0 0 3 0
log_not  "merge"                             "T1 副作用なし（merge が呼ばれない）"
run_case "T2 sync BEHIND=取り込みのみ"        sync  "BEHIND"         "$CHECKS_GREEN" 0 0 3 0
log_has  "fetch origin develop"              "T2 fetch origin develop 実行"
log_has  "merge origin/develop --no-edit"    "T2 merge origin/develop 実行"
log_not  "push"                              "T2 push しない（step 3 相乗り）"
run_case "T3 sync DIRTY=STOP"                sync  "DIRTY"          "$CHECKS_GREEN" 0 0 3 1
run_case "T4 sync DRAFT=正常続行"             sync  "DRAFT"          "$CHECKS_GREEN" 0 0 3 0
run_case "T5 sync UNKNOWN継続=ユーザー確認"   sync  "UNKNOWN"        "$CHECKS_GREEN" 0 0 3 2
run_case "T6 sync UNKNOWN→BEHIND=リトライ"    sync  "UNKNOWN,BEHIND" "$CHECKS_GREEN" 0 0 3 0
log_has  "merge origin/develop --no-edit"    "T6 リトライ後に merge 実行"

# --- final モード ---
run_case "T7 final CLEAN=合格"                final "CLEAN"          "$CHECKS_GREEN" 0 0 3 0
run_case "T8 final BLOCKED+CI緑=Approve待ち合格" final "BLOCKED"     "$CHECKS_GREEN" 0 0 3 0
run_case "T9 final UNSTABLE+CI fail=STOP"     final "UNSTABLE"       "$CHECKS_FAIL"  0 0 3 1
out_has  "⛔ CI 失敗"                          "T9 出力に ⛔ CI 失敗"
run_case "T10 final BEHIND→追従→合格"          final "BEHIND,BLOCKED" "$CHECKS_GREEN" 0 0 3 0
log_has  "push"                              "T10 push 実行（フルモード）"
run_case "T11 final BEHIND+コンフリクト=STOP"  final "BEHIND"         "$CHECKS_GREEN" 1 0 3 1
log_has  "merge --abort"                     "T11 作業ツリー復元（merge --abort）"
run_case "T12 final DRAFT継続=STOP"           final "DRAFT"          "$CHECKS_GREEN" 0 0 3 1
run_case "T13 final BEHIND連続=上限STOP"      final "BEHIND"         "$CHECKS_GREEN" 0 0 1 1
run_case "T14 final 未知値=STOP"              final "HOGE"           "$CHECKS_GREEN" 0 0 3 1

# --- 取得失敗の fail-closed（plan review Blocker 再発防止） ---
run_case "T15 sync 照会失敗=STOP"             sync  "CLEAN"          "$CHECKS_GREEN" 0 1 3 1
run_case "T16 final 照会失敗=STOP"            final "CLEAN"          "$CHECKS_GREEN" 0 1 3 1

# --- I146: cross-repo（fork）PR ガード（sync/final 共通・fail-closed） ---
# T17/T18 は BEHIND を与える（ガードが無ければ merge/push まで進む状態＝副作用アサーションが意味を持つ）
CROSS_VALUE=true run_case "T17 sync cross-repo=STOP"   sync  "BEHIND" "$CHECKS_GREEN" 0 0 3 1
log_not  "merge"                              "T17 副作用なし（merge が呼ばれない）"
CROSS_VALUE=true run_case "T18 final cross-repo=STOP"  final "BEHIND" "$CHECKS_GREEN" 0 0 3 1
log_not  "push"                               "T18 副作用なし（push が呼ばれない）"
GH_FAIL_CROSS=1  run_case "T19 sync 照会失敗=STOP"      sync  "CLEAN" "$CHECKS_GREEN" 0 0 3 1
CROSS_VALUE=""   run_case "T20 sync 空値=STOP"          sync  "CLEAN" "$CHECKS_GREEN" 0 0 3 1
CROSS_VALUE=hoge run_case "T21 sync 想定外値=STOP"      sync  "CLEAN" "$CHECKS_GREEN" 0 0 3 1

# --- I530: CI がそろうまで合格にしない（wait_ci）・NOT_PUSHED・sync は code-review.sh を読まない ---
run_case "T22 final BLOCKED+チェック無し=STOP"  final "BLOCKED" "$CHECKS_NONE"    0 0 3 1
out_has  "⚠️ CI タイムアウト（1秒）"             "T22 出力に ⚠️ CI タイムアウト（1秒）"
run_case "T23 final BLOCKED+一部だけ登録=STOP"  final "BLOCKED" "$CHECKS_PARTIAL" 0 0 3 1
run_case "T24 final CLEAN+チェック無し=STOP"    final "CLEAN"   "$CHECKS_NONE"    0 0 3 1
PR_HEAD=deadbeef run_case "T25 final PR の最新のコミットが手元と違う=STOP" final "BLOCKED" "$CHECKS_GREEN" 0 0 3 1
out_has  "NOT_PUSHED"                          "T25 出力に NOT_PUSHED"
T26_DIR="$WORK/t26"; mkdir -p "$T26_DIR"; cp "$TARGET_SCRIPT" "$T26_DIR/pr-base-sync.sh"
CASE_SCRIPT="$T26_DIR/pr-base-sync.sh" run_case "T26 sync は code-review.sh が無くても続行" sync "CLEAN" "$CHECKS_GREEN" 0 0 3 0

# --- I530 失敗の注入: 壊した写しに T22〜T24 と同じ入力を与え、exit 0（＝穴が開く）になることを確かめる ---
# 本物の T22〜T24 は exit 1 を求めるので、同じ壊し方が本物に入れば T22〜T24 が NG になる（本物のファイルは書き換えない）
# fg_copy <名前> <sed の式>: 写しのフォルダを作り pr-base-sync.sh を壊して、写しのパスを出す。壊し方が効いていなければ失敗
fg_copy() {
  local d="$WORK/$1"; mkdir -p "$d"
  cp "$TARGET_SCRIPT" "$d/pr-base-sync.sh"
  cp "$(dirname "$TARGET_SCRIPT")/code-review.sh" "$d/code-review.sh"
  sed -i "$2" "$d/pr-base-sync.sh"
  ! cmp -s "$d/pr-base-sync.sh" "$TARGET_SCRIPT" && echo "$d/pr-base-sync.sh"
}
# FG1: run_wait_ci の中身を古い判定（チェックの一覧に fail が無ければ合格）に置き換える
# shellcheck disable=SC2016  # 単一引用符の中は写しに書き込むコードの文字どおり
if FG=$(fg_copy FG1 '/^run_wait_ci() {$/a\  local out; out=$(gh pr checks "$PR_NUM" 2>\&1 || true); if echo "$out" | grep -q fail; then exit 1; fi; return 0'); then
  CASE_SCRIPT="$FG" run_case "FG1 古い判定の写しは T22 の入力で合格してしまう" final "BLOCKED" "$CHECKS_NONE"    0 0 3 0
  CASE_SCRIPT="$FG" run_case "FG1 古い判定の写しは T23 の入力で合格してしまう" final "BLOCKED" "$CHECKS_PARTIAL" 0 0 3 0
else echo "NG: FG1 の壊し方が効かない"; NG=$((NG+1)); fi
# FG2: CLEAN|HAS_HOOKS の行から run_wait_ci を消す
if FG=$(fg_copy FG2 '/^ *CLEAN|HAS_HOOKS)/s/run_wait_ci; //'); then
  CASE_SCRIPT="$FG" run_case "FG2 CLEAN で待たない写しは T24 の入力で合格してしまう" final "CLEAN" "$CHECKS_NONE" 0 0 3 0
else echo "NG: FG2 の壊し方が効かない"; NG=$((NG+1)); fi

# --- I803: dependabot・merged ---
# run_dep <名前> <mode> <状態キュー> <最新のコミットのキュー> <PR の state のキュー> <checks> <LOOP_MAX> <期待exit> [PR 番号（既定 219・"-" で省く）]
# 環境で AUTHOR_VALUE・UPDATE_FAIL・CROSS_VALUE を渡せる。gh の呼び出しは $LAST_GHLOG に残る
run_dep() {
  local name="$1" mode="$2" states="$3" heads="$4" prstates="$5" checks="$6" loop_max="$7" expect="$8" pr="${9:-219}"
  local d="$WORK/dep.$name" rc
  mkdir -p "$d"
  echo "$states" | tr ',' '\n' > "$d/state"
  echo "$heads" | tr ',' '\n' > "$d/head"
  echo "$prstates" | tr ',' '\n' > "$d/prstate"
  if [ -n "$checks" ]; then printf '%b\n' "$checks" > "$d/checks"; else : > "$d/checks"; fi
  LAST_LOG="$d/gitlog"; LAST_OUT="$d/out"; LAST_GHLOG="$d/ghlog"
  : > "$LAST_LOG"; : > "$LAST_GHLOG"
  local args=("$mode"); [ "$pr" = "-" ] || args+=("$pr")
  STATE_FILE="$d/state" HEAD_FILE="$d/head" PRSTATE_FILE="$d/prstate" CHECKS_FILE="$d/checks" \
    GIT_LOG="$LAST_LOG" GH_LOG="$LAST_GHLOG" GH_FAIL=0 MERGE_FAIL=0 \
    AUTHOR_VALUE="${AUTHOR_VALUE-app/dependabot}" UPDATE_FAIL="${UPDATE_FAIL:-0}" \
    CROSS_VALUE="${CROSS_VALUE-false}" GH_FAIL_CROSS=0 CI_WORKFLOWS="$WF" \
    PBS_RETRY_INTERVAL=0 PBS_RETRY_MAX=2 PBS_HEAD_WAIT_MAX=3 CI_WAIT_TIMEOUT=1 CI_POLL_INTERVAL=1 PBS_LOOP_MAX="$loop_max" \
    MERGED_WAIT_TIMEOUT=2 MERGED_POLL_INTERVAL=1 \
    PATH="$STUB_DIR:$PATH" timeout 60 bash "${CASE_SCRIPT:-$TARGET_SCRIPT}" "${args[@]}" > "$LAST_OUT" 2>&1
  rc=$?
  tally "$name" "$rc" "$expect"
}

run_dep "D1 取り込み不要・CI 緑=合格"            dependabot "BLOCKED"               "a"     "OPEN" "$CHECKS_GREEN" 3 0
log_not "pr update-branch" "D1 update-branch を呼ばない" "$LAST_GHLOG"
out_has  "✅ #219 はマージしてよい"                 "D1 出力に マージしてよい"
run_dep "D2 BEHIND→取り込み→緑=合格"            dependabot "BEHIND,BLOCKED"        "a,b"   "OPEN" "$CHECKS_GREEN" 3 0
if [ "$(grep -cF "pr update-branch 219" "$LAST_GHLOG")" -eq 1 ]; then echo "OK: D2 update-branch を 1 回呼ぶ"; PASS=$((PASS+1)); else echo "NG: D2 update-branch を 1 回呼ぶ"; NG=$((NG+1)); fi
run_dep "D3 CI 赤=STOP"                         dependabot "BLOCKED"               "a"     "OPEN" "$CHECKS_FAIL"  3 1
run_dep "D4 CI の途中で develop が進む=STOP"     dependabot "BLOCKED,BEHIND"        "a"     "OPEN" "$CHECKS_GREEN" 0 1
run_dep "D5 CI の途中で最新のコミットが変わる=STOP" dependabot "BLOCKED"            "a,a,c" "OPEN" "$CHECKS_GREEN" 0 1
run_dep "D5b 変わった後は新しいコミットで待ち直して合格" dependabot "BLOCKED"       "a,a,c" "OPEN" "$CHECKS_GREEN" 3 0
out_has  "↻ CI の途中で状態が変わりました"         "D5b 出力に待ち直しの行"
run_dep "D6 DIRTY=STOP"                         dependabot "DIRTY"                 "a"     "OPEN" "$CHECKS_GREEN" 3 1
out_has  "@dependabot recreate"                    "D6 出力に recreate の案内"
AUTHOR_VALUE=osushi0404-claude run_dep "D7 Dependabot 以外=STOP" dependabot "BEHIND,BLOCKED" "a,b" "OPEN" "$CHECKS_GREEN" 3 1
log_not "pr update-branch" "D7 update-branch を呼ばない" "$LAST_GHLOG"
run_dep "D8 閉じた PR=STOP"                     dependabot "BEHIND"                "a,b"   "CLOSED" "$CHECKS_GREEN" 3 1
log_not "pr update-branch" "D8 update-branch を呼ばない" "$LAST_GHLOG"
UPDATE_FAIL=1 run_dep "D9 取り込みに失敗=STOP"   dependabot "BEHIND"                "a,b"   "OPEN" "$CHECKS_GREEN" 3 1
run_dep "D10 取り込んでも最新のコミットが変わらない=STOP" dependabot "BEHIND"       "a"     "OPEN" "$CHECKS_GREEN" 3 1
run_dep "D11 番号なし=STOP"                     dependabot "BLOCKED"               "a"     "OPEN" "$CHECKS_GREEN" 3 1 -
log_not "gh " "D11 gh を呼ばない" "$LAST_GHLOG"
CROSS_VALUE=true run_dep "D12 fork=STOP"        dependabot "BEHIND"                "a,b"   "OPEN" "$CHECKS_GREEN" 3 1
log_not "pr update-branch" "D12 update-branch を呼ばない" "$LAST_GHLOG"
run_dep "D13 読み直しで UNKNOWN が続く=合格を出さない" dependabot "BLOCKED,UNKNOWN" "a"     "OPEN" "$CHECKS_GREEN" 3 2
run_dep "M1 マージされた"                       merged     "BLOCKED"               "a"     "OPEN,MERGED" "" 3 0
run_dep "M2 閉じられた"                         merged     "BLOCKED"               "a"     "CLOSED"      "" 3 1
run_dep "M3 待ちの上限"                         merged     "BLOCKED"               "a"     "OPEN"        "" 3 3

# W1: wait_ci の 2 つ目の引数（比べるコミット）。手元の HEAD が PR と同じでも、渡したコミットと違えば NOT_PUSHED
w1() {   # w1 <比べるコミット> → wait_ci の終了コード
  printf '%b\n' "$CHECKS_GREEN" > "$WORK/w1.checks"
  # shellcheck disable=SC2016  # 単一引用符の中は子の bash が展開する
  CHECKS_FILE="$WORK/w1.checks" GIT_LOG="$WORK/w1.gitlog" CI_WORKFLOWS="$WF" CI_WAIT_TIMEOUT=1 CI_POLL_INTERVAL=1 \
    PR_HEAD="$FAKE_HEAD" REVIEW_LIB_SOURCE_ONLY=1 PATH="$STUB_DIR:$PATH" \
    bash -c '. "$1" || exit 9; wait_ci 219 "$2"' _ "$(dirname "$TARGET_SCRIPT")/code-review.sh" "$1" > "$WORK/w1.out" 2>&1
}
if w1 "other-commit"; then echo "NG: W1 違うコミットを渡して合格した"; NG=$((NG+1))
elif grep -q 'CI_WAIT: NOT_PUSHED' "$WORK/w1.out"; then echo "OK: W1 違うコミットを渡すと NOT_PUSHED"; PASS=$((PASS+1))
else echo "NG: W1 NOT_PUSHED が出ない"; NG=$((NG+1)); fi
if w1 "$FAKE_HEAD"; then echo "OK: W1 同じコミットを渡すと合格"; PASS=$((PASS+1))
else echo "NG: W1 同じコミットで合格しない"; NG=$((NG+1)); fi

# --- I803 失敗の注入 ---
# FG3: CI の合格の後に状態と最新のコミットを読み直さず、そのまま合格にする写しは、D4・D5 の入力で合格してしまう
# shellcheck disable=SC2016  # sed の式の文字どおり
if FG=$(fg_copy FG3 's/run_wait_ci "\$H"; PASSED="\$H"/run_wait_ci "$H"; exit 0/'); then
  CASE_SCRIPT="$FG" run_dep "FG3 読み直しなしの写しは D4 の入力で合格してしまう" dependabot "BLOCKED,BEHIND" "a"     "OPEN" "$CHECKS_GREEN" 0 0
  CASE_SCRIPT="$FG" run_dep "FG3 読み直しなしの写しは D5 の入力で合格してしまう" dependabot "BLOCKED"        "a,a,c" "OPEN" "$CHECKS_GREEN" 0 0
else echo "NG: FG3 の壊し方が効かない"; NG=$((NG+1)); fi
# FG4: 作者の確かめを消した写しは、D7 の入力で update-branch まで進む
if FG=$(fg_copy FG4 '/= "app\/dependabot" \]/d'); then
  AUTHOR_VALUE=osushi0404-claude CASE_SCRIPT="$FG" run_dep "FG4 作者の確かめなしの写しは D7 の入力で合格してしまう" dependabot "BEHIND,BLOCKED" "a,b" "OPEN" "$CHECKS_GREEN" 3 0
else echo "NG: FG4 の壊し方が効かない"; NG=$((NG+1)); fi

echo "---"
if [ "$NG" -gt 0 ]; then
  echo "RESULT: NG (${NG} 件 / pass ${PASS})"
  exit 1
fi
echo "RESULT: OK (26+20 cases, ${PASS} assertions)"
