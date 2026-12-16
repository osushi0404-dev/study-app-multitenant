# I799 レビュー: 受け入れ条件の文だけを直した直しでも、差分のレビューで止める指摘を見直す

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config: ハーネスだけ（`scripts/claude/code-review.sh`・`.claude/agents/plan-reviewer.md`・`docs/runbooks/review-rules.md`・`docs/runbooks/plan-writing-rules.md`・テスト 1 本）

## テスト結果
- 自動: CI の Harness Tests（TC-01 の test_i799_ac_recheck.sh・TC-02 の test_i202_ledger_cleanup.sh を含む）が合格。手元でも TC-01（14 件）と関係するテスト 10 本が pass
- 手動: なし（計画 6）

## 計画との差分
- なし

## ロールバック
- PR の revert

## 自律判断の記録
- [plan] I798 の grill-me でユーザーが「BP・開発効率でベストに」と委任 → 原因の分かっている小さな直しを #799 に分けて先に行う — I773 の効き目の測定に混ざらないため
- [plan] `git push -u` の上流の設定が `.git/config` の鍵（config.lock が残っている）で失敗した。push 自体は成功。鍵のファイルはほかのワークツリーの作業のものかもしれないので触らず、以後の push はブランチ名を明示する — 消すのはユーザーの判断
- [plan] DB の控え: backup_I799_before_20261217_031332.sql を取った（close で消す）

- [plan-review] 計画レビュー OK（高リスク No）。Warning 2 件は行番号の目安の追記と、100KB 超のテストを足さない判断で閉じた — 安全側に倒れているため

- [implement] /simplify の指摘のうち、選び方の一本化・差分の作り方の一本化・不要な台帳の読み込みの省略・番号の一覧の使い回しを直した。テストの土台（gh・claude のスタブ・setup・round）の共通化は見送り — 既存の 4 本のテストに及び、範囲（I773 の測定に混ざらない最小の変更）を超えるため。名前付きの引数・プロンプトの文の共通化も見送り — 今の位置引数の作りにそろえ、変える範囲を小さくするため
- [implement] `.claude/agents/plan-reviewer.md` の編集は自動モードの決まりで値を書いた形の単独の呼び出しにした — 守られたファイルのため

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
