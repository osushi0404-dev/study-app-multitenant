# I757 レビュー: 組織の管理者が会員を組織から外す

## 変更概要
- 組織の管理者が、メンバー管理の画面から自分以外のメンバー（一般の会員・ほかの管理者）を組織から外せるようにする（アカウントと学習の記録を消し、組織の科目・問題は残す）

## 変更点
- `backend/accounts/account_deletion.py`（新しい）: `delete_account`（refresh の失効 → 削除）・`remove_member`（2 人の行のロックと確かめ直し）
- `backend/accounts/views.py`: `MemberViewSet` に `destroy`（本人確認つき・外すときは集計なしの絞り込み）
- `backend/problems/models.py`・マイグレーション 0029: `Problem.created_by` を SET_NULL
- `backend/core/openapi.py`・`backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts`: `/api/members/{id}/` の DELETE
- `frontend/src/components/members/RemoveMemberAction.tsx`（新しい）・`pages/MemberManagement.tsx`・`hooks/useMembers.ts`・`services/member.service.ts`: ［外す］と確認のダイアログ
- テスト: `test_I757_remove_member.py`（新しい）・`test_I620_registration_links.py`（詳細の経路の確かめ）・`test_I446_cross_api_tenant_isolation.py`（表）・`MemberManagement.test.tsx`

## 影響範囲
- Backend/Frontend/DB/Config: accounts（`MemberViewSet` の削除・`account_deletion.py`）・problems（`Problem.created_by` を SET_NULL・マイグレーション 0029）・OpenAPI の契約／メンバー管理の画面／Config なし

## テスト結果
- 自動: backend 226 件・frontend 26 件が手元で通過（詳細は auto_test）。CI は review-gate で確かめる
- 手動: 画面の確かめ No.1〜No.5 を implement で Claude が行い OK。test-gate でレビュー済みの HEAD でも No.1〜No.4 を確かめ直して OK（人の手動テストは無い）
- ゲート: gate-check OK・CI OK（review-gate）

## 計画との差分
- あり（計画書の計画変更記録: 403 の文・外すときの集計の省略・`minWidth` を変えない・TC-02 (c) の実測）

## ロールバック
- PR を revert。マイグレーションを戻すときは `created_by` が NULL の問題を先に付け直す（計画書 7）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] ブランチの上流の設定（`git push -u` の後半）が `.git/config.lock` の残りで書けなかった。push は通っているので、この後の push は送り先（`origin feature/I757-remove-org-member`）を毎回書いて進める — `.git/config.lock` はユーザーの返事待ちの件（消さない）
- [plan] イシューに書いた `MemberListBody.tsx` ではなく、行の操作を描く `pages/MemberManagement.tsx` と新しい `RemoveMemberAction.tsx` を変える — `MemberListBody` は一覧の外枠で行の操作を持たない（計画書の調査結果 2）
- [plan] 消す処理は新しい `accounts/account_deletion.py` に置く — `services.py` からは循環の import になる（計画書の調査結果 11）
- [plan] 成功・失敗の知らせの文は、確定した見出しの言い方と今の画面の知らせの形から決めた（計画書 9）

STAGE_DONE: plan NEXT: plan-review
- [plan-review] Warning 2 件・Info 2 件のうち、期待値の食い違い（V3）と幅の広い期待値（TC-02 c）を計画書とテスト文書で直した。TC-08 の失敗の注入は実装の記録に残す。監査ログは #670 の知らせと一緒に扱う（後に回す項目の表の範囲）— 方式・範囲・受け入れ条件を変えないので再レビューはしない

STAGE_DONE: plan-review NEXT: design-security-review
- [design-security-review] Blocker 0。Medium 1（確かめ直しに有効かを入れる）は計画書の B1 と TC-08 を直した。本人確認の印が 5 分の間に何回も使える点は今の資格情報の操作と同じ設計で、回数の制限は後に回す（I708）— 方式・範囲・受け入れ条件を変えないので計画レビューはやり直さない

- [implement] 403 の文は共通のエラーの形が 1 つにそろえていたので、TC-06 の期待値を実際の文に直した（実装は変えない）— 計画書の誤記
- [implement] TC-15 を 2 つのテストに分けた — 本人確認の印は画面の中で使い回されるため、2 回目の操作では本人確認が出ない（今の画面の正しい動き）
- [implement] /simplify の指摘のうち、見出しの ID を `useId` に・一覧の読み直しの共通化・ユーザー ID を行ごとに 1 回・外すときに一覧の集計を付けない・#677 での移し替えのコメント を直した。本人確認の流れを共通の関数にまとめる案（3 か所）・確認のダイアログの共通部品・`MemberCredentialActions` に口を足す案・`DestroyModelMixin` を外す案は見送った — 差分の外の部品を変える／明示のために残す
- [implement] 運営の削除が refresh を失効させず、消された人の古い refresh で 500 になる件を見つけた（失敗の注入で）。範囲の外なので計画書 9 の後に回す項目に入れた — 運営の画面は #677 で撤去予定
- [implement] 表の `minWidth` は 720 のまま — 広げても見え方が変わらないため（計画変更記録）
- [implement] 画面の確かめは /simplify の前のコードで行った。/simplify の変更は見た目と動きを変えない（Vitest 26 件・ビルドで確かめた）

STAGE_DONE: design-security-review NEXT: implement

STAGE_DONE: implement NEXT: review-gate

- [review-gate] 反証のレビューの前に、ユーザーのメモ docs/proposals/simple_pattern_check_20261212.md を一時フォルダへ移し、終わった後に戻した（ハッシュの一致を確かめた）— 作業ツリーにコミットしていない変更があると DIRTY で始まらないため。ユーザーに聞き、「BP の観点でベストなやり方で」の返事で進めた
- [review-gate] 反証のレビューは 1 周で OK。Low 3 件（TC-02 のパスキーの経路に外す前の対照が無い・失効の失敗の注入は常設していない・TC-05 で画像のつながりを見ていない）は retro に回す — 止める指摘ではない

STAGE_DONE: review-gate NEXT: test-gate

- [test-gate] gate-check の間だけユーザーのメモを一時フォルダへ移し、すぐ戻した（ハッシュ一致）— review-gate と同じ理由・同じ了承の範囲
- [test-gate] No.5（375px）は確かめ直さなかった — /simplify は並びの見た目を変えていない（Box と props の整理だけ）

STAGE_DONE: test-gate NEXT: retro
