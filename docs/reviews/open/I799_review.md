# I799 レビュー: 受け入れ条件の文だけを直した直しでも、差分のレビューで止める指摘を見直す

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config: ハーネスだけ（`scripts/claude/code-review.sh`・`.claude/agents/plan-reviewer.md`・`docs/runbooks/review-rules.md`・`docs/runbooks/plan-writing-rules.md`・テスト 1 本）

## テスト結果
- 自動:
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

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
