# I725 手動テスト: 開発の DB の操作を承認なしで進める（控えの確かめつき）・`DANGER_OK=1` と docker の食い違いを直す

このセッションの見張りは、develop から分かれた時点の写しで動く。このブランチの見張りの変更はマージの後に効く。そこでここでは、ブランチの版の見張りを直接呼び、本物のワークツリーの配置（`/mnt/c/...` の drvfs・実体のパス・本物の `git worktree list`）での判定だけを確かめる。マージ後の実測は、計画書 9 の「後に回す項目」。

| No | 実施環境 | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|---|------|----------|--------|--------|------|
| 1 | 今のセッション | このワークツリー（harness-1）の直下で、ブランチの版の見張りを直接呼ぶ。`CLAUDE_PROJECT_DIR` と入力の `cwd` は harness-1 の実体のパスにする。コマンドは `docker compose exec -T backend python manage.py flush --noinput`（見張りは判定だけで、コマンドは実行しない）。(a) 控えなし (b) 直下に一時の控え `backup_I725_check_20261210_000000.sql`（中身 `-- x`）を作った後、の 2 回呼ぶ。最後に一時の控えを消す | (a) 終了コード 2・標準エラーに `db-backup.sh` (b) 終了コード 0・出力に `permissionDecision` なし | Claude |  | 本物の primary（`/mnt/c/app/study-app-multitenant`）とワークツリーの一覧で、場所の判定が成り立つかを見る |
| 2 | 今のセッション | No.1 と同じ呼び方で、`CLAUDE_PROJECT_DIR` と `cwd` を `study` の実体のパス（`/mnt/c/app/study-app-multitenant/.claude/worktrees/study`）にして、No.1 (b) の控えを harness-1 に置いたまま呼ぶ（study の直下には何も作らない） | 終了コード 2（study は承認なしにならない） | Claude |  | study のファイルには書かない・読むのは `.env` のキーの名前と compose のファイルだけ |

結論: OK / NG
