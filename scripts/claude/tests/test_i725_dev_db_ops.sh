#!/usr/bin/env bash
# I725（plan_I725.md 4-1〜4-3・auto_test TC-01〜TC-20・TC-25〜TC-27・TC-FG1〜TC-FG12）:
#   DB・Redis のデータの操作は場所によらず見張りが承認なしで通すこと、DB 以外の危険な操作・コンテナの中の確認は
#   今までどおりであること、DANGER_OK=1 の付け替えを確かめる。
#   本体は同じフォルダの i725_cases.py（一時フォルダに小さなリポジトリとワークツリーを作り、見張りを別のプロセスで呼ぶ。
#   本物のリポジトリには何も書かない）。FG: 見張りの写しの条件を外すと、対応する確かめが不合格になること
#   I748（plan_I748.md 4-1・TC-FG13・TC-FG14）: 止まる・確認の確かめは理由の文も見る。別の理由で止める・確認にする
#   見張りに替えると、その確かめが不合格になること
# 実行: bash scripts/claude/tests/test_i725_dev_db_ops.sh
set -uo pipefail
REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT" || exit 1
TMP="$(mktemp -d)"
trap 'chmod -R u+rwX "$TMP" 2>/dev/null; rm -rf "$TMP"' EXIT
python3 -B "$REPO_ROOT/scripts/claude/tests/i725_cases.py" "$REPO_ROOT" "$TMP"
