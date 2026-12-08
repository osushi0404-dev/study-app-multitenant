# I666 レビュー: /signup の登録の流れ（シンプルな形）

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動:
- 手動:

## 計画との差分
- なし / あり（理由）

## ロールバック
-

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] ひとりで使う人の入れ先の組織はデータマイグレーションで用意し、登録の入力は challenge の行に持つ — 新しい表は第 3 段のメールの確認で作る。入力の差し替えを防ぐ
- [plan] `User.email` の一意は変えず、重複は「このメールアドレスは使えません」で止める — 重なりを許す変更は #622（メールアドレスで利用者を引く今の処理が壊れうる）
- [plan] 登録後の行き先はどちらもダッシュボード・画面の文言は設計書 4.2 に合わせる — ユーザーの指示「BP・UI/UX でベストなやり方」に基づく
- [plan-review] 計画レビュー（20261208_1000・HIGHRISK）の Warning 3 件は、方式・範囲を変えない追記なので計画変更記録に書き、再レビューはしない — plan-review のスキルの決まり
- [design-security-review] Blocker・High は 0 件。手動テスト No3 に組織名の文字の出力の確かめを足した — 攻撃シナリオ 9 は React の既定の守りで、決定論テストにしない（計画書の決まり）ので画面で見る

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
