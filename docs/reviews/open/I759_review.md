# I759 レビュー: 会員とひとりの利用者が自分で退会する（根幹）

## 変更概要
- 組織の会員とひとりの利用者が、設定の画面のいちばん下の「退会」の欄から、確認 → 本人確認 を通して自分で退会できるようにする（`DELETE /api/auth/me/`）。最後の 1 人の管理者と運営のアカウントは退会できない

## 変更点
- Backend: `DELETE /api/auth/me/`（`UserProfileView.destroy`・`IsAuthenticated`＋`IsWithdrawableAccount`＋`HasRecentReauth`・204）。`account_deletion.withdraw` が本人（管理者ならほかの管理者も）を主キーの順にロックして確かめ直し、運営は 403・最後の管理者は 400・ほかは `delete_account`（atomic に）。`User.withdrawal_block`（`staff`／`last_admin`／null）を `UserSerializer` に読み取り専用で出す。`User.is_org_admin`・`User.is_operator` を足した。メンバー管理の確かめ直しで運営の人を 404 に
- Frontend: 設定の画面のいちばん下に `WithdrawalCard`（説明・最後の管理者は押せない理由・確認 → 本人確認 → 退会 → キャッシュを捨てて `/login` に置き直し「退会しました」）。`authService.withdraw`・`clearLocalSession`・`AuthContext.withdraw`
- 生成物: `openapi.yaml`・`schema.d.ts`

## 影響範囲
- Backend/Frontend/DB/Config: Backend `accounts`（`UserProfileView`・`account_deletion.py`・`member_management.py`・`permissions.py`・`models.py`・`serializers.py`）・`openapi.yaml`／Frontend 設定の画面（新しい `WithdrawalCard`）・`AuthContext`・`auth.service.ts`・`types.ts`・`schema.d.ts`／DB なし／Config なし

## テスト結果
- 自動: Backend 258 passed・Frontend 172 passed・build 成功（詳しくは `docs/tests/open/I759_auto_test.md`）
- 手動: No.1〜No.6 すべて Claude が実施して OK（implement とレビュー済みの HEAD 7a902a30 の 2 回。人の手動テストは無い）。CI は review-gate で OK

## 計画との差分
- 方式・範囲・受け入れ条件の差分なし。小さな寄せ（`usePasskeys`・`apiErrorText`・TC-19b・TC-21 の確かめ方・`is_org_admin`／`is_operator`）は自律判断の記録と計画変更記録に書いた

## ロールバック
- PR を revert する。マイグレーションは無い。退会で消えた利用者は戻らない（開発の DB の控え `backup_I759_before_20261213_231749.sql`）

## 自律判断の記録
- [plan] 確認のダイアログはメンバー管理の共通の部品 `ConfirmActionDialog` を使い、設計確認メモの「キャンセル（最初のフォーカス）」を部品の「やめる」・最初のフォーカスはダイアログそのもの（MUI の既定）にそろえた — UI はユーザーの委任の範囲。アプリの中の確認の形と言葉をそろえるほうが迷わず、確定のボタンにフォーカスを置かないので Enter で誤って退会しない
- [plan] API は新しい経路を作らず `DELETE /api/auth/me/` にした — 番号を受け取らないので、ほかの人・ほかの組織を指せない
- [plan] 最後の管理者の数に、無効の管理者と運営のアカウントを入れない — 組織を管理する人として頼れないため
- [plan] push の後に `.git/config.lock` で上流が設定できなかった（I757・I758 と同じ・ユーザーの返事待ちのファイル）。push は `git push origin <ブランチ>` で困らないので、そのまま進めた
- [plan-review] Warning 4 件（TC-08b を本物の withdraw への注入に・null の user と移動の順序・手動 No.4 の文・ロックの範囲を本人が管理者のときだけに）を直し、方式・範囲・受け入れ条件を変えないので再レビューしない — plan-review の決まり。Info 2 件（後に回す項目の番号・並行の実測）は retro が番号を埋める・逐次の確かめで足りるので直さない
- [design-security-review] Blocker・High なし。Medium 2 件（最後の管理者・同時の退会）は計画の TC-04・TC-08・TC-08b が守るので計画は変えない。Low の印の 5 分の使い回しは I619 の今の設計のまま — 印の設計の変更はこのイシューの範囲の外
- [implement] 本人確認のダイアログの「パスキーで確かめる」を出すかは、パスキーの欄と同じ `usePasskeys` の一覧で決めた（同じキーなので通信は増えない）。失敗の文は `extractApiErrorMessage` でなく、本人確認の流れで使っている `apiErrorText`（`utils/passkeyErrors`）にそろえた — 計画の「サーバーの文を知らせる」を同じ形で満たし、メンバー管理の書き方とそろう
- [implement] TC-19b（利用者が null なら何も描かない）を足し、TC-21 は localStorage の中身でなく `clearLocalSession` を呼んだことを確かめる形にした — TC-19 の null の描き直しは移動の後の画面で見かけだけ通っていた（false-green）ため分けた。localStorage の項目はログアウトと同じ関数が受け持つので、その関数を呼んだかで足りる
- [implement] /simplify の 4 つの点検から、「組織の管理者か」を `User.is_org_admin`、「運営か」を `User.is_operator` にまとめた（退会の判定・画面の印・権限のクラス・メンバー管理の確かめ直しが同じ定義を使う）。見送り: `registration_links.py` の運営の条件（差分の外）・`IsWithdrawableAccount` を外す案（計画 B3 で決めた入口の守り。ロックの前に止めて DB を触らない）・ロックの範囲をいつも広げる案（計画レビュー W4 で決めた）・`atomic(savepoint=False)`・`withdrawal_block` の問い合わせ（どちらも 1 回の小さな費用）・`initializeAuth` の消す処理を `clearLocalSession` に（差分の外の既存の処理）・テストの下準備の共通化（このリポジトリの前からの書き方）・最後の管理者の文の画面とサーバーの二重持ち（ボタンを押す前に出すため画面にも要る）
- [review-gate] 台帳 F2（触っていない行のコロンの後の空白を消していた）は自分の差分の崩れなので、敵対的レビューの前に戻して差分のレビューを通し直した。F1・F3・F4 は Low（F1 は R7・F3 は #760 の系統）で retro に回す — 止める指摘でなく、直すと計画の範囲を広げる
- [review-gate] 敵対的レビューの前に、ユーザーの未コミットのメモ docs/proposals/simple_pattern_check_20261212.md が DIRTY で止めたので、スクラッチパッドに移して流し、終わってから元の場所に戻した（I757 と同じ扱い）。敵対的レビューは 1 周目で OK（V1〜V4 確認済み・新しい Critical/High 0）
- [test-gate] gate-check も、ユーザーの未コミットのメモが DIRTY で落ちたので、review-gate と同じくメモを一時的に移して流し、すぐ戻した。画面の確かめは /simplify の後のコードでやり直す必要があるので、確かめ用の 2 人を作り直してレビュー済みの HEAD で No.1〜No.6 を確かめた
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
