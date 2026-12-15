# I766 レビュー: 見張りの確認を「壊すもの・危ないもの以外は通す」で見直す（コンテナの中の確認を語から操作に）

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config: Config/Infra（見張り・見張りのテスト・手順書）

## テスト結果
- 自動:
- 手動:

## 計画との差分
-

## ロールバック
- このブランチのコミットを revert する（計画書 7）

## 自律判断の記録
- [plan] `git push -u` の後の上流の設定が `.git/config` のロック（`config.lock` が残っている・別のワークツリーの作業の残りとみられる）で失敗した。ロックのファイルは消さず（ファイルの削除は承認制）、以後の push は `git push origin feature/I766-guard-container-ask-narrowing` のようにブランチを書いて流す — ブランチは GitHub に作られ、Draft PR #775 も作れたので作業に差し支えない
- [plan] GitHub のコメント 1 の 1（I762 のマージ後の実測）は計画の調査で行った: `grep -rn SECRET_KEY .` は終了コード 0。`gh auth token` の実機の確かめは自動モードの確認役が止めた（承認なしで通ると鍵が出る）ため、ブランチの見張りを直接呼ぶ TC-04 で確認のままであることを固定する — 見張りの判定はこのイシューで変えない形で、鍵を出す操作を流さずに確かめられる
- [plan] 試作（スクラッチパッドの写しの見張りとリポジトリの写し 2 つ）で、計画の形を先に確かめた — 見張りの変更は止めすぎ・外しすぎのどちらも取り返しが重いので、計画の前に既存のテスト 22 本と過去の作業コマンドで差を全部洗い出した（計画書の調査結果 5）
- [plan] 控え: `backup_I766_before_20261215_145053.sql`（close で消す）

- [plan-review] 1 回目の Warning 3 件（.env の上書き・TC-04g/h の経路・手動テスト No.2 の false-green）を直し、AC2 の範囲が広がるので計画レビューをやり直した。2 回目の Warning 3 件（2b の失敗の注入・パスの正規化・手動テスト No.1）は確かめの追加と書き方の明記だけなので、直して計画変更記録に書き、やり直さない — plan-review のスキルの決まり（方式・範囲・受け入れ条件を変えない直しは再レビューしない）
- [plan-review] 安全装置（見張り）の変更なので、design-security-review の後、実装の前にユーザーの承認を取る — CLAUDE.md・workflow.md「止めて聞く条件」2・イシューの制約
- [design-security-review] Blocker 0 件・High 0 件。Medium は計画の必須防御条件（4-1・4-2 と TC）で覆うか、設計確認メモで受け入れ済み（R2〜R4）— 計画の変更は要らない
- [design-security-review] 安全装置の変更の承認: 2026-12-15 にユーザーが「BP の観点、開発効率の観点でベストなやり方で進めて」と回答し、計画（plan_I766.md）での実装を承認した

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
