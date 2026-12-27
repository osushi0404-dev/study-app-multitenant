#!/usr/bin/env bash
# I109 決定論ゲート: scheduled 依存監査の不変条件検証
# - dependency-audit.yml: YAML 構文・cron・ref: develop・最小権限・workflow_dispatch・simulate 分岐
# - 監査コマンドの CI 同一性: ci.yml とのペア検証（ci.yml 側だけ変更されても fail し乖離を検知）
# - dependency-audit-issue.sh: 重複防止分岐を gh スタブ（PATH 差し替え）で検証
# false-green 注入検証（TC-02）用に、検証対象を I109_TEST_WF / I109_TEST_CI_WF / I109_TEST_SCRIPT で
# 一時コピーへ差し替え可能（既定は実ファイル。実ファイルは改変しない）。
set -u

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
WF="${I109_TEST_WF:-$REPO_ROOT/.github/workflows/dependency-audit.yml}"
SCRIPT="${I109_TEST_SCRIPT:-$REPO_ROOT/scripts/claude/dependency-audit-issue.sh}"
CI_WF="${I109_TEST_CI_WF:-$REPO_ROOT/.github/workflows/ci.yml}"

# job_block <ファイル> <ジョブ名>: ワークフローの 1 つのジョブの step の run を 1 行ずつ出す
# （ci.yml には api-types にも npm audit があるので、画面のジョブの中だけを見るため。読み方は test_i204 と同じ yaml）
job_block() {
  python3 -I - "$1" "$2" <<'PY'
import sys, yaml
job = (yaml.safe_load(open(sys.argv[1], encoding="utf-8")).get("jobs") or {}).get(sys.argv[2]) or {}
for step in job.get("steps") or []:
    print(step.get("run") or "")
PY
}

FAIL=0
ok() { echo "OK: $1"; }
ng() { echo "NG: $1"; FAIL=1; }
# check <説明> <コマンド...>: コマンド成功なら OK・失敗なら NG（stderr は抑止）
check() {
  local desc="$1"
  shift
  if "$@" 2>/dev/null; then
    ok "$desc"
  else
    ng "$desc"
  fi
}

# ---- TC-01: 静的不変条件 ----
if python3 -c "import sys, yaml; yaml.safe_load(open(sys.argv[1]))" "$WF" 2>/dev/null; then
  ok "workflow YAML 構文"
else
  ng "workflow YAML 構文"
fi

check "cron 値（UTC22:00=JST7:00 毎日）" grep -qF "cron: '0 22 * * *'" "$WF"
check "checkout ref: develop（監査対象の固定）" grep -qF "ref: develop" "$WF"
check "permissions: issues: write" grep -qF "issues: write" "$WF"
check "permissions: contents: read（最小権限）" grep -qF "contents: read" "$WF"
check "手動トリガー（workflow_dispatch）" grep -qF "workflow_dispatch" "$WF"
check "テスト用 simulate 分岐の存在" grep -qF "inputs.simulate_failure" "$WF"

# CI 同一性（ペア検証）: 監査コマンドが scheduled 側と PR ゲート側の両方に存在すること
# I698: 本番用と開発用の両方を監査する（片方が本番用だけに戻ると落ちる）
# I703: ファイル全体ではなく backend のジョブの run の中で、シェルのコメントの行を除いて探す
# （コメントに文字列だけが残り、コマンドが戻っても通る false-green を防ぐ）
# I815: 「含む」でなく行の全体の一致で見る。例外（--ignore-vuln）が片方だけに・黙って足されると落ちる。
# 例外を足す・外すときは、この 1 行と docs/runbooks/dependency-audit.md の表も一緒に変える
BACKEND_AUDIT="pip-audit -r requirements.txt -r requirements-dev.txt --ignore-vuln CVE-2026-137940"
# backend_audit_ok <毎日の監査の yml> <ci.yml>: 監査の行がそれぞれちょうど 1 行で、決めた形と同じか
backend_audit_ok() {
  local wf_run ci_run
  wf_run="$(job_block "$1" backend-audit 2>/dev/null | sed -E 's/^[[:space:]]+//' | grep -v '^#')"
  ci_run="$(job_block "$2" backend-lint 2>/dev/null | sed -E 's/^[[:space:]]+//' | grep -v '^#')"
  # tee が監査の失敗を隠さないよう、毎日の監査には pipefail が要る
  printf '%s\n' "$wf_run" | grep -qxF 'set -o pipefail' \
    && [ "$(printf '%s\n' "$wf_run" | grep -F 'pip-audit')" = "$BACKEND_AUDIT 2>&1 | tee /tmp/audit_backend.txt" ] \
    && [ "$(printf '%s\n' "$ci_run" | grep -F 'pip-audit')" = "$BACKEND_AUDIT" ]
}
if backend_audit_ok "$WF" "$CI_WF"; then
  ok "backend 監査コマンドの CI 同一性（ペア検証・例外も一致）"
else
  ng "backend 監査コマンドの CI 同一性（ペア検証・例外も一致）"
fi
# 失敗の注入: 一時の写しを崩すと不一致になること
FG_DIR="$(mktemp -d)"
# fg <説明> <毎日の監査への sed> <ci.yml への sed>（崩さない側は空の式）
fg() {
  sed -E "$2" "$WF" > "$FG_DIR/wf.yml"
  sed -E "$3" "$CI_WF" > "$FG_DIR/ci.yml"
  if cmp -s "$WF" "$FG_DIR/wf.yml" && cmp -s "$CI_WF" "$FG_DIR/ci.yml"; then
    ng "失敗の注入: $1（写しが元のまま）"
  elif backend_audit_ok "$FG_DIR/wf.yml" "$FG_DIR/ci.yml"; then
    ng "失敗の注入: $1（合格してしまう）"
  else
    ok "失敗の注入: $1"
  fi
}
fg "(a) ci.yml だけ例外なし" "" "s/ --ignore-vuln CVE-2026-137940//"
fg "(b) 毎日の監査だけ例外なし" "s/ --ignore-vuln CVE-2026-137940//" ""
fg "(c) 両方に別の例外を追加" "s/(--ignore-vuln CVE-2026-137940)/\1 --ignore-vuln CVE-0000-0000/" "s/(--ignore-vuln CVE-2026-137940)/\1 --ignore-vuln CVE-0000-0000/"
fg "(d) ci.yml の失敗の握りつぶし" "" "s/(pip-audit -r .*)$/\1 || true/"
fg "(e) 毎日の監査の失敗の握りつぶし" "s/(pip-audit -r .*)$/\1 || true/" ""
fg "(f) ci.yml の監査の行を削除" "" "/pip-audit -r /d"
fg "(g) 毎日の監査の pipefail を削除" "/set -o pipefail/d" ""
rm -rf "$FG_DIR"
# I551: 画面は開発の道具も含めて high 以上を見る（--omit=dev・--audit-level=critical に戻さない）
FRONT_AUDIT_WF="$(job_block "$WF" frontend-audit 2>/dev/null | grep -F 'npm audit')"
FRONT_AUDIT_CI="$(job_block "$CI_WF" frontend-lint 2>/dev/null | grep -F 'npm audit')"
if printf '%s\n' "$FRONT_AUDIT_WF" | grep -qF -- "npm audit --audit-level=high" \
  && printf '%s\n' "$FRONT_AUDIT_CI" | grep -qF -- "npm audit --audit-level=high"; then
  ok "frontend 監査コマンドの CI 同一性（ペア検証・high 以上）"
else
  ng "frontend 監査コマンドの CI 同一性（ペア検証・high 以上）"
fi
if printf '%s\n%s\n' "$FRONT_AUDIT_WF" "$FRONT_AUDIT_CI" | grep -qE -- "--audit-level=critical|--omit=dev"; then
  ng "frontend 監査に --audit-level=critical・--omit=dev が残っていない"
else
  ok "frontend 監査に --audit-level=critical・--omit=dev が残っていない"
fi

check "起票スクリプト bash 構文" bash -n "$SCRIPT"

# ---- TC-04: runbook / CLAUDE.md 整合 ----
check "runbook 実在" test -f "$REPO_ROOT/docs/runbooks/dependency-audit.md"
check "CLAUDE.md 参照行" grep -qF "docs/runbooks/dependency-audit.md" "$REPO_ROOT/CLAUDE.md"
check "起票 body の runbook 参照（実在パス）" grep -qF "docs/runbooks/dependency-audit.md" "$SCRIPT"

# ---- TC-03: 重複防止ロジック（gh スタブ） ----
STUB_DIR="$(mktemp -d)"
trap 'rm -rf "$STUB_DIR"' EXIT
cat > "$STUB_DIR/gh" <<'STUB'
#!/usr/bin/env bash
echo "$*" >> "$GH_STUB_LOG"
if [ "$1" = "issue" ] && [ "$2" = "list" ]; then
  cat "$GH_STUB_LIST_RESULT"
fi
exit 0
STUB
chmod +x "$STUB_DIR/gh"
echo "dummy audit output" > "$STUB_DIR/audit.txt"

# ケースA: 既存 open イシューなし → create のみ
export GH_STUB_LOG="$STUB_DIR/log_a"
: > "$GH_STUB_LOG"
printf '' > "$STUB_DIR/list_a"
export GH_STUB_LIST_RESULT="$STUB_DIR/list_a"
PATH="$STUB_DIR:$PATH" bash "$SCRIPT" backend "$STUB_DIR/audit.txt" >/dev/null 2>&1
rc_a=$?
if [ "$rc_a" -eq 0 ] && grep -q "^issue create" "$GH_STUB_LOG" && ! grep -q "^issue comment" "$GH_STUB_LOG"; then
  ok "重複防止A: 既存なし → create 1回・comment 0回"
else
  ng "重複防止A: 既存なし → create 1回・comment 0回"
fi

# ケースB: 既存 open イシュー #42 あり → comment のみ
export GH_STUB_LOG="$STUB_DIR/log_b"
: > "$GH_STUB_LOG"
echo "42" > "$STUB_DIR/list_b"
export GH_STUB_LIST_RESULT="$STUB_DIR/list_b"
PATH="$STUB_DIR:$PATH" bash "$SCRIPT" backend "$STUB_DIR/audit.txt" >/dev/null 2>&1
rc_b=$?
if [ "$rc_b" -eq 0 ] && grep -q "^issue comment 42" "$GH_STUB_LOG" && ! grep -q "^issue create" "$GH_STUB_LOG"; then
  ok "重複防止B: 既存あり → comment 1回・create 0回"
else
  ng "重複防止B: 既存あり → comment 1回・create 0回"
fi

# ケースC: KIND 不正 → exit 2（許可リスト検証）
export GH_STUB_LOG="$STUB_DIR/log_c"
: > "$GH_STUB_LOG"
PATH="$STUB_DIR:$PATH" bash "$SCRIPT" badkind "$STUB_DIR/audit.txt" >/dev/null 2>&1
rc_c=$?
if [ "$rc_c" -eq 2 ]; then
  ok "KIND 許可リスト: badkind → exit 2"
else
  ng "KIND 許可リスト: badkind → exit 2（実際: exit $rc_c）"
fi

echo ""
if [ "$FAIL" -ne 0 ]; then
  echo "RESULT: NG"
  exit 1
fi
echo "RESULT: OK"
exit 0
