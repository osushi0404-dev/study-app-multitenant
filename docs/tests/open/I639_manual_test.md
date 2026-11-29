# I639 手動テスト: イシューのコメントを流れの入力に入れ、計画の「別イシュー」の番号を確かめる

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | ユーザーが `! bash scripts/claude/issue-source.sh body I547` を流す（このブランチでは入口が 75 で止まるため）。出力は Claude が読んで判定する | 本文の後ろに `## GitHub のコメント（<件数> 件・読んだ時点 …・同期しない）` があり、`<件数>` と `### <日時> @<login>（<立場>）` の見出しの数が、直前に Claude が流した `gh issue view 547 --json comments --jq '.comments | length'` の値と同じ（計画の時点では 12）。中身は `> ` の引用で出る。続けて `! bash scripts/claude/issue-source.sh body I644`（コメントの無いイシュー。test-gate の時点で #645 はコメント 2 件だったので、`gh issue list` で 0 件の #644 に替えた）の出力に `## GitHub のコメント` が無い | Human | OK（2026-11-29・ユーザーが `!` で流し Claude が判定）: I645 は本文の後ろに `## GitHub のコメント（2 件・読んだ時点 2026-11-29 10:00 UTC・同期しない）` と `### 2026-11-27T07:36:01Z @osushi0404-claude（CONTRIBUTOR）` などの見出し 2 つ、中身は `> ` の引用（`gh issue view 645 --json comments` の 2 件と一致）。I644 は本文だけでコメントの節が無い。なお I547 は手元に写し（docs/issues/closed/I547.md）があり、決まりどおり写しを出したので確かめにならなかった（テストの組み方の誤り。#645 に替えた） | 試した手段: Bash ツールからの起動役（このブランチは `issue-source.sh` を変えるので 75 で止まり `!` を案内する・I615）・サンドボックスの中で直接流す（gh が App の鍵を読めない）。実物の GitHub のコメントの形を確かめられるのは `!` で流した出力だけ |
| 2 | Claude が `bash scripts/claude/check-plan-followups.sh I466` を流す | exit 1。出力に `docs/plans/closed/plan_I466.md:165: ` と、表の削除を別イシューにする行がある | Claude | OK（2026-11-27 test-gate）: exit 1。`docs/plans/closed/plan_I466.md:165: - 残す: モデル（…）・admin・マイグレーション。表の削除は別イシュー（Danger Ops）` が出た | 実物の記録での取りこぼしの再現 |
| 3 | Claude が `bash scripts/claude/check-plan-followups.sh I639` を流す | exit 0（仕様の説明の行には `起票しない: 理由` が付き、後に回した行には番号がある） | Claude | OK（2026-11-27 test-gate）: exit 0・出力なし | 自分の計画書での実走 |

結論: OK
