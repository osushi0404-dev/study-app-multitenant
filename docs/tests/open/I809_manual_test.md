# I809 手動テスト: 守りの設定の確かめを Claude と実験役が自分で流せるようにする

| No | 手順 | 期待結果 | 実施者 | 実施環境 | 実結果 | 備考 |
|---:|------|----------|--------|----------|--------|------|
| 1 | `scripts/claude/tests/test_check_permission_prompt.sh` の R1〜R3 と Q2 の作り置きを、計画の調査結果 4 の記述と突き合わせる | 4 つの形（deny の Bash・Read の deny・見張りが止めた・承認待ち）の `decision_reason_type` の有無と値、拒否の文の決め手の語（「has been denied」「denied by your permission settings」「PreToolUse:」「requires approval」）が、調査結果 4 の記述と一致する | Claude | claude -p の判定 | OK（2026-12-18 test-gate・HEAD はレビュー済み）: 試しの本物の出力（作業用の控え）を読み直して突き合わせた。deny の Bash＝decision_reason_type が subcommandResults・文に「has been denied」／Read の deny＝拒否の行なし・文に「denied by your permission settings」／承認待ち＝asyncAgent・文に「requires approval」／見張り＝拒否の行なし・文が「PreToolUse:Bash hook error」で始まる。作り置き（R1〜R3・Q2）と一致 | 調査結果 4 は 2026-12-18 に試しのセッション（`test-session.sh`・develop の版）で取った本物の出力を書き写したもの |

結論: OK
