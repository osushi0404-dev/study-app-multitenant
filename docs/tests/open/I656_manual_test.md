# I656 手動テスト: 計画書の「後に回す項目」を決まった表にし、check-plan-followups.sh の確かめをその表だけにする

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `grep -rn "起票しない:" .claude/skills .claude/agents docs/runbooks docs/plans/templates` を流す。続けて `grep -n "後に回す項目" docs/plans/templates/plan_template.md docs/runbooks/plan-writing-rules.md .claude/skills/retro/SKILL.md` を流す | 1 つ目は出力なし・exit 1（印の説明が残っていない）。2 つ目は 3 ファイルすべてに 1 行以上ある（AC8） | Claude |  |  |
| 2 | `grep -nE "DEFER_RE\|OPT_OUT\|NUM_RE\|own_re\|fence\|別イシュー\|後続" scripts/claude/check-plan-followups.sh` を流す | 出力なし・exit 1（語で拾う処理・印・番号の除外・囲みの処理が無い。AC6） | Claude |  |  |
| 3 | `grep -n "後に回す項目の表" .claude/agents/plan-reviewer.md` と `grep -n "敵対的レビューステージ" .claude/agents/plan-reviewer.md` を流す | 1 つ目は P1 の節の中に 1 行（Blocker の文を含む）。2 つ目は「読むべきファイル」の 5 の行にある（AC7・I547 F7） | Claude |  |  |
| 4 | `bash scripts/claude/check-plan-followups.sh I656`・`bash scripts/claude/check-plan-followups.sh I639` を 1 つずつ流す | I656 は exit 0・出力なし（この計画書の表は「なし」の 1 行。4.1 の字下げした例は読まれない）。I639 は exit 1 で `docs/plans/closed/plan_I639.md: 「### 後に回す項目」の表がありません` の 1 行だけ（散文の「別イシュー」「後続」の行は出ない） | Claude |  |  |
| 5 | `docs/reviews/backlog/I639.md` と `docs/reviews/backlog/I547.md` を開く | I639.md に F1・F2・F3 の行が無く、F4・E1・E2 の行がある。I547.md に F7 の行が無い（AC10） | Claude |  |  |

結論: OK / NG
