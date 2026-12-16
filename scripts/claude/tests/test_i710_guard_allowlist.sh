#!/usr/bin/env bash
# I710（plan_I710.md 4-1〜4-3・4-2b・4-10・auto_test TC-A1〜A12・TC-G1〜G17・TC-K1〜K6・TC-D1〜D5・TC-R1・TC-W4 と FG）:
#   外で動く git・docker を、許す形の一覧に照らす見張りと、起動役の git・close の記録の移し方を確かめる。
#   本体は同じフォルダの i710_cases.py（一時フォルダに小さなリポジトリを作り、見張りを別のプロセスで呼ぶ。
#   本物のリポジトリには何も書かない）。FG: 見張り・起動役・スクリプトの写しを壊すと、対応する確かめが不合格になること
# 実行: bash scripts/claude/tests/test_i710_guard_allowlist.sh
set -uo pipefail
REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT" || exit 1
TMP="$(mktemp -d)"
trap 'chmod -R u+rwX "$TMP" 2>/dev/null; rm -rf "$TMP"' EXIT
python3 -B "$REPO_ROOT/scripts/claude/tests/i710_cases.py" "$REPO_ROOT" "$TMP"
