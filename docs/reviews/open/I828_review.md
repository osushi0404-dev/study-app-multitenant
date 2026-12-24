# I828 レビュー: 本番用の設定を直し、手元で本番の構成を動かす

## 変更概要
- （実装後に書く）

## 変更点
- （実装後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: 計画書の 3 のとおり

## テスト結果
- 自動: 未実施
- 手動: 未実施

## 計画との差分
- なし

## ロールバック
- PR を revert する。DB の変更は無い

## 自律判断の記録
- [plan] 受け入れ条件を 3 つ足した（手元の `.env` をイメージに入れない・5MB までの画像を断らない・見せかけでないヘルスチェック）— どれも元の 7 つを直しても残り、本番で壊れるため
- [plan] 本番用の compose の起動と停止はユーザーに `!` で流してもらう — 見張りが `docker compose -f` を許さず、広げるのは安全装置の変更になるため
- [plan] `/admin/` は新しい nginx の設定に入れない — 画面の `/admin/users` とぶつかるため。正式に閉じるのは #830
- [plan] 控えを取った（`backup_I828_before_20261224_130953.sql`・close で消す）
- [plan-review] 1 回目の指摘（Blocker 1・Warning 6・Info 6）をすべて計画に反映した — どれも妥当で、直しても範囲は変わらないため
- [plan-review] 2 回目（OK・高リスク Yes）の Warning 3・Info 6 も反映した。方式・範囲は変わらないので再レビューはしない
- [design-security-review] 大きい本文（55MB）を受けるのは `/api/problems/` だけにし、手元の秘密のファイルは本人だけが読める形で作る — 外から大きい本文を送れる範囲と、秘密の漏れを狭めるため。Blocker は 0 件

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
