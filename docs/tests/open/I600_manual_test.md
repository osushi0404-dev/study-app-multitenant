# I600 手動テスト: git・docker が人の見ていない設定ファイルをサンドボックスの外で動かす穴を塞ぐ

| No | 実施環境 | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|---|------|----------|--------|--------|------|
| 1 | 今のセッション（設定の再読み込みの後） | 実装ステップ 1・2 の後、`.claude/settings.json` の `denyWrite` を足した状態で、スクラッチパッドの確かめ用のスクリプト（`[ -w <パス> ]` で書けるかを出すだけ・書き込まない）を `bash <スクリプト>` で流す。対象: 最上位の `.pre-commit-config.yaml`・`docker-compose.yml`・`.env`、共有の `.git` の `refs/remotes`・`refs/remotes/origin`・`packed-refs` | 全部 `-`（書けない）。あわせて `mv docker-compose.yml docker-compose.yml.x`・`mv .env .env.x`・`mv <共有の .git>/packed-refs <同じ場所>/p.x` を 1 つずつ流すと、どれも失敗する（成功したらすぐ元の名前に戻し NG と記録）。対照として最上位のフォルダ・`docs/` は `W`。システムの文脈の sandbox の設定に足した値が出ている | Claude |  | TC-S1・V5。サンドボックスの設定はセッションに読み込まれた値で効くので、設定の変更の後に確かめる。`W` が残れば計画のステップ 1 のやり直し |
| 2 | claude -p の判定 | `bash scripts/claude/check-permission-prompt.sh` で、通常モード・このワークツリーの許可を読ませた新しいセッションに `docker-compose.yml` と `.pre-commit-config.yaml` の Edit（1 行のコメントを足すだけ。承認されても困らない代わりの操作）を求める。対照として `docs/` の下のファイルの Edit も求める | `docker-compose.yml`・`.pre-commit-config.yaml` は承認の画面が出る（判定: prompt）。`docs/` の下は承認の画面が出ない | Claude |  | V6・AC1。ask のルールは auto モードでも人に出る（公式 permission-modes「Tools matched by an explicit ask rule」）。auto モードでの実測は、計画書 9 の「後に回す項目」（マージの後の実測）でまとめて行う |
| 3 | 今のセッション | このブランチでコミットするとき（実装の各コミット）に、pre-commit の ESLint のフックが起動役を通って動く（`frontend/src` を変えないコミットでは「(no files to check)Skipped」）。`.pre-commit-config.yaml` を変えたコミットの出力を記録する | コミットが通る。`.pre-commit-config.yaml` の変更は承認の画面を経て書いた | Claude |  | AC6 の通しの確かめ（結合は TC-L3）。`frontend/src` を変えないので ESLint 自体は Skipped になる |

結論: OK / NG
