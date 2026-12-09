# I727 レビュー: CI のハーネスのテストを複数のジョブに分けて同時に流し、待ち時間を短くする

## 変更概要
- CI の Harness Tests（約 15 分）を、重みで分けた 4 つのジョブ（`Harness Tests 1/4`〜`4/4`）で同時に流し、結果を必須の check `Harness Tests` にまとめる

## 変更点
- （実装後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: Config（`.github/workflows/ci.yml`）・ハーネスのテスト（`scripts/claude/tests/`）だけ。アプリのコードは変えない

## テスト結果
- 自動:
- 手動:

## 計画との差分
- なし

## ロールバック
- この PR のコミットを revert する（ブランチ保護の設定は変えていない）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] matrix でなく名前を書いた 4 つのジョブ＋YAML のアンカーにした — matrix は Claude の CI 待ち（`expected_ci_jobs`）の名前の照合を壊し、直しても審査は BASE の写しで動くのでこの PR に効かない（計画の調査結果 5）
- [plan] 組の数を 4・分け方を重み付きの LPT にした — 実測の試算で 4 組とも約 3.7 分。ファイル名の順の分け方は 5.6 分に偏る（計画の調査結果 4）
- [plan-review] 計画レビューの Warning 3 件（R5 の根拠・ci_mut の書き方・TC-07 と新しいテストの重み）は計画書への追記で直し、再レビューはしない — 方式・範囲・受け入れ条件を変えないため
- [design-security-review] Blocker・High は無し。Low 5 件（権限・secrets を足さない・式は env で渡す・`--shard` の検証・まとめの判定）は計画の必須条件として「## セキュリティレビュー結果」に書いた — どれも計画の 4-3・4-4・R1 と既存の test_i182 で覆える

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
