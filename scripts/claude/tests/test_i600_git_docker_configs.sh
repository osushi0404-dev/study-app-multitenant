#!/usr/bin/env bash
# I600（plan_I600.md 4-2・4-3・auto_test TC-D1〜D10・TC-G1〜G7）: 外で動く git・docker が、人の見ていない設定・
#   基準の参照・外のホストのパスを使う形を見張りが止めることを確かめる。本体は同じフォルダの i600_cases.py
#   （一時フォルダに小さなリポジトリを作り、見張りを別のプロセスで呼ぶ。本物のリポジトリには何も書かない）。
#   FG: 見張りの写しを壊すと、対応する確かめが不合格になること
# 実行: bash scripts/claude/tests/test_i600_git_docker_configs.sh
set -uo pipefail
REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT" || exit 1
TMP="$(mktemp -d)"
trap 'chmod -R u+rwX "$TMP" 2>/dev/null; rm -rf "$TMP"' EXIT
python3 -B "$REPO_ROOT/scripts/claude/tests/i600_cases.py" "$REPO_ROOT" "$TMP"
