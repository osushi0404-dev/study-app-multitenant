# I758 レビュー: 組織の管理者がメンバーを管理者にする・メンバーに戻す

## 変更概要
- 組織の管理者が、メンバー管理の画面から、自分以外のメンバーを管理者にし、自分以外の管理者をメンバーに戻せるようにする（`PATCH /api/members/<pk>/role/`・本人確認つき）

## 変更点
- （implement の後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: Backend `accounts`（`MemberViewSet`・役割の入力・新しい `member_management.py`・`account_deletion.py`）・`core/openapi.py`／Frontend メンバー管理の画面／DB なし／Config なし

## テスト結果
- 自動: （implement・CI の後に書く）
- 手動: （test-gate の後に書く）

## 計画との差分
- なし（implement の後に見直す）

## ロールバック
- PR を revert する。DB の変更は無い。変えた役割は残るので、戻したい人は revert の前に画面で戻す（開発の DB の控え `backup_I758_before_20261213_014520.sql`）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] ダイアログと知らせの文は、設計確認でユーザーが「UI/UX 的にベストなものに」と委ねた範囲として Claude が決めた（計画書 9 の表）— 確定したボタンの文言と I757 の文の形に合わせた
- [plan] push の後に上流の設定が `.git/config` のロック（`.git/config.lock` が残っている）で書けなかった。ロックのファイルは消さず、上流なしで進めた — 前から残っているロックで、扱いはユーザーの返事待ち（記憶）。push は `git push origin <ブランチ>` で行える

STAGE_DONE: plan NEXT: plan-review
