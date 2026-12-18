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

## 振り返り

### かんたんなまとめ
- 良かった点: 新しいスクリプトを作らず今ある仕組み（状態の読み方・CI の待ち方）を使い回したので、外で動くスクリプトの一覧（安全装置）を変えずに済んだ。「マージしてよい」の判定の要（取り込み済み・CI 全部緑・その間に動いていない）を、わざと壊した写しで落ちることまで試験で確かめた
- 今回の問題への直接の対処: コードレビューで、取り込みの直後に GitHub の状態の計算が遅れると、取り込み済みの PR を「止まった」と誤って報告しうると分かった。計画の段階で、取り込みの後の状態の移り変わりを本物の PR で確かめず、マージ後の実測に回していたため。→ 後続 #806 で直す。溜まった 9 本をこの手順で進める前に直すので、ハーネスの最優先にした
- 同じ問題を次回から防ぐ改善: 新しい仕組みは追加しない。#806 では最初の手順で本物の PR の動きを確かめる（計画の書き方の決まり「外の挙動に頼るときは先に小さく確かめる」に既にあるので、決まりは足さない）

### 詳細
#### 良かった点
- 既存の部品（resolve_status・wait_ci）の使い回しで、起動役（.claude/hooks/unreviewed.py）を変えずに済んだ
- 判定の要を失敗の注入つきの試験（FG3・FG4）で守った

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 予期しない問題 | 計画の段階で、外部（GitHub）の状態の計算の遅れを本物で確かめず、マージ後の実測に回した | #806 で取り込み直後の BEHIND の読み直しを足し、最初に本物の PR で確かめる |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| （なし） | | 外の挙動を先に確かめる決まりは plan-writing-rules「外部/ハーネス挙動依存のスパイク実証」に既にある | 足さない（見送りの理由は自律判断の記録） | |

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

- [retro] 台帳の残り: F1 → #806（後続イシュー・ハーネスの最優先・溜まった Dependabot の PR をこの手順で進める前に直す）／F2・F3 → docs/reviews/backlog/I803.md
- [retro] 計画の後に回した項目 0 件
- [retro] 改善案「取り込みの直後の状態の遅れを本物の PR で先に確かめる」: 起票（#806 に同梱して起票）— 実害（使い始めの 1 本目で誤って止まる）があり、同梱先が無い
- [retro] 改善案「`final` にも CI の後の読み直しを入れる」: 見送り — 実害が出ていない。`final` は自分の PR で、develop が進めばマージの画面で BEHIND が出てユーザーが気づける
- [retro] 改善案「grill-me で、別イシューにすると決める前に設定ファイルを読む」: 見送り — grill-me の手順 2（コードベースを読む）に既にあり、起票の前に自分で気づいて手戻りが無かった
- [retro] 改善案「DB の控えの確かめ（docker compose ps）をつながずに流す」: 見送り — 見張りの決まり（外に出すコマンドは単体で流す）が既にある。`| head` をつないだ自分の書き方の誤りで、このイシューは DB を触らないので実害なし

- [close] base 追従（step 0）の `pr-base-sync.sh sync` は、このブランチで入口を変えているので 75 になった（計画 R5）。`gh pr view 804 --json mergeStateStatus` で BLOCKED（BEHIND でない）を確かめ、取り込みは要らないと判断した — sync は BEHIND のときだけ取り込むので、結果は同じ
- [close] gate-check の dirty はユーザーの未追跡のメモ（docs/proposals/simple_pattern_check_20261212.md）。test-gate と同じく一時的に移して確かめ、すぐ戻した
- [close] 最後の確認（`pr-base-sync.sh final`）も 75 になるので、ユーザーに `!` で 1 回流してもらう（計画 R5）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
