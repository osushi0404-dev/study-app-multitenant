# I801 手動テスト: 記事「Rethinking Claude Code best practices」の勧めとハーネスの照合の一覧を作る

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | `docs/proposals/I801_bp_article_audit.md` の照合の表を読み、領域の列の値を数える | 1〜10 の領域がすべて 1 回以上現れる。各行の判定の列が「合っている」「違う」「当てはまらない」「手で確かめる」のどれか | Claude |  |  |
| 2 | 照合の表の「違う」の行の扱いの案の列と、「当てはまらない」の行の根拠の列を読む。CLAUDE.md の絶対ルールの行を探す | 「違う」の全行に #番号 か見送りの理由がある。「当てはまらない」の全行に理由がある。絶対ルール（CLAUDE.md の「1. 絶対ルール」）を扱う行が 1 行以上あり、「違う」なら変える案と「変えるかは振り分け先で聞く」がある | Claude |  |  |
| 3 | 表の根拠の列の `ファイル:行` を全件抜き出し、ファイルごとに `test -f` と行数（`wc -l`）で実在を確かめる | 全件のファイルがあり、行の番号がファイルの行数以下 | Claude |  |  |
| 4 | 一覧の「手で確かめる」の項目（GitHub の Settings → Branches の develop・main の保護の中身など）を GitHub の画面で見て、項目ごとに設定の値を返信する | 項目ごとの値が返る（例: Require a pull request: オン／Require review from Code Owners: オン／Do not allow bypassing: オン など） | Human |  | 試した手段: gh api（`repos/osushi0404-dev/study-app-multitenant/branches/develop/protection` が HTTP 403。Claude の名義の GitHub App の鍵では読めない）・Playwright MCP（GitHub の Settings はリポジトリの管理者のログインが要り、Claude のブラウザはログインしていない） |

結論: OK / NG
