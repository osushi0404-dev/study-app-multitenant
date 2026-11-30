# I656 レビュー: 計画書の「後に回す項目」を決まった表にし、check-plan-followups.sh の確かめをその表だけにする

## 変更概要
- （implement の後に書く）

## 変更点
- （implement の後に書く）

## 影響範囲
- Backend/Frontend/DB: なし
- Config/Infra: ハーネスのスクリプト・テスト・retro のスキル・計画レビュー役・ひな形・手順書・一覧

## テスト結果
- （test-gate の後に書く）

## 計画との差分
- （implement の後に書く）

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
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
