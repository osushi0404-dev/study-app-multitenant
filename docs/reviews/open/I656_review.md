# I656 レビュー: 計画書の「後に回す項目」を決まった表にし、check-plan-followups.sh の確かめをその表だけにする

## 変更概要
- 計画書の 9 に「### 後に回す項目」の決まった表を置き、`check-plan-followups.sh` はその表の行き先が `#数字` かだけを確かめる形に作り直した（語で拾う処理・`起票しない` の印・番号の除外・囲みの処理を外した）
- 表の外で後に回した項目は計画レビュー役が見る（P1 に観点を足した）

## 変更点
- `scripts/claude/check-plan-followups.sh`（作り直し）・`scripts/claude/tests/test_i639_plan_followups.sh`（作り直し・場面 18・FG 8）
- `docs/plans/templates/plan_template.md`（9 に表）・`docs/runbooks/plan-writing-rules.md`（9) に決まり）・`.claude/skills/retro/SKILL.md`（4-1）・`.claude/agents/plan-reviewer.md`（P1 の観点・I547 F7 の節名 2 か所）
- 一覧: I639 の F1〜F3・I547 の F7 を消した

## 影響範囲
- Backend/Frontend/DB: なし
- Config/Infra: ハーネスのスクリプト・テスト・retro のスキル・計画レビュー役・ひな形・手順書・一覧

## テスト結果
- 自動: CI 全緑（Harness Tests に test_i639_plan_followups.sh〔場面 18・FG 8〕を含む）。決定論ゲートは code-review（20261130_1641）で OK
- 手動: No.1〜5（Claude）すべて OK。人の手動テストは無い

## 計画との差分
- あり（計画変更記録）: 区切りの行は `-` を含む行だけにした（空の行が区切り扱いで飛ばされていた）。FG-SEPR を足した

## ロールバック
- この PR のコミットを revert する。GitHub のデータ・DB は変えない

## 自律判断の記録
- [plan] 高リスク: No と見込んだ — 変えるファイルが `docs/runbooks/review-rules.md` の (b) の一覧に無く、`.claude/agents/` は「Yes にしない」に当たる（イシューの「制約」の見込みは I593 の前の決まり）。判定は計画レビュー役
- [plan] 受け入れ条件の「`起票しない` が 0 件」の確かめを印の形 `起票しない:` で数える — `docs/runbooks/workflow.md:89` の「起票しない。」は別の決まりで残すため
- [plan] plan-issue のスキルには文を足さない・issue-flow.md は変えない・決まりの正を plan-writing-rules.md の 9 に置く — 写しを増やさない（計画書の 9）
- [plan] 一覧 I547 F7 を同梱・I209 F1 と `FILE=-` の行は残す — 計画書の 9
- [plan-review] 計画レビュー OK（高リスク: No・該当条件に (b) の一覧と「Yes にしない」を挙げていた）。Warning 3 件は直した（手動 No.1〜3 の形・コメントの語・plan-reviewer.md の 2 か所目）— 方式・範囲・受け入れ条件を変えないので再レビューしない
- [implement] 区切りの行は `-` を含む行だけにした（計画変更記録）— `[-:| ]+` だと空の行が区切り扱いで飛ばされ、ひな形の空の行で止まらなかった
- [implement] shellcheck は手元に無いので pre-commit と CI に任せた — 手元のホストに入っていない
- [implement] /simplify の点検 4 つ（再利用・簡潔さ・効率・高さ）: 採ったのは 3 件（テストの引数の既定値を `${3-I777}`・場面を `t{1..18}`・retro の 4-1 とスクリプトの案内の表の書き方を手順書への参照にした）。見送りは 1 件（`!head++` で見出しの判定をまとめる案。読みにくくなるため）。再利用・効率は「なし」
- [review-gate] code-review（20261130_1641）FINAL_VERDICT: OK・敵対的レビュー不要（NOT_REQUIRED）・CI 全緑。台帳の F1・F2 は Low・再現なしで止めない — retro が振り分ける
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
