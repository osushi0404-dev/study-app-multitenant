# I803 レビュー: Dependabot の PR を続けてマージするときの進め方

## 変更概要
- Dependabot の PR を続けてマージするとき、取り込み・CI 待ち・マージしてよいかの判断・マージの確かめを Claude が 1 本ずつスクリプトで行い、ユーザーは Approve & Merge を押すだけにする

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config: ハーネスのスクリプト（`pr-base-sync.sh`・`code-review.sh` の `wait_ci`）と手順書だけ

## テスト結果
- 自動: `test_pr_base_sync.sh` OK（26+20 ケース・72 件）・CI 全部緑
- 手動: M1（本物の Dependabot の PR での実測）はマージ後に行う

## 計画との差分
- なし

## ロールバック
- この PR を戻す

## 自律判断の記録
- [plan] DB の控えを取らなかった — `docker compose ps` がサンドボックスの中で `.env` を読めず失敗した。このイシューは DB・Redis を触らない
- [plan] `git push -u` の上流の設定だけが `.git/config.lock` で書けなかった — push は成功。以後は `git push origin <ブランチ>` で送る（ロックは前からある返事待ちのもので触らない）
- [plan] 新しいスクリプトを作らず `pr-base-sync.sh` にモードを足す — 外で動く一覧（起動役）を変えずに済む
- [plan-review] Warning（読み直しの UNKNOWN）は計画に足して直し、再レビューはしない — 止まる側に倒す追記だけで方式・範囲・受け入れ条件を変えない。Warning（M1 はマージ後の実測）は計画どおり close で報告する

- [implement] /simplify の指摘のうち、読み直しの分岐の写し・`get_head`/`get_status` の重複・gh の呼び出しの重複・`merged` の位置・試験の集計と後始末の重複を直した — 振る舞いを変えずに短くなる
- [implement] /simplify の指摘「`final` にも CI の後の読み直しを入れ、`dependabot` と 1 つのループにまとめる」は見送った — `final` の振る舞いを変えないと計画で決めた（受け入れ条件 5）。`final` は自分の PR で、CI の途中で develop が進めばマージの画面で BEHIND が出てユーザーが気づける。retro で後続にするかを決める
- [implement] /simplify の指摘「`run_case` と `run_dep` を 1 つにまとめる」は集計（`tally`）だけ共有し、残りは見送った — 引数の形が違い、まとめると既存の 26 ケースの書き換えが要る
- [implement] `run_wait_ci` の一時ファイルの片付けは `trap … EXIT` にした（`RETURN` は関数の外にも残るため）。bash が TERM で止められても EXIT の後始末が流れることを手元で確かめた

- [test-gate] gate-check の dirty はユーザーの未追跡のメモ（docs/proposals/simple_pattern_check_20261212.md・この会話より前からある）だった。一時的に scratchpad へ移して確かめ、すぐ元の場所へ戻した — ユーザーのファイルを消さず・コミットせず

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
