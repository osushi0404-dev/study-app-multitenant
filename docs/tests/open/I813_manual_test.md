# I813 手動テスト: 試しのセッションの見張りの判定から承認をなくし、ブランチの設定で外で起こせるようにする

| No | 手順 | 期待結果 | 実施者 | 実施環境 | 実結果 | 備考 |
|---:|------|----------|--------|----------|--------|------|
| 1 | 自動モードのこのセッションから `bash scripts/claude/test-session.sh "Reply with only OK." --model haiku --allowedTools Read` を流す | 承認の画面が出ずに見張りが止める。エラーの文に `[guard]`・`--allowedTools`・`! bash scripts/claude/test-session.sh` が出る | Claude | 今のセッション（見張りの停止の文で見分ける） |  | 判定は作業ツリーの `.claude/hooks/unreviewed.py` から効くので、マージの前に確かめられる（計画の調査結果 4）。止まらずに起動しても、子は「OK」と答えるだけで害は無い |
| 2 | 自動モードのこのセッションから `bash scripts/claude/test-session.sh "Reply with only OK." --model haiku --tools Read --branch-settings` を流す | 承認の画面が出ずに起動役まで届き、終了コード 75 と `! bash scripts/claude/test-session.sh` の案内が出る（入口をブランチで変えているため。4 なら語が当たって中で動いている） | Claude | 今のセッション（起動役の終了コードで見分ける） |  | マージの後の実機の確かめ（外で動いて OK と答える）は、計画の「後に回す項目」 |
