# I737 レビュー: 公式の組織を止められないようにする・I734 のレビューの残り

## 変更概要
- 公式の組織を DB の制約で常に有効にし、無効にする操作で全員のパスキーが消えないようにする（F2・F3）。あわせて I734 のレビューの残り（F4〜F7）、同じ組織のほかの人の記録が集計にも出ないことの確かめ（F8）、見るだけの一覧の見出しと説明（F9）

## 変更点
- （実装後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: accounts（制約・マイグレーション・seed・片付け）・core の I446 のテスト／メンバーの見るだけの一覧・メニュー／organizations に CHECK 制約 1 つ／なし

## テスト結果
- 自動: （実装後に書く）
- 手動: （test-gate で書く）

## 計画との差分
- なし

## ロールバック
- PR を戻し、`python manage.py migrate accounts 0031` で制約を外す（データは変わらない）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] git の上流の設定は書けなかった（共有の `.git/config.lock`〔2026-12-09 22:40 の 0 バイト・読み取りだけ〕が残っていて `git push -u` の上流の書き込みが失敗）。push は済み。ロックは別のワークツリーと共有の場所なので消さず、push は `git push origin feature/I737-official-org-followups` の形で行う — ほかのセッションが使っている可能性があり、消すのはユーザーの判断
- [plan] DB の控えを取った（`backup_I737_before_20261212_144641.sql`・close で消す）
- [plan-review] 2 回目の計画レビューで判定 HIGHRISK（DB の制約・パスキーの扱い・境界の確かめ）。Warning 2 件・Info 1 件は文の直しだけで、方式・範囲を変えないので再レビューはしない — plan-review のスキルの決まり

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
