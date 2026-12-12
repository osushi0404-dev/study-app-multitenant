# I758 レビュー: 組織の管理者がメンバーを管理者にする・メンバーに戻す

## 変更概要
- 組織の管理者が、メンバー管理の画面から、自分以外のメンバーを管理者にし、自分以外の管理者をメンバーに戻せるようにする（`PATCH /api/members/<pk>/role/`・本人確認つき）

## 変更点
- Backend: `PATCH /api/members/<pk>/role/`（`MemberViewSet.change_role`・`IsOrgMemberManager`＋`HasRecentReauth`・本文は `role` だけ〔`MemberRoleSerializer`〕・200 で変えた後の `Member`）。書き換えは新しい `accounts/member_management.py` の `change_role`。2 人の行のロックと確かめ直しを `lock_manageable_target` に移し、外す（`account_deletion.remove_member`・I757）と共通にした
- Backend: OpenAPI の契約に `/api/members/{id}/role/` を足し、`openapi.yaml`・`schema.d.ts` を作り直した。横断のテストの表に新しい経路を足した
- Frontend: 行に［管理者にする］／［メンバーに戻す］（確認のダイアログ → 本人確認 → 変更 → 知らせ・一覧の読み直し）。確認のダイアログは共通の `ConfirmActionButton` にし、［外す］（I757）も同じ部品を使う

## 影響範囲
- Backend/Frontend/DB/Config: Backend `accounts`（`MemberViewSet`・役割の入力・新しい `member_management.py`・`account_deletion.py`）・`core/openapi.py`／Frontend メンバー管理の画面／DB なし／Config なし

## テスト結果
- 自動: 手元で pytest 239 件・Vitest 38 件・build が通過（詳細は `docs/tests/open/I758_auto_test.md`。正は CI）
- 手動: 画面の確かめ No.1〜No.6 は implement で Claude が OK。test-gate でレビュー済みのコードの管理者にする・戻すを確かめ直して OK（`docs/tests/open/I758_manual_test.md`）。人の手動テストは無い
- test-gate: `gate-check.sh` OK（CI は review-gate で OK）

## 計画との差分
- あり: 確認のダイアログを共通の部品 `ConfirmActionButton.tsx` にし、`RemoveMemberAction.tsx` を包みに替えた（/simplify の指摘・振る舞いは同じ）。計画変更記録に書いた

## ロールバック
- PR を revert する。DB の変更は無い。変えた役割は残るので、戻したい人は revert の前に画面で戻す（開発の DB の控え `backup_I758_before_20261213_014520.sql`）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] ダイアログと知らせの文は、設計確認でユーザーが「UI/UX 的にベストなものに」と委ねた範囲として Claude が決めた（計画書 9 の表）— 確定したボタンの文言と I757 の文の形に合わせた
- [plan] push の後に上流の設定が `.git/config` のロック（`.git/config.lock` が残っている）で書けなかった。ロックのファイルは消さず、上流なしで進めた — 前から残っているロックで、扱いはユーザーの返事待ち（記憶）。push は `git push origin <ブランチ>` で行える
- [plan-review] Warning 2 件（TC-02 を本物の JWT に・TC-08 の失敗の注入を常設の TC-08b に）と手動の戻し方の Info を直した。応答を target_now から返す Info は採らない — 集計の注釈を持つのは target の側で、ロック後に書き換わる経路は無い
- [design-security-review] Blocker・High は無し。Low の残余（印の 5 分の使い回し・戻される前に受け付けた 1 件・戻された人が発行したリンク）は受け入れの候補として retro で処遇を決める — 今の資格情報の操作・I757 と同じ設計で、データの破壊・組織の越境に当たらない
- [implement] 確認のダイアログを共通の部品にした（計画変更記録）— /simplify の 3 つの点検が同じ写しを指摘。振る舞いは I757 の画面のテストと画面の確かめで同じことを確かめた
- [implement] /simplify の効率・テストの下準備の重なりの指摘は採らない（計画変更記録）— 計画で決めた応答の形・イシューごとのテストのファイルの形
- [implement] 画面の確かめに使った `e2e_user_c`（E2E の前提はメンバー）は、確かめの最後にメンバーに戻し、DB でも `user` を確かめた — E2E の前提を壊さない
- [review-gate] コードレビューは OK（Low 4 件は台帳に残し retro で振り分ける）。反証のレビューは 1 周で OK（V1〜V4 確認済み）
- [review-gate] 反証のレビューが手元の未コミットのメモ（`docs/proposals/simple_pattern_check_20261212.md`・前のイシューからの返事待ち）で DIRTY になったので、レビューの間だけスクラッチパッドへ移し、終わってから戻した — 消さずに作業ツリーを比べられる状態にするため（I757 と同じ扱い）
- [test-gate] gate-check が未コミットのメモで dirty になったので、レビューのときと同じくスクラッチパッドへ移して流した。メモは流れの最後（close の後）に戻す — この流れで作ったものでも実装の一部でもなく、ユーザーの返事待ちのメモ（消さない）
- [test-gate] 画面の確かめは、レビュー済みのコードで管理者にする・戻すを流し直し、No.4・No.6 は implement の結果を使った — /simplify の後の変更は確認のダイアログの部品だけで、その画面は 02:36 に確かめ済み

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
