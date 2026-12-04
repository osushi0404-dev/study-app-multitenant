# I502 レビュー: 画面のトークン更新を直す

## 変更概要
- （実装後に書く）

## 変更点
- （実装後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: Frontend だけ（計画書 3）

## テスト結果
- 自動（手元・implement）: 関係する Jest 7 ファイル 40 件が通る（`services/__tests__`・`utils/__tests__/redirect`・`pages/__tests__/Login`・`contexts/__tests__`）。全体は CI
- Red（直す前のコード）: TC-08・TC-10・TC-12・TC-15 が落ち、`redirect.test.ts`・`api.refresh.test.ts` は直した後にしか無い名前を読むので読み込みで止まった。延長の振る舞いの失敗は下の FG と手動 No.0 で確かめた
- 失敗の注入（FG・計画 §6）: 直したコードを 1 か所ずつ壊して、対応するテストが落ちることを確かめた（すべて元に戻した）
  - TC-01: `TOKEN_REFRESH_URL` を `/api/auth/token/refresh/` に戻す → I502 TC-01 が落ちた
  - TC-02: 新しい refresh の保存を消す → I502 TC-02 が落ちた
  - TC-03: `refreshAccessTokenOnce` を通さず毎回延長する → I502 TC-03 が落ちた
  - TC-04: 延長の通信の `_retry` を外す → I502 TC-04 が落ちた
  - TC-05: 別タブの確かめを外す → I502 TC-05 が落ちた
  - TC-06: 延長の失敗の記録を `error` に戻す → I502 TC-06 が落ちた
  - TC-08: 手元のトークンを消さないようにする → I502 TC-08 が落ちた
  - TC-15: ログアウトの `_retry`・`skipAuthHeader` を外す → I502 TC-15 が落ちた
  - TC-09: origin の比べを外す → I502 TC-09（`/\t/evil.example`）が落ちた
  - TC-10: `reason` を見ない → I502 TC-10 が落ちた
  - TC-11: `next` を `safeNextPath` に通さない → I502 TC-11 の 3 件が落ちた
  - TC-12: `state.from` の `search` を捨てる → I502 TC-12 が落ちた
  - TC-09（敵対的レビューの後に追加）: 畳んだ後の `//` の確かめを外す → `/.//evil.example`・`/./\\evil.example`・`/a/..//evil.example` の 3 件が落ちた
  - TC-16（敵対的レビューの後に追加）: 元の要求の `_retry = true` を外す → 延長とやり直しが止まらずに繰り返され、Jest がメモリ切れ（`JavaScript heap out of memory`）で落ちた
  - TC-13・TC-14（E2E）: 直す前の画面で同じ操作をして、`/api/auth/token/refresh/` が 404 → `/login`（クエリなし）に移ることを手動 No.0 で確かめた。直した後は CI の E2E で通ることを確かめる
- 手動: `docs/tests/open/I502_manual_test.md`（No.0〜No.5 は implement の画面の確認で実施。test-gate でレビュー済みの 387b8220 で No.1〜No.5 を確かめ直し、すべて OK。`/.//evil.example` も `/dashboard` になった）
- test-gate: `gate-check.sh I502` OK（2026-12-04 17:07）。自動テストは CI（review-gate で成功を確認）。auto_test に test-gate で流す決定論ゲートは無い

## 計画との差分
- イシューとの差: 受け入れ条件に「失敗の記録にトークン・パスワードを出さない」を足し、`ErrorToast.tsx` の `console.log` 削除と `Login.tsx` の `console.error` の変更を含めた。イシューの範囲を超えるが、規約 §11 の是正（計画レビューの Warning P1）

## ロールバック
- PR を revert する（画面だけ・DB の変更なし）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 戻り先は読み込み直しの道筋のクエリ `?reason=session_expired&next=` で渡す — 読み込み直しをまたぐのでルーターの状態は使えない。読み込み直しは前の利用者の取得の控えを捨てるために残す
- [plan] 失敗の記録からトークン・パスワードを外す範囲を、本イシューで触るファイルの失敗の記録と `ErrorToast.showErrorToast` の `console.log` まで広げた — 調べたら axios のエラーを丸ごと出していて refresh トークン・パスワードが出ていた（規約 §11）
- [plan] テストは Jest＋axios-mock-adapter — 規約 §16 で Vitest・MSW への移行は #551・#511 が受け持つ

- [plan-review] Warning 3 件（P1・P4・P7）は計画書・テスト文書・レビュー文書に反映し、方式・範囲・受け入れ条件を変えないので再レビューしない — 計画書の書き方の「Warning・Info は直せるものは直す」

- [plan-review] 誤って `git add docs/` で他イシューの未コミットのファイル 22 件をコミットに入れたので、push の前に `git rm --cached` と amend で外した（手元のファイルは残した） — 他の作業の未コミットのファイルをこのブランチに入れない
- [design-security-review] 期限切れのアクセストークンでのログアウトの穴（S1）を計画に入れ、受け入れ条件を 1 つ足したので、計画レビューを通り直してからこの段階を締める — workflow.md「ゲート」（受け入れ条件を変えたら plan-review を通り直す）

- [plan-review] TC-13 の直す前の失敗は、手元で E2E が流せないときは手動 No.0（同じ操作）を根拠にし、CI の E2E は直した後の通る記録（run の URL）をテスト結果に残す — 計画レビュー（2 回目）の Warning P4

- [implement] 手動 No.2 の戻り先の画面を `/quiz?subject=1` から `/settings?i502=1` に替えて確かめた — 一般の利用者の科目 1 は問題が 0 問で、ログインの後に `/quiz?subject=1` に移った後（`POST /api/quiz/` 201）、クイズ画面の今の決まりでダッシュボードへ戻るため。戻り先の振る舞いはクエリ付きの設定画面で確かめられる
- [implement] 開発の通信の記録（`.env.development` で有効）で `/auth/` の通信の中身を出さないようにした（計画変更記録に記載） — 延長を共通のインスタンスに移すと、延長の refresh と新しいトークンがこの記録に出ると画面の確認で分かったため
- [implement] /simplify の指摘のうち、2 つの印を 1 つの定数にまとめる・使われなくなった `getRefreshToken` を消す・`LOGIN_PATH` を使う・`TokenRefreshRequest` を使う、を入れた。見送ったもの: 印を 1 つの名前に作り替えてログイン・登録の窓口にも広げる案／AuthContext が ApiClient の知らせを受ける作りに替える案／`ProtectedRoute` も `?next=` にする案（どれも計画の外の作り替えで、計画で決めた範囲を超える）・テストの文言を定数から読む案（テストは利用者に見える文言そのものを確かめる）

- [review-gate] 敵対的レビュー 1 周目は OK だったが、変えた行の Medium 2 件（`safeNextPath` が畳んだ後の `//` を通す・元の要求の `_retry` を確かめるテストが無い）を直し、基本レビューと 2 周目で確かめる — review-gate の「アプリ本体のイシューに関係する Medium は上限が残っていれば直す」（2 周のうち 1 周を使用）。Low 3 件（AuthContext.logout と要求インターセプタの `console.error` に error を丸ごと出す箇所・TC-04 の落ち方の記録）は retro に回す

- [review-gate] 敵対的レビュー 2 周目（1707）は OK・指摘は Low 4 件（TC-11 の結合で見る戻り先が 3 値だけ・TC-16 と TC-04 の落ち方がメモリ切れ／タイムアウト・`Register.tsx` が登録の失敗で error と応答の中身を丸ごと出す）。どれも次の周の理由にせず retro に回す — review-gate の決まり（Low は次の周に進む理由にしない）。2 周を使い切ったので、この後にコードを変えるときは止めて聞く

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
