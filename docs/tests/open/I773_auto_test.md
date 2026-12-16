# I773 自動テスト: ハーネスの見直し: 今のモデルには要らない支えを点検し、測ってから減らす

実行コマンド（例）: 下の決定論ゲート（review-gate が実走する）。backend・frontend のテストは変更が無いので流さない

結果:
- backend: 対象外（変更なし）
- frontend: 対象外（変更なし）

## テストケース

### TC-01: 変えたスキル・手順書を読む既存のテストが通る（AC9・AC4・AC5）
- 対象: plan-issue・implement・retro の SKILL.md と review-rules.md の決まりを確かめている既存のテスト 9 本（計画 1 の調査結果 7）
- 期待値: 9 本とも exit 0（各テストの最終行が `fail=0` か `RESULT: OK`）
- 新しいテストは作らない（文言の書き換えはテストにしない・plan-writing-rules.md「決定論テストの対象の選び方」）。既存のテストは失敗の注入（FG）をそれぞれの中に持つ
- 実装前の実行（2026-12-17・変更前の版）: 9 本とも exit 0（i114 14/14・i180 13/13・i202 161/0・i205 91/0・i224 9/0・i185 15/0・i179 15/0・i193 177/0・i525 7/0）
- 実装後の実行: 未実行（実装前のため）

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i114_retro_plain_output.sh
bash scripts/claude/tests/test_i180_retro_triage.sh
bash scripts/claude/tests/test_i202_ledger_cleanup.sh
bash scripts/claude/tests/test_i205_stop_criteria.sh
bash scripts/claude/tests/test_i224_push_points.sh
bash scripts/claude/tests/test_i185_harness_docs.sh
bash scripts/claude/tests/test_i179_worktree_docs.sh
bash scripts/claude/tests/test_i193_official_flow.sh
bash scripts/claude/tests/test_i525_skill_sandbox_form.sh
```
