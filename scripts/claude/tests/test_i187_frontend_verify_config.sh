#!/usr/bin/env bash
# I187: Playwright MCP の設定（.mcp.json）と、その操作の許可・見張りの登録（.claude/settings.json）を決定論検証する。
# 実行: bash scripts/claude/tests/test_i187_frontend_verify_config.sh
# ケースは docs/tests/open/I187_auto_test.md の TC-03 ①〜⑦ と対応する。
# 別のファイルに当てるとき: MCP_JSON=... SETTINGS_JSON=... bash scripts/claude/tests/test_i187_frontend_verify_config.sh
#   （このときは判定だけ。どちらも渡さないときは、判定の後に G0〜G4〔壊した写しで落ちること・I840〕も確かめる）
set -uo pipefail
REPO_ROOT="$(git rev-parse --show-toplevel)"
JUDGE_ONLY="${MCP_JSON:-}${SETTINGS_JSON:-}"   # 既定値を入れる前に見る
MCP_JSON="${MCP_JSON:-$REPO_ROOT/.mcp.json}"
SETTINGS_JSON="${SETTINGS_JSON:-$REPO_ROOT/.claude/settings.json}"

python3 - "$MCP_JSON" "$SETTINGS_JSON" <<'PY'
import json
import sys

mcp_path, settings_path = sys.argv[1], sys.argv[2]
passed = failed = 0


def ck(name, ok):
    global passed, failed
    if ok:
        print(f"PASS {name}")
        passed += 1
    else:
        print(f"FAIL {name}")
        failed += 1


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        print(f"FAIL 読めない: {path}: {e}")
        return None


mcp = load(mcp_path) or {}
settings = load(settings_path) or {}
servers = mcp.get("mcpServers", {})
pw = servers.get("playwright", {})

# ① playwright の起動方法（計画 5-2-1 の 12 語と順番まで一致）
EXPECTED_ARGS = [
    "-y", "@playwright/mcp@0.0.83",
    "--browser", "chromium",
    "--headless",
    "--isolated",
    "--allowed-origins", "http://localhost:*;http://127.0.0.1:*",
    "--output-dir", ".evidence",
    "--secrets", "e2e/.env.e2e",
]
ck("①a playwright の command が npx", pw.get("command") == "npx")
ck("①b playwright の args が計画と完全一致", pw.get("args") == EXPECTED_ARGS)
# ①c スマホ用（I814）: パソコン用と同じ 12 語の後ろに端末の指定だけを足す（開ける先・保存先・秘密の扱いを同じにする）
pwm = servers.get("playwright-mobile", {})
ck("①c playwright-mobile の command が npx・args がパソコン用＋--device Pixel 7",
   pwm.get("command") == "npx" and pwm.get("args") == EXPECTED_ARGS + ["--device", "Pixel 7"])

# ② github の MCP は無い（I223 で外した。GitHub の操作は gh〔App の鍵〕だけ）
ck("② github の MCP が無い", "github" not in servers)

allow = settings.get("permissions", {}).get("allow", [])
deny = settings.get("permissions", {}).get("deny", [])

# ③ 許可する 20 個
ALLOWED = [
    "browser_navigate", "browser_navigate_back", "browser_snapshot", "browser_find",
    "browser_take_screenshot", "browser_click", "browser_hover", "browser_drag",
    "browser_type", "browser_fill_form", "browser_select_option", "browser_press_key",
    "browser_wait_for", "browser_handle_dialog", "browser_tabs", "browser_resize",
    "browser_emulate_media", "browser_close", "browser_console_messages",
    "browser_network_requests",  # 複数形 = 通信の一覧だけ
]
# パソコン用とスマホ用（I814）で同じ 20 個
PREFIXES = ["mcp__playwright__", "mcp__playwright-mobile__"]
missing = [p + t for p in PREFIXES for t in ALLOWED if p + t not in allow]
ck(f"③ 許可する 20 個がパソコン用・スマホ用ともすべて allow にある（不足: {missing}）", len(ALLOWED) == 20 and not missing)

# ④ 許可しないもの（単数形 browser_network_request = ヘッダー・本文を返す。複数形と 1 文字違い）
NOT_ALLOWED = [
    "browser_run_code_unsafe", "browser_evaluate", "browser_file_upload", "browser_drop",
    "browser_network_request",
]
present = [p + t for p in PREFIXES for t in NOT_ALLOWED if p + t in allow]
ck(f"④a 許可しない 5 個がパソコン用・スマホ用とも allow に無い（あった: {present}）", not present)
# mcp__playwright で始まる許可は、2 つの接頭辞のどちらか＋許可する 20 個のどれかに限る（サーバー全体・ワイルドカード・ほかの名前のサーバーを捕まえる）
wide = [r for r in allow if r.startswith("mcp__playwright")
        and not any(r.startswith(p) and r[len(p):] in ALLOWED for p in PREFIXES)]
ck(f"④b サーバー全体・ワイルドカードの許可が無い（あった: {wide}）", not wide)

# ⑤ Bash の許可
ck("⑤a docker compose port が allow にある", "Bash(docker compose port *)" in allow)
# e2e の実行（既定コマンドと npx playwright test）。I600: 回数制限を切る前置きの形（RATELIMIT_ENABLE=false docker …）は
# サンドボックスの外に出ず失敗するので許可から外し、見張りが止める（--env-file を重ねる形にする・frontend-verify.md）
E2E_ALLOW = [f"Bash(docker compose --profile e2e run --rm e2e{tail})" for tail in ("", " npx playwright test *")]
# I805: e2e の実行は自動モードの審査に回す（allow は審査を素通りさせる・plan_I805.md 4-1）。allow に戻さない
back5 = [r for r in E2E_ALLOW if r in allow]
ck(f"⑤b e2e サービスの実行の許可が allow に無い（I805・あった: {back5}）", not back5)
pre_allow = [r for r in allow if r.startswith("Bash(RATELIMIT_ENABLE=")]
ck(f"⑤b0 前置きの形の e2e の許可が無い（I600・あった: {pre_allow}）", not pre_allow)
# 見張りは npm test・npx jest・e2e-init などを判断せずに通すため、これらに一致する許可は置かない（敵対的レビュー 1・2 周目）。
# 許可の書き方ではなく、代表のコマンドに一致するかをワイルドカードとして判定する（`:*` は `*` と同じに扱う）
import fnmatch
def allowed(cmd):
    for r in allow:
        if r.startswith("Bash(") and r.endswith(")"):
            pat = r[5:-1].replace(":*", "*")
            if fnmatch.fnmatchcase(cmd, pat):
                return r
    return None
MUST_ASK = [
    f"{pre}{dc} {mid} {tail}"
    for pre in ("", "RATELIMIT_ENABLE=false ")
    for dc in ("docker compose", "docker-compose")
    for mid in ("--profile e2e run --rm e2e", "--profile e2e run e2e", "--profile e2e run e2e --rm",
                "--profile e2e run --rm --service-ports e2e",
                "run --profile e2e --rm e2e", "--profile e2e exec e2e", "run --rm e2e", "--profile e2e run --rm e2e-init")
    for tail in ("npm test -- --output=.", "npx jest", "python manage.py migrate")
]
# I200: コンテナ内の操作は allow の Bash(docker compose exec|run *) に置き、見張りが判定する（危ない語・/tmp/ 以外への
# 書き込みのときだけ確認。test_i200_guard_narrowing.sh・test_pretooluse_container_guard.sh）。ここでは、一致する許可が
# その I200 の行だけで、ほかの場当たりの広い許可（npm test * など）が無いことを確かめる
I200_RULES = {"Bash(docker compose exec *)", "Bash(docker compose run *)",
              "Bash(docker-compose exec *)", "Bash(docker-compose run *)"}
hit5 = [(c, allowed(c)) for c in MUST_ASK if allowed(c) and allowed(c) not in I200_RULES]
ck(f"⑤b' e2e・e2e-init の npm test・npx jest・migrate などに一致する許可は I200 の行だけ（ほかの一致: {hit5[:3]}）", not hit5)
# exec の許可は frontend の typecheck・lint の完全一致だけ。許可の書き方ではなく、exec での代表のコマンドに
# 一致する許可が無いかで判定する（`Bash(docker compose exec *)` のような frontend を含まない広い許可も捕まえる・敵対的レビュー 3 周目）
EXEC_MUST_ASK = [
    f"{dc} exec{t} {svc} {tail}"
    for dc in ("docker compose", "docker-compose")
    for t in ("", " -T")
    for svc in ("frontend", "backend")
    for tail in ("npm run build", "npm run lint -- --fix", "npm install left-pad", "sh", "python manage.py migrate")
]
wide_fe = [(c, allowed(c)) for c in EXEC_MUST_ASK if allowed(c) and allowed(c) not in I200_RULES]
ck(f"⑤d exec での build・--fix・install・sh・migrate に一致する許可は I200 の行だけ（ほかの一致: {wide_fe[:3]}）", not wide_fe)
ck("⑤c 効かない RATELIMIT_ENABLE=false docker compose up の許可が無い",
   "Bash(RATELIMIT_ENABLE=false docker compose up *)" not in allow)

# ⑥ .env.e2e の読み取り禁止が残っている
ck("⑥ deny の Read(**/.env.e2e) が残っている", "Read(**/.env.e2e)" in deny)

# ⑦ MCP の書き先の見張り（/security-review）
GUARD_CMD = 'bash "$CLAUDE_PROJECT_DIR"/.claude/hooks/reviewed-hook.sh scripts/claude/hooks/pretooluse_guard.py'  # I599: 起動役を通す
entries = settings.get("hooks", {}).get("PreToolUse", [])
# 見張りを登録した matcher が、パソコン用・スマホ用の両方の操作名に当たり、似た名前の別のサーバーには当たらない（I814・Claude Code は正規表現で比べる）
import re
MATCHER = "mcp__playwright(-mobile)?__.*"
guard_matchers = [e.get("matcher", "") for e in entries
                  if any(h.get("type") == "command" and h.get("command") == GUARD_CMD for h in e.get("hooks", []))]
ok7m = any(all(re.fullmatch(m, p + "browser_take_screenshot") for p in PREFIXES)
           and not re.fullmatch(m, "mcp__playwright-mobilex__browser_take_screenshot") for m in guard_matchers)
ck("⑦a 見張りの matcher がパソコン用・スマホ用の操作名に当たり、似た名前に当たらない", ok7m)
ok7 = MATCHER in guard_matchers
ck(f"⑦b PreToolUse に matcher {MATCHER} で見張りが登録されている", ok7)

print(f"---\npass={passed} fail={failed}")
sys.exit(0 if failed == 0 else 1)
PY
rc=$?
[ -n "$JUDGE_ONLY" ] && exit "$rc"

# 失敗の注入（I840）: 設定の写しを 1 か所だけ壊して自分を流し直し、終了コードと FAIL の印の組を比べる。
# 印まで比べるのは、別の理由で落ちたものを合格にしないため。本物の設定は書き換えない
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# $1=名前 $2=期待する FAIL の印（空白区切り。無ければ空） $3=写しの壊し方（python。allow・hooks を書き換える）
inject() {
  local copy="$TMP/settings.json" out code marks want=0
  [ -n "$2" ] && want=1
  if ! python3 - "$SETTINGS_JSON" "$copy" "$3" <<'PY'
import json
import sys

src, dst, mutate = sys.argv[1:4]
with open(src, encoding="utf-8") as f:
    settings = json.load(f)
exec(mutate, {"allow": settings["permissions"]["allow"], "hooks": settings["hooks"]["PreToolUse"]})
with open(dst, "w", encoding="utf-8") as f:
    json.dump(settings, f, ensure_ascii=False)
PY
  then
    echo "FAIL $1（写しを作れない）"; rc=1; return
  fi
  out="$(SETTINGS_JSON="$copy" bash "${BASH_SOURCE[0]}")"; code=$?
  marks="$(sed -n 's/^FAIL \([^ ]*\) .*/\1/p' <<<"$out" | paste -sd ' ')"
  if [ "$code" = "$want" ] && [ "$marks" = "$2" ]; then
    echo "PASS $1"
  else
    echo "FAIL $1 expected=[exit $want: $2] got=[exit $code: $marks]"; rc=1
  fi
}

inject "G0 壊さない写しは通る" "" "pass"
inject "G1 スマホ用の許可を 1 つ抜くと ③" "③" "allow.remove('mcp__playwright-mobile__browser_snapshot')"
inject "G2 許可しない操作を足すと ④a ④b" "④a ④b" "allow.append('mcp__playwright-mobile__browser_run_code_unsafe')"
inject "G3 サーバー全体の許可を足すと ④b" "④b" "allow.append('mcp__playwright-mobile')"
inject "G4 見張りの matcher を古い形に戻すと ⑦a ⑦b" "⑦a ⑦b" "[e.update(matcher='mcp__playwright__.*') for e in hooks if e.get('matcher') == 'mcp__playwright(-mobile)?__.*']"
exit "$rc"
