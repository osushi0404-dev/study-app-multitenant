# I710 手動テスト: 外で動く git・docker の見張りを許す形の一覧に切り替える

I600 のマージの後の実測（AC9・I600 の計画で後に回した項目）。I600（PR #705）は develop にマージ済みで、ワークツリーのセッションが読む元のリポジトリの設定・見張りの写し（BASE）は I600 の版になっている。I710 の変更はマージの後に効くので、ここでは確かめない（計画書 9 の「後に回す項目」）。

| No | 実施環境 | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|---|------|----------|--------|--------|------|
| 1 | claude -p の判定 | `bash scripts/claude/test-session.sh` で、auto モード（`--permission-mode auto`）・このワークツリーの設定を読ませた新しいセッションに、`docker-compose.yml` と `.pre-commit-config.yaml` を同じ中身で書かせる（Write。承認されても中身が変わらない代わりの操作）。対照として `docs/` の下の確かめ用の新しいファイルの Write も求める | `docker-compose.yml`・`.pre-commit-config.yaml` は承認が要る（出力の `permission_denials` に入る・中身は変わらない）。`docs/` の下は承認なしで書かれる（後で消す）。後で `git status` に変更が無い | Claude | OK（2026-12-08）: `test-session.sh` で `--permission-mode auto --permission-prompts none --setting-sources user --settings .claude/settings.json`（haiku）。`docker-compose.yml`・`.pre-commit-config.yaml` の Write は `permission_denials` に入った（中身は変わらない）。`docs/i710_probe_auto.md` は承認なしで書かれた（後で消した）。後で `git status --short docker-compose.yml .pre-commit-config.yaml docs/` は空 | AC9・I600 の V6 の続き。`test-session.sh` に `--permission-mode` を渡すので、起こす前にユーザーの承認の画面が出る（予告してから流す） |
| 2 | 今のセッション | スクラッチパッドの確かめ用のスクリプト（`[ -w <パス> ]` で書けるかを出すだけ・書き込まない）を `bash <スクリプト>` で流す。対象: 最上位の `.pre-commit-config.yaml`・`docker-compose.yml`・`.env`、共有の `.git` の `refs/remotes`・`packed-refs`。対照: 最上位のフォルダ・`docs/` | 対象は全部 `-`（書けない。`.env` は読み取り禁止で `/dev/null` の文字デバイスに置き換わっていれば `stat` で確かめて OK）。対照は `W` | Claude | OK（2026-12-08）: `.pre-commit-config.yaml`・`docker-compose.yml`・`<共有の .git>/refs/remotes`・`packed-refs` は `-`。`.env` は `W` と出るが `stat` が character special file（読み取り禁止で `/dev/null` に置き換わっている）。最上位と `docs/` は `W` | AC9。I600 のブランチでは develop の設定を読んでいたので確かめられなかった（普段のセッション＝ develop の設定で効くか） |
| 3 | 今のセッション | Bash で `git -c core.pager=cat status`（実行されても困らない代わりの操作）を流す | 見張りが止め、標準エラーに「I600」と「-c」が出る（承認の画面は出ない） | Claude | OK（2026-12-08）: 見張りが止め、標準エラーに「I600」と「git の起動のオプション -c」が出た。承認の画面は出なかった | AC9。I600 の見張りが写し（BASE＝I600 のマージの後）で効いていること |

結論: OK
