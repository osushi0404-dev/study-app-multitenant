# I757 レビュー: 組織の管理者が会員を組織から外す

## 変更概要
- 組織の管理者が、メンバー管理の画面から自分以外のメンバー（一般の会員・ほかの管理者）を組織から外せるようにする（アカウントと学習の記録を消し、組織の科目・問題は残す）

## 変更点
- （implement で書く）

## 影響範囲
- Backend/Frontend/DB/Config: accounts（`MemberViewSet` の削除・`account_deletion.py`）・problems（`Problem.created_by` を SET_NULL・マイグレーション 0029）・OpenAPI の契約／メンバー管理の画面／Config なし

## テスト結果
- 自動:
- 手動:

## 計画との差分
- なし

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

STAGE_DONE: design-security-review NEXT: implement
