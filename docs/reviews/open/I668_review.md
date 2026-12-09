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
- [implement] test_I539 は、撤去した API を叩くテスト（TC-01〜06・08〜10）を消し、TC-07・07b・11・13 を API を使わずに直接作る形にした — 撤去した経路を確かめる意味が無くなった。残る決まり（invitable・個人の利用者は科目を作れない・他の個人の組織が見えない）は残す
- [implement] test_I665 の TC-22 と test_I539 の TC-07 は、公開の科目一覧・登録の API の代わりに `Organization.objects.invitable()` を直接確かめる — 招待の引き当ては撤去し、残る用途はメンバー管理（can_manage_members）だけになったため
- [implement] /simplify の指摘のうち、T3 を `invitable()` で絞る案は見送った — `invitable()` は使われている組織だけに絞るので、使われていない組織のメンバーが片付けの対象から外れ、振る舞いが変わる
- [implement] /simplify の指摘のうち、種のデータのメンバーを `create_member` で作る案は見送った — 画面の申し込み向けの部品（パスワード無し・重複は画面向けの 400）で、種はパスワードと運営の印を付けるので手順が増える。メールアドレスが無いことは test_I636・test_I513 で固定した
- [implement] /simplify の指摘のうち、`UserRegistrationSerializer` の登録用の分岐の整理は見送った — 計画の「後に回す項目」で #677 に回したもの。`AdminUserViewSet.create` が context を渡さずに使っている点（I668 の前から）も #677 で扱う
- [implement] /simplify の指摘のうち、`invitable()` の名前の変更・0029 の関連モデルの自動の列挙・verify_data のメールアドレスを空にする処理の移動は見送った — 名前の変更は呼ぶ側の広い書き換えになる（コメントだけ直した）。0029 は過去のモデルで、並べた 4 つで漏れが無い。verify_data は起動のたびに決まった形にそろえる作りで、片付けを流さない DB でも形がそろう
- [review-gate] 基本のレビュー（Low 4 件）と敵対的レビュー（1 周・OK・Low 4 件）の軽い指摘は、OK の周の後に差分を足さないため直さずに retro に回す — 止める指摘が無く、直すと OK の周が無くなる

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
