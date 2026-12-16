# I799 自動テスト: 受け入れ条件の文だけを直した直しでも、差分のレビューで止める指摘を見直す

実行コマンド: 下の決定論ゲート（review-gate の `code-review.sh` が実走する）。ハーネスのテストは CI の Harness Tests も流す

結果:
- harness: 2026-12-17 手元で TC-01（14 件 PASS）・TC-02 と関係するテスト 8 本（test_i197・i205・i212・i512・i593・i193・review_gates・i109）が pass（run-all・shellcheck も Passed）

## テストケース

### TC-01: `scripts/claude/tests/test_i799_ac_recheck.sh`（新規・exit 0 で合格）
台帳の関数（A）:
- A1 `ledger_ac_open`: 台帳 `F1 High open STOP=ac:1 REPRO=yes`・`F2 High open STOP=flow REPRO=yes`・`F3 Low open STOP=ac:2 REPRO=no`（止めない）・`F4 High resolved STOP=ac:3` → 出力は `F1` の LEDGER 行の 1 行だけ（番号は 2 列目）
- A2 `ledger_update delta` に番号の一覧 `F1` を渡し、FINDING 行 `F1 resolved STOP=ac:1`・`F2 resolved STOP=flow`・`F9 open STOP=flow 再現あり`（新しい指摘）→ 台帳の F1 は `STATUS=resolved`・F2 は `STATUS=open`・`F9` も振り直しの番号（`F5`）の行も無い
- A3 一覧を渡さないときは今までどおり（同じ入力で F2 も resolved・新しい指摘が入る）
- FG-A1 `ac_open` の `blocking(e)` の条件を外した写しで A1 が不合格（F3 も出る）
- FG-A2 絞り込みの行を外した写しで A2 が不合格（F2 が resolved になる）

本体の通し（E・gh と claude はスタブ・計画レビューの判定は No）:
- E1 1 周目（全体）でレビュー役が `F1 High open STOP=ac:1 再現あり` と `F2 High open FILE=a.py LINE=2 STOP=flow 再現あり` を書く → FINAL_VERDICT が HIGH
- E2 2 周目: 計画書 `docs/plans/open/plan_I900.md` の受け入れ条件の文だけを直してコミット。レビュー役の本文は `F1 resolved`・`F2 resolved`・`F7 High open STOP=flow 再現あり` → claude の呼び出しは `agent` の 1 回だけ（`official` は 0 回）・台帳の F1 が resolved・F2 が open・F7 の行が無い・FINAL_VERDICT が HIGH（F2 が残る）
- E3 レビュー役の入力に、計画書の差分の行（直した文）と「受け入れ条件の見直し」があり、止める指摘の節に F2 の LEDGER 行が無い
- E4 開いた ac が無い台帳（F2 だけ）で計画書だけを直す → claude の呼び出し 0 回・台帳を引き継ぐ（今までどおり）
- E5 開いた ac がある台帳で、レビューの記録（`docs/reviews/`）だけを変える → claude の呼び出し 0 回（今までどおり）
- E6 見直しの回でレビュー役が失敗（`E2E_FAIL=1`）→ FINAL_VERDICT が BLOCKER
- FG-E2 `AC_RECHECK=1` にする条件を外した写し（常に 0）で E2 が不合格（呼び出し 0 回・F1 が open のまま）
- FG-E2b 見直しの回で番号の一覧を `ledger_update` に渡さない写しで E2 が不合格（F2 が resolved になる）

### TC-02: `scripts/claude/tests/test_i202_ledger_cleanup.sh`（既存・exit 0 で合格）
- W4（記録の場所だけの変更でレビュー役を呼ばない）と FG-W4 が今までどおり通る（受け入れ条件 3 の回帰）

## 実行記録
- 2026-12-17 review-gate: 決定論ゲート 2 本は code-review.sh がレビュー前の中身として手元で流さず、CI の Harness Tests（1/4〜4/4・まとめ）が流して合格（`gh pr checks 800`・CI_WAIT: OK・REVIEWED_COMMIT 98270c7c）
- 2026-12-17 test-gate: `bash scripts/claude/gate-check.sh I799` → exit 0（GATE_CHECK: OK）。test-gate に回された重いゲートは無い

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i799_ac_recheck.sh
bash scripts/claude/tests/test_i202_ledger_cleanup.sh
```
