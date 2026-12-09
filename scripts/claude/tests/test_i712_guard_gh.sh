#!/usr/bin/env bash
# I712（plan_I712.md 4-1〜4-3・4-2b・auto_test TC-P1〜P8・TC-H1〜H14 と FG-P1〜P7・FG-H1〜H15）:
#   外で動く gh を許す形の一覧に照らす見張りと、命令の位置の読み方の直し（F12〜F17）を確かめる。
#   本体は同じフォルダの i712_cases.py（一時フォルダに小さなリポジトリを作り、見張りを別のプロセスで呼ぶ。
#   本物のリポジトリには何も書かない・gh は動かさない）。FG: 見張りの写しを壊すと、対応する確かめが不合格になること
# 実行: bash scripts/claude/tests/test_i712_guard_gh.sh
set -uo pipefail
REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT" || exit 1
TMP="$(mktemp -d)"
trap 'chmod -R u+rwX "$TMP" 2>/dev/null; rm -rf "$TMP"' EXIT
python3 -B "$REPO_ROOT/scripts/claude/tests/i712_cases.py" "$REPO_ROOT" "$TMP"
