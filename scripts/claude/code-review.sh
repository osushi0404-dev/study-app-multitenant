#!/usr/bin/env bash
set -euo pipefail

# ---- helper functions (テストは REVIEW_LIB_SOURCE_ONLY=1 で source して利用) ----

# I197: レビュー役が正常に終わらなかったときの記録（BLOCKER）。最後のツール呼び出し・その結果・経過を残す。
# claude_log_last_tool は review-process-lib.sh の関数（本体と、この関数を使う呼び出し元が読み込む）
reviewer_failure_record() {   # $1=イシュー $2=claude の終了コード $3=ログ
  local issue="$1" rc="$2" log="$3" last name inp res secs
  last=$(claude_log_last_tool "$log" 2>/dev/null || true)
  IFS=$'\t' read -r name inp res secs <<< "${last:-(読めない)}"
  cat <<EOF
# コードレビュー [${issue}]（未完了）

レビュー役の claude -p が正常に終わらなかった（exit=${rc}。124 は時間切れ・0 は空の出力）。判定できないため BLOCKER とする。

- 最後のツール呼び出し: ${name:-(なし)} ${inp:-}
- その結果（先頭）: ${res:-(なし)}
- 最後の出来事から止まるまで: ${secs:-?} 秒

RISK: YES
VERDICT: BLOCKER
EOF
}

# open/closed 両方を検索してパスを返す（issues/tests/reviews 等の単一パターン用）
find_file() {
  local dir="$1" pattern="$2"
  if [ -f "docs/${dir}/open/${pattern}" ]; then echo "docs/${dir}/open/${pattern}"
  elif [ -f "docs/${dir}/closed/${pattern}" ]; then echo "docs/${dir}/closed/${pattern}"
  else echo ""
  fi
}

# 計画書専用: plan_I###*.md の連番を数値ソートし最大（最新）を返す。
# 無印=最古=0、_N=N。open/closed 横断で最大サフィックスを選ぶ（同値は open 優先）。該当なしは空文字。
find_plan_file() {
  local issue="$1" f n best="" best_n=-1
  for f in "docs/plans/open/plan_${issue}.md" docs/plans/open/plan_"${issue}"_*.md \
           "docs/plans/closed/plan_${issue}.md" docs/plans/closed/plan_"${issue}"_*.md; do
    [ -f "$f" ] || continue
    if [[ "$f" =~ plan_${issue}_([0-9]+)\.md$ ]]; then n="${BASH_REMATCH[1]}"; else n=0; fi
    if [ "$n" -gt "$best_n" ]; then best_n="$n"; best="$f"; fi
  done
  echo "$best"
}

# レビュー結果の重大度判定: 一次=機械可読 VERDICT 行 / 保険=装飾許容 grep（旧出力の後方互換）
# I193（I185 種類 C）: VERDICT 行も表の印も無い（レビューが正常に終わっていない）ときは OK にせず BLOCKER（fail-closed）
detect_code_verdict() {
  local file="$1" v
  v=$(grep -oE '^VERDICT:[[:space:]]*(BLOCKER|HIGH|OK)[[:space:]]*$' "$file" 2>/dev/null | tail -1 | grep -oE '(BLOCKER|HIGH|OK)' || true)
  if [ -n "$v" ]; then echo "$v"; return; fi
  if grep -qE '^\|\s*\*{0,2}Blocker\b' "$file"; then echo "BLOCKER"; return; fi
  if grep -qE '^\|\s*\*{0,2}High\b'    "$file"; then echo "HIGH"; return; fi
  echo "BLOCKER"
}

# I193（L13）: 最後の VERDICT 行の前に `REVIEWED_COMMIT: <sha>` を 1 行入れる（既存の REVIEWED_COMMIT 行は消す）。
# gate-check.sh が「このレビューが見た HEAD から今の HEAD までにコードの変更が無いか」を確かめるのに使う。
# 最後の VERDICT 行の直前が RISK 行なら、RISK 行のさらに前に入れる（detect_risk_flag は「直後が VERDICT の RISK 行」
# だけを採用するため、RISK と VERDICT を離すと RISK が読めず常に YES になる）。
add_reviewed_commit() {
  local file="$1" sha="$2" tmp
  tmp=$(mktemp)
  awk -v sha="$sha" '
    NR == FNR {
      if ($0 ~ /^REVIEWED_COMMIT:/) next
      n++; line[n] = $0
      if ($0 ~ /^VERDICT:/) last = n
      next
    }
    END {
      at = last
      if (at > 1 && line[at - 1] ~ /^RISK:/) at = at - 1
      for (i = 1; i <= n; i++) {
        if (i == at) print "REVIEWED_COMMIT: " sha
        print line[i]
      }
      if (last == 0) print "REVIEWED_COMMIT: " sha
    }
  ' "$file" /dev/null > "$tmp"
  mv "$tmp" "$file"
}

# I212・I227: 組み込みのレビューに出させた判定の 1 行（行全体が `<名前>: <数>`）があるか（exit 0＝ある）。
# 組み込みのレビューの判定の行（SECURITY_FINDINGS など）の正規表現はここだけ（I212 F7: 2 か所にあると、片方だけ変えて
# 判定と記録の注意が食い違う。台帳の LEDGER_ROUND などの記録の行は別の読み方のまま）。
# 行全体の固定の形だけを読む（文の中の語では当たらない）。出力のどこにあってもよい（締めの文が後に付いても読む・I212 W3）。
# here-string で渡す（pipefail の下で grep -q が先に終わって 141 になる誤判定を避ける・I193 L1）
findings_line_present() {   # $1=行の名前（正規表現に入るので、コードの中の定数だけを渡す） $2=出力
  grep -qE "^${1}:[[:space:]]*[0-9]+[[:space:]]*\$" <<< "$2"
}

# I212: /security-review に出させる判定の 1 行（findings_line_present SECURITY_FINDINGS で読む）
SECURITY_FINDINGS_PROMPT='このレビューの出力の最後の行には、報告する脆弱性の件数を SECURITY_FINDINGS: <件数> の形（半角数字・0 件なら SECURITY_FINDINGS: 0）で必ず 1 行だけ出す。'

# I193・I227: 組み込みのレビューの出力が「対象を読めた結果」か（exit 0＝読めた）。文の言い回し（「指摘なし」など）では決めない。
#   security: 判定の行 SECURITY_FINDINGS があるとき（--append-system-prompt で出させる・I212）
#   code: 公式の /code-review の決まった出力の形（JSON として読める指摘の配列）があるとき。/code-review は足した指示に従わず
#         この形だけを出す（I227 のスパイク）
#   それ以外の種類: 読めていない扱い
official_output_readable() {   # $1=種類（code / security） $2=出力
  case "$1" in
    security) findings_line_present SECURITY_FINDINGS "$2" ;;
    code) official_findings_json_present "$2" ;;
    *) return 1 ;;
  esac
}

# I227: 出力に、JSON として読める指摘の配列があるか（exit 0＝ある）。```（言語名は何でもよい）の囲みの中を順に試し、
# 囲みが 1 つも無ければ出力全体を試す。どれかが「要素がすべて "file" を持つオブジェクトの配列」なら読めた結果（空の配列も）。
# 出力は信用しないので、json.loads で読むだけ（評価しない）。出力は標準入力で渡す
official_findings_json_present() {   # $1=出力
  # shellcheck disable=SC2016  # 単一引用符の中は Python のコード（正規表現の $ を展開させない）
  python3 -I -c '
import json, re, sys
text = sys.stdin.read()
blocks = re.findall(r"^```[A-Za-z0-9_+-]*[ \t]*\n(.*?)^```[ \t]*$", text, re.M | re.S) or [text]
def ok(s):
    try:
        v = json.loads(s)
    except ValueError:
        return False
    return isinstance(v, list) and all(isinstance(e, dict) and "file" in e for e in v)
sys.exit(0 if any(ok(b) for b in blocks) else 1)
' <<< "$1"
}

# I193: claude が先頭に出す手元の設定の警告（「Permission allow rule (…) is not matched …」）を除く。
# レビューの中身ではないので、記録にも「読めたか」の判定にも混ぜない
drop_cli_warnings() {
  grep -vE '^Permission allow rule \(' || true
}

# I193: 「記録の場所」（レビューの後に変えてもレビューを通り直さなくてよい場所）。gate-check.sh もこの関数を使う。
# docs/{issues,reviews,tests,plans}/ の下のうち templates/ 以外（テンプレートは次のイシューの決まりなので含めない）
is_record_path() {   # $1=パス → 記録の場所なら exit 0
  case "$1" in
    docs/issues/templates/*|docs/reviews/templates/*|docs/tests/templates/*|docs/plans/templates/*) return 1 ;;
    docs/issues/*|docs/reviews/*|docs/tests/*|docs/plans/*) return 0 ;;
  esac
  return 1
}

# I193: 2 つのコミットの間で、記録の場所の外のファイルが変わったか（変わったファイル名を出して exit 1）。
# git の失敗は 2（I206 F12。呼び出し元は「0 のときだけ変わっていない」の形なので、止める側に倒れる）
changed_outside_records() {   # $1=from $2=to → 0=変わっていない / 1=変わった / 2=git の失敗
  local f out="" names
  names=$(mktemp) || return 2
  # git の失敗を戻り値で受けるため、一時ファイルに受ける（process substitution は失敗を返さない）
  git -c core.quotePath=false diff -z --name-only --no-renames "$1" "$2" > "$names" || { rm -f "$names"; return 2; }
  while IFS= read -r -d '' f; do
    is_record_path "$f" || out+="${f}"$'\n'
  done < "$names"
  rm -f "$names"
  if [ -n "$out" ]; then printf '%s' "$out"; return 1; fi
  return 0
}

# I193 4 回目 H1: 今のブランチの開いている PR の番号を出す。戻り値: 0=見つかった / 1=gh の失敗 / 2=開いている PR が無い。
# 「PR を取れない」と「PR が無い」を区別し、どちらも呼び出し元が止める（CI 待ちを飛ばさない）
find_pr_num() {
  local branch num
  branch=$(git rev-parse --abbrev-ref HEAD) || return 1
  num=$(gh pr list --head "$branch" --state open --json number --jq '.[0].number // empty' 2>/dev/null) || return 1
  [ -n "$num" ] || return 2
  printf '%s\n' "$num"
}

# I193: 指定した PID と、その子孫のプロセスをすべて止める（背景の組み込みレビューの timeout・claude まで届かせる）。
# ps --ppid は Linux（procps）のもの。このリポジトリの実行環境（WSL・CI の ubuntu）は Linux だけ
kill_tree() {
  local pid="$1" child
  for child in $(ps -o pid= --ppid "$pid" 2>/dev/null); do kill_tree "$child"; done
  kill "$pid" 2>/dev/null || true
}

# I193: 組み込みのレビュー（/code-review・/security-review）を読み取り専用（plan モード）・時間上限つきで実行する。
# plan モードにするのは、claude -p にはプロジェクトの settings の許可（git push・rm など）がそのまま効くため
# （差分の中の文章に誘導された書き込み・push を仕組みで止める）。失敗・時間切れは本文に書いて返す（呼び出し元は止めない）。
run_official_review() {   # $1=プロンプト（例: /code-review medium origin/develop...HEAD） $2=種類（code / security。読めたかの決め方と足す指示を選ぶ）
  local prompt="$1" kind="$2" out rc=0 extra=()
  # I212: /security-review には判定の 1 行を出させる。/code-review は足した指示に従わないので付けない（I227 のスパイク）
  if [ "$kind" = "security" ]; then extra=(--append-system-prompt "$SECURITY_FINDINGS_PROMPT"); fi
  # I197: 承認が要る操作は待たずに拒否する（--permission-prompts none。黙って止まる経路を作らない）
  # I223: GitHub へは読み取りだけの App の鍵（GH_APP_READONLY=1。書き込みは GitHub が拒否する）
  out=$(GH_APP_READONLY=1 timeout "${OFFICIAL_REVIEW_TIMEOUT:-900}" claude -p --permission-mode plan --permission-prompts none --strict-mcp-config ${extra[@]+"${extra[@]}"} "$prompt" 2>&1 < /dev/null) || rc=$?
  if [ "$rc" -ne 0 ]; then
    printf '(実行できず: exit=%s。124 は時間切れ)\n' "$rc"
    return 0
  fi
  out=$(printf '%s\n' "$out" | drop_cli_warnings)
  if ! official_output_readable "$kind" "$out"; then
    printf '(注意: 出力に決まった形の結果〔/code-review は指摘の JSON 配列・/security-review は SECURITY_FINDINGS の行〕が無く、対象を読めていない可能性がある。この出力は判定の根拠にしない)\n'
  fi
  printf '%s\n' "$out" | neutralize_machine_lines
}

# I193: 機械が読む行（VERDICT: など）を行頭から外す。組み込みのレビューの出力を記録に貼るとき、
# その中の行（差分の中の文章を引用したものを含む）が判定の行として読まれないようにする。
# I197: 敵対的レビューの記録が読む行（ITEM・EXPERIMENT_BEGIN/END・合計の行）も対象にする
neutralize_machine_lines() {
  sed -E -e 's/^([[:space:]]*)(VERDICT|RISK|REVIEWED_COMMIT|STAGE_DONE|NEW_CRITICAL|NEW_HIGH|NEW_CRITICAL_TOTAL|NEW_HIGH_TOTAL|UNVERIFIED|ROUNDS|ITEM|FINDING|LEDGER|LEDGER_ROUND|FIX_GATE|FINAL_VERDICT|ADVERSARIAL_STAGE|ADVERSARIAL_VERDICT|CI_WAIT|OFFICIAL_SECURITY|REVIEW_COMPLETE):/\1> \2:/' \
    -e 's/^([[:space:]]*)(EXPERIMENT_BEGIN|EXPERIMENT_END)([[:space:]]|$)/\1> \2\3/'
}

# I193 7 回目 H2: 高リスク（パス判定 YES）で組み込みの /security-review が動かなかったら HIGH。
# 公式のセキュリティレビューは高リスクのときの多層防御の 1 枚なので、抜けたまま OK にしない（止まる側）。
# I212: 「動いた」は、出力に判定の行（findings_line_present SECURITY_FINDINGS）があるときだけ（文の形に頼らない）。
# I227: 差分が無くて動かしていない回は、本体の NO_DELTA=1 で OK にする。表示の文字列「(実行していない: 差分なし)」では
# 決めない（出力がそれを引用しても OK にしない・I212 台帳 F1）。NO_DELTA が 1 以外は動かした回として判定の行を求める
official_security_verdict() {   # $1=RISK_PATH（YES/NO） $2=NO_DELTA（1=差分なしで動かしていない） $3=組み込みの /security-review の出力
  [ "$1" = "YES" ] || { echo OK; return; }
  [ "$2" = "1" ] && { echo OK; return; }
  # 読めたかの決まりは official_output_readable の 1 か所（記録の注意と判定を食い違わせない）
  if official_output_readable security "$3"; then echo OK; else echo HIGH; fi
}

# I193: PR で動くワークフローのジョブ名（jobs.<id>.name。無ければ id）を 1 行ずつ出す。
# 対象は CI_WORKFLOWS（空白区切り・既定 .github/workflows/ci.yml .github/workflows/e2e.yml）。読めなければ何も出さない。
expected_ci_jobs() {
  # shellcheck disable=SC2086  # CI_WORKFLOWS は空白区切りの一覧として分ける
  python3 -I - ${CI_WORKFLOWS:-.github/workflows/ci.yml .github/workflows/e2e.yml} <<'PY' 2>/dev/null || true
import sys, yaml
for path in sys.argv[1:]:
    d = yaml.safe_load(open(path, encoding="utf-8")) or {}
    for jid, job in (d.get("jobs") or {}).items():
        print((job or {}).get("name") or jid)
PY
}

# I193・I498: CI 待ちの上限の既定（秒）。既定の正はこの 1 か所（pr-base-sync.sh の final も wait_ci そのものを呼ぶ・I530）。
# 1980 秒＝CI で時間の上限を持つ一番長いジョブ（.github/workflows/ci.yml の Harness Tests の分けた組 Harness Tests 1/4 などの
# それぞれ・timeout-minutes: 30。I727）が
# 自分の上限で止まるより先に待ちをやめないよう、30 分＋3 分（登録・順番待ちの分）。実測は 6〜11 分（PR #495 で 10 分 56 秒）
CI_WAIT_TIMEOUT_DEFAULT=1980
# CI 待ち。CI_WAIT_TIMEOUT 秒（既定 CI_WAIT_TIMEOUT_DEFAULT）まで CI_POLL_INTERVAL 秒（既定 15）ごとに見る。
# 使い方: wait_ci <PR番号> [比べるコミット]。比べるコミットを省くと手元の HEAD。I803: 手元に無いブランチの PR（Dependabot）は
# pr-base-sync.sh dependabot が PR の最新のコミットを渡す
# - PR の最新のコミット（headRefOid）が比べるコミットと違う → そのコミットを CI が見ていない（CI_WAIT: NOT_PUSHED・失敗）
# - fail か cancel が 1 つでもある → 失敗
# - PR で動くワークフローのジョブ（expected_ci_jobs）が全部、pass か skipping で出そろったときだけ成功。
#   チェックがまだ無い・一部しか登録されていない（push 直後）・ジョブ名を読めない・gh が失敗した → 待つ（時間切れで止まる）
# 戻り値: 0=成功（CI_WAIT: OK）/ 1=失敗（CI_WAIT: FAIL・NOT_PUSHED）/ 3=時間切れ（CI_WAIT: TIMEOUT）
wait_ci() {
  local pr="$1" timeout_s="${CI_WAIT_TIMEOUT:-$CI_WAIT_TIMEOUT_DEFAULT}" interval="${CI_POLL_INTERVAL:-15}" elapsed=0
  local head pr_head checks expected name state missing
  head="${2:-$(git rev-parse HEAD)}"
  pr_head=$(gh pr view "$pr" --json headRefOid -q .headRefOid 2>/dev/null || true)
  if [ "$pr_head" != "$head" ]; then
    echo "⛔ PR の最新のコミット（${pr_head:-取得できず}）が手元の HEAD（${head}）と違います。push してから実行してください。"
    echo "CI_WAIT: NOT_PUSHED"
    return 1
  fi
  expected=$(expected_ci_jobs)
  if [ -z "$expected" ]; then
    # 握りつぶして待ち続けると、CI が全部緑でも時間切れになるだけなので、理由を出して止める（I193 M5）
    echo "⛔ PR で動くワークフローのジョブ名を読めません（${CI_WORKFLOWS:-.github/workflows/ci.yml .github/workflows/e2e.yml}。python3 と PyYAML が要る）。"
    echo "CI_WAIT: NO_JOBS"
    return 1
  fi
  while [ "$elapsed" -lt "$timeout_s" ]; do
    checks=$(gh pr checks "$pr" --json name,bucket --jq '.[] | "\(.bucket)\t\(.name)"' 2>/dev/null || true)
    if printf '%s\n' "$checks" | grep -qE '^(fail|cancel)	'; then
      gh pr checks "$pr" 2>&1 || true
      echo "CI_WAIT: FAIL"
      return 1
    fi
    missing=""
    while IFS= read -r name; do
      [ -n "$name" ] || continue
      state=$(printf '%s\n' "$checks" | awk -F'\t' -v n="$name" '$2 == n { print $1 }' | head -1)
      case "$state" in pass|skipping) ;; *) missing="${missing} ${name}" ;; esac
    done <<< "$expected"
    if [ -z "$missing" ]; then
      echo "CI_WAIT: OK"
      return 0
    fi
    echo "  待ち${missing:+（未完了:${missing}）}... ${elapsed}s / ${timeout_s}s"
    sleep "$interval"
    elapsed=$((elapsed + interval))
  done
  echo "CI_WAIT: TIMEOUT"
  return 3
}

# I086: 高リスク判定の機械可読解析。
# RISK 行は VERDICT 行の直前（隣接行）に出力される正規仕様（code-reviewer.md）。
# 本文中の引用（fenced block・テーブル・fixture 等）に紛れた `RISK: NO` を拾って
# fail-open するのを防ぐため、「直後の行が VERDICT 行である RISK 行」のみを候補とし、
# その最後（＝最終 VERDICT 直前）を採用する。候補が無ければ YES（fail-closed）。
# （I086 敵対レビュー H2 対応: 本文全体 grep + tail -1 は引用注入で破れる）
detect_risk_flag() {
  local file="$1" v
  v=$(awk '
    /^RISK:[[:space:]]*YES[[:space:]]*$/ { pend="YES"; next }
    /^RISK:[[:space:]]*NO[[:space:]]*$/  { pend="NO";  next }
    /^VERDICT:/ { if (pend != "") last=pend; pend=""; next }
    { pend="" }
    END { if (last != "") print last }
  ' "$file" 2>/dev/null)
  if [ -n "$v" ]; then echo "$v"; return; fi
  echo "YES"
}

# I086→I181: パス決定論トリガ。「GitHub から復旧できない例外」（docs/runbooks/danger-ops.md
# 「GitHub から復旧できる範囲（I182）」）に関わるファイルの変更だけを強制 YES にする。
# それ以外の手元のハーネス（スキル・スクリプト・レビュー指示・中核文書・テスト）は GitHub が最後の守り
# （docs/runbooks/review-rules.md）なので対象外。LLM 側（code-reviewer.md・plan-reviewer.md）も同じ集合。
# case glob の * は / にも一致するため .github/* はワークフロー・CODEOWNERS を含む配下すべてに一致する。
# I593: この集合（guard_path_trigger）は変更の種類 guard・止めて聞く条件 2 の安全装置の集合と同じ。高リスクの判定
# path_risk_trigger は、これに「変更前の版で動かせない判定の部品」（review_mechanism_trigger）を足したもの。
guard_path_trigger() {
  local files="$1" f
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    case "$f" in
      .github/*|.pre-commit-config.yaml|.secrets.baseline|scripts/claude/hooks/pretooluse_guard.py|.claude/settings.json|.claude/settings.local.json) echo YES; return;;
    esac
  done <<< "$files"
  echo NO
}

# I593: 変更前の版（BASE の写し）で動かせない判定の部品。起動役そのもの（.claude/hooks/・作業ツリーから動く）・
# 本体の会話が作業ツリーから読む審査の段階のスキル・手元で作業ツリーの版が流れる gate-check.sh。
# レビュー役の定義・決まり・審査の入口は写しの版で動くので入れない（docs/runbooks/review-rules.md）。
review_mechanism_trigger() {
  local files="$1" f
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    case "$f" in
      .claude/hooks/*|.claude/skills/review-gate/*|.claude/skills/test-gate/*|.claude/skills/fix-loop/*|.claude/skills/plan-review/*|scripts/claude/gate-check.sh) echo YES; return;;
    esac
  done <<< "$files"
  echo NO
}

path_risk_trigger() {
  if [ "$(guard_path_trigger "$1")" = YES ] || [ "$(review_mechanism_trigger "$1")" = YES ]; then echo YES; else echo NO; fi
}

# I593: 審査が写しの版で動いていなければ（人が `!` で作業ツリーの版を流した）高リスク。判定は reviewer-agents-lib.sh
reviewer_source_risk() {
  if declare -F reviewer_from_snapshot >/dev/null && reviewer_from_snapshot; then echo NO; else echo YES; fi
}

# I086: 高リスク判定の合成（LLM RISK OR パス決定論）と敵対ステージ要否の決定を関数化する。
# 本体フローに直書きすると配線（OR・分岐）を壊してもテストが文字列存在のみで素通りする
# false-green になるため、挙動を関数として固定しユニットテストで検証する（敵対レビュー H5 対応）。
combine_risk() {   # $1=RISK_LLM $2=RISK_PATH → YES/NO
  if [ "$1" = "YES" ] || [ "$2" = "YES" ]; then echo YES; else echo NO; fi
}
adversarial_stage_decision() {   # $1=RISK_FINAL → REQUIRED/NOT_REQUIRED
  if [ "$1" = "YES" ]; then echo REQUIRED; else echo NOT_REQUIRED; fi
}
# I086 敵対レビュー H6 対応: SKILL が解析する機械可読行の emit を関数に集約する。
# 本体直書きだと RISK 行と ADVERSARIAL_STAGE 行が別変数を参照する誤配線をしても
# 前方一致 grep が素通りする（false-green）。引数 $2（risk_final）が両行を一貫して
# 決める構造に固定し、入出力対応をユニットテストで担保する。副作用なしの純関数。
emit_decision_lines() {   # $1=review_file $2=risk_final $3=final_verdict
  echo "REVIEW_FILE: $1"
  echo "RISK: $2"
  echo "FINAL_VERDICT: $3"
  echo "ADVERSARIAL_STAGE: $(adversarial_stage_decision "$2")"
}

# 案A(I069): レビュー記録（生産物）は生産者がコミットする。引数の1ファイルのみを path-scoped で
# add→commit（他の index/作業ツリーに触れない・auto-push しない・後続 close が push）。
# ブランチガード: 保護ブランチ（develop/main/detached HEAD/取得失敗）では commit せず未追跡のまま残す
#   （develop 直 commit 禁止＝絶対ルール3。未追跡分は close 案B が回収）。
# 非ブロック: add/commit が失敗してもレビューフロー（呼び出し元）は止めない。
commit_review_artifact() {
  local file="$1" issue="$2" kind="$3" branch
  branch=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "")
  case "$branch" in
    develop|main|HEAD|"")
      echo "ℹ️ ブランチ '${branch:-detached}' のため ${file} は commit しません（close 案B が回収）。"
      return 0 ;;
  esac
  if ! git add -- "$file" 2>/dev/null; then
    echo "⚠️ git add 失敗（未追跡のまま・close 案B が回収）: ${file}"
    return 0
  fi
  git commit -q -m "docs(${issue}): ${kind} 記録" -- "$file" 2>/dev/null \
    || echo "⚠️ git commit 失敗（未追跡のまま・close 案B が回収）: ${file}"
  return 0
}

# ---- I084: 決定論ゲート実走（auto_test.md 指定ゲートを実走し実 exit code を VERDICT に注入） ----

# 「## 決定論ゲート（自動実走）」直後の単一 fenced ```bash ブロックから
# 非空・非コメント行を 1 行 1 コマンドで抽出する（見出し不在なら空）。
extract_gate_commands() {
  local f="$1"
  [ -f "$f" ] || return 0
  awk '
    /^## 決定論ゲート（自動実走）/ { insec=1; next }
    insec && /^## /  { insec=0 }
    insec && /^```/  { infence = !infence; next }
    insec && infence {
      line=$0; sub(/[[:space:]]+$/, "", line)
      if (line ~ /^[[:space:]]*#/) next
      if (line ~ /^[[:space:]]*$/) next
      print line
    }
  ' "$f"
}

# ゲートコマンドを ALLOW（副作用なし・実走）/ HEAVY（test-gate 委譲・実走しない）/
# UNSAFE（allowlist 不一致・チェーン系＝実走しない fail-closed）に分類する。
# 判定順: HEAVY(先頭コマンド anchored) → allowlist(チェーンメタ文字ガード付き)ALLOW → UNSAFE。
classify_gate() {
  local cmd="$1"
  # 1. HEAVY: 先頭コマンド anchored（部分一致にしない。grep 引数の heavy 語で誤 defer しない）
  case "$cmd" in
    docker\ *|docker-compose\ *|npm\ *|npx\ *|pytest\ *|jest\ *|playwright\ *) echo HEAVY; return;;
    python\ -m\ pytest*|python3\ -m\ pytest*) echo HEAVY; return;;
    *manage.py\ test*) echo HEAVY; return;;
  esac
  # 2. チェーン/展開メタ文字を含む行は実走しない（実行する ALLOW のみに課す安全境界）
  # shellcheck disable=SC2016  # 単一引用符内は literal メタ文字（$( ` を展開させない意図）
  case "$cmd" in
    *';'*|*'|'*|*'&'*|*'`'*|*'$('*|*'>'*) echo UNSAFE; return;;
  esac
  # パストラバーサル拒否: case glob の `*` は `/` にもマッチするため、allowlist の
  # `bash scripts/claude/tests/*.sh` 経由で `.../../evil.sh` を実走させない（安全境界）。
  case "$cmd" in *'../'*) echo UNSAFE; return;; esac
  # 3. allowlist 前方一致（副作用なし読み取り系）→ ALLOW
  case "$cmd" in
    bash\ scripts/claude/tests/*.sh|bash\ scripts/claude/tests/*.sh\ *) echo ALLOW; return;;
    grep\ *) echo ALLOW; return;;   # I084-CL-GREP: doc-sync 存在（grep -q）
    !\ grep\ *) echo ALLOW; return;;   # doc-sync 不在（! grep -q＝pattern が無いとき exit0）
    python3\ -m\ json.tool*)   echo ALLOW; return;;
    bash\ -n\ *)               echo ALLOW; return;;
    python3\ -m\ py_compile\ *) echo ALLOW; return;;
  esac
  echo UNSAFE
}

# 1 ゲートを timeout 付きで実走し exit code を返す（command not found / timeout も非ゼロ＝fail-closed）。
# GATE_TIMEOUT はテストで上書き可能（既定 120 秒）。
# 不在検証 `! grep …` は特別扱い: 生 `!` はエラー(exit≥2・ファイル不在等)まで 0 に反転し
# false-PASS になるため、内側コマンドの exit を見て「一致なし(1)＝pass / それ以外＝fail-closed」に正す。
run_one_gate() {
  local cmd="$1" rc
  case "$cmd" in
    '! grep '*)
      timeout "${GATE_TIMEOUT:-120}" bash -c "${cmd#! }" >/dev/null 2>&1; rc=$?
      [ "$rc" -eq 1 ] && return 0 || return 1 ;;   # grep 一致なし(1)のみ pass・エラー(≥2)は fail
  esac
  timeout "${GATE_TIMEOUT:-120}" bash -c "$cmd" >/dev/null 2>&1
}

# I599: scripts/claude/ にレビュー前の中身が無いか（判定の本体 .claude/hooks/unreviewed.py の dirty。0 のときだけ真）。
# 引数（ゲートの行）は見ない: レビュー前の中身が 1 つでもあれば、テストのスクリプトは手元で流さない（第 2 版）
gate_reviewed() {
  local root
  root="$(git rev-parse --show-toplevel 2>/dev/null)" || return 1
  python3 -I -B "$root/.claude/hooks/unreviewed.py" dirty >/dev/null 2>&1
}

# 宣言ゲートを分類・実走し、グローバル GATE_EVIDENCE（証跡 md）/ GATE_VERDICT（OK|BLOCKER）を設定する。
# サブシェル汚染を避けるため呼び出し元は $() を使わず直呼びすること（W1）。
run_declared_gates() {
  local f="$1" cmd cls code had=0 reviewed=0
  GATE_VERDICT=OK; GATE_EVIDENCE=""
  gate_reviewed && reviewed=1   # I599: リポジトリ全体の問いなので 1 回だけ求める
  while IFS= read -r cmd; do
    [ -n "$cmd" ] || continue
    had=1
    cls=$(classify_gate "$cmd")
    # I599: レビュー前の中身があるときは、スクリプトを動かす行を手元で流さない（このスクリプトはサンドボックスの外で
    # 動くので、新しく書いたテストが外で動く）。test_*.sh は CI の Harness Tests（run-all.sh）が必ず流し、review-gate は
    # CI の合格を待つ。test_ で始まらないもの（CI が流さない）は止める。判定できないとき（判定のファイルが無い等）も流さない
    if [ "$cls" = ALLOW ] && [[ "$cmd" == bash\ scripts/claude/* ]] && [ "$reviewed" -eq 0 ]; then
      case "${cmd#bash scripts/claude/tests/}" in
        test_*)
          GATE_EVIDENCE+="- \`${cmd}\` → ⏭ レビュー前の中身のため手元では流さない（CI の Harness Tests が流す・I599）"$'\n' ;;
        *)
          GATE_EVIDENCE+="- \`${cmd}\` → ⚠️ レビュー前の中身で CI も流さないため実走しない（I599・fail-closed）"$'\n'
          GATE_VERDICT=BLOCKER ;;
      esac
      continue
    fi
    case "$cls" in
      ALLOW)
        code=0; run_one_gate "$cmd" || code=$?
        if [ "$code" -eq 0 ]; then
          GATE_EVIDENCE+="- \`${cmd}\` → exit=0 ✅"$'\n'
        else
          GATE_EVIDENCE+="- \`${cmd}\` → exit=${code} ❌ FAIL"$'\n'
          GATE_VERDICT=BLOCKER   # I084-RUN-FAIL: ALLOW 実走 FAIL は fail-closed
        fi ;;
      HEAVY)
        GATE_EVIDENCE+="- \`${cmd}\` → ⏭ test-gate に委譲（heavy・code-review では実走しない）"$'\n' ;;
      UNSAFE)
        GATE_EVIDENCE+="- \`${cmd}\` → ⚠️ 実走対象外（allowlist 不一致/チェーン系・fail-closed）"$'\n'
        GATE_VERDICT=BLOCKER ;;
    esac
  done < <(extract_gate_commands "$f")
  [ "$had" -eq 1 ] || GATE_EVIDENCE="(決定論ゲート宣言なし)"
}

# 宣言セクション外の fenced ```bash/```sh ブロック内に allowlist ゲートパターンがあれば HIGH。
# テーブルセル・インライン backtick・散文・heavy は非検出（本 auto_test.md 自身の自傷 HIGH を回避・W4）。
omission_lint() {
  local f="$1" outside hit
  [ -f "$f" ] || { echo OK; return; }
  outside=$(awk '
    /^## 決定論ゲート（自動実走）/ { insec=1; next }
    /^## / && insec { insec=0 }
    /^```/ { fence = !fence; next }
    { if (!insec && fence) print }
  ' "$f")
  hit=$(printf '%s\n' "$outside" | grep -oE '(bash[[:space:]]+scripts/claude/tests/[^[:space:]]+\.sh|grep[[:space:]]+-[qL]|python3[[:space:]]+-m[[:space:]]+json\.tool|bash[[:space:]]+-n[[:space:]]|python3[[:space:]]+-m[[:space:]]+py_compile)' | head -1)   # I084-OM-GREP
  [ -n "$hit" ] && echo HIGH || echo OK
}

# VERDICT 順位（BLOCKER>HIGH>OK）と、複数 VERDICT の最大を返す。
verdict_rank() { case "$1" in BLOCKER) echo 3;; HIGH) echo 2;; *) echo 1;; esac; }
combine_verdict() {
  local best=OK best_r=1 v r
  for v in "$@"; do
    r=$(verdict_rank "$v")
    if [ "$r" -gt "$best_r" ]; then best_r=$r; best="$v"; fi   # I084-CB-CMP
  done
  echo "$best"
}

# レビュー記録の先頭へ証跡セクションを prepend し、末尾の VERDICT 行を FINAL に書換える。
inject_gate_result() {
  local file="$1" evidence="$2" omission="$3" final="$4" tmp
  tmp=$(mktemp)
  {
    echo "## 決定論ゲート実行結果（code-review.sh 自動注入）"
    echo ""
    printf '%s\n' "$evidence"
    echo "- omission-lint: ${omission}"
    echo "- FINAL VERDICT（gate/omission/LLM 合成）: ${final}"
    echo ""
    echo "---"
    echo ""
    cat "$file"
  } > "$tmp"
  if grep -qE '^VERDICT:' "$tmp"; then
    sed -i -E "s/^VERDICT:.*/VERDICT: ${final}/" "$tmp"
  else
    printf '\nVERDICT: %s\n' "$final" >> "$tmp"
  fi
  mv "$tmp" "$file"
}

# ---- I197 §4.8: 基本レビューの台帳（やり直しは差分と台帳だけを見て、合否は台帳から決定論で出す） ----
# 台帳の行（スクリプトが書く）: `LEDGER: F<n> SEV=… STATUS=<open|resolved> SCOPE=<delta|outside> KIND=<app|harness|guard> STOP=<…> REPRO=<yes|no> RISK=<up|-> SECURITY=<yes|no> FILE=<パス|-> | 要約`
# レビュー役の行（code-reviewer が書く・I205）:
#   `FINDING: F<n> SEV=… STATUS=… FILE=<パス|-> LINE=<n|n-m|-> SECURITY=… STOP=<flow|leak|github|test|ac:<番号>|-> | 要約 | 再現: …`
# SCOPE（行で決める）と KIND（FILE のパスで決める）はレビュー役に書かせず、スクリプトが決める。止めるかは blocking()（I205: 変更の種類ごと）。
# 台帳は最新の記録に累積で全部書く

# I202（共通化）: レビューの記録（docs/reviews/ と docs/reviews/closed/ の <I###>_<種類>_*.md）を、ファイル名の時刻順に出す。
# 種類は code_review・adversarial_review・plan_review。gate-check.sh・adversarial-review.sh もこの関数を使う
review_records() {   # $1=I### $2=種類
  find docs/reviews -maxdepth 2 -type f -name "${1}_${2}_*.md" 2>/dev/null \
    | awk -F/ '{ print $NF "\t" $0 }' | LC_ALL=C sort | cut -f2
  return 0
}

# I202（共通化）: 記録の最後の `REVIEWED_COMMIT:` の SHA（無ければ空）
record_reviewed_commit() {   # $1=ファイル
  grep -oE '^REVIEWED_COMMIT:[[:space:]]*[0-9a-f]{7,40}[[:space:]]*$' "$1" 2>/dev/null | tail -1 | grep -oE '[0-9a-f]{7,40}' || true
}

# I212: 記録が「見終えた」か（REVIEW_COMPLETE: YES の行があれば exit 0）。行が無い古い記録は見終えていない扱い
# （起点にしない側＝見直す範囲が広がる側に倒す）
record_complete() { grep -qE '^REVIEW_COMPLETE:[[:space:]]*YES[[:space:]]*$' "$1" 2>/dev/null; }

# LEDGER_ROUND: のある（＝レビュー役が正常に終わった）コードレビュー記録を、ファイル名の時刻順に出す
ledger_records() {   # $1=I###
  local f
  while IFS= read -r f; do
    grep -qE '^LEDGER_ROUND:[[:space:]]*[0-9]+[[:space:]]*$' "$f" && printf '%s\n' "$f"
  done < <(review_records "$1" code_review)
  return 0
}
# 台帳のある最新のコードレビューの記録（無ければ空）。review_mode（台帳と周の数の引き継ぎ）と --route（I208）が使う
latest_ledger_record() { ledger_records "$1" | tail -1; }

# 全体か差分か: "full<TAB>1<TAB><TAB>" か "delta<TAB><n><TAB><起点の SHA><TAB><前の記録>"。
# 差分にするのは、台帳のある最新の記録の REVIEWED_COMMIT が今の HEAD の祖先のときだけ（rebase などで祖先でなければ全体）。
# I212: 起点は、台帳のある記録のうち見終えた（record_complete）最新の記録の REVIEWED_COMMIT（HEAD の祖先のものだけ）。
# 無ければブランチの分岐点（比べる相手との merge-base）＝ブランチ全体を差分のレビューとして見直す。
# 台帳と周の数（<n>・<前の記録>）は、起点に関係なく台帳のある最新の記録から引き継ぐ（I206 の番号の合流を壊さない）
review_mode() {   # $1=I### [$2=比べる相手（既定 origin/develop）]
  local last n sha rec rec_sha i base="" recs=()
  mapfile -t recs < <(ledger_records "$1")
  last=""; [ "${#recs[@]}" -gt 0 ] && last="${recs[-1]}"
  if [ -n "$last" ]; then
    n=$(grep -oE '^LEDGER_ROUND:[[:space:]]*[0-9]+[[:space:]]*$' "$last" | tail -1 | grep -oE '[0-9]+' || true)
    sha=$(record_reviewed_commit "$last")
    if [ -n "$n" ] && [ -n "$sha" ] && git merge-base --is-ancestor "$sha" HEAD 2>/dev/null; then
      # 新しい順に見て、最初に当たった記録で止める
      for (( i = ${#recs[@]} - 1; i >= 0; i-- )); do
        rec="${recs[i]}"
        record_complete "$rec" || continue
        rec_sha=$(record_reviewed_commit "$rec")
        if [ -n "$rec_sha" ] && git merge-base --is-ancestor "$rec_sha" HEAD 2>/dev/null; then base="$rec_sha"; break; fi
      done
      [ -n "$base" ] || base=$(git merge-base "${2:-origin/develop}" HEAD 2>/dev/null) || base=""
      if [ -n "$base" ]; then printf 'delta\t%s\t%s\t%s\n' "$(( n + 1 ))" "$base" "$last"; return 0; fi
    fi
  fi
  printf 'full\t1\t\t\n'
}

# 差分のレビューの範囲: ブランチ自身が変えたファイル（比べる相手との merge-base から HEAD）のうち、起点から HEAD までに
# 変わったもの（記録の場所を除く）。develop の取り込みで入った develop 側だけの変更は含めない
delta_files() {   # $1=比べる相手 $2=起点の SHA
  local own since
  own=$(branch_own_files "$1") || return 2
  since=$(git -c core.quotePath=false diff -z --name-only --no-renames "$2" HEAD | tr '\0' '\n') || return 2
  LC_ALL=C comm -12 <(printf '%s\n' "$own" | LC_ALL=C sort) <(printf '%s\n' "$since" | LC_ALL=C sort) | grep -v '^$' || true
  return 0
}

# I205: ブランチ自身が変えたファイル（比べる相手との merge-base から rev〔既定 HEAD〕・記録の場所を除く）。delta_files の土台。
# I202: -z で読む（引用符などを含む名前もそのまま）。gate-check.sh の branch_files もこの関数を使う
branch_own_files() {   # $1=比べる相手 [$2=rev]
  local rev="${2:-HEAD}" mb f
  mb=$(git merge-base "$1" "$rev") || return 2
  while IFS= read -r -d '' f; do
    [ -n "$f" ] && ! is_record_path "$f" && printf '%s\n' "$f"
  done < <(git -c core.quotePath=false diff -z --name-only --no-renames "$mb" "$rev")
  return 0
}

# I205: 差分の中かどうかを行で決めるための、行の塊「<パス>\t<始め>\t<終わり>」（HEAD の行番号）。
# 全体のレビュー（起点が空）: ブランチが変えた行（merge-base から HEAD）。
# 差分のレビュー: 起点から HEAD までに変わった行のうち、ブランチが変えた行（develop の取り込みで入った行は入れない）。
# 消しただけの塊は消した位置の 1 行、塊の無い変更（バイナリなど）はファイル全体。
# 読み取りが崩れても見逃し側に倒れないよう（I205 計画 4.11）: git の設定（接頭辞・外部 diff・相対パス）に左右されない
# オプションで取り、対象のファイルのうち diff に出てこなかったものはファイル全体にする。git が失敗したら 2（本体は止める）
delta_hunks() {   # $1=比べる相手 $2=起点の SHA（空なら全体のレビュー）
  local mb files a b l rc
  mb=$(git merge-base "$1" HEAD) || return 2
  if [ -n "$2" ]; then files=$(delta_files "$1" "$2") || return 2; else files=$(branch_own_files "$1") || return 2; fi
  [ -n "$files" ] || return 0
  a=$(mktemp); b=$(mktemp); l=$(mktemp)
  printf '%s\n' "$files" > "$l"
  xargs -d '\n' git --literal-pathspecs -c core.quotePath=false diff -U0 --no-renames --no-color --no-ext-diff --no-textconv --no-relative \
    --src-prefix=a/ --dst-prefix=b/ "$mb" HEAD -- < "$l" > "$a" || { rm -f "$a" "$b" "$l"; return 2; }
  if [ -n "$2" ]; then
    # 起点からの塊と、ブランチ自身の塊（merge-base から）の重なりだけ
    xargs -d '\n' git --literal-pathspecs -c core.quotePath=false diff -U0 --no-renames --no-color --no-ext-diff --no-textconv --no-relative \
      --src-prefix=a/ --dst-prefix=b/ "$2" HEAD -- < "$l" > "$b" || { rm -f "$a" "$b" "$l"; return 2; }
    hunks_from_diff "$l" "$a" "$b"
  else
    hunks_from_diff "$l" "$a"
  fi
  rc=$?; rm -f "$a" "$b" "$l"; return "$rc"
}
# diff（-U0）から行の塊を出す: <対象のファイルの一覧> <diff A> [<diff B>（あれば A と重なる行だけ）]
hunks_from_diff() { python3 -I -c "$_HUNKS_PY" "$@"; }

_HUNKS_PY='
import re, sys
HUNK = re.compile(r"@@ -[0-9]+(?:,[0-9]+)? \+([0-9]+)(?:,([0-9]+))? @@")
WHOLE = [(1, 999999999)]
def hunks(path):
    out, cur, head = {}, None, False
    for line in open(path, encoding="utf-8", errors="replace").read().split("\n"):
        if line.startswith("diff --git "):
            cur = line[len("diff --git "):].rsplit(" b/", 1)[-1]
            out.setdefault(cur, []); head = True
        elif head and line.startswith("+++ "):
            # 見出しとして読むのは diff --git の後、最初の @@ までだけ（追加した行の中身「++ …」と取り違えない）
            if line.startswith("+++ b/"):
                # 空白を含むパスでは、git が行末にタブを付ける（I205 F11）
                cur = line[len("+++ b/"):].rstrip("\t"); out.setdefault(cur, [])
        elif cur is not None and line.startswith("@@ "):
            head = False
            m = HUNK.match(line)
            if m:
                c, d = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
                out[cur].append((max(c, 1), max(c, 1)) if d == 0 else (c, c + d - 1))
    # 塊の無い変更（バイナリ・モード）はファイル全体
    return {p: (r or WHOLE) for p, r in out.items()}
expected = [l for l in open(sys.argv[1], encoding="utf-8").read().split("\n") if l]
a = hunks(sys.argv[2])
b = hunks(sys.argv[3]) if len(sys.argv) > 3 else a
# 対象のファイルなのに diff に出てこなかった（読み取りが崩れた）ものは、ファイル全体（止める側）
for p in expected:
    if p not in a or p not in b:
        a[p] = b[p] = WHOLE
if b is a:   # 全体のレビュー: そのまま出す
    for p in sorted(a):
        for s, e in a[p]:
            print(f"{p}\t{s}\t{e}")
    sys.exit(0)
for p in sorted(set(a) & set(b)):
    for s1, e1 in a[p]:
        for s2, e2 in b[p]:
            s, e = max(s1, s2), min(e1, e2)
            if s <= e:
                print(f"{p}\t{s}\t{e}")
'

_LEDGER_PY='
import os, re, sys
# I202 F5: STOP= の後ろに任意の目印 RISK=up（計画の見立てを超えた高リスクの変更。止めるかどうかとは別で、敵対的レビューを必須にする）
# I512: RISK の後ろに任意の目印 ACCEPTED=R<番号>（計画書の「## 8. Risk & 回避策」で処遇が受け入れの行。振り分けにだけ効き、止める判定には効かない）
FIND = re.compile(r"FINDING: (F[0-9]+) SEV=(Blocker|High|Medium|Low) STATUS=(open|resolved) FILE=(\S+) LINE=(\S+) SECURITY=(yes|no) STOP=(\S+)(?: RISK=(up))?(?: ACCEPTED=(R[0-9]+))?(?: \| (.*))?")
# 前の形（I197・KIND などの欄なし／I205・RISK の欄なし／I202・FILE の欄なし）の行も読む。足りない欄は止める側の既定値（app・STOP=-・REPRO=yes）。
# RISK・FILE は -（I208: FILE はその指摘のファイル。一覧の行に出す）
LEDG = re.compile(r"LEDGER: (F[0-9]+) SEV=(Blocker|High|Medium|Low) STATUS=(open|resolved) SCOPE=(delta|outside)(?: KIND=(app|harness|guard) STOP=(\S+) REPRO=(yes|no)(?: RISK=(up|-))?(?: ACCEPTED=(R[0-9]+))?)? SECURITY=(yes|no)(?: FILE=(\S+))?(?: \| (.*))?")
REPRO_MARK = re.compile(r"(?:^|\s*\|)\s*再現:")   # 要約の後ろの「| 再現: …」の印（最後のものを使う）
NO_REPRO = {"なし", "無し", "-", "none", "n/a"}   # 「再現: なし」などは再現なし（I205-F5）
# 「なし（理由）」「なし。」のように、先頭が「なし」などで直後が句読点・括弧・コロンでも再現なし（I206 F7）。
# 直後が文字・空白（「なしでも落ちる」「なし 入力 x」）は再現あり。「-」は完全一致だけ（箇条書きの「- 入力…」を外さない）
NO_REPRO_HEAD = re.compile(r"(?:なし|無し|none|n/a)(?:$|[（(。、.,:：])")
RANK = {"Low": 0, "Medium": 1, "High": 2, "Blocker": 3}
# ハーネスの止める条件の一覧（I205）: ① flow 流れが動かなくなる ② leak 秘密情報・個人情報が外に出る
# ③ github develop・main を直接壊す／GitHub から戻せない設定を壊す ④ ac:<番号> 受け入れ条件の未達
# ⑤ test テストを弱める差分（入力の TEST_WEAKENING）に計画書の理由が無い（I593。種類によらず止める）
STOP_RE = re.compile(r"flow|leak|github|test|ac:[0-9]+")
LINE_RE = re.compile(r"([0-9]+)(?:-([0-9]+))?")
HUNK_MARGIN = 3   # 塊の前後の行数（git の既定の前後の行数と同じ）
# 変更の種類（I205）。guard は guard_path_trigger() と同じ集合（テスト R-K2 で一致を固定・I593 で path_risk_trigger から分けた）。どれでもないものは app（厳しい側）
GUARD_PREFIX = (".github/",)
GUARD_FILES = {".pre-commit-config.yaml", ".secrets.baseline", "scripts/claude/hooks/pretooluse_guard.py",
               ".claude/settings.json", ".claude/settings.local.json"}
HARNESS_PREFIX = (".claude/", "scripts/claude/", "docs/", "rules/")
HARNESS_FILES = {"CLAUDE.md", ".mcp.json", ".worktreeinclude"}
# kind_of は casefold して比べるので、比べる相手も 1 回だけ casefold しておく（I205-F4）
GUARD_CF = {f.casefold() for f in GUARD_FILES}
HARNESS_CF = {f.casefold() for f in HARNESS_FILES}

def norm_path(path):
    # 表記の形を列挙せず、:行番号 を除いてリポジトリのルート（cwd）からの相対パスに揃える
    return os.path.relpath(os.path.normpath(os.path.abspath(path.split(":", 1)[0])))

def kind_of(path):
    # 大文字・小文字の表記違いも同じ場所として比べる（scope_of の casefold と合わせる・I205-F4。前置きの一覧は小文字）
    p = path.casefold()
    if p in GUARD_CF or p.startswith(GUARD_PREFIX):
        return "guard"
    if p in HARNESS_CF or p.startswith(HARNESS_PREFIX):
        return "harness"
    return "app"

def split_repro(rest):
    # 要約と再現を、最後の「| 再現:」で分ける（要約の中の「| 再現:」で切れない）。中身が空・「なし」などなら再現なし（I205-F5）
    ms = list(REPRO_MARK.finditer(rest))
    if not ms:
        return rest.strip(), "no"
    m = ms[-1]
    body = rest[m.end():].strip()
    return rest[:m.start()].strip(), "no" if (not body or body.casefold() in NO_REPRO or NO_REPRO_HEAD.match(body.casefold())) else "yes"

def branch_kind(paths):
    # FILE=- の指摘の種類: ブランチが変えたファイルに guard があれば guard、無くて app があれば app、どちらも無ければ harness
    ks = set(kind_of(p) for p in paths)
    return "guard" if "guard" in ks else "app" if ("app" in ks or not paths) else "harness"

def read_lines(path):
    return [l for l in open(path, encoding="utf-8", errors="replace").read().split("\n") if l] if path else []

def read_findings(path):
    out = []
    for line in open(path, encoding="utf-8", errors="replace").read().split("\n"):
        if not line.startswith("FINDING:"):
            continue
        m = FIND.fullmatch(line.rstrip())
        if not m:
            print("形の崩れた FINDING 行: " + line[:120], file=sys.stderr)
            sys.exit(2)
        out.append(m.groups())   # (id, SEV, STATUS, FILE, LINE, SECURITY, STOP, RISK, ACCEPTED, 残り)
    return out

def read_ledger(path):
    led = {}
    if path:
        for line in open(path, encoding="utf-8", errors="replace").read().split("\n"):
            m = LEDG.fullmatch(line.rstrip())
            if m:
                fid, sev, st, scope, kind, stop, repro, risk, acc, sec, file, title = m.groups()
                led[fid] = [sev, st, scope, kind or "app", stop or "-", repro or "yes", sec, title or "", risk or "-", file or "-", acc or "-"]
    return led

def ledger_line(fid, e):
    sev, st, scope, kind, stop, repro, sec, title, risk, file, acc = e
    # 目印はあるときだけ書く（無い行は I512 の前と 1 文字も変えない）
    mark = f" ACCEPTED={acc}" if acc != "-" else ""
    return f"LEDGER: {fid} SEV={sev} STATUS={st} SCOPE={scope} KIND={kind} STOP={stop} REPRO={repro} RISK={risk}{mark} SECURITY={sec} FILE={file}" + (f" | {title}" if title else "")

def blocking(e):
    sev, st, scope, kind, stop, repro, sec = e[:7]
    if st != "open":
        return False
    sec_blocker = sev == "Blocker" and sec == "yes"
    if kind == "guard":           # GitHub から復旧できない例外: I197 のまま（再現は問わない）
        return RANK[sev] >= 2 and (scope == "delta" or sec_blocker)
    if repro != "yes":            # 再現の無い指摘は止めない（アプリ本体・ハーネス共通）
        return False
    if sec_blocker:               # 差分の外でもセキュリティの Blocker は止める（共通）
        return True
    if scope != "delta":
        return False
    if kind == "app":             # アプリ本体: Blocker・High・Medium。受け入れ条件の未達（ac:<番号>）・理由の無いテストの弱め（test・I593）は重大度に関係なく止める
        return RANK[sev] >= 1 or stop.startswith("ac:") or stop == "test"
    return bool(STOP_RE.fullmatch(stop))   # それ以外のハーネス: 止める条件の一覧に当たるものだけ（重大度は見ない）

def is_rest(e):
    # 台帳の残り: open で止めない指摘（差分のレビューの入力に見せ、直ったら resolved と書いてよい・I202）
    return e[1] == "open" and not blocking(e)

PLAN_RISK_HEAD = re.compile(r"## 8\.")   # I512: 計画書の「## 8. Risk & 回避策」の節
PLAN_RISK_ROW = re.compile(r"\|\s*(R[0-9]+)\s*[:：]")   # 表の行の最初のセルが R<番号>: で始まる
PLAN_COMMENT = re.compile(r"<!--.*?-->", re.S)   # 閉じた HTML コメント（行をまたいでも・1 行に複数でも）
PLAN_FENCE = re.compile(r" {0,3}(```|~~~)")   # コードの囲みの開き・閉じ（行頭から空白 3 つまで）

def strip_fences(text):
    # 囲みの中は本文ではない: 開きから同じ記号の閉じまでの行を取り除く（閉じていなければ後ろを全部取り除く＝fail-closed）
    out, fence = [], None
    for line in text.split("\n"):
        m = PLAN_FENCE.match(line)
        if fence:
            if m and m.group(1) == fence:
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        out.append(line)
    return "\n".join(out)

def accepted_risks(plan):
    # I512: 計画書の 8 の節の表で、最後のセルが「受け入れ」と完全に一致する行の R 番号の集合。
    # 同じ R 番号に受け入れでない行が 1 つでもあれば外す（処遇が食い違う番号は受け入れと確かめられない）。
    # 本文でないところは先に全文から取り除く（行ごとの特例を積まない）: コードの囲み → 閉じた HTML コメントの順。
    # 閉じていない <!-- から後ろは読まない。
    # パスが空・読めない・節が無いときは空の集合（目印が効かない＝今までどおりの振り分け・fail-closed）
    if not plan or not os.path.isfile(plan):
        return set()
    text = PLAN_COMMENT.sub("", strip_fences(open(plan, encoding="utf-8", errors="replace").read())).split("<!--", 1)[0]
    acc, other, inside = set(), set(), False
    for line in text.split("\n"):
        if line.startswith("## "):
            inside = bool(PLAN_RISK_HEAD.match(line))
            continue
        if not inside:
            continue
        m = PLAN_RISK_ROW.match(line)
        if not m:
            continue
        cells = line.rstrip().split("|")
        if len(cells) > 2 and cells[-1] == "" and cells[-2].strip() == "受け入れ":
            acc.add(m.group(1))
        else:
            other.add(m.group(1))
    return acc - other

def accepted_why_not(e, acc_set):
    # I512: 目印が効かない理由（効くなら空）。効くのは計画書で受け入れた R 番号の、Medium 以下・再現なし・アプリ本体でない行だけ
    # （アプリ本体は目印に関係なく後続イシュー。効かせると Medium・SECURITY=yes の行が最優先から外れる）
    if e[10] not in acc_set:
        return "計画書の 8 の表に処遇が受け入れの行が無い"
    if RANK[e[0]] > 1:
        return "High 以上"
    if e[5] != "no":
        return "再現あり"
    if e[3] == "app":
        return "アプリ本体"
    return ""

ACCEPTED_DROPS = ("SECURITY=yes", "guard の Medium 以上")   # I512: 計画で受け入れた行で外す理由（止める判定は変えない）

def route_reasons(e):
    # I208: open の指摘を後続イシューにする理由（欄の値だけで決める。要約は見ない）。空なら軽い指摘の一覧
    sev, kind, repro, sec = e[0], e[3], e[5], e[6]
    r = []
    if blocking(e):
        r.append("止める指摘")
    if RANK[sev] >= 1 and repro == "yes":
        r.append("再現のある Medium 以上")
    if sec == "yes" and (repro == "yes" or RANK[sev] >= 1):
        r.append("SECURITY=yes")   # I480: Low かつ再現なしは一覧へ（最優先の後続が続かないように）
    if kind == "app":
        r.append("アプリ本体")
    if kind == "guard" and RANK[sev] >= 1:
        r.append("guard の Medium 以上")   # GitHub から復旧できない例外: 再現を問わない（blocking() の guard は High 以上で、こちらは Medium 以上）
    return r

mode = sys.argv[1]
if mode == "parse":
    for g in read_findings(sys.argv[2]):
        print("\t".join(x or "" for x in g[:7] + g[9:]))   # RISK・ACCEPTED の欄は出さない（列はこれまでどおり）
elif mode == "kinds":
    # kinds <パスの一覧>: 「種類\tパス」を出す（レビュー役の入力の「変更の種類」の節）
    for p in read_lines(sys.argv[2]):
        print(f"{kind_of(p)}\t{p}")
elif mode == "update":
    # update <full|delta> <前の記録|""> <今回のレビュー> <行の塊の一覧（delta_hunks）> [<ブランチが変えたファイルの一覧>]
    review_kind, prev, cur, hunk_file = sys.argv[2:6]
    branch_files = read_lines(sys.argv[6]) if len(sys.argv) > 6 else []
    # I799: 受け付ける番号の一覧（任意）。受け入れ条件の見直しの回は、開いた STOP=ac: の番号だけを台帳に入れる
    only = set(read_lines(sys.argv[7])) if len(sys.argv) > 7 else None
    led = read_ledger(prev) if review_kind == "delta" else {}
    # 差分のレビューの入力に見せた指摘: 止める指摘（書き直す）と「台帳の残り」（止めない open の指摘。直ったときだけ
    # resolved と書いてよい・I202 台帳の限界）。台帳の残りの番号の行の扱いは下のループの中（I207）
    shown = set(k for k, e in led.items() if blocking(e))
    rest_ids = set(k for k, e in led.items() if is_rest(e))
    remap, seen = {}, set()   # 今回のレビューの中で振り直した番号・読んだ番号（同じ番号の 2 回目は同じ指摘の書き直し・I197-F12）
    hunks = {}
    for l in read_lines(hunk_file):
        p, s, e = l.rsplit("\t", 2)   # 後ろの 2 列が行番号（パスにタブが入っても落ちない・I205 F11）
        hunks.setdefault(p.casefold(), []).append((int(s), int(e)))
    findings = read_findings(cur)
    if only is not None:
        # 番号の振り直しより前に絞る（一覧の外の行が振り直した番号で入り込まないように）
        findings = [g for g in findings if g[0] in only]
    # 振り直し先は、前の台帳と今回のレビューの番号のどちらとも重ならない番号から振る（I206 F1: 合流を防ぐ）
    next_id = max([int(k[1:]) for k in led] + [int(g[0][1:]) for g in findings] or [0]) + 1
    def scope_of(path, line, stop):
        # delta（止める側）: 受け入れ条件の未達・FILE=-・行が読めない・リポジトリの外・実在しないファイル・塊と重なる行。
        # outside にするのは「リポジトリの中の実在のファイルで、どの塊（前後 HUNK_MARGIN 行）とも重ならない行」だけ
        # 理由の無いテストの弱め（test・I593）も受け入れ条件の未達と同じく行によらず差分の中（消えた行に向く指摘で、
        # HEAD の行が変更の塊と重ならないことが普通にあるため）
        if stop.startswith("ac:") or stop == "test" or path == "-":
            return "delta"
        m = LINE_RE.fullmatch(line)
        if not m:
            return "delta"
        norm = norm_path(path)
        if norm == ".." or norm.startswith("../") or not os.path.isfile(norm):
            return "delta"
        # guard のファイルは、ブランチが変えたファイルなら行に関係なく差分の中（I197 のまま＝ファイル単位・I205-F3）
        if kind_of(norm) == "guard" and norm.casefold() in hunks:
            return "delta"
        a = int(m.group(1)); b = int(m.group(2) or a)
        a, b = min(a, b), max(a, b)
        # 大文字・小文字を区別しないファイルシステムでの表記違いも同じファイルとして比べる（I202 F16）
        for s, e in hunks.get(norm.casefold(), []):
            if a <= e + HUNK_MARGIN and b >= s - HUNK_MARGIN:
                return "delta"
        return "outside"
    def merged(o, sev, st, stop, repro, sec, title, risk, file, acc):
        # 既にある行への書き直し: SCOPE・KIND は前のまま（今回の範囲で決め直すと、触っていない行の未解決の指摘が消える）。
        # 止める側の値は残す（重大度は下げない・SECURITY・REPRO は yes が残る・一覧に当たる STOP は残る・RISK は up が残る）。
        # FILE は前のまま（I208。前の形の行の - だけ今回の値で埋める）。ACCEPTED は今回の行の値（I512: 最新のレビュー役の判断。
        # 外せば - になり、振り分けは後続イシュー側に倒れる）
        return [sev if RANK[sev] > RANK[o[0]] else o[0], st, o[2], o[3],
                o[4] if STOP_RE.fullmatch(o[4]) else stop, "yes" if "yes" in (repro, o[5]) else "no",
                "yes" if "yes" in (sec, o[6]) else "no", title or o[7], "up" if "up" in (risk, o[8]) else "-",
                o[9] if o[9] != "-" else file, acc]
    for fid, sev, st, path, line, sec, stop, risk, acc, rest in findings:
        stop = stop if STOP_RE.fullmatch(stop) else "-"
        risk = risk or "-"
        acc = acc or "-"
        title, repro = split_repro(rest or "")
        # この行だけで決めた台帳の行（新しい指摘のときと、台帳の残りの行が止める中身かの判定に使う。既にある指摘の書き直しでは使わない）
        file = "-" if path == "-" else norm_path(path)   # I208: 一覧の行に出すファイル（kind_of と同じく :行番号 を除いて揃える）
        kind = branch_kind(branch_files) if path == "-" else kind_of(file)
        fresh = [sev, st, scope_of(path, line, stop), kind, stop, repro, sec, title, risk, file, acc]
        if fid in rest_ids:
            # I207: 台帳の残りの番号の行は、同じ回の何行目でも、その行の中身だけで決める（同じ回の前の行に左右されない・F2）
            if st == "resolved":
                # 直った: 前の行を resolved にする（振り直し先には付けない）
                led[fid] = merged(led[fid], sev, st, stop, repro, sec, title, risk, file, acc)
                continue
            if not blocking(fresh):
                # 止めない中身（「直していない」の書き直しなど）: 新しい行を作らず（I206 F8）、STATUS・要約は前のまま、
                # 止める側の値だけ前の行へ合流する（F1）
                o = led[fid]
                led[fid] = merged(o, sev, o[1], stop, repro, sec, o[7], risk, file, acc)
                continue
            # 止める中身の open は、下で新しい指摘として振り直す（前の SCOPE を引き継いで止まらなくなるのを防ぐ・I197-F1 の守り）
        keep = fid in seen or fid in shown
        if fid in remap:
            fid = remap[fid]
        elif fid in led and not keep:
            # 入力に見せていない既存の番号（直った指摘）・台帳の残りの番号を open で使った行は、新しい指摘として振り直す
            remap[fid] = f"F{next_id}"
            fid = remap[fid]
            next_id += 1
        seen.add(fid)
        if fid in led:
            led[fid] = merged(led[fid], sev, st, stop, repro, sec, title, risk, file, acc)   # 既にある指摘の書き直し
        else:
            led[fid] = fresh
    for fid in sorted(led, key=lambda x: int(x[1:])):
        print(ledger_line(fid, led[fid]))
elif mode == "blocking":
    # 止める指摘の LEDGER 行だけを出す（差分のレビューの入力・記録の「止める指摘」の節。合否と同じ blocking() で選ぶ）
    led = read_ledger(sys.argv[2])
    for fid in sorted(led, key=lambda x: int(x[1:])):
        if blocking(led[fid]):
            print(ledger_line(fid, led[fid]))
elif mode == "ac_open":
    # I799: 止める指摘のうち STOP=ac: の LEDGER 行（受け入れ条件の見直しの対象。止める判定と同じ blocking() で選ぶ）
    led = read_ledger(sys.argv[2])
    for fid in sorted(led, key=lambda x: int(x[1:])):
        if blocking(led[fid]) and led[fid][4].startswith("ac:"):
            print(ledger_line(fid, led[fid]))
elif mode == "open":
    # 台帳の残り（STATUS=open で止めない指摘）の LEDGER 行（差分のレビューの入力・I202 台帳の限界）
    led = read_ledger(sys.argv[2])
    for fid in sorted(led, key=lambda x: int(x[1:])):
        if is_rest(led[fid]):
            print(ledger_line(fid, led[fid]))
elif mode == "route":
    # I208: route <issue|backlog> <台帳のファイル> [<計画書>]: open の指摘（止める指摘も含む）を欄の値だけで振り分け、retro がそのまま使う行を出す。
    # issue は後続イシューにする行（理由つき）、backlog は軽い指摘の一覧（docs/reviews/backlog/）に貼る行。
    # I512: 計画書があれば、目印 ACCEPTED=R<番号> を 8 の表と照合する（無い・合わなければ目印は効かない）
    side = sys.argv[2]
    if side not in ("issue", "backlog"):
        print("route の種類は issue か backlog: " + side, file=sys.stderr)
        sys.exit(2)
    led = read_ledger(sys.argv[3])
    acc_set = accepted_risks(sys.argv[4] if len(sys.argv) > 4 else "")
    for fid in sorted(led, key=lambda x: int(x[1:])):
        e = led[fid]
        if e[1] != "open":
            continue
        why_not = accepted_why_not(e, acc_set) if e[10] != "-" else "目印なし"
        ok = not why_not
        if e[10] != "-" and not ok:
            print(f"目印を使わない: {fid} ACCEPTED={e[10]}（{why_not}）", file=sys.stderr)
        r = [x for x in route_reasons(e) if not (ok and x in ACCEPTED_DROPS)]
        head = f"- {fid} SEV={e[0]} REPRO={e[5]} KIND={e[3]} SECURITY={e[6]} FILE={e[9]} | {e[7]}"
        if side == "issue" and r:
            print(f"{head} | 後続イシューにする理由: " + "・".join(r))
        elif side == "backlog" and not r:
            why = []
            if e[0] == "Low":
                why.append("Low")
            if e[5] == "no":
                why.append("再現なし")
            if not why:   # route_reasons() の条件を変えて、一覧に回す理由の無い行ができたら止める（黙って一覧に落とさない）
                print("一覧に回す理由の無い行: " + fid, file=sys.stderr)
                sys.exit(2)
            if ok:
                why.append(f"計画で受け入れ（{e[10]}）")
            print(f"{head} | 一覧に回した理由: " + "／".join(why))
elif mode == "risk":
    # risk <台帳のファイル…>: どれかの台帳の行に RISK=up があれば YES（計画の見立てを超えた高リスク・I202 F5）。
    # 数えるのは KIND=app の行だけ（ハーネスだけの変更では付けない決まりをスクリプトで強制・guard はパスの判定で YES になる・I206 F6）
    print("YES" if any(e[8] == "up" and e[3] == "app" for p in sys.argv[2:] for e in read_ledger(p).values()) else "NO")
elif mode == "verdict":
    stops = [e for e in read_ledger(sys.argv[2]).values() if blocking(e)]
    print("BLOCKER" if any(e[0] == "Blocker" for e in stops) else "HIGH" if stops else "OK")
'
# FINDING 行を「id\tSEV\tSTATUS\tFILE\tLINE\tSECURITY\tSTOP\t要約（と再現）」で出す。形の崩れた FINDING 行があれば 2
parse_findings() { python3 -I -c "$_LEDGER_PY" parse "$1"; }
# パスの一覧（ファイル）の各行を「種類\tパス」で出す（I205: app / harness / guard）
ledger_kinds() { python3 -I -c "$_LEDGER_PY" kinds "$1"; }
# 累積の台帳（LEDGER 行）を出す: <full|delta> <前の記録|""> <今回のレビュー> <行の塊の一覧> [<ブランチが変えたファイルの一覧>]。
# 形の崩れた FINDING 行があれば 2
ledger_update() { python3 -I -c "$_LEDGER_PY" update "$@"; }
# 台帳の合否: 止める指摘（blocking()・変更の種類ごと）に Blocker があれば BLOCKER、ほかの止める指摘があれば HIGH、無ければ OK
ledger_verdict() { python3 -I -c "$_LEDGER_PY" verdict "$1"; }
# 止める指摘（合否と同じ規則）の LEDGER 行だけを出す
ledger_blocking() { python3 -I -c "$_LEDGER_PY" blocking "$1"; }
# I799: 止める指摘のうち STOP=ac: の LEDGER 行を出す（受け入れ条件の見直しの対象。番号は 2 列目）
ledger_ac_open() { python3 -I -c "$_LEDGER_PY" ac_open "$1"; }
# 台帳の残り（open で止めない指摘）の LEDGER 行だけを出す（I202）
ledger_open_rest() { python3 -I -c "$_LEDGER_PY" open "$1"; }
# open の指摘の振り分け（I208）: <issue|backlog> <台帳のファイル>。種類の誤りは 2
ledger_route() { python3 -I -c "$_LEDGER_PY" route "$@"; }
# 台帳（ファイルをいくつでも）に計画の見立てを超えた高リスクの目印（RISK=up）があれば YES（I202 F5）
ledger_risk() { python3 -I -c "$_LEDGER_PY" risk "$@"; }

# 高リスクの判定（計画の段階で決める・周ごとに変えない）: 最新の計画レビュー記録の「## 高リスク判定」の `判定: Yes|No`。
# 読めない・記録が無いときは YES（止まる側）
plan_risk() {   # $1=I###
  local f v
  # set -euo pipefail の下でも、見つからないときに止まらず空になるよう || true を付ける
  f=$(review_records "$1" plan_review | tail -1 || true)
  [ -n "$f" ] || { echo YES; return; }
  # 読み方は plan-issue-review.sh の detect_plan_verdict の保険と同じ（大文字・小文字を区別しない・行末まで Yes か No だけ）
  v=$(awk '/^## 高リスク判定/ { s=1; next } s && /^## / { s=0 } s && /^判定:/ { print toupper($0); exit }' "$f" \
        | grep -oE '^判定:[[:space:]]*(YES|NO)[[:space:]]*$' | grep -oE '(YES|NO)' || true)
  if [ "$v" = "NO" ]; then echo NO; else echo YES; fi
}

# 記録の RISK 行を 1 行にして、最後の VERDICT 行の直前に置く（code-reviewer の RISK 行は使わず、スクリプトの判定で書き直す）
set_risk_line() {   # $1=ファイル $2=YES|NO
  local tmp; tmp=$(mktemp)
  awk -v r="$2" '
    NR == FNR { if ($0 ~ /^RISK:/) next; n++; line[n] = $0; if ($0 ~ /^VERDICT:/) last = n; next }
    END { for (i = 1; i <= n; i++) { if (i == last) print "RISK: " r; print line[i] } if (last == 0) print "RISK: " r }
  ' "$1" /dev/null > "$tmp"
  mv "$tmp" "$1"
}

# I593: テストを弱めうる差分を決定論で数える（plan_I593.md 4-5）。引数 <base> <head>。1 行 1 件で
#   TEST_WEAKENING: deleted <パス> ／ fewer-tests <パス> <前>-><後> ／ fewer-checks <パス> <前>-><後> ／ skip <パス>:<行> <中身>
# を出す。無ければ `TEST_WEAKENING: なし`。git が失敗したら非 0（呼ぶ側が止める）。止めるかはレビュー役が計画書と照らして決める
_TEST_WEAKENING_PY='
import re, subprocess, sys
base, head = sys.argv[1], sys.argv[2]
def git(*a):
    return subprocess.run(["git", "-c", "core.quotePath=false", *a], capture_output=True, text=True, check=True).stdout
def is_test(p):
    name = p.rsplit("/", 1)[-1]
    if p.startswith("scripts/claude/tests/") or p.startswith("e2e/"):
        return True
    if p.startswith("backend/"):
        return "/tests/" in p or (name.startswith("test_") and name.endswith(".py"))
    if p.startswith("frontend/"):
        return "/__tests__/" in p or re.search(r"\.(test|spec)\.[cm]?[jt]sx?$", name) is not None
    return False
def lang(p):
    if p.endswith(".py"): return "py"
    if re.search(r"\.[cm]?[jt]sx?$", p): return "js"
    if p.endswith(".sh"): return "sh"
    return ""
TESTS = {"py": re.compile(r"^\s*(?:async\s+)?def\s+test_", re.M),
         "js": re.compile(r"^\s*(?:it|test)(?:\.each\(.*?\))?\s*\(", re.M)}
CHECKS = {"py": re.compile(r"^\s*assert\b|\bself\.assert\w+\(", re.M),
          "js": re.compile(r"\bexpect\s*\("),
          "sh": re.compile(r"^\s*ck\w*\s", re.M)}
SKIP = {"py": re.compile(r"@pytest\.mark\.(?:skip|skipif|xfail)\b|\bpytest\.(?:skip|xfail)\(|@unittest\.(?:skip|skipIf|skipUnless|expectedFailure)\b|\bxfail\b|\bskipIf\b|\bskipUnless\b"),
        "js": re.compile(r"\b(?:it|test|describe)\.(?:skip|only|todo|fixme)\b|\bx(?:it|describe|test)\s*\(|\.(?:skip|only|todo|fixme)\("),
        "sh": re.compile(r"\b(?:skip|SKIP)\b")}
def blob(rev, p):
    try:
        return git("show", f"{rev}:{p}")
    except subprocess.CalledProcessError:
        return None
out = []
fields = git("diff", "--no-renames", "--name-status", "-z", base, head).split("\0")
for st, p in zip(fields[0::2], fields[1::2]):
    if not is_test(p):
        continue
    if st.startswith("D"):
        out.append(f"deleted {p}")
        continue
    lg = lang(p)
    # 足したファイル（A）と、数え方の無い拡張子は中身を取らない（git の起動を減らす）
    old = new = None
    if not st.startswith("A") and (lg in TESTS or lg in CHECKS):
        old, new = blob(base, p), blob(head, p)
    if old is not None and new is not None:
        for kind, table in (("fewer-tests", TESTS), ("fewer-checks", CHECKS)):
            rx = table.get(lg)
            if rx is None:
                continue
            a, b = len(rx.findall(old)), len(rx.findall(new))
            if b < a:
                out.append(f"{kind} {p} {a}->{b}")
    rx = SKIP.get(lg)
    if rx is None:
        continue
    line = 0
    for d in git("diff", "--no-renames", "-U0", base, head, "--", p).splitlines():
        m = re.match(r"@@ -\S+ \+(\d+)", d)
        if m:
            line = int(m.group(1)); continue
        if d.startswith("+") and not d.startswith("+++"):
            if rx.search(d[1:]):
                out.append(f"skip {p}:{line} {d[1:].strip()[:160]}")
            line += 1
for o in out or ["なし"]:
    print("TEST_WEAKENING: " + o)
'
test_weakening_report() {   # $1=base $2=head
  python3 -I -c "$_TEST_WEAKENING_PY" "$1" "$2"
}

# I593: レビュー役の入力と記録（証跡）に入れる節。範囲はいつもブランチ全体（merge-base から HEAD）。取れなければ止める側の 1 行
weakening_section() {   # $1=比べる相手（origin/develop）
  local mb out
  if mb=$(git merge-base "$1" HEAD 2>/dev/null) && out=$(test_weakening_report "$mb" HEAD); then
    printf '%s\n' "$out"
  else
    printf 'TEST_WEAKENING: 数えられなかった（git の失敗。差分を自分で見て、テストの削除・スキップを確かめる）\n'
  fi
}

# テストから関数のみを source するためのガード（本体は実行しない）
if [ "${REVIEW_LIB_SOURCE_ONLY:-}" = "1" ]; then return 0; fi

# I208: 台帳の残りの振り分け（retro 4-0 が使う）: --route <issue|backlog> <I###>。レビューは動かさない。
# 台帳のある最新のコードレビューの記録（latest_ledger_record）を読み、記録のパスは標準エラーに出す。記録が無ければ 2
if [ "${1:-}" = "--route" ]; then
  [ $# -eq 3 ] || { echo "Usage: $0 --route <issue|backlog> I###" >&2; exit 2; }
  # I512（一覧の I208 F3）: 種類は記録を探す前に確かめる。計画書のパスを組み立てるので、番号は I<数字> の形だけを通す（../・glob を通さない）
  case "$2" in issue|backlog) ;; *) echo "route の種類は issue か backlog: $2" >&2; exit 2 ;; esac
  [[ "$3" =~ ^I[0-9]+$ ]] || { echo "イシューの番号は I<数字> の形: $3" >&2; exit 2; }
  cd "$(git rev-parse --show-toplevel)" || exit 2
  rec=$(latest_ledger_record "$3")
  [ -n "$rec" ] || { echo "台帳のあるコードレビューの記録がありません: $3" >&2; exit 2; }
  echo "記録: $rec" >&2
  # I512: 目印 ACCEPTED=R<番号> を照合する計画書（レビュー役が読むのと同じ最新の計画書。無ければ目印は効かない）
  plan=$(find_plan_file "$3")
  echo "計画書: ${plan:-なし}" >&2
  ledger_route "$2" "$rec" "$plan"; exit $?
fi

# I226: 自動テスト文書の見出しの検査だけを流す（PostToolUse のフックが使う）: --lint-auto-test <ファイル>…。レビューは動かさない。
# 決定論ゲートの見出しの外の bash ブロックにゲートのコマンドがあれば（見出しの書き違い・宣言漏れ）標準エラーに出して 1
if [ "${1:-}" = "--lint-auto-test" ]; then
  [ $# -ge 2 ] || { echo "Usage: $0 --lint-auto-test <auto_test.md>…" >&2; exit 2; }
  rc=0
  for f in "${@:2}"; do
    [ "$(omission_lint "$f")" = OK ] && continue
    echo "$f: 「## 決定論ゲート（自動実走）」の節の外の bash ブロックにゲートのコマンドがあります（見出しの書き違いか宣言漏れ）。ひな形 docs/tests/templates/auto_test_template.md の見出しに合わせてください。直さないと review-gate が HIGH にします" >&2
    rc=1
  done
  exit "$rc"
fi

# I197: 別プロセスのレビュー役を「時間上限つき・承認なし・途中の出力を残す」で起動し、記録を読む関数
# （関数だけを読み込む使い方〔gate-check・テストの写し〕には要らないので、本体でだけ読む）
# shellcheck source=scripts/claude/review-process-lib.sh disable=SC1091  # -x なしの単体の検査（TC-C1）でもたどらない。ライブラリは別に検査される
. "$(dirname "${BASH_SOURCE[0]}")/review-process-lib.sh"
# I593: レビュー役の定義をこのファイルと同じ版（写しから動けば写しの版）から渡す
# shellcheck source=scripts/claude/reviewer-agents-lib.sh disable=SC1091
. "$(dirname "${BASH_SOURCE[0]}")/reviewer-agents-lib.sh"

ISSUE="${1:?Usage: $0 I###}"
REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT"

# 一時ファイルはすべてこのフォルダに作り、途中で止まっても消す（I206 F14）
OFFICIAL_DIR=$(mktemp -d)
OFFICIAL_PIDS=()
cleanup_official() {
  local p
  for p in "${OFFICIAL_PIDS[@]}"; do kill_tree "$p"; done   # 子の timeout・claude まで止める（I193 F5）
  rm -rf "$OFFICIAL_DIR"
}
trap cleanup_official EXIT

TIMESTAMP=$(date +%Y%m%d_%H%M)
REVIEW_FILE="docs/reviews/${ISSUE}_code_review_${TIMESTAMP}.md"
# I197: 同じ分のうちにもう一度流しても前の記録を上書きしない（台帳の前の周が消えるため）
n=1; while [ -e "$REVIEW_FILE" ]; do n=$(( n + 1 )); REVIEW_FILE="docs/reviews/${ISSUE}_code_review_${TIMESTAMP}_${n}.md"; done
REVIEWER_AGENT="code-reviewer"   # 定義: .claude/agents/code-reviewer.md（tools: Read, Grep, Glob）。I593: このファイルと同じ版の定義を --agents で渡す
reviewer_agent_args "$REVIEWER_AGENT" "$OFFICIAL_DIR/agents" || { echo "⛔ レビュー役の定義を用意できません（上の理由）。止めます。"; exit 1; }

# I193: 比べる相手（origin/develop）を最新にする（古い develop と比べて無関係の差分を見ないため）
if ! git fetch -q origin develop; then
  echo "⛔ git fetch origin develop に失敗しました。比べる相手が古いままなので止めます。"
  exit 1
fi

ISSUE_FILE=$(find_file "issues" "${ISSUE}.md")
PLAN_FILE=$(find_plan_file "$ISSUE")

[ -z "$ISSUE_FILE" ] && { echo "⚠️ イシューファイルが見つかりません"; exit 1; }

# このレビューが見る HEAD（記録の REVIEWED_COMMIT になる）
REVIEWED_HEAD=$(git rev-parse HEAD)

# I197 §4.8: 全体のレビューか差分のレビューか（台帳のある最新の記録の REVIEWED_COMMIT が HEAD の祖先なら差分）
IFS=$'\t' read -r REVIEW_KIND LEDGER_N SINCE PREV_LEDGER_REC <<< "$(review_mode "$ISSUE" origin/develop)"
SCOPE_FILE="$OFFICIAL_DIR/scope"
# 前の周の台帳は、始めた時点で写しておく（以後に記録が変わっても、読んだ台帳を使う）
PREV_LEDGER_FILE=""
if [ -n "$PREV_LEDGER_REC" ]; then PREV_LEDGER_FILE="$OFFICIAL_DIR/prev_ledger"; grep -E '^LEDGER: ' "$PREV_LEDGER_REC" > "$PREV_LEDGER_FILE" || true; fi
if [ "$REVIEW_KIND" = "delta" ]; then
  delta_files origin/develop "$SINCE" > "$SCOPE_FILE" || { echo "⛔ 差分のレビューの範囲を取れません（起点 ${SINCE}）"; exit 1; }
  REVIEW_RANGE="${SINCE}...HEAD"
  echo "差分のレビュー（台帳の ${LEDGER_N} 周目・起点 ${SINCE}・範囲のファイル $(grep -c . "$SCOPE_FILE" || true) 本）"
  if [ "$SINCE" != "$(record_reviewed_commit "$PREV_LEDGER_REC")" ]; then
    echo "（前の記録 ${PREV_LEDGER_REC} は見終えていない〔REVIEW_COMPLETE: NO〕ため、見終えた最新の記録〔無ければブランチの分岐点〕から見直します）"
  fi
else
  REVIEW_RANGE="origin/develop...HEAD"
  echo "全体のレビュー（台帳の 1 周目）"
fi
# I205: 差分の中かどうかを行で決める（全体のレビューでもブランチが変えた行だけ）。FILE=- の種類にブランチが変えたファイルを使う
HUNKS_FILE="$OFFICIAL_DIR/hunks"; BRANCH_OWN_FILE="$OFFICIAL_DIR/branch_own"
delta_hunks origin/develop "$SINCE" > "$HUNKS_FILE" || { echo "⛔ 差分の行の塊を取れません（起点 ${SINCE:-merge-base}）"; exit 1; }
branch_own_files origin/develop > "$BRANCH_OWN_FILE" || { echo "⛔ ブランチが変えたファイルを取れません"; exit 1; }
# I202: 差分のレビューで、起点の後に記録の場所の外が 1 つも変わっていない（直したものが無い）なら、レビュー役も組み込みの
# レビューも呼ばない。台帳は前の周のまま引き継ぐ（止める指摘が残っていれば合否も前と同じ）。
# 範囲（delta_files）で決めないのは、変更を develop の中身に戻す直し・ファイルを消す直しは、ブランチが変えたファイルから
# 外れて範囲が空に見えるため（I202 review-gate 1 周目 F2。直したのにレビュー役が呼ばれず、止める指摘が resolved にならない）
NO_DELTA=0; OUTSIDE_SINCE_FILE="$OFFICIAL_DIR/outside_since"
if [ "$REVIEW_KIND" = "delta" ]; then
  if changed_outside_records "$SINCE" HEAD > "$OUTSIDE_SINCE_FILE"; then
    NO_DELTA=1; echo "起点の後に記録の場所の外は変わっていないため、レビュー役は呼ばずに台帳を引き継ぎます。"
  fi
fi
# I799: 受け入れ条件の見直し。記録の場所の外が変わっていなくても、計画書かイシューの写し（受け入れ条件がある・どちらも記録の場所）が
# 変わり、台帳に開いた STOP=ac: の止める指摘があれば、レビュー役にその指摘だけを見直させる（組み込みのレビューは動かさない）。
# 台帳に入れるのはその番号の行だけ（LEDGER_ONLY。ほかの指摘・新しい指摘はレビュー役が何を書いても台帳を変えない）
AC_RECHECK=0; AC_DOC_PATHS=(); LEDGER_ONLY=(); AC_LINES=""; AC_IDS_LIST=""
if [ "$NO_DELTA" = "1" ] && [ -n "$PREV_LEDGER_FILE" ]; then
  [ -n "$PLAN_FILE" ] && AC_DOC_PATHS+=("$PLAN_FILE")
  AC_DOC_PATHS+=("$ISSUE_FILE")
  AC_DOCS=$(git -c core.quotePath=false diff --name-only "$SINCE" HEAD -- "${AC_DOC_PATHS[@]}") || { echo "⛔ 計画書・イシューの差分を取れません（起点 ${SINCE}）"; exit 1; }
  if [ -n "$AC_DOCS" ]; then
    AC_LINES=$(ledger_ac_open "$PREV_LEDGER_FILE") || { echo "⛔ 台帳の受け入れ条件の指摘を読めません"; exit 1; }
  fi
  if [ -n "$AC_LINES" ] && [ -n "$AC_DOCS" ]; then
    AC_RECHECK=1
    printf '%s\n' "$AC_LINES" | cut -d' ' -f2 > "$OFFICIAL_DIR/ac_ids"
    AC_IDS_LIST=$(paste -sd' ' "$OFFICIAL_DIR/ac_ids")
    LEDGER_ONLY=("$OFFICIAL_DIR/ac_ids")
    echo "ただし、受け入れ条件の止める指摘（${AC_IDS_LIST}）があり計画書・イシューが変わったので、レビュー役にその指摘だけを見直させます。"
  fi
fi
# レビュー役に見せるファイル（差分のレビュー）: 範囲 ∪ 取り消したファイル。取り消したファイル＝起点の時点でブランチが変えていて、
# 起点の後に変わり、今は範囲に無いもの（develop の中身に戻した・消した。範囲から外れるので、別に足さないと差分が見えない・
# I202 review-gate 2 周目 F11）。develop の取り込みだけで変わったファイルは入らない。行の塊・台帳の SCOPE には使わない
SHOWN_FILES_FILE="$OFFICIAL_DIR/shown_files"; : > "$SHOWN_FILES_FILE"
if [ "$REVIEW_KIND" = "delta" ]; then
  OWN_AT_SINCE=$(branch_own_files origin/develop "$SINCE") || { echo "⛔ 起点の時点でブランチが変えたファイルを取れません（起点 ${SINCE}）"; exit 1; }
  # 作れなければ止める（I206 F21）。{ } の終了コードは最後のコマンドのものなので、cat と comm を && でつなぐ
  { cat "$SCOPE_FILE" &&
    LC_ALL=C comm -12 <(printf '%s\n' "$OWN_AT_SINCE" | LC_ALL=C sort) <(LC_ALL=C sort "$OUTSIDE_SINCE_FILE") \
      | LC_ALL=C comm -23 - <(LC_ALL=C sort "$SCOPE_FILE")
  } | sed '/^$/d' > "$SHOWN_FILES_FILE" || { echo "⛔ 差分のレビューで見せるファイルの一覧を作れません（起点 ${SINCE}）"; exit 1; }
fi
# I799: 受け入れ条件の見直しの回に見せるのは、計画書・イシューの写しの差分だけ
if [ "$AC_RECHECK" = "1" ]; then printf '%s\n' "$AC_DOCS" > "$SHOWN_FILES_FILE"; fi

# git 情報取得（最大 100KB、|| true で SIGPIPE による pipefail を抑制）。差分のレビューは見せるファイルの起点からの差分だけ
if [ "$REVIEW_KIND" = "delta" ]; then
  if [ -s "$SHOWN_FILES_FILE" ]; then
    GIT_DIFF=$(xargs -d '\n' git --literal-pathspecs diff "$SINCE" HEAD -- < "$SHOWN_FILES_FILE" | head -c 102400 || true)
  else
    GIT_DIFF="(起点の後に、記録の場所の外で変わったファイルは無い)"
  fi
else
  GIT_DIFF=$(git diff origin/develop...HEAD | head -c 102400 || true)
fi
GIT_LOG=$(git log "$REVIEW_RANGE" --oneline)
# I086 敵対レビュー H3 対応: core.quotePath=false で取得する。git 既定（true）は非 ASCII を含む
# パスを "..."（八進エスケープ）で丸ごとクォートし、path_risk_trigger の先頭リテラル glob が
# 不一致になって監視パスを NO に落とす（日本語ファイル名で安全網が fail-open する）ため。
# I181: --no-renames で名前変更を「元の場所の削除＋新しい場所の追加」として両方出す（既定は新しい名前だけで、
# 監視しているファイルを外へ移す変更が path_risk_trigger をすり抜けるため）。
GIT_FILES=$(git -c core.quotePath=false diff origin/develop...HEAD --name-only --no-renames)

# I193: 組み込みのレビュー（公式）を背景で同時に走らせ、CI 待ちと重ねる（互いに依存しないため）。
# パス判定（決定論）が YES のときは組み込みの /security-review も走らせる。結果は自作のレビュー役に渡す。
RISK_PATH=$(path_risk_trigger "$GIT_FILES")
# I197 §4.8: 高リスクは計画の段階（計画レビューの判定）とパスの判定で決める（周ごとの code-reviewer の判定は使わない）。
# I202 F5: レビュー役の後に、台帳の目印（RISK=up）でも YES にする（下の台帳の後）
RISK_PLAN=$(plan_risk "$ISSUE")
RISK_FINAL=$(combine_risk "$RISK_PLAN" "$RISK_PATH")
# I593: 写しの版で動いていなければ（人が `!` で作業ツリーの版を流した）高リスク
RISK_SOURCE=$(reviewer_source_risk)
RISK_FINAL=$(combine_risk "$RISK_FINAL" "$RISK_SOURCE")
if [ "$RISK_SOURCE" = "YES" ]; then REVIEWER_SOURCE_NOTE="作業ツリー（写しで動かせなかった → 高リスク）"; else REVIEWER_SOURCE_NOTE="写し $(basename "$(reviewer_src_root)")"; fi
if [ "$NO_DELTA" = "1" ]; then
  # 表示用の文字列（記録とレビュー役への入力）。判定には使わない（判定は NO_DELTA を渡す・I227）
  echo "(実行していない: 差分なし)" > "$OFFICIAL_DIR/code"
  [ "$RISK_PATH" = "YES" ] && echo "(実行していない: 差分なし)" > "$OFFICIAL_DIR/security"
else
  echo "組み込みの /code-review を背景で実行しています..."
  run_official_review "/code-review medium ${REVIEW_RANGE}" code > "$OFFICIAL_DIR/code" &
  OFFICIAL_PIDS+=("$!")
  if [ "$RISK_PATH" = "YES" ]; then
    # /security-review は「origin の既定のブランチ」との差分を見る。手元の origin/HEAD が develop でなければ記録に残す
    if [ "$(git symbolic-ref -q refs/remotes/origin/HEAD || true)" != "refs/remotes/origin/develop" ]; then
      echo "(注意: 手元の origin/HEAD が origin/develop を指していないため、/security-review が develop 以外と比べた可能性がある)" > "$OFFICIAL_DIR/security_note"
    fi
    echo "組み込みの /security-review を背景で実行しています..."
    run_official_review "/security-review" security > "$OFFICIAL_DIR/security" &
    OFFICIAL_PIDS+=("$!")
  fi
fi

# I593: テストを弱めうる差分（ブランチ全体・毎周）。組み込みのレビューを裏で起こした後に数える（待ち時間に重ねる）
WEAKENING=$(weakening_section origin/develop)

# CI 待機（I193: 時間切れは exit 3・失敗は exit 1。打ち切った後に先へ進まない）。
# PR を取れない（gh の失敗）・PR が無いときも、CI を確かめられないので止める（I193 4 回目 H1。新しい流れでは
# /plan-issue が Draft PR を作るので、PR が無いのは異常。前は PR を取れないと CI 待ちを丸ごと飛ばしていた）
PR_RC=0
PR_NUM=$(find_pr_num) || PR_RC=$?
if [ "$PR_RC" -ne 0 ]; then
  if [ "$PR_RC" -eq 2 ]; then
    echo "⛔ ブランチ $(git rev-parse --abbrev-ref HEAD) の開いている PR がありません。CI を確かめられないので止めます。"
  else
    echo "⛔ PR を調べられませんでした（gh の失敗。認証・ネットワークを確かめてください）。CI を確かめられないので止めます。"
  fi
  echo "CI_WAIT: NO_PR"
  exit 1
fi
echo "CI を確認しています (PR #${PR_NUM})..."
CI_RC=0
wait_ci "$PR_NUM" || CI_RC=$?
if [ "$CI_RC" -eq 3 ]; then
  echo "⛔ CI が ${CI_WAIT_TIMEOUT:-$CI_WAIT_TIMEOUT_DEFAULT} 秒で終わりませんでした。"
  exit 3
fi
if [ "$CI_RC" -ne 0 ]; then
  echo "⛔ CI が失敗しています。"
  exit 1
fi

# I084: auto_test.md の決定論ゲートをスクリプト自身で実走し、実 exit code を証跡化する。
# 直呼び（$() 不可）で GATE_EVIDENCE / GATE_VERDICT をグローバル設定する（W1）。
AUTO_TEST_FILE=$(find_file "tests" "${ISSUE}_auto_test.md")
GATE_VERDICT=OK; OMISSION_VERDICT=OK; GATE_EVIDENCE="(決定論ゲート宣言なし)"
if [ -n "$AUTO_TEST_FILE" ]; then
  run_declared_gates "$AUTO_TEST_FILE"
  OMISSION_VERDICT=$(omission_lint "$AUTO_TEST_FILE")
fi
# I593: 審査の版とテストを弱めうる差分を証跡（記録）に残す
GATE_EVIDENCE+="- 審査の版: ${REVIEWER_SOURCE_NOTE}"$'\n'
if [ "$AC_RECHECK" = "1" ]; then
  GATE_EVIDENCE+="- 受け入れ条件の見直し（I799）: 記録の場所だけの直しで、計画書・イシューが変わり、開いた STOP=ac（${AC_IDS_LIST}）をレビュー役が見直した（ほかの指摘は台帳に入れない）"$'\n'
fi
GATE_EVIDENCE+="- テストを弱めうる差分（ブランチ全体・I593）:"$'\n'"$(printf '%s\n' "$WEAKENING" | sed 's/^/  - /')"$'\n'

# 組み込みのレビューの終わりを待って結果を受け取る（それぞれ OFFICIAL_REVIEW_TIMEOUT で止まる）
wait "${OFFICIAL_PIDS[@]}" 2>/dev/null || true
OFFICIAL_PIDS=()
OFFICIAL_CODE=$(cat "$OFFICIAL_DIR/code" 2>/dev/null || echo "(実行できず: 結果のファイルが無い)")
OFFICIAL_SECURITY="(実行していない: パス判定 NO)"
if [ "$RISK_PATH" = "YES" ]; then
  OFFICIAL_SECURITY="$(cat "$OFFICIAL_DIR/security_note" 2>/dev/null || true)
$(cat "$OFFICIAL_DIR/security" 2>/dev/null || echo "(実行できず: 結果のファイルが無い)")"
fi
SECURITY_VERDICT=$(official_security_verdict "$RISK_PATH" "$NO_DELTA" "$OFFICIAL_SECURITY")
if [ "$SECURITY_VERDICT" != "OK" ]; then
  echo "⛔ 高リスクの変更で、組み込みの /security-review が動きませんでした（実行できず・判定の行 SECURITY_FINDINGS が無い）。HIGH として記録します。"
  echo "OFFICIAL_SECURITY: FAILED"
  GATE_EVIDENCE+="- ⛔ 高リスク（パス判定 YES）で組み込みの /security-review が動かなかった（HIGH。直すものは無いので review-gate が 1 回だけ実行し直す）"$'\n'
fi

# コンテキスト組み立て（条件で空になる語は先に変数にする。$( [ … ] && … ) は偽で 1 を返し set -e で止まるため）
FILES_NOTE=""; [ "$REVIEW_KIND" = "delta" ] && FILES_NOTE="（差分のレビューの範囲と、取り消したファイル）"
CONTEXT="イシュー番号: ${ISSUE}

### イシューファイル
$(cat "$ISSUE_FILE")

### 計画書
$([ -n "$PLAN_FILE" ] && cat "$PLAN_FILE" || echo "(計画書なし)")

### レビューの種類（I197 §4.8）
$(if [ "$AC_RECHECK" = "1" ]; then
  printf '受け入れ条件の見直し（記録の場所だけの直し・台帳の %s 周目）。見るのは下の「git diff」（起点 %s から HEAD までの、計画書・イシューの差分）と、次の止める指摘（STOP=ac）が直ったかだけ。\n' "$LEDGER_N" "$SINCE"
  printf '下の止める指摘のすべてについて、FINDING 行を同じ id で書き直す（STATUS=resolved か open）。ほかの指摘・新しい指摘は書いても台帳に入らない（スクリプトが番号で絞る）。\n'
  printf '\n#### 止める指摘（前の周まで・見直すのはこれだけ）\n'
  printf '%s\n' "$AC_LINES"
  printf '\n#### 見せるファイル（計画書・イシューの写し）\n'; cat "$SHOWN_FILES_FILE"
elif [ "$REVIEW_KIND" = "delta" ]; then
  printf '差分のレビュー（台帳の %s 周目）。見るのは下の「git diff」（起点 %s から HEAD までの、直した差分）と、次の「止める指摘（前の周まで）」が直ったかだけ。\n' "$LEDGER_N" "$SINCE"
  printf '下の止める指摘のすべてについて、FINDING 行を同じ id で書き直す（STATUS=resolved か open）。新しい指摘は続きの番号で書く（差分の外で見つけたものも書いてよいが、止めるかどうかはスクリプトが FILE・LINE・STOP・再現の欄と変更の種類から決める）。\n'
  MAX_ID=$(grep -oE '^LEDGER: F[0-9]+' "$PREV_LEDGER_FILE" | grep -oE '[0-9]+' | sort -n | tail -1 || true)
  if [ -n "$MAX_ID" ]; then printf '\n台帳の最大の番号: F%s（新しい指摘はこの次から）\n' "$MAX_ID"
  else printf '\n台帳の最大の番号: なし（新しい指摘は F1 から）\n'; fi
  printf '\n#### 止める指摘（前の周まで）\n'
  ledger_blocking "$PREV_LEDGER_FILE" || true
  printf '\n#### 台帳の残り（止めない open の指摘。直したと差分から分かるものだけ、同じ番号で STATUS=resolved の FINDING 行を書く。直していないものは書かない〔open で書いても台帳は変わらない〕。新しい指摘は新しい番号で書く）\n'
  ledger_open_rest "$PREV_LEDGER_FILE" || true
  printf '\n#### 差分のレビューの範囲のファイル（範囲と、取り消したファイル）\n'; cat "$SHOWN_FILES_FILE"
else
  printf '全体のレビュー（台帳の 1 周目）。ブランチ全体を見て、指摘ごとに FINDING 行を書く（止めるかどうかはスクリプトが FILE・LINE・STOP・再現の欄と変更の種類から決める。ブランチで触っていない行の指摘は止めない）。\n'
fi)

### 変更の種類（I205・スクリプトが決めた。種類ごとの止め方は code-reviewer の定義の「止める指摘の書き方」）
$(if [ "$REVIEW_KIND" = "delta" ]; then ledger_kinds "$SHOWN_FILES_FILE"; else ledger_kinds "$BRANCH_OWN_FILE"; fi)

### 決定論ゲート実行結果（スクリプト実走済み・実 exit code／読解で上書きしないこと）
${GATE_EVIDENCE}

### テストを弱めうる差分（決定論・I593。ブランチ全体。全件について、計画書に理由があるかを確かめる）
${WEAKENING}
omission-lint: ${OMISSION_VERDICT}

### git log (${REVIEW_RANGE})
${GIT_LOG}

### 変更ファイル一覧${FILES_NOTE}
$(if [ "$REVIEW_KIND" = "delta" ]; then cat "$SHOWN_FILES_FILE"; else printf '%s' "$GIT_FILES"; fi)

### git diff (${REVIEW_RANGE}, max 100KB)
\`\`\`diff
${GIT_DIFF}
\`\`\`

### 組み込み /code-review の指摘（公式・plan モード。file・line・summary・failure_scenario）
${OFFICIAL_CODE}

### 組み込み /security-review の指摘（公式・plan モード。パス判定 YES のときだけ実行）
${OFFICIAL_SECURITY}"

# claude -p でレビュー実行（I193: 公式のサブエージェント定義を --agent で呼ぶ。読み取り専用は定義の tools で効かせる）
# 時間上限 REVIEW_TIMEOUT（既定 900 秒）。時間切れ・失敗・空は、その旨の記録を残して BLOCKER にする（fail-closed）
# I197: 承認なし（--permission-prompts none）・途中の出力を残す形で起動し、本文は記録の result から受け取る
REVIEW_RC=0
REVIEW_IN="$OFFICIAL_DIR/reviewer_in.txt"; REVIEW_LOG="$OFFICIAL_DIR/reviewer.jsonl"
printf '%s' "$CONTEXT" > "$REVIEW_IN"
if [ "$NO_DELTA" = "1" ] && [ "$AC_RECHECK" = "0" ]; then
  # 範囲が空: レビュー役は呼ばない（FINDING 行の無い本文で、台帳は前の周のまま引き継がれる・I202）
  REVIEW="# コードレビュー [${ISSUE}]（差分なし）

起点 ${SINCE} の後に、記録の場所の外でブランチが変えたファイルは無い。レビュー役は呼んでいない。台帳は前の周のまま。

## 台帳
指摘なし

VERDICT: OK"
else
  run_claude_logged "${REVIEW_TIMEOUT:-900}" "$REVIEW_LOG" "$REVIEW_IN" \
    "${REVIEWER_ARGS[@]}" --tools "Read,Grep,Glob" --permission-prompts none || REVIEW_RC=$?
  REVIEW=$(claude_log_result "$REVIEW_LOG" 2>/dev/null) || REVIEW=""
fi
REVIEW_OK=1
if [ "$REVIEW_RC" -ne 0 ] || [ -z "$REVIEW" ]; then
  REVIEW_OK=0
  echo "⚠️ レビュー役が終わりませんでした（claude -p exit=${REVIEW_RC}。124 は時間切れ）。BLOCKER として記録します。"
  REVIEW=$(reviewer_failure_record "$ISSUE" "$REVIEW_RC" "$REVIEW_LOG")
fi
# レビュー役が正常に終わったか（台帳の作成の失敗では変わらない。食い違いの検査に使う・I202 F14）
REVIEWER_RAN="$REVIEW_OK"

# I193: レビューの間に、記録の場所の外のファイルが動いたら（組み込みのレビューと記録の REVIEWED_COMMIT の
# 対象がずれるので）決定論で BLOCKER にする。記録だけのコミット（敵対的レビューの記録など）は数えない（gate-check と同じ）
if DRIFT_FILES=$(changed_outside_records "$REVIEWED_HEAD" HEAD); then
  :
else
  echo "⛔ レビューを始めた後に、記録の場所の外のファイルが変わりました。BLOCKER として記録します（動かしてから review-gate をやり直してください）:"
  printf '%s' "$DRIFT_FILES"
  GATE_EVIDENCE+="- ⛔ レビューを始めた後に HEAD が ${REVIEWED_HEAD} から $(git rev-parse HEAD) に動き、記録の場所の外が変わった（BLOCKER）"$'\n'
  GATE_VERDICT=BLOCKER
fi

# 出力正規化
REVIEW_CLEAN=$(printf '%s\n' "$REVIEW" | sed -E 's/[[:space:]]*$//; s/^([[:space:]]*)(LEDGER|LEDGER_ROUND|REVIEW_COMPLETE):/\1> \2:/')

# ファイル保存。判定（RISK・VERDICT）は自作のレビュー役の本文だけで行い、組み込みのレビューの出力は判定の後に足す
# （組み込みの出力の中の表の「| High |」などを、VERDICT 行が無いときの代わりの判定が拾わないように。I193 M6）
mkdir -p "$(dirname "$REVIEW_FILE")"
printf '%s\n' "$REVIEW_CLEAN" > "$REVIEW_FILE"

# I197 §4.8: 台帳（累積）と合否。レビュー役が正常に終わり FINDING 行を読めたときだけ台帳の周に数える
LEDGER_FILE="$OFFICIAL_DIR/ledger"
if [ "$REVIEW_OK" = "1" ] && ledger_update "$REVIEW_KIND" "${PREV_LEDGER_FILE:-}" "$REVIEW_FILE" "$HUNKS_FILE" "$BRANCH_OWN_FILE" "${LEDGER_ONLY[@]}" > "$LEDGER_FILE"; then
  LEDGER_VERDICT=$(ledger_verdict "$LEDGER_FILE")
  # 累積の台帳と台帳の周を本文の後ろに足す（正常に終わった周だけ。失敗した周は台帳に入れない）。
  # I205: 止める指摘（スクリプトが決めた）も書く。fix-loop が直すのはこの節の指摘だけ
  { printf '\n## 台帳（累積・スクリプトが書く）\n'; cat "$LEDGER_FILE"; printf 'LEDGER_ROUND: %s\n' "$LEDGER_N"
    printf '\n## 止める指摘（スクリプトが決めた・fix-loop が直すのはこれだけ）\n'
    printf '（再現は本文の同じ番号の FINDING 行）\n'
    ledger_blocking "$LEDGER_FILE" | sed 's/^LEDGER: /- /'; } >> "$REVIEW_FILE"
else
  [ "$REVIEW_OK" = "1" ] && GATE_EVIDENCE+="- ⛔ code-reviewer の FINDING 行の形が崩れている（BLOCKER・台帳の周に数えない）"$'\n'
  REVIEW_OK=0; : > "$LEDGER_FILE"; LEDGER_VERDICT=BLOCKER
fi
# I202 F5: 台帳の目印（計画の見立てを超えた高リスク）。今回の台帳と、この I### の前のコードレビューの記録の台帳のどれかに
# RISK=up があれば YES（rebase の後の全体のレビューで台帳が作り直されても、一度 YES になった判定を戻さない）
# （今回の記録にも、この時点で台帳の行が足してある）
mapfile -t CODE_REVIEWS < <(review_records "$ISSUE" code_review)
RISK_LEDGER=$(ledger_risk "${CODE_REVIEWS[@]}") || RISK_LEDGER=YES
RISK_FINAL=$(combine_risk "$RISK_FINAL" "$RISK_LEDGER")
# I197 §4.8・I202: 高リスク判定は計画レビュー・パス・台帳の目印（code-reviewer は判定しない）。証跡は注入セクションに残す
GATE_EVIDENCE+="- 高リスク判定: ${RISK_FINAL}（計画レビュー=${RISK_PLAN} / path=${RISK_PATH} / 審査の版=${RISK_SOURCE} / 台帳の目印=${RISK_LEDGER}）"$'\n'
LLM_VERDICT=$(detect_code_verdict "$REVIEW_FILE")
# I205: code-reviewer の VERDICT 行は、全体のレビューでも差分のレビューでも合否に使わない（止めるかはスクリプトが FINDING 行の欄から決める）。
# VERDICT 行が無い＝出力が壊れているときだけ止める
grep -qE '^VERDICT:[[:space:]]*(BLOCKER|HIGH|OK)[[:space:]]*$' "$REVIEW_FILE" && REVIEWER_VERDICT=OK || REVIEWER_VERDICT=BLOCKER
# レビュー役が止めると言うのに、読める FINDING 行が 1 行も無い（表の中・箇条書きなどで書いた）→ 食い違いは止める側。
# レビュー役が失敗したときは失敗の記録が理由を書いているので、この検査はしない（I202 F14）
if [ "$REVIEWER_RAN" = "1" ] && [ "$LLM_VERDICT" != "OK" ] && ! grep -qE '^FINDING: ' "$REVIEW_FILE"; then
  REVIEWER_VERDICT=BLOCKER
  GATE_EVIDENCE+="- ⛔ code-reviewer の VERDICT は ${LLM_VERDICT} なのに、読める FINDING 行が無い（BLOCKER）"$'\n'
fi
GATE_EVIDENCE+="- 台帳（${REVIEW_KIND}・${LEDGER_N} 周目）: ${LEDGER_VERDICT}（code-reviewer の VERDICT=${LLM_VERDICT}・合否に使わない）"$'\n'
# I212: レビュー役と（高リスクなら）組み込みの /security-review が範囲を見終えたか。YES の記録だけが次の差分のレビューの起点になる
# （台帳に止める指摘が残った HIGH は見終えているので YES。/security-review が動かなかった・レビュー役の出力が壊れた・台帳を作れなかったは NO。
# 組み込みの /code-review は合否に使わない参考なので条件に入れない）
REVIEW_COMPLETE=NO
if [ "$REVIEW_OK" = "1" ] && [ "$REVIEWER_VERDICT" = "OK" ] && [ "$SECURITY_VERDICT" = "OK" ]; then REVIEW_COMPLETE=YES; fi
GATE_EVIDENCE+="- 見終えたか（次の差分のレビューの起点にできるか・I212）: ${REVIEW_COMPLETE}"$'\n'

# I084: 決定論ゲート結果で VERDICT を決定論的に上書きする（LLM 出力非依存）。
# FINAL = max(gate, omission, 台帳, code-reviewer の出力の壊れ, 組み込みのセキュリティ)。証跡を記録先頭へ注入し末尾 VERDICT 行を FINAL に書換え。
FINAL_VERDICT=$(combine_verdict "$GATE_VERDICT" "$OMISSION_VERDICT" "$LEDGER_VERDICT" "$REVIEWER_VERDICT" "$SECURITY_VERDICT")
inject_gate_result "$REVIEW_FILE" "$GATE_EVIDENCE" "$OMISSION_VERDICT" "$FINAL_VERDICT"
# 記録の RISK 行はスクリプトの判定で書き直す（gate-check はこの行とパスの判定を読む）
set_risk_line "$REVIEW_FILE" "$RISK_FINAL"
# I193（L13）: このレビューが見た HEAD を記録する（gate-check.sh が読む）
add_reviewed_commit "$REVIEW_FILE" "$REVIEWED_HEAD"
# I212: 見終えたか（review_mode が次の起点を選ぶのに読む）。組み込みのレビューの出力（無効にした行）より前に置く
printf 'REVIEW_COMPLETE: %s\n' "$REVIEW_COMPLETE" >> "$REVIEW_FILE"
# 判定の後に、組み込みのレビューの出力を参考として足す（機械が読む行は neutralize_machine_lines で無効にしてある）
printf '\n## 組み込みのレビューの出力（公式・参考）\n\n### 組み込み /code-review の指摘\n\n%s\n\n### 組み込み /security-review の指摘\n\n%s\n' \
  "$OFFICIAL_CODE" "$OFFICIAL_SECURITY" >> "$REVIEW_FILE"

# 案A(I069): 生産物（レビュー記録）を生産者がコミットする（feature ブランチ時のみ・path-scoped）。
commit_review_artifact "$REVIEW_FILE" "$ISSUE" "code-review"

# PR コメント投稿（GitHub のコメントの上限 65,536 文字を超えるときは、組み込みのレビューの出力の前までと記録への参照だけにする。I193 L2）
if [ -n "$PR_NUM" ]; then
  PR_BODY=$(cat "$REVIEW_FILE")
  if [ "${#PR_BODY}" -gt 60000 ]; then
    PR_BODY="$(sed '/^## 組み込みのレビューの出力（公式・参考）/,$d' "$REVIEW_FILE" | head -c 58000)

（長いため一部だけを載せた。全文は ${REVIEW_FILE}）"
  fi
  gh pr review "$PR_NUM" --comment --body "$PR_BODY" \
    || echo "⚠️ PR コメント投稿失敗。手動で実行: gh pr review $PR_NUM --comment --body-file $REVIEW_FILE"
fi

# I086: SKILL（オーケストレーション層）が解析する機械可読行（emit を関数に集約・H6 対応）
emit_decision_lines "$REVIEW_FILE" "$RISK_FINAL" "$FINAL_VERDICT"

echo "REVIEWED_COMMIT: ${REVIEWED_HEAD}"

# 判定の要約（次の段階は review-gate スキルが FINAL_VERDICT・ADVERSARIAL_STAGE の行で決める。I193）
case "$(detect_code_verdict "$REVIEW_FILE")" in
  BLOCKER) printf '\n⛔ Blocker が残っています（修正へ）。\n' ;;
  HIGH)    printf '\n❌ レビュー NG（修正へ）。\n' ;;
  *)
    if [ "$RISK_FINAL" = "YES" ]; then
      printf '\n⚠️ 高リスク判定 YES（敵対的レビューへ）。\n'
    else
      printf '\n✅ コードレビュー完了（テストへ）。\n'
    fi ;;
esac
