# I815 レビュー: 依存の監査の例外

## 変更概要
- 修正版が無く、このアプリに当たらない Pillow の CVE-2026-137940 だけを、依存の監査（PR の CI・毎日の監査）で見逃す

## 変更点
- 計画書の 4 のとおり

## 影響範囲
- Config: GitHub Actions の 2 つのワークフロー

## テスト結果
- 自動: `I815_auto_test.md`
- 手動: `I815_manual_test.md`

## 計画との差分
- なし

## ロールバック
- PR を revert する

## 自律判断の記録
- [plan] I828 に混ぜず、先に単独の PR にする — どの PR も同じ理由で止まっているため
- [plan] DB の控えは取らない — DB に触らない。I828 の控えが残っている

STAGE_DONE: plan NEXT: plan-review
