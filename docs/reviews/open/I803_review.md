# I803 レビュー: Dependabot の PR を続けてマージするときの進め方

## 変更概要
- Dependabot の PR を続けてマージするとき、取り込み・CI 待ち・マージしてよいかの判断・マージの確かめを Claude が 1 本ずつスクリプトで行い、ユーザーは Approve & Merge を押すだけにする

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config: ハーネスのスクリプト（`pr-base-sync.sh`・`code-review.sh` の `wait_ci`）と手順書だけ

## テスト結果
- 自動:
- 手動:

## 計画との差分
- なし

## ロールバック
- この PR を戻す

## 自律判断の記録
- [plan] DB の控えを取らなかった — `docker compose ps` がサンドボックスの中で `.env` を読めず失敗した。このイシューは DB・Redis を触らない
- [plan] `git push -u` の上流の設定だけが `.git/config.lock` で書けなかった — push は成功。以後は `git push origin <ブランチ>` で送る（ロックは前からある返事待ちのもので触らない）
- [plan] 新しいスクリプトを作らず `pr-base-sync.sh` にモードを足す — 外で動く一覧（起動役）を変えずに済む
- [plan-review] Warning（読み直しの UNKNOWN）は計画に足して直し、再レビューはしない — 止まる側に倒す追記だけで方式・範囲・受け入れ条件を変えない。Warning（M1 はマージ後の実測）は計画どおり close で報告する

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
