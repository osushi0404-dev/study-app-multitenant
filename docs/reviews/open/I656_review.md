# I656 レビュー: 計画書の「後に回す項目」を決まった表にし、check-plan-followups.sh の確かめをその表だけにする

## 変更概要
- 計画書の 9 に「### 後に回す項目」の決まった表を置き、`check-plan-followups.sh` はその表の行き先が `#数字` かだけを確かめる形に作り直した（語で拾う処理・`起票しない` の印・番号の除外・囲みの処理を外した）
- 表の外で後に回した項目は計画レビュー役が見る（P1 に観点を足した）

## 変更点
- `scripts/claude/check-plan-followups.sh`（作り直し）・`scripts/claude/tests/test_i639_plan_followups.sh`（作り直し・場面 16・FG 7）
- `docs/plans/templates/plan_template.md`（9 に表）・`docs/runbooks/plan-writing-rules.md`（9) に決まり）・`.claude/skills/retro/SKILL.md`（4-1）・`.claude/agents/plan-reviewer.md`（P1 の観点・I547 F7 の節名 2 か所）
- 一覧: I639 の F1〜F3・I547 の F7 を消した

## 影響範囲
- Backend/Frontend/DB: なし
- Config/Infra: ハーネスのスクリプト・テスト・retro のスキル・計画レビュー役・ひな形・手順書・一覧

## テスト結果
- 自動: CI 全緑（Harness Tests に test_i639_plan_followups.sh〔場面 16・FG 7〕を含む）。決定論ゲートは code-review（20261130_1641・20261130_1722）で OK
- 手動: No.1〜5（Claude）すべて OK（念のための決まりを外した後にもう一度流した）。人の手動テストは無い

## 計画との差分
- あり（計画変更記録）: close の後に念のための決まり 3 つ（列の数・見出しの行の無い表・文字としての縦棒）を外した（ユーザーの確認）。区切りの行は `-` を含む行だけにした（空の行が区切り扱いで飛ばされていた）。FG-SEPR を足した

## ロールバック
- この PR のコミットを revert する。GitHub のデータ・DB は変えない

## 振り返り

### I656 振り返り（かんたんなまとめ）

#### 良かった点
- ひな形をそのまま計画書として流すテストを入れた（理由: 実装の途中で、ひな形の空の行が表の区切りと見分けられずに黙って飛ばされる穴を、このテストがその場で見つけた）
- 語で文章から拾う方式をやめて、決まった表だけを見る形にし、補いの決まり 4 つを丸ごと外せた（理由: 決まりを足すのではなく刈る方向で、誤検出の手間も見逃しも同時に無くなった）
- I547 で直したレビュー役で初めて流れを最後まで通し、引き継いだ確かめ 2 点がどちらも OK だった（理由: 計画レビューが高リスクの一覧を実際に読んで判定していた）

#### 今回の問題への直接の対処
- 表の区切りの行の見分け方が緩く、空の行まで区切りとして飛ばしていた。区切りの行を「- を含む行」に絞り、壊すと落ちることを確かめるテストも足した（実装の段階で直した）

#### 同じ問題を次回から防ぐ改善
- 新しく足すものはありません。今回見つかった小さな問題は、どれもその段階の確かめ（テスト・計画レビュー）でその場で捕まり、手戻りが無かったためです

### I656 振り返り

#### 良かった点
- T18（ひな形をそのまま計画書にして流す）が、ひな形とスクリプトのずれと区切りの行の判定の穴を implement で捕まえた
- 語で拾う方式の補いの決まり（印・番号の除外・自分の番号・囲み）を全部外し、表の 1 つの仕組みにした
- I547 の事後の確かめ 2 点がどちらも OK

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 予期しない問題 | 区切りの行の正規表現 `[-:| ]+` が `-` を含まない空の行にも当たった | `-` を 1 つ以上含む行だけを区切りにした。FG-SEPR を足した（implement・計画変更記録） |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| （なし） | | | | |

#### 見送り（手順 2.7 の 4 問）
- 区切りの行の穴: implement の T18 がその場で捕まえ、手戻りは無い（問 2）
- 手動テストの grep を表の中に `\|` で書いて false-green になりうる形: 計画レビューが Warning で捕まえ、計画の時点で直した（問 2）
- イシューの「制約」の高リスクの見込みが I593 の前の決まりのままだった: 計画の調査で review-rules.md と照らして直し、計画レビューも No と判定した（問 2）
- 受け入れ条件の確かめ（`起票しない` が 0 件）が別の決まりの文（workflow.md:89）にも当たる形だった: 計画の調査で印の形に絞った（問 2）
- サンドボックスの中から `.claude/skills/`・`.claude/agents/` を書けない・作業ツリーの隔離が `git` を含む複雑な形のコマンドを止めた: 手順書（danger-ops.md）に書かれた既知の決まりで、Edit ツールと単体の形で済んだ。実害は数回の打ち直しだけ（問 1）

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
- [retro] 台帳の残り: F1・F2 → docs/reviews/backlog/I656.md（どちらも Low・再現なし。後続イシューに回す行は 0 件）
- [retro] 計画の後に回した項目 0 件（check-plan-followups.sh I656 が新しい表の方式で exit 0。表は「なし」の 1 行）
- [retro] I547 の事後の確かめ（#656 のコメント）: (1) 流れが止まらずに通ったか → OK（plan-review・code-review とも判定の行が読め、レビュー役の出力の形の崩れで止まらなかった）。(2) 計画レビューの高リスク判定が一覧を読んでいたか → OK（計画レビューの記録 20261130_1634 の「該当条件」が review-rules.md の (b) の 2 つの一覧と「Yes にしない」の条件を挙げた）。起票なし
- [retro] 改善案 5 件はすべて見送り（理由は「## 振り返り」の見送りの節）— どれも流れの中でその場で捕まり、手戻りが無かった
- [close] develop への追従は不要（BLOCKED＝承認待ち）・gate-check OK。記録を closed へ移し、PR #660 の説明を書き換えた
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
- [close の後] マージ依頼の後、ユーザーに「自分で決めたルールで今の目的に不要なものは」と問われて点検し、念のための決まり 3 つ（列の数・見出しの行の無い表・文字としての縦棒）を外すことにした（ユーザーは「BP でベストに」と任せた）。マージ前なのでこの PR で直す。受け入れ条件を変えるので、記録を open へ戻して計画レビューから通り直す
STAGE_DONE: close NEXT: plan-review
- [plan-review] 2 回目の計画レビュー OK（20261130_1720・指摘は参考 4 件だけ・高リスク No）
STAGE_DONE: plan-review NEXT: implement
- [implement] 念のための決まり 3 つを外した（スクリプトの分岐 3 つ・テストの場面 3 つ・FG-COLS）。FG-HEAD は「最初の行を飛ばす」壊し方に変えた。手元で 16 場面・FG 7 つすべて PASS
STAGE_DONE: implement NEXT: review-gate
- [review-gate] 2 回目の code-review（20261130_1722）FINAL_VERDICT: OK・NOT_REQUIRED・CI 全緑。新しい指摘 F3（案内の文に「なし」の書き方が出ない）は Low・再現なし — retro で一覧へ
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] 2 回目: gate-check OK・手動 No.1〜5 をもう一度流して全部 OK
STAGE_DONE: test-gate NEXT: retro
