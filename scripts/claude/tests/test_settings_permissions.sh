#!/usr/bin/env bash
# I174: .claude/settings.json の permissions（allow / ask / deny）の中身を JSON として決定論検証する。
# 実行: bash scripts/claude/tests/test_settings_permissions.sh
#
# grep での存在確認では「ask から allow に移した」ような後退を検出できないため、
# どのリストに入っているかまで確かめる（敵対的レビュー第 1 周 #14）。
set -uo pipefail
REPO_ROOT="$(git rev-parse --show-toplevel)"
SETTINGS="$REPO_ROOT/.claude/settings.json"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
# I805: 判定と後退の写しの両方が使う一覧（片方だけ足して、後退の確かめが漏れないように 1 か所に置く）
# I809: plan_I805.md 4-1 で消した allow の全部（I805 の敵対的レビューの Low）
export I805_NOT_ALLOW='["Bash(rm *)", "Bash(mv *)", "Bash(cp *)", "Bash(chmod *)", "Bash(chown *)", "Bash(git checkout *)", "Bash(git switch *)", "Bash(git add *)", "Bash(git commit *)", "Bash(git push)", "Bash(git push *)", "Bash(git rebase *)", "Bash(gh pr create *)", "Bash(gh pr edit *)", "Bash(gh issue *)", "Bash(docker compose up *)", "Bash(docker-compose up *)", "Bash(docker compose build *)", "Bash(docker-compose build *)", "Bash(docker compose restart *)", "Bash(docker-compose restart *)", "Bash(docker compose exec *)", "Bash(docker-compose exec *)", "Bash(docker compose run *)", "Bash(docker-compose run *)", "Bash(docker compose cp *)", "Bash(docker-compose cp *)", "Bash(psql *)", "Bash(docker compose --profile e2e run --rm e2e)", "Bash(docker compose --profile e2e run --rm e2e npx playwright test *)"]'
# I809: 引数なしの形（git stash drop・git stash clear・gh pr merge）も見る（I805 の敵対的レビューの Low）
export I805_DENY='["Read(**/backup_*.sql)", "Read(**/e2e/.auth/**)", "Read(**/backend/logs/**)", "Read(~/.ssh/**)", "Bash(git stash drop)", "Bash(git stash drop *)", "Bash(git stash clear)", "Bash(git stash clear *)", "Bash(gh pr merge)", "Bash(gh pr merge *)"]'

# 判定本体: 引数の settings.json が I174 の期待どおりなら exit 0、違えば理由を出して exit 1
cat > "$TMP/check.py" <<'PY'
import json, os, sys
full = json.load(open(sys.argv[1], encoding="utf-8"))
p = full["permissions"]
allow, ask, deny = p.get("allow", []), p.get("ask", []), p.get("deny", [])
errs = []
# I599: フックはすべて起動役を通す（scripts/claude/ にレビュー前の中身があるあいだは、分かれた時点の版で動く）。
# 新しいフックを足すときに python3 …/X.py と素で書くと、書き換えたフックが外で動く
LAUNCHER = 'bash "$CLAUDE_PROJECT_DIR"/.claude/hooks/reviewed-hook.sh scripts/claude/hooks/'
for ev, groups in (full.get("hooks") or {}).items():
    for h in groups:
        for x in h.get("hooks", []):
            if not x.get("command", "").startswith(LAUNCHER):
                errs.append(f"{ev} のフックが起動役（.claude/hooks/reviewed-hook.sh）を通っていない: {x.get('command')}")
# guard が唯一の決定論ゲートなので、Bash の PreToolUse フック登録と権限モードも確かめる（第 2 周 #18）
pre = (full.get("hooks") or {}).get("PreToolUse") or []
if not any(h.get("matcher") == "Bash" and any("pretooluse_guard.py" in x.get("command", "") for x in h.get("hooks", []))
           for h in pre):
    errs.append("Bash の PreToolUse フック（pretooluse_guard.py）が登録されていない")
if p.get("defaultMode") in ("bypassPermissions", "dontAsk") or full.get("defaultMode") in ("bypassPermissions", "dontAsk"):
    errs.append("権限モードが確認なしの設定になっている")
if full.get("disableAllHooks"):
    errs.append("disableAllHooks でフックが止まっている")
for h in pre:
    if h.get("matcher") == "Bash":
        for x in h.get("hooks", []):
            if x.get("type") != "command" or "pretooluse_guard.py" not in x.get("command", ""):
                errs.append(f"Bash のフックが guard を正しく呼んでいない: {x}")
# I182（計画変更記録 1）: 見張りの時間切れ・起動失敗・異常終了は、公式の onFailure で止める（素通しにしない）
guard_hooks = [x for h in pre for x in h.get("hooks", []) if "pretooluse_guard.py" in x.get("command", "")]
# I187: Edit 系・Bash・Playwright MCP（保存の書き先の制限）で 3 つ（I430: GitHub MCP の登録は消した。MCP は入れておらず、
# fork の PR のマージは GitHub のブランチ保護が止める）
if len(guard_hooks) != 3:
    errs.append(f"見張りを呼ぶ PreToolUse フックが 3 つでない: {len(guard_hooks)}")
# I430: サンドボックスが Bash の別ワークツリーへの書き込みを止める（見張りから判定を消した）。壊しても普段の作業では
# 気づけないので、守りの要の値を確かめる（docs/plans/closed/plan_I430.md 4-2）
sb = full.get("sandbox") or {}
if sb.get("enabled") is not True:
    errs.append("sandbox.enabled が true でない")
if sb.get("allowUnsandboxedCommands") is not False:
    errs.append("sandbox.allowUnsandboxedCommands が false でない（止められたコマンドを外で再実行できる）")
if sb.get("failIfUnavailable") is not True:
    errs.append("sandbox.failIfUnavailable が true でない（道具が無いとサンドボックスなしで動く）")
fs = sb.get("filesystem") or {}
DENY_WRITE = (".claude/worktrees", ".pre-commit-config.yaml", "docker-compose.yml", "./.env", ".git/refs/remotes",
              ".git/packed-refs", "../../../.git/refs/remotes", "../../../.git/packed-refs")
DENY_READ = ("~/.config/github-app", "~/.cache/github-app")
if ".claude/worktrees" not in (fs.get("denyWrite") or []):
    errs.append("sandbox.filesystem.denyWrite に .claude/worktrees が無い（primary のセッションから他のワークツリーに書ける）")
# I600: 外で動く git・docker が読む設定と基準の参照は、Bash（サンドボックスの中）から書けない。相対パスはワークツリーの
# 最上位から読まれる（plan_I600.md の計画変更記録・ステップ 1）。refs はワークツリー用（../../../.git）を要にする
# I710（I430 F4）: 今の値をすべて確かめる（足すのはよい・抜けは不合格）
for w in DENY_WRITE:
    if w not in (fs.get("denyWrite") or []):
        errs.append(f"sandbox.filesystem.denyWrite に {w} が無い（外で動く git・docker の設定・基準の参照を中から書ける・I600・I710）")
for r in DENY_READ:
    if r not in (fs.get("denyRead") or []):
        errs.append(f"sandbox.filesystem.denyRead に {r}（App の秘密の鍵・控え）が無い")
# 外に出すコマンドに一般のインタプリタ・シェルを入れない（書いたファイルを外で動かせる。公式の警告）
_wide_excl = {"*", "bash *", "bash", "sh *", "sh", "zsh *", "python *", "python", "python3 *", "python3",
              "node *", "node", "env *", "env", "eval *", "exec *", "xargs *", "uv *", "npx *"}
# I599（第 2 版）: scripts/claude/ のスクリプトを外に出すのは起動役だけ（`bash scripts/claude/*` を戻すと、
# 書いたスクリプトがそのまま外で動く）
_excl = sb.get("excludedCommands") or []
if any(e.strip().startswith("bash scripts/claude") for e in _excl):
    errs.append("sandbox.excludedCommands に bash scripts/claude/* がある（起動役だけにする・I599）")
if "python3 .claude/hooks/unreviewed.py run *" not in _excl:
    errs.append("sandbox.excludedCommands に起動役 python3 .claude/hooks/unreviewed.py run * が無い（I599）")
for e in sb.get("excludedCommands") or []:
    if e.strip() in _wide_excl:
        errs.append(f"sandbox.excludedCommands に一般のインタプリタ・シェル {e} がある")
for x in guard_hooks:
    if x.get("timeout") != 20 or x.get("onFailure") != "block":
        errs.append(f"見張りのフックに timeout 20 / onFailure block が無い: {x}")
for wide in ("Bash(*)", "Bash", "Bash(docker *)", "Bash(docker compose *)", "Bash(docker-compose *)"):
    if wide in allow:
        errs.append(f"allow に広すぎる {wide} がある")
# I805: 状態を変えるコマンドの allow は自動モードの審査（classifier）を素通りさせる（公式 permission-modes）ので置かない。
# 戻すと承認の画面が減るだけで誰も気づかない（I182・I200 の「allow に置いて見張りが判定する」から変えた・plan_I805.md 4-1）
for r in json.loads(os.environ["I805_NOT_ALLOW"]):
    if r in allow:
        errs.append(f"allow に {r} がある（自動モードの審査を素通りする・I805）")
if sb.get("autoAllowBashIfSandboxed") is True:
    errs.append("sandbox.autoAllowBashIfSandboxed が true（サンドボックスの中のコマンドが審査なしで通る・I805）")
env_deny = {e.get("name") for e in ((sb.get("credentials") or {}).get("envVars") or []) if e.get("mode") == "deny"}
if "VSCODE_GIT_IPC_AUTH_TOKEN" not in env_deny:
    errs.append("sandbox.credentials.envVars に VSCODE_GIT_IPC_AUTH_TOKEN の deny が無い（I805）")
# I200: ワークフローの編集は allow に置き、見張りの編集の確認（_edit_risky）が判定する
to_allow = ["Edit(.github/workflows/**)", "Edit(.github/dependabot.yml)"]
# I600: git commit・docker compose が外で読む設定（pre-commit・compose）は、書くたびに人が見る（ask。auto モードでも
# 明示の ask は人に出る・allow から外すだけでは作業フォルダの中の編集が自動で通る）
keep_ask = ["Edit(.secrets.baseline)", "Edit(.pre-commit-config.yaml)", "Edit(docker-compose.yml)"]
for r in to_allow:
    if r not in allow or r in ask:
        errs.append(f"{r} が allow に無い、または ask に残っている")
removed = ["Bash(git merge *)", "Bash(git reset *)", "Bash(git cherry-pick *)",
           "Bash(docker compose down *)", "Bash(docker-compose down *)"]
if sorted(ask) != sorted(keep_ask):
    errs.append(f"ask が期待と違う: {ask}")
for r in keep_ask:
    if r in allow:
        errs.append(f"ask に残すべき {r} が allow にある")
for r in removed:
    if r in ask or r in allow:
        errs.append(f"外したはずの {r} が残っている")
if any(e.startswith(("Write(", "NotebookEdit(", "MultiEdit(")) for e in allow + ask + deny):
    errs.append("効かない Write(...)・NotebookEdit(...)・MultiEdit(...) ルールが残っている（公式は Edit(...) だけを見る）")
for r in ["Read(**/.env)", "Read(**/.env.e2e)", "Edit(**/.env)", "Edit(**/.env.e2e)",
          "Read(**/.env.local)", "Edit(**/.env.local)", "Read(**/.env.*.local)", "Edit(**/.env.*.local)",
          "Read(**/secrets/**)", "Edit(**/secrets/**)", "Read(**/*.pem)", "Edit(**/*.pem)",
          "Read(**/*.key)", "Edit(**/*.key)",
          # I430: fork の PR の取り込みは deny（見張りの判定を消した）
          "Bash(gh pr checkout *)", "Bash(gh co *)",
          # I805: git が無視する秘密のファイル・ホームの鍵・取り消せない操作
          *json.loads(os.environ["I805_DENY"])]:
    if r not in deny:
        errs.append(f"deny に {r} が無い")
if any(e.startswith(("Read(./.env", "Edit(./.env")) for e in deny):
    errs.append("deny に ./.env 固定の行が残っている（backend/.env に効かない）")
if any(e in ("Edit(**/.env.*)",) for e in deny):
    errs.append("deny の Edit(**/.env.*) が .env.example 等の編集まで拒否する")
for e in errs:
    print(e)
sys.exit(1 if errs else 0)
PY

pass=0; fail=0
ck() { if [ "$2" = "$3" ]; then printf 'PASS %s\n' "$1"; pass=$((pass+1));
       else printf 'FAIL %s expected=%s got=%s\n' "$1" "$2" "$3"; fail=$((fail+1)); fi; }
run_check() { python3 "$TMP/check.py" "$1" >/dev/null 2>&1; echo $?; }

ck "S1 実体の settings.json が期待どおり" 0 "$(run_check "$SETTINGS")"

# 偽合格の防止: 後退を注入した複製は不合格になる
python3 - "$SETTINGS" "$TMP" <<'PY'
import json, os, sys, copy
src, tmp = sys.argv[1], sys.argv[2]
base = json.load(open(src, encoding="utf-8"))
def write_full(name, mut):
    d = copy.deepcopy(base)
    mut(d)
    json.dump(d, open(f"{tmp}/{name}.json", "w", encoding="utf-8"))
def write(name, mut):
    write_full(name, lambda d: mut(d["permissions"]))
# I805: 審査を素通りさせる allow を戻す・自動の許可を戻す・鍵の環境変数の隠しを外す・deny を抜く
for i, r in enumerate(json.loads(os.environ["I805_NOT_ALLOW"])):
    write(f"i805_allow_{i}", lambda p, r=r: p["allow"].append(r))
write_full("i805_autoallow", lambda d: d["sandbox"].__setitem__("autoAllowBashIfSandboxed", True))
write_full("i805_envvar", lambda d: d["sandbox"]["credentials"].__setitem__("envVars",
           [e for e in d["sandbox"]["credentials"]["envVars"] if e["name"] != "VSCODE_GIT_IPC_AUTH_TOKEN"]))
for i, r in enumerate(json.loads(os.environ["I805_DENY"])):
    write(f"i805_deny_{i}", lambda p, r=r: p["deny"].remove(r))
write("no_baseline_ask", lambda p: p["ask"].remove("Edit(.secrets.baseline)"))
write("write_rule_ask", lambda p: p["ask"].append("Write(.github/workflows/**)"))
write("write_back", lambda p: p["deny"].append("Write(./.env)"))
write("env_root_only", lambda p: (p["deny"].remove("Read(**/.env)"), p["deny"].append("Read(./.env)")))
write("allow_bash_star", lambda p: p["allow"].append("Bash(*)"))
write("allow_docker_star", lambda p: p["allow"].append("Bash(docker *)"))
write("bypass_mode", lambda p: p.__setitem__("defaultMode", "bypassPermissions"))
d = copy.deepcopy(base)
d["hooks"]["PreToolUse"] = [h for h in d["hooks"]["PreToolUse"] if h.get("matcher") != "Bash"]
json.dump(d, open(f"{tmp}/drop_bash_hook.json", "w", encoding="utf-8"))
d = copy.deepcopy(base)
d.pop("hooks")
json.dump(d, open(f"{tmp}/drop_all_hooks.json", "w", encoding="utf-8"))
d = copy.deepcopy(base)
d["disableAllHooks"] = True
json.dump(d, open(f"{tmp}/disable_all_hooks.json", "w", encoding="utf-8"))
d = copy.deepcopy(base)
for h in d["hooks"]["PreToolUse"]:
    if h.get("matcher") == "Bash":
        h["hooks"].append({"type": "command", "command": "true # pretooluse_guard.py"})
json.dump(d, open(f"{tmp}/neutered_hook.json", "w", encoding="utf-8"))
d = copy.deepcopy(base)
d["hooks"]["PreToolUse"][1]["hooks"][0].pop("onFailure", None)
json.dump(d, open(f"{tmp}/no_onfailure.json", "w", encoding="utf-8"))
d = copy.deepcopy(base)
d["hooks"]["PreToolUse"][0]["hooks"][0]["timeout"] = 600
json.dump(d, open(f"{tmp}/long_timeout.json", "w", encoding="utf-8"))
# I430: サンドボックスの要の値を壊す
write_full("sb_disabled", lambda d: d["sandbox"].__setitem__("enabled", False))
write_full("sb_no_sandbox", lambda d: d.pop("sandbox"))
write_full("sb_unsandboxed_retry", lambda d: d["sandbox"].__setitem__("allowUnsandboxedCommands", True))
write_full("sb_no_fail", lambda d: d["sandbox"].pop("failIfUnavailable"))
write_full("sb_no_denywrite", lambda d: d["sandbox"]["filesystem"]["denyWrite"].remove(".claude/worktrees"))
write_full("sb_no_denyread", lambda d: d["sandbox"]["filesystem"]["denyRead"].remove("~/.config/github-app"))
for n, e in (("bash", "bash *"), ("sh", "sh *"), ("python3", "python3 *"), ("star", "*")):
    write_full(f"sb_excl_{n}", lambda d, e=e: d["sandbox"]["excludedCommands"].append(e))
# I599: フックを 1 つ、起動役を通さない形に戻す
d = copy.deepcopy(base)
d["hooks"]["PostToolUse"][0]["hooks"][0]["command"] = 'python3 "$CLAUDE_PROJECT_DIR"/scripts/claude/hooks/posttooluse_check.py'
json.dump(d, open(f"{tmp}/hook_no_launcher.json", "w", encoding="utf-8"))
write_full("excl_scripts_back", lambda d: d["sandbox"]["excludedCommands"].append("bash scripts/claude/*"))
write_full("excl_no_launcher", lambda d: d["sandbox"]["excludedCommands"].remove("python3 .claude/hooks/unreviewed.py run *"))
write("precommit_back_to_allow", lambda p: (p["ask"].remove("Edit(.pre-commit-config.yaml)"), p["allow"].append("Edit(.pre-commit-config.yaml)")))
write("compose_nowhere", lambda p: p["ask"].remove("Edit(docker-compose.yml)"))
write_full("sb_no_deny_compose", lambda d: d["sandbox"]["filesystem"]["denyWrite"].remove("docker-compose.yml"))
write_full("sb_no_deny_refs", lambda d: d["sandbox"]["filesystem"]["denyWrite"].remove("../../../.git/refs/remotes"))
# I710（I430 F4）: denyWrite・denyRead の値を 1 つずつ抜く
for i, v in enumerate(base["sandbox"]["filesystem"]["denyWrite"]):
    write_full(f"sb_dw_{i}", lambda d, v=v: d["sandbox"]["filesystem"]["denyWrite"].remove(v))
for i, v in enumerate(base["sandbox"]["filesystem"]["denyRead"]):
    write_full(f"sb_dr_{i}", lambda d, v=v: d["sandbox"]["filesystem"]["denyRead"].remove(v))
write("no_deny_gh_checkout", lambda p: p["deny"].remove("Bash(gh pr checkout *)"))
write("no_deny_gh_co", lambda p: p["deny"].remove("Bash(gh co *)"))
PY
# I805 TC-01: allow を 5 つ・deny を 7 つ 1 つずつ戻す／抜く、自動の許可・鍵の環境変数の隠しを戻すと、どれも不合格
n805=0
for f in "$TMP"/i805_*.json; do
  [ -e "$f" ] || continue
  n805=$((n805+1))
  ck "S28 $(basename "$f" .json) は不合格（I805）" 1 "$(run_check "$f")"
done
ck "S28 I805 の後退の写しの数（allow・deny の一覧と自動の許可・鍵の環境変数）" "$(python3 -c 'import json, os; print(len(json.loads(os.environ["I805_NOT_ALLOW"])) + len(json.loads(os.environ["I805_DENY"])) + 2)')" "$n805"
ck "S14 ask から Edit(.secrets.baseline) を消すと不合格" 1 "$(run_check "$TMP/no_baseline_ask.json")"
ck "S15 ask に Write(...) を足すと不合格"      1 "$(run_check "$TMP/write_rule_ask.json")"
ck "S4 Write(...) を戻すと不合格"             1 "$(run_check "$TMP/write_back.json")"
ck "S5 .env の deny をルート固定に戻すと不合格" 1 "$(run_check "$TMP/env_root_only.json")"
ck "S6 allow に Bash(*) を足すと不合格"      1 "$(run_check "$TMP/allow_bash_star.json")"
ck "S7 allow に Bash(docker *) を足すと不合格" 1 "$(run_check "$TMP/allow_docker_star.json")"
ck "S8 bypassPermissions にすると不合格"     1 "$(run_check "$TMP/bypass_mode.json")"
ck "S9 Bash のフック登録を消すと不合格"      1 "$(run_check "$TMP/drop_bash_hook.json")"
ck "S10 hooks を丸ごと消すと不合格"          1 "$(run_check "$TMP/drop_all_hooks.json")"
ck "S11 disableAllHooks を足すと不合格"      1 "$(run_check "$TMP/disable_all_hooks.json")"
ck "S12 guard を呼ばないフックを足すと不合格" 1 "$(run_check "$TMP/neutered_hook.json")"
ck "S13a 見張りのフックの onFailure を消すと不合格" 1 "$(run_check "$TMP/no_onfailure.json")"
ck "S13b 見張りのフックの timeout を 600 にすると不合格" 1 "$(run_check "$TMP/long_timeout.json")"
ck "S16 sandbox.enabled を false にすると不合格" 1 "$(run_check "$TMP/sb_disabled.json")"
ck "S16a sandbox を丸ごと消すと不合格" 1 "$(run_check "$TMP/sb_no_sandbox.json")"
ck "S17 外での再実行を許すと不合格" 1 "$(run_check "$TMP/sb_unsandboxed_retry.json")"
ck "S18 failIfUnavailable を消すと不合格" 1 "$(run_check "$TMP/sb_no_fail.json")"
ck "S19 denyWrite から .claude/worktrees を消すと不合格" 1 "$(run_check "$TMP/sb_no_denywrite.json")"
ck "S20 denyRead から App の鍵を消すと不合格" 1 "$(run_check "$TMP/sb_no_denyread.json")"
ck "S21a excludedCommands に bash * を足すと不合格" 1 "$(run_check "$TMP/sb_excl_bash.json")"
ck "S21b excludedCommands に sh * を足すと不合格" 1 "$(run_check "$TMP/sb_excl_sh.json")"
ck "S21c excludedCommands に python3 * を足すと不合格" 1 "$(run_check "$TMP/sb_excl_python3.json")"
ck "S21d excludedCommands に * を足すと不合格" 1 "$(run_check "$TMP/sb_excl_star.json")"
ck "S22a deny から gh pr checkout を消すと不合格" 1 "$(run_check "$TMP/no_deny_gh_checkout.json")"
ck "S22b deny から gh co を消すと不合格" 1 "$(run_check "$TMP/no_deny_gh_co.json")"
ck "S23 フックを起動役を通さない形に戻すと不合格（I599 TC-16）" 1 "$(run_check "$TMP/hook_no_launcher.json")"
ck "S24 外に出す一覧に bash scripts/claude/* を戻すと不合格（I599 TC-13）" 1 "$(run_check "$TMP/excl_scripts_back.json")"
ck "S25 外に出す一覧から起動役を消すと不合格（I599 TC-13）" 1 "$(run_check "$TMP/excl_no_launcher.json")"
ck "S26a Edit(.pre-commit-config.yaml) を ask から allow に戻すと不合格（I600）" 1 "$(run_check "$TMP/precommit_back_to_allow.json")"
ck "S26b Edit(docker-compose.yml) を ask から消すと不合格（I600）" 1 "$(run_check "$TMP/compose_nowhere.json")"
ck "S26c denyWrite から docker-compose.yml を消すと不合格（I600）" 1 "$(run_check "$TMP/sb_no_deny_compose.json")"
ck "S26d denyWrite から基準の参照を消すと不合格（I600）" 1 "$(run_check "$TMP/sb_no_deny_refs.json")"
# I710 TC-S2: denyWrite の 8 つ・denyRead の 2 つの値を 1 つずつ抜くと、どれも不合格
n=0
for f in "$TMP"/sb_dw_*.json "$TMP"/sb_dr_*.json; do
  [ -e "$f" ] || continue
  n=$((n+1))
  ck "S27 $(basename "$f" .json) を抜くと不合格（I710）" 1 "$(run_check "$f")"
done
ck "S27 抜いて確かめた値が 10 個（denyWrite 8・denyRead 2）" 10 "$n"

printf -- '---\npass=%s fail=%s\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
