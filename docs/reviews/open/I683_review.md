# I683 レビュー: 画面の Node.js を 26 に上げ、React Router を 7 に上げて本番の high の脆弱性を消す

## 変更概要
- 画面の Node.js を 18 から 26 に（CI・定期の監査・Docker）、`react-router-dom` を 6 から 7.18.7 に上げ、本番の画面に入る React Router の high の脆弱性を消す。Jest 27 が 7 系を読めるようにする設定を足し、規約 §16 と #551・#562 の範囲を直す

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config: Frontend（依存・Jest の設定）・Config（CI・Docker）・文書（規約 §16）

## テスト結果
- 自動:
- 手動:

## 計画との差分
- なし

## ロールバック
- PR を revert する（DB・データの変更は無い）。#551・#562 の本文は GitHub の編集の履歴から戻す

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] Node.js は 26 にする（24 に下げない）— Node.js 26 の Docker の中で型チェック・Jest・組み立て・ESLint・API の型の道具が通った（計画書の調査結果 2）
- [plan] Jest のつなぎ（`moduleNameMapper`・`TextEncoder`）で 7 系を読ませる — Jest を上げる案・`react-router` の import に変える案は #551・#562 の範囲と重なる。つなぎは #551 で消える
- [plan] ワークフローの `node-version` の書き換えは、イシューの実装対象（ユーザーが選んだ範囲）として止めずに進める — 値だけに限り、権限・secrets・トリガーは変えない（計画書 V1）
- [plan] 新しい自動テストは足さない — 振る舞いを変えない版上げで、壊れたら既存の Jest・E2E が CI で落とす
- [plan-review] 1 回目の Blocker 2 件（TC-03 の合否の向き・後に回す項目の表の漏れ）を直してやり直し、2 回目で完了（高リスク: Yes・`.github/*` の変更）。2 回目の Warning 2 件はテスト文書だけ直し、やり直さない — 方式・範囲・受け入れ条件を変えないため
- [design-security-review] Blocker・High なし（Low 4 件・シナリオ Low 4 件）。新しい自動テストは足さず、V1〜V4 と手動 No.1・No.4 で確かめる — 画面の動き・認証・API を変えない版上げで、守りの要は版（V3）と差分の範囲（V1・V4）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
