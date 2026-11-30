# I656 手動テスト: 計画書の「後に回す項目」を決まった表にし、check-plan-followups.sh の確かめをその表だけにする

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `! grep -rq "起票しない:" .claude/skills .claude/agents docs/runbooks docs/plans/templates` を流す。続けて `grep -q "後に回す項目" <ファイル>` を `docs/plans/templates/plan_template.md`・`docs/runbooks/plan-writing-rules.md`・`.claude/skills/retro/SKILL.md` の 1 つずつに流す | どれも exit 0（印の説明が残っていない・3 ファイルすべてに新しい方式の文がある。AC8） | Claude | OK（2026-11-30 2 回目: 1 つ目 exit 0・3 ファイルとも exit 0） |  |
| 2 | `! grep -q -e DEFER_RE -e OPT_OUT -e NUM_RE -e own_re -e fence -e 別イシュー -e 後続 -e '列が 3 つ' -e '見出しの行が無い' scripts/claude/check-plan-followups.sh` を流す | exit 0（語で拾う処理・印・番号の除外・囲みの処理と、外した念のための決まり〔列の数・見出しの行の無い表〕が無い。コメントと案内にも「別イシュー」「後続」の語が無い・計画 4.3。AC6） | Claude | OK（exit 0） |  |
| 3 | `grep -q "後に回す項目の表" .claude/agents/plan-reviewer.md` を流す。続けて `! grep -q "同じファイルの (b)）" .claude/agents/plan-reviewer.md` と `! grep -q "参照する同じファイルの (b)" .claude/agents/plan-reviewer.md` を流す | どれも exit 0（P1 に観点がある。「同じファイルの (b)」とだけ書いた 2 か所〔読むべきファイルの 5・「## 高リスク判定」の節〕が節名つきに直っている。AC7・I547 F7） | Claude | OK（3 つとも exit 0） |  |
| 4 | `bash scripts/claude/check-plan-followups.sh I656`・`bash scripts/claude/check-plan-followups.sh I639` を 1 つずつ流す | I656 は exit 0・出力なし（この計画書の表は「なし」の 1 行。4.1 の字下げした例は読まれない）。I639 は exit 1 で `docs/plans/closed/plan_I639.md: 「### 後に回す項目」の表がありません` の 1 行だけ（散文の「別イシュー」「後続」の行は出ない） | Claude | OK（I656 は exit 0・出力なし。I639 は exit 1 で「表がありません」の 1 行だけ） |  |
| 5 | `docs/reviews/backlog/I639.md` と `docs/reviews/backlog/I547.md` を開く | I639.md に F1・F2・F3 の行が無く、F4・E1・E2 の行がある。I547.md に F7 の行が無い（AC10） | Claude | OK（I639.md は F4・E1・E2 だけ。I547.md に F7 が無い） |  |

結論: OK
