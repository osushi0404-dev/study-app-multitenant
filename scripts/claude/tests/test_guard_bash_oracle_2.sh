#!/usr/bin/env bash
# I733（plan_I733.md 4-7）: guard_bash_oracle.py（本物の bash との差分テスト）の後半の part（2/2）。
# 前半は test_guard_bash_oracle.sh。CI の組に分けて流すために 2 つにした（和が全体と同じことは test_i733_oracle_parts.sh）
# 実行: bash scripts/claude/tests/test_guard_bash_oracle_2.sh [-v]
set -uo pipefail
# 見張りの「信頼する場所」の起点（I174 0-16）。外から渡された値で一時リポジトリが信頼されなくならないよう消す
unset CLAUDE_PROJECT_DIR
exec python3 "$(dirname "$0")/guard_bash_oracle.py" --part 2/2 "$@"
