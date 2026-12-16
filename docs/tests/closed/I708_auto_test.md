# I708 自動テスト: 「幹を先に・細部は後」をアプリ開発の原則にし、計画・レビュー・grill-me に当てはめる

実行コマンド: 新しいテストは作らない（手順書・スキル・レビュー役の文言の書き換えのため。`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）。既存のハーネスのテストは CI（`harness-tests` などのジョブ）が流す。

結果:
- backend: 対象外（変更なし）
- frontend: 対象外（変更なし）

## テストケース

| TC | 確かめること | 入力・手順 | 期待値 | 結果 |
|---|---|---|---|---|
| TC-01 | 原則の節と、それを参照する 9 ファイルの参照がつながっている（参照先の実在の 1 回の確かめ・決定論ゲートにはしない） | implement の後に、9 ファイル（`CLAUDE.md`・`docs/runbooks/workflow.md`・`.claude/agents/plan-reviewer.md`・`.claude/agents/code-reviewer.md`・`.claude/agents/adversarial-reviewer.md`・`.claude/skills/grill-me/SKILL.md`・`docs/proposals/review_perspective_framework.md`・`docs/proposals/learning_app_quality_criteria.md`・`docs/plans/templates/plan_template.md`）について 1 ファイルずつ `grep -q "範囲は幹を先に" <ファイル>` を流す（9 回）。続けて `grep -q "^## 範囲は幹を先に（アプリ開発の原則・I708）$" docs/runbooks/plan-writing-rules.md` を 1 回流す | 10 回すべて exit 0（1 回でも非ゼロなら不合格。まとめた grep は 1 ファイルでも当たれば exit 0 になるので使わない） | OK（2026-12-07 implement: 10 回すべて exit 0） |
| TC-02 | 既存のハーネスのテスト（レビュー役・CLAUDE.md・grill-me を読むもの）が壊れていない | review-gate の CI の結果を見る（`test_i181_review_slim.sh`・`test_i185_harness_docs.sh`・`test_i193_official_flow.sh`・`test_i197_*`・`test_i202_ledger_cleanup.sh`・`test_i205_stop_criteria.sh`・`test_i593_review_from_base.sh`・`test_review_verdict.sh` を含むジョブ） | CI のハーネスのテストのジョブが pass | OK（2026-12-07 review-gate: fix-loop の後の CI〔a2884bc1〕で CI_WAIT: OK＝Harness Tests を含む全ジョブ pass。直す前は TC-14pin workflow_stop_conditions で fail） |

## 再発防止記録（fix-loop・2026-12-07）
- なぜ失敗したか: `docs/runbooks/workflow.md` の「## 止めて聞く条件」のブロックは `scripts/claude/tests/test_i185_harness_docs.sh`（TC-14pin workflow_stop_conditions）が固定した文章と丸ごと照合している。計画 4-7 でそのブロックに 1 段落足したのに、固定した文章を作り直していなかった（CI の Harness Tests が fail=1）
- 何を変えたか: `bash scripts/claude/tests/test_i185_harness_docs.sh --update` で固定した文章を作り直した。差分は `scripts/claude/tests/fixtures/i185/workflow_stop_conditions.txt` の 2 行（足した段落と前の空行）だけで、ほかの 4 つの固定は変わっていない
- セキュリティ上の考慮点: 止める条件の 3 つは変えていない（条件 1 に当たらない場合の説明だけ）。固定した文章の差分が PR に出るので、意図した変更かをレビューで確かめられる
- 次回どう防ぐか: 手順書の文言を変える計画では、`grep -rl "<変えるファイル名>" scripts/claude/tests/` で、そのファイルのブロックを固定しているテスト（fixtures）を消費箇所として洗い出す（retro で決まりへの反映を判断する）
- 確かめた結果: `bash scripts/claude/tests/test_i185_harness_docs.sh` → pass=15 fail=0（直す前は CI で TC-14pin workflow_stop_conditions が FAIL＝失敗の条件で落ちることは確かめ済み）。全体は push の後に CI が流す

## 実行記録
- 2026-12-07 test-gate: `bash scripts/claude/gate-check.sh I708` → exit 0（GATE_CHECK: OK）。決定論ゲートの宣言なし・heavy の委譲なし。pytest・Vitest・E2E は CI が正（流し直さない）
