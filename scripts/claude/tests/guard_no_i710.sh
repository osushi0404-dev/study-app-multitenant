#!/usr/bin/env bash
# I710: 見張り（pretooluse_guard.py）の、許す形の一覧の判定（_allow_reasons）を外した写しを作り、そのパスを出す。
# I710 の判定は後ろの判定（危険操作・確認・コンテナ・checkout・push など）より先に止めるので、後ろの判定を確かめる
# 既存のテストは、この写しで今までどおりの期待を確かめる（I710 の止め方は test_i710_guard_allowlist.sh が受け持つ）。
# 使い方: GUARD="$(bash scripts/claude/tests/guard_no_i710.sh "$GUARD" "$TMP")" || exit 1
# 終了コード: 0 = 写しを作った・1 = 置き換え元が 1 つでない（見張りの形が変わった）・引数が違う
set -uo pipefail
src="${1:-}"; dir="${2:-}"
if [ ! -f "$src" ] || [ ! -d "$dir" ]; then
  echo "guard_no_i710.sh: 見張りのファイルと一時フォルダを渡してください" >&2
  exit 1
fi
out="$dir/guard_no_i710.py"
python3 - "$src" "$out" <<'P' || exit 1
import sys
src = open(sys.argv[1], encoding="utf-8").read()
old = "        i710 = _allow_reasons(pcmd)\n"
if src.count(old) != 1:
    sys.exit("guard_no_i710.sh: I710 の呼び出し（i710 = _allow_reasons(pcmd)）が 1 つでない")
open(sys.argv[2], "w", encoding="utf-8").write(src.replace(old, "        i710 = []\n"))
P
echo "$out"
