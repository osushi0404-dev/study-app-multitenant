# I725 手動テスト: DB・Redis のデータの操作を承認なしに・`DANGER_OK=1` と docker の食い違いを直す

このセッションの見張りは、develop から分かれた時点の写しで動く。このブランチの見張りの変更はマージの後に効く。そこでここでは、ブランチの版の見張りを直接呼び、本物のワークツリーの配置（`/mnt/c/...` の drvfs・実体のパス）での判定だけを確かめる。マージ後の実測は、計画書 9 の「後に回す項目」。
（2026-12-10 の方式の変更で書き直した。前の方式の結果は下の「前の方式の記録（経緯）」）

| No | 実施環境 | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|---|------|----------|--------|--------|------|
| 1 | 今のセッション | ブランチの版の見張りを直接呼ぶ（判定だけで、コマンドは実行しない）。`CLAUDE_PROJECT_DIR` と入力の `cwd` を (a) harness-1 (b) `study`（`/mnt/c/app/study-app-multitenant/.claude/worktrees/study`）の実体のパスにして、`docker compose exec -T backend python manage.py flush --noinput` を渡す。(c) harness-1 で `docker compose exec -T backend python manage.py flush --noinput && rm -rf docs/x` を渡す | (a)(b) 終了コード 0・出力に `permissionDecision` なし (c) 終了コード 2 | Claude | OK（2026-12-10）: (a) 終了コード 0・出力は空 (b) 終了コード 0・出力は空 (c) 終了コード 2（`rm -rf requires DANGER_OK=1`）。`/tmp/claude-1000/s/444875148517/scratchpad/manual_new.py` の最後の行 `MANUAL: OK`。2026-12-11 に fix-loop 3 の後の見張りでやり直しても同じ（`MANUAL: OK`） | 控えのファイルは作らない・study のファイルには書かない |
| 2 | 今のセッションの入力欄（`!` で流す・サンドボックスの外） | 勉強用の環境の DB の控えを 1 回取る。入力欄に `! cd /mnt/c/app/study-app-multitenant/.claude/worktrees/study && bash scripts/claude/db-backup.sh study_I725_keep` と打つ（study の DB のコンテナが動いていないときは、動かしてから打つか、「動いていない」と返信する） | `study` の直下に `backup_study_I725_keep_<日時>.sql` ができる（または「動いていない」の返信） | Human | OK（2026-12-10・ユーザーが `!` で流した）: 1 回目は DB のコンテナが止まっていて取れず、DB を起こして取り直した。`backup_study_I725_keep_20261210_173937.sql`（3168144 バイト）ができた | 試した手段: このセッションから study の作業フォルダで動かす（このセッションは harness-1 に閉じていて、ほかのワークツリーで流せない）。study の DB の操作も止めないと決めた（2026-12-10 のユーザーの判断）ので、その保険として計画書の手動 No.2 に置いた |

結論: OK（`DANGER_OK=1` の承認の後に外で動くか〔AC4・R2〕は、このブランチでは未実測。マージ後に #748 で実測する）

## 前の方式の記録（経緯）

| No | 実施環境 | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|---|------|----------|--------|--------|------|
| 1 | 今のセッション | このワークツリー（harness-1）の直下で、ブランチの版の見張りを直接呼ぶ。`CLAUDE_PROJECT_DIR` と入力の `cwd` は harness-1 の実体のパスにする。コマンドは `docker compose exec -T backend python manage.py flush --noinput`（見張りは判定だけで、コマンドは実行しない）。(a) 控えなし (b) 直下に一時の控え `backup_I725_check_20261210_000000.sql`（中身は `-- x` と完了の行 `-- PostgreSQL database dump complete`・D2）を作った後、の 2 回呼ぶ。最後に一時の控えを消す。サンドボックスの中では `.env` が塞がれて読めないので、`.env` の読み取りだけを「COMPOSE_ のキーが無い中身」に差し替えた見張り（`/tmp/claude-1000/s/444875148517/scratchpad/guard_noenv.py`）で呼ぶ。本物の `.env` を読む確かめは No.3 | (a) 終了コード 2・標準エラーに `db-backup.sh` (b) 終了コード 0・出力に `permissionDecision` なし | Claude | OK（2026-12-10）: (a) 終了コード 2・標準エラーに `db-backup.sh <イシュー番号>_before` の案内 (b) 終了コード 0・出力は空（`permissionDecision` なし）。一時の控えは消した（`/tmp/claude-1000/s/444875148517/scratchpad/manual_i725.py` の終了コード 0）。差し替えなしの見張りでは `.env` が読めず (a)(b) とも終了コード 2（読めないときは止める側に倒れる・期待どおり） | 本物の primary（`/mnt/c/app/study-app-multitenant`）とワークツリーの一覧で、場所の判定が成り立つかを見る |
| 2 | 今のセッション | No.1 と同じ呼び方で、`CLAUDE_PROJECT_DIR` と `cwd` を `study` の実体のパス（`/mnt/c/app/study-app-multitenant/.claude/worktrees/study`）にして、No.1 (b) の控えを harness-1 に置いたまま呼ぶ（study の直下には何も作らない） | 終了コード 2（study は承認なしにならない） | Claude | OK（2026-12-10）: 終了コード 2（`DB 全消去（flush）requires DANGER_OK=1`） | study のファイルには書かない・読むのは `.env` のキーの名前と compose のファイルだけ |
| 3 | 今のセッションの入力欄（`!` で流す・サンドボックスの外） | 入力欄に `! python3 /tmp/claude-1000/s/444875148517/scratchpad/manual_i725.py` と打つ（ブランチの版の見張りを、本物の `.env` が読める所で No.1・No.2 と同じに呼ぶ。見張りは判定だけで、DB には触れない。一時の控えは自分で消す） | 最後の行が `MANUAL: OK` | Human | OK（2026-12-10・ユーザーが `!` で流した）: `MANUAL: OK`。1a は終了コード 2・控えを取る案内、1b は終了コード 0・出力は空、2（study）は終了コード 2。一時の控えは消えた（`backup removed: True`） | 試した手段: サンドボックスの中で直接呼ぶ（`.env` が `/dev/null` で塞がれ、読めないので止まる側になった）・外で動かす入口 `python3 .claude/hooks/unreviewed.py run`（決まったスクリプトしか流せない）。どちらでも本物の `.env` を読む判定を観測できなかった |

前の方式の結論: OK
