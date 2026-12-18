# I809 手動テスト: 守りの設定の確かめを Claude と実験役が自分で流せるようにする

| No | 手順 | 期待結果 | 実施者 | 実施環境 | 実結果 | 備考 |
|---:|------|----------|--------|----------|--------|------|
| 1 | `scripts/claude/tests/test_check_permission_prompt.sh` の作り置き（10〜13）と、計画の調査結果 4 の本物の出力（2026-12-18 の試し）を突き合わせる | 作り置きの `decision_reason_type`・拒否の文・`permission_denials` の形が、本物と同じ（縮めたのは `thinking_tokens` などの判定に使わない行だけ） | Claude | claude -p の判定 |  | 本物の出力は試しのセッション（`test-session.sh`・develop の版）で取った |
| 2 | このイシューで変えた文書の、試しのセッションの例（`.claude/agents/adversarial-reviewer.md`・`docs/runbooks/danger-ops.md`・`docs/runbooks/plan-writing-rules.md`）を、起動役の語の判定（4-1 の関数 `_launch_words`）に通す | 例のコマンドの引数に、外に出す型の語（`run`・`claude`・`hooks`・`python3`・`py`・`unreviewed`）が無い（`<指示>` の置き場所を除く） | Claude | claude -p の判定 |  | 語の判定はブランチの `unreviewed.py` を直接呼ぶ |

結論: OK / NG
