# I784 手動テスト: 溜まった Dependabot の PR を仕分けて、気づける仕組みを入れる

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| TC-M1 | #628 に `@dependabot rebase`、#405 に `@dependabot recreate` をコメントし、最大 10 分待って `gh pr view <番号> --json commits,comments` を見る | どちらも、Dependabot の返事のコメントが付くか、ブランチの最後のコミットの日時がコメントの後になる。どちらも無ければ「受け付けない」と記録し、`gh pr update-branch 628` で develop を取り込み、最後のコミットが新しくなることを見る | Claude |  | 実装ステップ 1。結果で手順書の書き方を決める |
| TC-M2 | `gh pr list --author app/dependabot --state open` と仕分けの表（`docs/reviews/open/I784_review.md`「## 仕分けの表」）を突き合わせる | 表の行の PR の数が 24。I784 の始めに開いていた 24 本のうち、開いたまま残るのはマージ依頼の行の PR だけ。イシュー・閉じの行の PR は `gh pr view <番号> --json state` が `CLOSED` | Claude |  |  |
| TC-M3 | 閉じた PR ごとに `gh pr view <番号> --json comments` を見る。起票したイシューごとに `gh issue view <番号>` を見る | 閉じた PR すべてに、行き先のイシューの番号（`#<番号>`）か閉じる理由が書かれたコメントがある。各イシューの本文に、対応する PR の番号がすべて書かれている | Claude |  |  |
| TC-M4 | 新しいセッションを起こす: `bash scripts/claude/test-session.sh "セッション開始時の文脈にある「開いている Dependabot の PR」で始まる行を、そのまま 1 行だけ出力してください"`。直後に `gh pr list --author app/dependabot --state open --json number --jq length` を流す | 1 つめの出力が `開いている Dependabot の PR: N 本（#…）→ …` の行で、N が 2 つめの出力の数と同じ。番号の並びが `gh pr list` の番号と同じ集合。題名の文が出ていない | Claude |  | 実施環境: claude -p の判定（作業の始めのフックはサンドボックスの外で動くので、フックそのものを Bash で流すと gh の鍵が読めず確かめにならない） |

結論: OK / NG
