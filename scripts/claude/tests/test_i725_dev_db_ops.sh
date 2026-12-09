#!/usr/bin/env bash
# I725（plan_I725.md 4-1〜4-5・auto_test TC-01〜TC-28・TC-31・TC-FG1〜TC-FG5）:
#   今いるワークツリーの開発の DB・Redis の操作は、直近の控えがあれば見張りが承認なしで通すこと、
#   primary・study・ほかの DB に届く形は今までどおり止めること、DANGER_OK=1 の付け替えを確かめる。
#   本体は同じフォルダの i725_cases.py（一時フォルダに小さなリポジトリとワークツリーを作り、見張りを別のプロセスで呼ぶ。
#   本物のリポジトリには何も書かない）。FG: 見張りの写しの条件を外すと、対応する確かめが不合格になること
# 実行: bash scripts/claude/tests/test_i725_dev_db_ops.sh
set -uo pipefail
REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT" || exit 1
TMP="$(mktemp -d)"
trap 'chmod -R u+rwX "$TMP" 2>/dev/null; rm -rf "$TMP"' EXIT
python3 -B "$REPO_ROOT/scripts/claude/tests/i725_cases.py" "$REPO_ROOT" "$TMP"
