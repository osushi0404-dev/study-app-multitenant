#!/usr/bin/env bash
# I762: 見張り（pretooluse_guard.py）の「サンドボックスの中で動く単純コマンドの秘密の表示の確認を外す」判定（_in_sandbox）を
# 常に偽にした写し（どのコマンドも外で動くとみなす見張り）を作り、そのパスを出す。
# 秘密の表示の判定の読み方（オプションの表・再帰検索・環境変数の表示の形。I444・I454・I463・I469 など）は、外で動く形
# （コンテナの中など）では今も確認の理由になる。既存のテストのホストの形は、この写しで今までどおりの期待を確かめる
# （コンテナの形に移すと、コンテナの中の危ない語の層でも確認になり、読み方が壊れても合格してしまうため・plan_I762.md R5）。
# 中で動く形が確認にならないことは test_i762_sandbox_secret_display.sh が受け持つ。
# 使い方: GO="$(bash scripts/claude/tests/guard_outside.sh "$GUARD" "$TMP")" || exit 1
# 終了コード: 0 = 写しを作った・1 = 置き換え元が 1 つでない（見張りの形が変わった）・引数が違う
set -uo pipefail
src="${1:-}"; dir="${2:-}"
if [ ! -f "$src" ] || [ ! -d "$dir" ]; then
  echo "guard_outside.sh: 見張りのファイルと一時フォルダを渡してください" >&2
  exit 1
fi
out="$dir/guard_outside.py"
python3 - "$src" "$out" <<'P' || exit 1
import sys
src = open(sys.argv[1], encoding="utf-8").read()
old = "def _in_sandbox(c: dict) -> bool:\n"
if src.count(old) != 1:
    sys.exit("guard_outside.sh: _in_sandbox の定義が 1 つでない")
open(sys.argv[2], "w", encoding="utf-8").write(src.replace(old, old + "    return False\n"))
P
echo "$out"
