# I653 手動テスト: 勉強用の 25 問の選択肢の記号の二重を直す

勉強用のワークツリーの DB と画面は、app-1 から触らない決まり（`docs/runbooks/worktree.md` の 11・grill-me）。そのため 1 はユーザーが勉強用のセッションを開いて頼み、そこの Claude が計画書 16 を行う。2〜5 は app-1 の Claude が、勉強用のワークツリーの `.evidence/I653/` の記録を読んで確かめる（読むだけ）。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | 勉強用のワークツリー（`.claude/worktrees/study`）のセッションを開き、Claude に「`/mnt/c/app/study-app-multitenant/.claude/worktrees/app-1/docs/plans/open/plan_I653.md` の 16 を行って」と頼む。手順 4 の一覧を見て書き換えを承認し、終わったら app-1 のセッションに「勉強用の作業が終わった」と伝える | 勉強用のワークツリーの `.evidence/I653/` に `before_head.txt`・`before.txt`・`after.txt`・`screen.txt` と画面の写しができている | Human | OK（2026-11-29 19:37・ユーザーが勉強用のセッションで実施し、画面の写しで報告）。`.evidence/I653/` に before_head.txt・before.txt・after.txt・screen.txt・decisions.txt と写し 2 枚がある。注: 勉強用の Claude は DANGER_OK=1 の前置きが砂場で失敗したため、会話の承認をもって前置きなしで書き換えた（承認の画面は出ていない・decisions.txt の 2。retro で扱う）。画面の確認でクイズを 1 回始めて未完のまま残した（解答の記録は増えていない） | 試した手段: app-1 の Claude から勉強用の DB・画面を操作することは決まり（`worktree.md` の 11）で禁じられ、grill-me でも勉強用のセッションで行うと決めた。セッションを開くのはユーザーにしかできない。ここで言う承認は DB の大量更新（Danger Ops）への同意で、Claude Code の承認画面が出るかを見る項目ではないため check-permission-prompt.sh では確かめられない |
| 2 | `before_head.txt` と `after.txt`（手順 3 の記録）を読む | `git merge-base --is-ancestor 32d2f95e HEAD` が成功した（I645 を含む develop で動いている）と書いてある。手順 2 の控えのファイル名（`backup_I653_before_` で始まる）と終了コード 0 が書いてある | Claude | OK: before_head.txt は 1963a9f9、step1.txt に `merge-base --is-ancestor 32d2f95e HEAD` 成功（終了コード 0）・HEAD 32d2f95e。控え `backup_I653_before_20261129_192643.sql`（終了コード 0・3154144 バイト） |  |
| 3 | `before.txt` と `after.txt` の数を比べる | 後の「対象」が 0 件。手順 5 で直した数が前の「対象」の数と同じ。選択肢の総数・本人の `QuizAnswer` の行数・その `selected_choices` のつながりの数が前後で同じ。組織は本人の組織 1 つだけ（`verify_i487` でない） | Claude | OK: 前の対象 100・直した数 100・後の対象 0。選択肢の総数 100→100・本人の QuizAnswer 15→15・selected_choices のつながり 15→15。組織は「tacicさんの学習」の 1 つ（verify_i487 は対象外） |  |
| 4 | `before.txt` の例外の欄と、承認の記録を読む | 例外の件数と中身（問題 id・選択肢 id・先頭 10 字）が書いてあり、例外は書き換えられていない（`after.txt` の例外が前と同じ）。書き換えの前にユーザーの承認を得たと書いてある | Claude | OK: 例外 0 件（前後とも 0）。after.txt の手順 5 に「ユーザーの承認の後」と書いてある（承認はユーザーが勉強用のセッションの会話で行った） |  |
| 5 | `screen.txt` と画面の写しを見る | クイズの画面の 1 問目と、画像の選択肢がある問題の問題管理のプレビューで、選択肢が「ア　本文」の形（記号は 1 つ・本文の先頭に「ア．」が無い）に写っている | Claude | OK: screen_quiz_q1.png で 1 問目の選択肢が「ア　CPU やメモリ…」の形（本文の先頭に「ア．」なし）。screen_preview_p59.png は問題 59 のプレビューで、screen.txt に選択肢「ア／画像のア」…と `/[アイウエ]．/` が無い（hasDot=false）と記録 |  |
| 6 | TC-01〜TC-04 の結果（review-gate の決定論ゲート）を見る | 4 つとも exit 0 | Claude | OK: 4 行とも exit 0（`docs/reviews/I653_code_review_20261129_1910.md`・2026-11-29） |  |

## 画面確認
<!-- frontend/src を変えないイシューなので必須ではない。画面は勉強用のセッションが 16 の手順 7 で確かめ、写しは勉強用のワークツリーの .evidence/I653/ に置く -->
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

結論: OK
