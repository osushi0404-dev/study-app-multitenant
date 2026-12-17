# I801 手動テスト: 記事「Rethinking Claude Code best practices」の勧めとハーネスの照合の一覧を作る

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `docs/proposals/I801_bp_article_audit.md` の照合の表を読み、領域の列の値を数える | 1〜10 の領域がすべて 1 回以上現れる。各行の判定の列が「合っている」「違う」「当てはまらない」「手で確かめる」のどれか | Claude | OK（2026-12-18・HEAD 7ab6690d の後の記録だけのコミット）: 照合の表は 52 行。領域 1〜10 がすべて現れ、判定はすべて 4 つの値のどれか |  |
| 2 | 照合の表の「違う」の行の扱いの案の列と、「当てはまらない」の行の根拠の列を読む。CLAUDE.md の絶対ルールの行を探す | 「違う」の全行に #番号 か見送りの理由がある。「当てはまらない」の全行に理由がある。絶対ルール（CLAUDE.md の「1. 絶対ルール」）を扱う行が 1 行以上あり、「違う」なら変える案と「変えるかは振り分け先で聞く」がある | Claude | OK: 「違う」の全行に #番号か見送りがある。絶対ルールの行は 1-4・1-7（違う・変える案と「聞く」あり）・1-8（合っている）・1-9（当てはまらない）。「当てはまらない」の 5-2・7-6・9-2 は理由が「このリポジトリ」の列にあり、扱いの列は「—」 |  |
| 3 | 表の根拠の列の `ファイル:行` を全件抜き出し、ファイルごとに `test -f` と行数（`wc -l`）で実在を確かめる | `test -f <ファイル>` と `[ <行> -le "$(wc -l < <ファイル>)" ]` が全件 exit 0 | Claude | OK: `ファイル:行` 81 件で、`test -f` と行数の比較が全件 exit 0 |  |
| 4 | 一覧の「手で確かめる」の行の全部（GitHub の Settings → Branches の develop・main の保護の中身など）を GitHub の画面で見て、項目ごとに設定の値を返信する | 「手で確かめる」の全行に値が返る（例: Require a pull request: オン／Require review from Code Owners: オン など）。ユーザーが確かめられなかった行は、一覧に「未確認で残す」と確かめる先のイシュー番号が付く | Human |  | 試した手段: gh api（`repos/osushi0404-dev/study-app-multitenant/branches/develop/protection` が HTTP 403。Claude の名義の GitHub App の鍵では読めない）・Playwright MCP（GitHub の Settings はリポジトリの管理者のログインが要り、Claude のブラウザはログインしていない） |
| 5 | `git diff --name-only origin/develop...HEAD` の出力を見る | 出力が `docs/proposals/I801_bp_article_audit.md` と `docs/{issues,plans,tests,reviews}/` の下の I801 の記録（`docs/reviews/I801_*` を含む）だけ | Claude | OK: 出力は docs/issues/open/I801.md・docs/plans/open/plan_I801.md・docs/proposals/I801_bp_article_audit.md・docs/reviews/I801_code_review_20261218_0250.md・docs/reviews/I801_plan_review_20261218_0238.md・docs/reviews/open/I801_review.md・docs/tests/open/I801_auto_test.md・docs/tests/open/I801_manual_test.md の 8 件だけ |  |

結論: OK / NG
