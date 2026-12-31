# I854 レビュー: tools/api-types の js-yaml の版上げ

## 変更概要
- `tools/api-types` の間接の依存を、脆弱性を直した版に上げる

## 変更点
- `tools/api-types/package-lock.json`: `@redocly/openapi-core` 1.34.24→1.34.25・`js-yaml` 4.3.2→4.3.3

## 影響範囲
- Backend/Frontend/DB: なし。Config/Infra: 型を作る道具のロックファイルだけ

## テスト結果
- 自動: TC-01〜TC-03 合格（`I854_auto_test.md`）
- 手動:

## 計画との差分
- なし

## ロールバック
- PR を revert する

## 自律判断の記録
- [plan] Dependabot の修正の PR を待たずに自分で直す — 届いておらず、待つ間はほかの PR が全部止まる
- [plan] 常設のテストを足さない — CI の同じジョブが PR ごとに同じ確かめを流している
- [implement] 組み込みの `/simplify` と画面のビルドは流さない — 変わるのはロックファイルの 7 行だけで、整理するコードも画面の変更も無い
- [implement] 一時フォルダ `e2e/tmp-i854/` の削除（TC-04）は、ユーザーの承認を待って最後に行う — 見張りがフォルダごとの削除を止めたため。`git add` はファイル名で行い、コミットに混ぜない

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
