# I759 レビュー: 会員とひとりの利用者が自分で退会する（根幹）

## 変更概要
- 組織の会員とひとりの利用者が、設定の画面のいちばん下の「退会」の欄から、確認 → 本人確認 を通して自分で退会できるようにする（`DELETE /api/auth/me/`）。最後の 1 人の管理者と運営のアカウントは退会できない

## 変更点
- （実装の後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: Backend `accounts`（`UserProfileView`・`account_deletion.py`・`member_management.py`・`permissions.py`・`models.py`・`serializers.py`）・`openapi.yaml`／Frontend 設定の画面（新しい `WithdrawalCard`）・`AuthContext`・`auth.service.ts`・`types.ts`・`schema.d.ts`／DB なし／Config なし

## テスト結果
- 自動: （実装の後に書く）
- 手動: （test-gate の後に書く）

## 計画との差分
- （実装の後に書く）

## ロールバック
- PR を revert する。マイグレーションは無い。退会で消えた利用者は戻らない（開発の DB の控え `backup_I759_before_20261213_231749.sql`）

## 自律判断の記録
- [plan] 確認のダイアログはメンバー管理の共通の部品 `ConfirmActionDialog` を使い、設計確認メモの「キャンセル（最初のフォーカス）」を部品の「やめる」・最初のフォーカスはダイアログそのもの（MUI の既定）にそろえた — UI はユーザーの委任の範囲。アプリの中の確認の形と言葉をそろえるほうが迷わず、確定のボタンにフォーカスを置かないので Enter で誤って退会しない
- [plan] API は新しい経路を作らず `DELETE /api/auth/me/` にした — 番号を受け取らないので、ほかの人・ほかの組織を指せない
- [plan] 最後の管理者の数に、無効の管理者と運営のアカウントを入れない — 組織を管理する人として頼れないため
- [plan] push の後に `.git/config.lock` で上流が設定できなかった（I757・I758 と同じ・ユーザーの返事待ちのファイル）。push は `git push origin <ブランチ>` で困らないので、そのまま進めた
STAGE_DONE: plan NEXT: plan-review
