# I678 レビュー: 登録後の「はじめにすること」の案内と組織の情報の編集

## 変更概要
- 招ける組織の管理者に、ダッシュボードの「はじめにすること」（科目を作る・問題を取り込む〔準備中〕・メンバーを招く。済みはデータから判定・全部済めば出さない）と、設定の「組織の情報」（組織名・種類・カテゴリーの編集）を足した

## 変更点
- 裏側: `GET/PUT /api/organization/`（呼んだ人の組織だけ・`IsOrgSettingsManager`）・`GET /api/dashboard/getting-started/`・選べるカテゴリーの決まりを `selectable_categories()` に 1 か所に・契約と型の作り直し・I446 の経路の表
- 画面: `GettingStartedCard`・`OrganizationInfoCard`・`refreshUser`・登録の画面と検証／400 の理由／カテゴリーの状態を共通に

## 影響範囲
- Backend/Frontend/DB/Config: Backend（accounts・dashboard・core）・Frontend（ダッシュボード・設定・登録）・E2E（signup.spec.ts）。DB の変更・マイグレーションなし

## テスト結果
- 自動: 手元で 裏側 1058 件・画面 290 件・E2E の登録（TC-24・TC-25）が OK（詳細は docs/tests/open/I678_auto_test.md）。最終は CI
- 手動: 10 項目すべて OK（Claude・Playwright MCP・コミット 4a98fa97。docs/tests/open/I678_manual_test.md・画像は .evidence/I678/）

## 計画との差分
- あり（計画書の計画変更記録の implement の行。スキーマの名前・応答の形の確かめ・読み直しの失敗の文・I446 の表・/simplify の整理。どれも方式・範囲・受け入れ条件は変えない）

## ロールバック
- PR を戻す（revert）だけ。DB の変更が無いので、データの戻しは要らない

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 対象の利用者の判定に既存の `can_manage_members`（I636）を使い、権限クラスは継承して断る文だけを変える — イシューの範囲（`invitable()` の組織の管理者）と同じで、画面と API が同じ判定を読む
- [plan] 組織の情報は `GET`・`PUT /api/organization/`（URL に ID を取らない）、はじめにすることは `GET /api/dashboard/getting-started/` — 他の組織を指す道を作らない・集計は dashboard のセレクタに置く
- [plan] フォームは yup・通知は `toast.success` — Zod は未導入（#552）・NotificationContext にトーストの入口が無い。規約との差は後に回す項目に書いた
- [plan] 画面の文言・配置の細部（済み／まだ・準備中・保存の通知・カードの位置）は Claude が決めた — grill-me でユーザーが「UI/UX 的に最適な形にしておいて」と任せた
- [plan] 一覧（backlog）の I223 B1〜B4・I224 F9 は残す — ハーネスの行で、このイシューと関係しない
- [plan-review] 計画レビューの Warning 2 件（TC-04・TC-09 の 403 の根拠／TC-13 の取得の失敗）を直した。Info は対応不要（dashboard が accounts の権限クラスを読むのは既存の形と同じ）— 方式・範囲・受け入れ条件は変えないので再レビューしない
- [design-security-review] Blocker・High なし。Medium 3 件（権限クラスの書き忘れ・IDOR・一括代入）は計画の必須の防御と TC で覆う。Low の組織名の制御文字は登録と同じ確かめにそろえて後に回し、XSS は手動 No.9 で画面を見る — 今は組織名をメールに使わず、React の既定で文字として出るため
- [implement] TC-02 のテストは保存の後に利用者を DB から読み直して確かめる — 先に読み込んだ利用者は古い組織を持ったままで、実装ではなくテストの組み方の誤りだった
- [implement] 画面確認は e2e_user_b（組織 B は問題が 0 件で「はじめにすること」が出る）で行い、保存を確かめた後に組織 B の名前と種類を元の値（`E2E Org B`・`personal`）に 1 件だけ戻した — 確かめ用のデータを他の確かめに影響させないため。組織 A は 3 つとも済みでカードが出ないことも見た
- [implement] `/simplify` の 4 つの点検の指摘のうち、重なりを共通にする・使わない引数を外す・保存の後の余分な取得をやめる・カテゴリーが空のときの問い合わせを省く・使わない設定の行を消す（APIView に）・コメントの位置を直す、を採った。見送り: 起動時の読み直しを `refreshUser` に寄せる（起動の処理は依存なしの useEffect で、hooks の lint に当たる）／はじめにすることの 3 つの問い合わせを 1 つにまとめる（管理者のダッシュボードを開くときだけの 3 回の存在確認で、読みやすさを優先）／PUT の応答でカテゴリーを 2 回確かめる（同じ 1 行の問い合わせ）／読む側で選べない値を空にするのを画面側へ移す（計画レビュー済みの API の形を変える）／カテゴリーの選択肢をログイン後の経路から読む（計画の後に回す項目に足した）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
- [review-gate] CI の Backend Tests が API の形の書き出しの古さで落ちた（commit の前の lint の直しで docstring を折り返し、説明文が変わった）。fix-loop に回す — CI の失敗は fix-loop が直す決まり
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] CI の失敗（openapi.yaml が古い）は案 A（スキーマと型を作り直す）で直した — 決まりの手順どおりで、lint の抑制を増やさない（診断レビュー PASS・docs/reviews/I678_fix_diagnosis_20261209_1726.md）
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] 2 回目: CI OK・コードレビュー OK（docs/reviews/I678_code_review_20261209_1728.md）・高リスクのため敵対的レビュー 1 周目 OK（docs/reviews/I678_adversarial_review_20261209_1741.md・未検証 0・Low 2 件は retro へ）
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] 手動テストは開発の DB に確かめ用の組織 2 つ（i678-verify-a・b）と管理者・メンバー（verify_i678a・verify_i678b・verify_i678a_member・パスワードで入れる）を作って行った。5 番の問題とメンバーは画面でなく DB に直接作った — 新しい組織が要り、問題の作成・メンバーの追加の画面（パスキーの本人確認つき）は I678 の範囲外で、見たいのはカードが消えることのため。確かめ用のデータは開発の DB にだけ残る（残しても他の確かめに影響しない）
STAGE_DONE: test-gate NEXT: retro
