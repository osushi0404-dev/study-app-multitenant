# I678 レビュー: 登録後の「はじめにすること」の案内と組織の情報の編集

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
- [plan] 対象の利用者の判定に既存の `can_manage_members`（I636）を使い、権限クラスは継承して断る文だけを変える — イシューの範囲（`invitable()` の組織の管理者）と同じで、画面と API が同じ判定を読む
- [plan] 組織の情報は `GET`・`PUT /api/organization/`（URL に ID を取らない）、はじめにすることは `GET /api/dashboard/getting-started/` — 他の組織を指す道を作らない・集計は dashboard のセレクタに置く
- [plan] フォームは yup・通知は `toast.success` — Zod は未導入（#552）・NotificationContext にトーストの入口が無い。規約との差は後に回す項目に書いた
- [plan] 画面の文言・配置の細部（済み／まだ・準備中・保存の通知・カードの位置）は Claude が決めた — grill-me でユーザーが「UI/UX 的に最適な形にしておいて」と任せた
- [plan] 一覧（backlog）の I223 B1〜B4・I224 F9 は残す — ハーネスの行で、このイシューと関係しない
- [plan-review] 計画レビューの Warning 2 件（TC-04・TC-09 の 403 の根拠／TC-13 の取得の失敗）を直した。Info は対応不要（dashboard が accounts の権限クラスを読むのは既存の形と同じ）— 方式・範囲・受け入れ条件は変えないので再レビューしない
- [design-security-review] Blocker・High なし。Medium 3 件（権限クラスの書き忘れ・IDOR・一括代入）は計画の必須の防御と TC で覆う。Low の組織名の制御文字は登録と同じ確かめにそろえて後に回し、XSS は手動 No.9 で画面を見る — 今は組織名をメールに使わず、React の既定で文字として出るため

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
