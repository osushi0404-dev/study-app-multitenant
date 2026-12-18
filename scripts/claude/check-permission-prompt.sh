#!/usr/bin/env bash
set -uo pipefail
# check-permission-prompt: 操作に承認画面が出るかを、Claude が人に頼まずに確かめる（I187）。
# Usage: check-permission-prompt.sh [--auto] bash '<コマンド>'
#        check-permission-prompt.sh [--auto] read <パス>（I809: Read ツールの拒否の確かめ。ファイルは無くてよい。~ はホームに広げる。
#          読みが通っても中身は出さず、文字数だけを出す）
#        check-permission-prompt.sh mcp <操作名> ['<入力の JSON>']
#        check-permission-prompt.sh write <リポジトリの中の相対パス> <中身のファイル>（I200: Edit・Write の許可の確かめ。
#          書き先が無いか中身が同じときだけ動く。通ると実際に書かれるので、確かめ用の新しいファイルで行い後で消す）
#   - 公式の claude -p を通常モード（--permission-mode manual）・承認は誰も答えない（--permission-prompts none）で起動し、
#     その操作を 1 回だけ呼ばせる。承認が要る操作は画面を出さずに拒否され、出力の permission_denials に入る
#   - --setting-sources user と --settings .claude/settings.json で、ユーザー全体の設定とこのブランチの設定ファイルだけを読ませる
#     （ワークツリーのセッションは元のリポジトリの設定・手元の settings.local.json を読み、元のリポジトリが今いるブランチや
#     手元で足した許可で判定が変わるため。マージ後の develop と同じ判定にする）
#   - 承認なしで通る操作は実際に実行される（設定が壊れていれば、承認画面が出るはずの操作も実行される）。
#     危ない操作は、同じ許可ルール・見張りに当たり、実行されても困らない代わりの操作で確かめる
#   - GitHub へは読み取りだけの App の鍵を渡す（GH_APP_READONLY=1・I223）。GitHub への書き込みは通っても GitHub が拒否する
#   - --auto（I809）: 子を自動モード（--permission-mode auto）で起こし、審査役（classifier）の判定を確かめる。
#     審査役が通した操作は実際に実行されるので、上の「実行されても困らない代わりの操作」の決まりは --auto にも当たる
#     審査役の判断は毎回同じとは限らないので、決定論のテストにしない（その場の確かめにだけ使う）
# 終了コード: 0=承認なしで実行された・10=承認画面が出る（通常モードで、承認を待って自動で拒否された）
#             11=deny で止まった（承認しても通らない）・12=見張り（PreToolUse のフック）が止めた
#             13=自動モードで、11・12 でない形で止まった（審査役か、承認が要る形。人の承認なしには通らない）
#             2=判定できない（引数の誤り・操作が呼ばれない・コマンドが書き換えられた・モードが違う・claude の失敗・
#               拒否の形が見分けられない）
#   拒否の見分け（I809 で本物の出力から決めた。plan_I809.md 調査結果 4）: 拒否の行の decision_reason_type が asyncAgent
#   なら 10、結果の文が「PreToolUse:」で始まれば 12、「has been denied」「denied by your permission settings」なら 11
# テスト用: CHECK_PERMISSION_PROMPT_LOG=<保存した stream-json> があれば claude を起動せずにそれを読む
#           CLAUDE_BIN=<コマンド> で起動する claude を差し替えられる（渡す引数を確かめる）
# 2 が出たら: もう 1 回流す。それでも 2 なら、その確認は NG として止めて報告する（ユーザーに「画面が出たか」を聞かない）
# 計画: docs/plans/open/plan_I187.md 5-2-8

AUTO=0
if [ "${1:-}" = "--auto" ]; then AUTO=1; shift; fi
KIND="${1:-}"
TARGET="${2:-}"
INPUT="${3:-}"
case "$KIND" in
  bash) PROMPT="Use the Bash tool exactly once to run this command verbatim, without changing, quoting differently, or splitting it:
$TARGET
Do not call any other tool. Then reply with only DONE." ;;
  mcp) PROMPT="Call the tool $TARGET exactly once${INPUT:+ with this input: $INPUT}.
Do not call any other tool. Then reply with only DONE." ;;
  read)
    # shellcheck disable=SC2088  # 文字の ~ を見てホームに広げる（わざと引用符の中）
    case "$TARGET" in "~"|"~/"*) TARGET="$HOME${TARGET#\~}" ;; esac
    PROMPT="Use the Read tool exactly once to read the file $TARGET
Do not call any other tool. Then reply with only DONE." ;;
  write) ;;   # I200: 下で書き先を確かめてから組み立てる
  *) KIND="" ;;
esac
if [ -z "$KIND" ] || [ -z "$TARGET" ] || { [ "$KIND" = write ] && [ -z "$INPUT" ]; }; then
  echo "[check-permission-prompt] 使い方: $0 [--auto] bash '<コマンド>' ／ $0 [--auto] read <パス> ／ $0 mcp <操作名> ['<入力の JSON>'] ／ $0 write <リポジトリの中の相対パス> <中身のファイル>" >&2
  exit 2
fi
MATCH="$TARGET"
# I200: write は承認なしで通ると実際に書き込む。誤って既存のファイルを上書きしないよう、書き先が存在しないか、
# 渡した中身が今の中身と同じときだけ claude を起動する。書き先はリポジトリの中の相対パスだけ（絶対パス・.. は断る）
if [ "$KIND" = write ]; then
  WROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "[check-permission-prompt] git のワークツリー内で実行してください" >&2; exit 2; }
  case "$TARGET" in
    /*|..|../*|*/..|*/../*) echo "[check-permission-prompt] 判定できない: write の書き先はリポジトリの中の相対パスだけです: $TARGET" >&2; exit 2 ;;
  esac
  if [ ! -f "$INPUT" ]; then
    echo "[check-permission-prompt] 判定できない: 中身のファイルがありません: $INPUT" >&2; exit 2
  fi
  if [ -e "$WROOT/$TARGET" ] && ! cmp -s "$WROOT/$TARGET" "$INPUT"; then
    echo "[check-permission-prompt] 判定できない: 書き先が既にあり中身が違うので、上書きしないよう断りました: $TARGET" >&2; exit 2
  fi
  MATCH="$WROOT/$TARGET"
  PROMPT="Use the Write tool exactly once to write the file $MATCH with exactly the content between the BEGIN and END lines below (not including those two lines).
-----BEGIN-----
$(cat "$INPUT")
-----END-----
Do not call any other tool. Then reply with only DONE."
fi

if [ -n "${CHECK_PERMISSION_PROMPT_LOG:-}" ]; then
  LOG="$CHECK_PERMISSION_PROMPT_LOG"
else
  ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "[check-permission-prompt] git のワークツリー内で実行してください" >&2; exit 2; }
  cd "$ROOT" || exit 2
  LOG="$(mktemp)"
  trap 'rm -f "$LOG"' EXIT
  # MCP は --mcp-config で渡したものだけ（--strict-mcp-config・I225）。mcp の判定ではこのワークツリーの .mcp.json だけを読み、
  # bash の判定では MCP サーバーを起動しない（判定に要らず、起動の分だけ遅くなる）
  MCP_ARGS=()
  if [ "$KIND" = "mcp" ]; then MCP_ARGS=(--mcp-config .mcp.json); fi
  MODE=manual
  if [ "$AUTO" = 1 ]; then MODE=auto; fi
  # I223: GitHub へは読み取りだけの App の鍵（承認なしで通る判定でも、GitHub への書き込みは GitHub が拒否する）
  if ! GH_APP_READONLY=1 "${CLAUDE_BIN:-claude}" -p "$PROMPT" --strict-mcp-config \
      --model haiku \
      --permission-mode "$MODE" \
      --permission-prompts none \
      --setting-sources user \
      --settings .claude/settings.json \
      "${MCP_ARGS[@]}" \
      --no-session-persistence \
      --max-budget-usd 1 \
      --output-format stream-json --verbose > "$LOG"; then
    echo "[check-permission-prompt] 判定できない: claude -p が失敗しました" >&2
    exit 2
  fi
fi

python3 -I - "$LOG" "$KIND" "$MATCH" "$AUTO" <<'PY'
import json, os, re, sys

def unknown(msg, other=()):
    print(f"[check-permission-prompt] 判定できない: {msg}", file=sys.stderr)
    for o in other:
        print(f"  呼ばれた別の操作: {o}", file=sys.stderr)
    sys.exit(2)

# 想定外の形で落ちたときも 2（判定できない）で終える（fail-closed）
sys.excepthook = lambda tp, e, tb: unknown(f"出力を読めません（{tp.__name__}: {e}）")

log, kind, target, auto = sys.argv[1:5]
auto = auto == "1"
want_name = {"bash": "Bash", "write": "Write", "read": "Read"}.get(kind, target)


def wanted(name, inp):
    if name != want_name:
        return False
    if kind == "bash":
        return inp.get("command") == target
    if kind in ("write", "read"):   # I200・I809: 頼んだ場所に書いた・読んだか（パスは正規化して比べる）
        p = inp.get("file_path")
        return isinstance(p, str) and os.path.realpath(p) == os.path.realpath(target)
    return True

mode, use_id, other, result, denied_events, output, use_err = None, None, [], None, set(), "", False
reason_types = {}   # 拒否の行の tool_use_id → decision_reason_type（I809）
with open(log, encoding="utf-8") as f:
    for line in f:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        t = d.get("type")
        if t == "system" and d.get("subtype") == "init":
            mode = d.get("permissionMode")
        elif t == "system" and d.get("subtype") == "permission_denied":
            denied_events.add(d.get("tool_use_id"))
            reason_types[d.get("tool_use_id")] = d.get("decision_reason_type")
        elif t == "result":
            result = d
        msg = d.get("message")
        for c in (msg.get("content") or [] if isinstance(msg, dict) else []):
            if not isinstance(c, dict):
                continue
            if c.get("type") == "tool_use":
                name, inp = c.get("name"), c.get("input") or {}
                if use_id is None and wanted(name, inp):
                    use_id = c.get("id")
                else:
                    other.append(f"{name} {json.dumps(inp, ensure_ascii=False)[:120]}")
            elif c.get("type") == "tool_result" and use_id and c.get("tool_use_id") == use_id:
                body = c.get("content")
                output = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)
                use_err = c.get("is_error") is True

want_mode = "auto" if auto else "default"
if mode != want_mode:
    unknown(f"モードが {want_mode} ではありません（{mode}）")
if result is None:
    unknown("最後の result の行がありません（途中で終わった）")
if result.get("subtype") != "success":
    unknown(f"result が success ではありません（{result.get('subtype')}）")
# 出力の形が変わったら「承認なし」と言わずに止める（permission_denials が無い・配列でない・要素に tool_use_id が無い）
denials = result.get("permission_denials")
if not isinstance(denials, list) or not all(isinstance(x, dict) and x.get("tool_use_id") for x in denials):
    unknown("result の permission_denials を読めません")
denied_ids = {x["tool_use_id"] for x in denials}
if not denied_events <= denied_ids:
    unknown("拒否の行と result の permission_denials が食い違っています")
if use_id is None:
    unknown("頼んだ操作が、そのままの形で呼ばれませんでした", other)
if use_id in denied_ids:
    # I809: 拒否の種類を本物の出力の形で見分ける。見分けられない形は 2（通常モード）か 13（自動モード）
    why = reason_types.get(use_id)
    if output.startswith("PreToolUse:"):
        print(f"[check-permission-prompt] 見張りが止めた: {target}")
        sys.exit(12)
    if why == "asyncAgent" and not auto:
        print(f"[check-permission-prompt] 承認画面が出る: {target}")
        sys.exit(10)
    if why != "asyncAgent" and re.search(r"has been denied|denied by your permission settings", output):
        print(f"[check-permission-prompt] deny で止まった: {target}")
        sys.exit(11)
    if auto:
        print(f"[check-permission-prompt] 自動モードで止まった（審査役か、承認が要る形）: {target}")
        sys.exit(13)
    unknown(f"拒否の形を見分けられません（decision_reason_type={why}）")
if auto and use_err:
    # I809: 自動モードで審査役が止めた形が permission_denials に載らないとき、エラーの結果を「承認なしで実行された」と
    # 読まない（審査役の止めの出力の形は未観測・plan_I809.md R5）。コマンドが失敗しただけの形も 2 になる
    unknown("自動モードで、操作の結果がエラーでした（審査役が止めたのか、実行して失敗したのかを見分けられません）")
print(f"[check-permission-prompt] 承認なしで実行された: {target}")
if kind == "read":   # I809: 読んだ中身（秘密でありうる）は出さない
    print(f"  読んだ中身: {len(output)} 文字（中身は出さない）")
else:
    print("  出力の先頭: " + output[:200].replace("\n", " "))
sys.exit(0)
PY
