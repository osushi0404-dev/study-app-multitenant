# I708 自動テスト: 「幹を先に・細部は後」をアプリ開発の原則にし、計画・レビュー・grill-me に当てはめる

実行コマンド: 新しいテストは作らない（手順書・スキル・レビュー役の文言の書き換えのため。`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）。既存のハーネスのテストは CI（`harness-tests` などのジョブ）が流す。

結果:
- backend: 対象外（変更なし）
- frontend: 対象外（変更なし）

## テストケース

| TC | 確かめること | 入力・手順 | 期待値 | 結果 |
|---|---|---|---|---|
| TC-01 | 原則の節と、それを参照する 9 ファイルの参照がつながっている（参照先の実在の 1 回の確かめ・決定論ゲートにはしない） | implement の後に、9 ファイル（`CLAUDE.md`・`docs/runbooks/workflow.md`・`.claude/agents/plan-reviewer.md`・`.claude/agents/code-reviewer.md`・`.claude/agents/adversarial-reviewer.md`・`.claude/skills/grill-me/SKILL.md`・`docs/proposals/review_perspective_framework.md`・`docs/proposals/learning_app_quality_criteria.md`・`docs/plans/templates/plan_template.md`）について 1 ファイルずつ `grep -q "範囲は幹を先に" <ファイル>` を流す（9 回）。続けて `grep -q "^## 範囲は幹を先に（アプリ開発の原則・I708）$" docs/runbooks/plan-writing-rules.md` を 1 回流す | 10 回すべて exit 0（1 回でも非ゼロなら不合格。まとめた grep は 1 ファイルでも当たれば exit 0 になるので使わない） | OK（2026-12-07 implement: 10 回すべて exit 0） |
| TC-02 | 既存のハーネスのテスト（レビュー役・CLAUDE.md・grill-me を読むもの）が壊れていない | review-gate の CI の結果を見る（`test_i181_review_slim.sh`・`test_i185_harness_docs.sh`・`test_i193_official_flow.sh`・`test_i197_*`・`test_i202_ledger_cleanup.sh`・`test_i205_stop_criteria.sh`・`test_i593_review_from_base.sh`・`test_review_verdict.sh` を含むジョブ） | CI のハーネスのテストのジョブが pass | 実装前のため未実行 |
