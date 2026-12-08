# I665 レビュー: 「公式」の組織と、ひとりの利用者に公式の科目・問題を見せる仕組み

## 変更概要
- （実装後に書く）

## 変更点
- （実装後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: 計画書 3 のとおり（実装後に差分を書く）

## テスト結果
- 自動: 実装前
- 手動: 実装前

## 計画との差分
- なし（実装後に更新）

## ロールバック
- 計画書 7 のとおり（PR の revert・`migrate accounts 0027`）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 例外の条件を `learning_org_id` の 1 か所にし、読み取りの 6 か所を置き換える — 条件を散らすと境界が食い違う（規約 §5）
- [plan] ひとりの利用者は `role='user'`・書き込みは `IsOrgAdmin` で本人だけの組織を断る — 設計書 2・9.1、画面を変えずに管理の入口が出ない
- [plan] 公式の組織のカテゴリーは無効の `official`・種類は `corporate` — `category` は必須で、「個人利用」と呼ばない（#665 のコメントの訂正）・`/signup` の選択肢に出さない
- [plan] 操作の記録・自動削除などからの除外・以前の形の利用者のメニュー・2 人目の管理者は後に回す — 幹を先に（I708）
- [plan-review] 2 回目の計画レビュー（HIGHRISK）の Warning はテストの書き方だけを直し、再レビューしない — 方式・範囲・受け入れ条件を変えない（plan-review の決まり）
- [design-security-review] Blocker 0 件。科目の一覧のキャッシュのキーと絞り込みに同じ読む組織を使うことを必須の防御条件に加えた — キャッシュが当たったときは組織で絞り直さないため

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
