# I773 自動テスト: ハーネスの見直し: 今のモデルには要らない支えを点検し、測ってから減らす

実行コマンド（例）: 下の決定論ゲート（review-gate が実走する）。backend・frontend のテストは変更が無いので流さない

結果:
- backend: 対象外（変更なし）
- frontend: 対象外（変更なし）

## テストケース

### TC-01: 変えたスキル・手順書を読む既存のテストが通る（AC9・AC4・AC5）
- 対象: plan-issue・implement・retro の SKILL.md と review-rules.md の決まりを確かめている既存のテスト 9 本（計画 1 の調査結果 7）
- 期待値: 9 本とも exit 0（各テストの最終行が `fail=0` か `RESULT: OK`。test_i114 は 4-4 で R3 を消すので実装後は `RESULT: OK (13/13)`）
- 新しいテストは作らない（文言の書き換えはテストにしない・plan-writing-rules.md「決定論テストの対象の選び方」）。既存のテストは失敗の注入（FG）をそれぞれの中に持つ
- 実装前の実行（2026-12-17・変更前の版）: 9 本とも exit 0（i114 14/14・i180 13/13・i202 161/0・i205 91/0・i224 9/0・i185 15/0・i179 15/0・i193 177/0・i525 7/0）
- 実装後の実行（2026-12-17・implement の /simplify の後）: 9 本とも exit 0（i114 13/13・i180 13/13・i202 161/0・i205 91/0・i224 9/0・i185 15/0・i179 15/0・i193 177/0・i525 7/0）

### TC-02: 書き換えた test_i114 の G6 が、文言を消した retro で落ちる（失敗の注入・計画 4-4）
- 手順: retro の SKILL.md の写しから `経過（根本原因に至った理由）の提示を維持` の行を消したファイルを `$TMPDIR` に作り、`I114_TEST_SKILL=<写し> bash scripts/claude/tests/test_i114_retro_plain_output.sh` を流す
- 期待値: exit 1・出力に `NG: G6` がある。本物の retro では exit 0（TC-01）
- 本物のファイルは書き換えない。環境変数を使うので決定論ゲートには置かず、implement で流して結果をここに書く
- 実行（2026-12-17・implement）: 写しでは exit 1・出力は `NG: G6 根本原因の経過維持・用語のみ平易化` の 1 件だけ。本物の retro では exit 0（13/13）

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
