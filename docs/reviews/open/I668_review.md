# I668 レビュー: 今の /register と共通の招待リンク /register/<slug> の撤去・開発用のデータの作り直し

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
- [plan] 以前の `/register` のひとりの利用者は、科目だけでなくアカウントと組織ごと消す — 開発の DB の 21 人とも過去のテストのアカウントで、役割が admin のまま残ると管理のメニューが出る
- [plan] 以前の共通の招待リンクで作られたメールアドレス付きのメンバーも消す — 新しい仕組みのメンバーはメールアドレスを持たない。種のデータは作り直す
- [plan] 古い登録の画面だけが使う認証なしの API 3 つ（validate-slug・validate-field・公開の科目一覧）も撤去する — 未ログインで組織名・科目名・アドレスの有無を返す入口を残さない
- [plan] 中身の無い共有の組織はデータのマイグレーション 0029 で消し、0027 は書き換えない — 規約 §4。中身が無いので失うものが無い
- [plan] `e2e_solo` を `role='user'` にする — `/signup` のひとりの利用者と同じ形
- [plan-review] 消す範囲を広げる 3 点はユーザーが「BP の観点でベストなやり方で」と任せたので、計画どおりを採った — 古いテストのアカウントを残さない・控えと実行前の一覧の承認で守る・0029 は中身の無い行だけ
- [design-security-review] Blocker・High なし。片付けのコマンドは消す対象を引数で受け取らない（`--execute` だけ）ことを必須の条件にした — 組織をまたいで消す道具の入力を最小にするため

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
