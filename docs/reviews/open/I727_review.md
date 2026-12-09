# I727 レビュー: CI のハーネスのテストを複数のジョブに分けて同時に流し、待ち時間を短くする

## 変更概要
- CI の Harness Tests（約 15 分）を、重みで分けた 4 つのジョブ（`Harness Tests 1/4`〜`4/4`）で同時に流し、結果を必須の check `Harness Tests` にまとめる

## 変更点
- `.github/workflows/ci.yml`: Harness Tests を `harness-tests-1`〜`4`（Harness Tests 1/4〜4/4・steps はアンカーで共有・組は env の HARNESS_SHARD）に分け、まとめのジョブ `harness-tests`（Harness Tests・needs 全部・if: always()・全部 success のときだけ成功）を足した
- `scripts/claude/tests/run-all.sh`: `--shard K/N`（形と大小の検証・shard.py で組を選ぶ・空の組は exit 0）と、遅い 5 本の表示
- `scripts/claude/tests/shard.py`（新規）: 重み付きの LPT で組を決める。`shard-weights.txt`（新規）: 30 秒ほど以上の 9 本の重み
- `scripts/claude/tests/test_i727_harness_shard.sh`（新規）: TC-01〜TC-06 と FG
- `scripts/claude/tests/test_i204_tool_sync.sh`: C の節を組のジョブ全部を見る形に
- `scripts/claude/code-review.sh`（コメントだけ）・`docs/runbooks/branch-protection-setup.md`・`docs/runbooks/onboarding.md`

## 影響範囲
- Backend/Frontend/DB/Config: Config（`.github/workflows/ci.yml`）・ハーネスのテスト（`scripts/claude/tests/`）だけ。アプリのコードは変えない

## テスト結果
- 自動: CI（run 48254215915・48255863279）success。新しい test_i727_harness_shard.sh（29 項目・FG つき）と直した test_i204_tool_sync.sh を含む 72 本が 4 つの組で全部 PASS。決定論ゲートの py_compile・bash -n は exit 0
- 手動: 4 件とも Claude が実施して OK（組の 4 つが同時に動き合計 72 本・一番遅い組 4 分 51 秒 ≦ 6 分・CI 全体 約 15 分 → 約 7.6 分・Claude の CI 待ちは CI_WAIT: OK・runs-on は全部 ubuntu-latest）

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
- [implement] /simplify の指摘のうち、shard.py の重複の除き方と重みの引き方を 1 か所にまとめ、テストの同じプロセスで 2 回呼ぶだけの確かめ（何も見ていない）を消した — 振る舞いは変わらない
- [implement] /simplify の指摘のうち次は見送った: shard.py の K・N の確かめ（run-all.sh と二重だが、単独で呼ばれても壊れた指定で組を出さない守り）／2 つのテストの組のジョブを探す式の重複（片方だけ変えると落ちて気づける）／テストの run-all の呼び出しを同時に流す案（約 15 秒縮むが、並行の書き込みでテストが不安定になりうる。代わりに重みの一覧に載せて組の偏りを防いだ）／FG-03 の呼び出し（計画の TC にある）
- [implement] 新しいテストは手元で約 38 秒だったので、計画の 9 のとおり重みの一覧に足した
- [review-gate] 敵対的レビューの 1 周目は新しい Critical・High なし。V5（本物の CI の観測）だけが未実施で HIGH。V5 は CI でしか見えないので決定論の TC にできず、手動テスト 1〜4 を先に実施して実結果を記録し、V5 に実験のコマンドを書いて 2 周目に進めた — 記録の直しだけでコードは変えない
- [review-gate] 基本レビューと敵対的レビューの Low（CI 待ちの上限 1980 秒がまとめのジョブの分を含まない・まとめのジョブの step の continue-on-error を TC-05 が見ない）は止める指摘ではないので直さず、retro に回す

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
