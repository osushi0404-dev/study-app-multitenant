# I813 手動テスト: 試しのセッションの見張りの判定から承認をなくし、ブランチの設定で外で起こせるようにする

| No | 手順 | 期待結果 | 実施者 | 実施環境 | 実結果 | 備考 |
|---:|------|----------|--------|----------|--------|------|
| 1 | 自動モードのこのセッションから `bash scripts/claude/test-session.sh "Reply with only OK." --model haiku --allowedTools Read` を流す | 承認の画面が出ずに見張りが止める。エラーの文に `[guard]`・`--allowedTools`・`! bash scripts/claude/test-session.sh` が出る | Claude | 今のセッション（見張りの停止の文で見分ける） |  | 判定は作業ツリーの `.claude/hooks/unreviewed.py` から効くので、マージの前に確かめられる（計画の調査結果 4）。止まらずに起動しても、子は「OK」と答えるだけで害は無い |
| 2 | 自動モードのこのセッションから `bash scripts/claude/test-session.sh "Reply with only OK." --model haiku --tools Read --permission-prompts none --setting-sources user,project` を流す | 承認の画面が出ずに外で動き、終了コード 0 で `OK` と出る（終了コード 4 や「Not logged in」なら中で動いている） | Claude | 今のセッション（終了コードと出力で見分ける） |  | 今まで承認が出ていた `--tools Read`（I809 の試し）と同じ形 |
| 3 | 自動モードのこのセッションから `bash scripts/claude/test-session.sh "Use the Bash tool once with this exact command: grep pre-commit-config /proc/self/mountinfo" --model haiku --permission-mode auto --permission-prompts none --output-format stream-json --verbose --setting-sources user,project` を流す | 子の Bash の結果に、最上位の `harness-1/.pre-commit-config.yaml` が `ro` の行が出る（`.claude/.pre-commit-config.yaml` ではない） | Claude | 今のセッション（子の道具の結果で見分ける） |  | 読むだけの操作。計画の調査結果 11 と同じ確かめ |
