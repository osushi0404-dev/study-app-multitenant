# I502 レビュー: 画面のトークン更新を直す

## 変更概要
- （実装後に書く）

## 変更点
- （実装後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: Frontend だけ（計画書 3）

## テスト結果
- 自動:
- 手動:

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

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
