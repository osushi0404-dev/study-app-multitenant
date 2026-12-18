# I805 レビュー: 守りの設定を記事の勧めに合わせる（許可・読み取り禁止・サンドボックス）

## 変更概要
-

## 変更点
-

## 影響範囲
-

## テスト結果
-

## 計画との差分
-

## ロールバック
-

## 自律判断の記録
- [plan] DB の控えを取った（`backup_I805_before_20261218_122053.sql`）— close で消す
- [plan] 計画の前のスパイク（レビュー前の設定ファイルを `test-session.sh` に渡す形）は、起動役の承認の対象でサンドボックスの中で動きログインできなかったので、未実証の 4 点を実装のステップ 1 のゲートにした — plan-writing-rules.md「外部/ハーネス挙動依存のスパイク実証」(2)
- [plan] 秘密のファイルは Read だけを禁止し Edit は禁止しない — close で控えを消す `rm` を止めないため
- [plan] ホームの鍵の Read の禁止をリポジトリの設定にも入れる — 貼る前から守られ、決定論テストで守れる

STAGE_DONE: plan NEXT: plan-review
- [plan-review] 1 回目の Blocker 2 件（deny と承認の区別・test-session が外で起動されない）は、deny の確かめを「無ければ中身が出る」形にし、Read・bypass・自動モードの確かめをユーザーの ! に替えて直した — 計画変更記録 1・2
- [plan-review] 2 回目は HIGHRISK（Blocker なし）。Warning（使う側の確かめ・TC-10/11 の直す前の比べ）は計画書 3 と自動テスト文書に足した。方式・範囲・受け入れ条件は変えないので再レビューしない。メモ Q6 との違いは close の PR の説明にも書く

STAGE_DONE: plan-review NEXT: design-security-review
- [design-security-review] Blocker なし（Medium 2・Low 4）。Medium の 2 件は禁止事項と手動テスト 4・9 の確かめ方で対処し、計画の範囲は変えない

STAGE_DONE: design-security-review NEXT: implement
- [implement] ステップ 1 のゲートで、控えの deny の形（/ 始まり→**/）と、控えを中の rm で消せないこと（R7）が分かったので、計画を直して計画レビューをやり直す — 計画変更記録 1〜3
- [plan-review] 3 回目は HIGHRISK（Blocker なし）。Warning（TC の表の整理・4-4 の古い説明）は直した。メモ Q6（Edit も禁止）と違う点は close の報告でユーザーに明示する

STAGE_DONE: plan-review NEXT: design-security-review
- [design-security-review] 2 回目（範囲に db-backup.sh --remove を足した後）: Blocker なし。--remove の削除の範囲を Medium の必須防御条件として足した

STAGE_DONE: design-security-review NEXT: implement
