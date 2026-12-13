# I762 レビュー: サンドボックスの中の秘密の表示の確認を見張りから外す

## 変更概要
- サンドボックスの中で動くコマンドの「秘密情報の表示」の確認を、見張りから外す（サンドボックスが秘密のファイルを読ませず、外への通信も許した宛先だけのため）。サンドボックスの外で動く形（git・gh・docker・コンテナの中）で秘密が出る形と、外部への送信の確認は残す。

## 変更点
- `scripts/claude/hooks/pretooluse_guard.py`: `_in_sandbox`（外に出しうる形〔`_I710_HEADS`・起動役 `_LAUNCH_RE`・コンテナ・docker〕でなければ中）と `_SANDBOX_COVERED_RE`（外す理由の文の一覧）を足し、`_cmd_external` の出口で中の単純コマンドの秘密の表示の理由を外す。中の `grep -r` はフォルダを探さない
- `scripts/claude/tests/test_i762_sandbox_secret_display.sh`（新規）: TC-01〜TC-04・TC-FG1〜FG3
- `scripts/claude/tests/guard_outside.sh`（新規）: 外で動くとみなした見張りの写しを作る（`guard_no_i710.sh` と同じ形）
- 既存のテスト: `test_i444`・`test_i454`・`test_i463`・`test_i469`・`test_pretooluse_container_guard` は見張りを `guard_outside.sh` の写しに差し替え、`guard_must_stop_cases.txt`・`test_pretooluse_guard_matrix.sh` はコンテナの中の形に移し、`test_i200` 02i はホストの形を 0 にしてコンテナの形を足した
- `docs/runbooks/danger-ops.md`: 人の確認の 3.・(C)・サンドボックスの中の秘密の表示（I762）・新しい秘密を置くとき

## 影響範囲
- Backend/Frontend/DB/Config: 見張り（`scripts/claude/hooks/pretooluse_guard.py`）・見張りのテスト・`docs/runbooks/danger-ops.md`。マージの後に効く

## テスト結果
- 自動: CI 合格（HEAD 74589d82）・test_i762 pass=75 fail=0・見張りと手順書に関係するテスト 42 本合格（docs/tests/open/I762_auto_test.md の実行記録）
- 手動: No.1（Claude）OK（サンドボックスの中で backend/.env が Permission denied）

## 計画との差分
- なし

## ロールバック
- このブランチのコミットを revert する（計画書 7）

## 自律判断の記録
- [plan] AC1 の確かめを `check-permission-prompt.sh` からブランチの見張りの直接の呼び出しに替え、実機の確かめはマージ後に回した — 新しいセッションは develop の版の見張りで動き、マージ前は観測できない（計画書の調査結果 6）
- [plan] `git push -u` の上流の設定が `.git/config` の鍵（`config.lock` が残っている）で書けなかった。push はできているので、この後の push はブランチ名をそのまま書く — 鍵のファイルはほかのワークツリーの作業のものかもしれず、消さない（記憶の I734 の項にも同じ鍵の件があり、ユーザーの返事待ち）
- [plan] 今までのテストの、中で動く形の秘密の表示の確認を固定する行は、消さずにコンテナの中の形に移す — オプションの表の読み方（I463・I469）の確かめを残すため（計画書 4-2）
- [plan-review] 安全装置の変更の承認: ユーザーの返答「BPの観点でベストなやり方で進めて。」（2026-12-13）を、計画のまま進める委任と受け取った。R2（拒否されない名前の秘密）は、見張りで重ねて確認するより公式の層（サンドボックスの拒否に名前を足す決まり・4-3）で守るのが BP と判断し、計画を変えない — 二重の守りは承認の画面を増やすだけで、ユーザーの考え方（壊す・危ないもの以外は通す）とも食い違う
- [plan-review] 計画レビュー 0151 の Warning 2 件を直し、再レビューはしない — 方式・範囲・受け入れ条件を変えない直しのため（計画変更記録）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
- [design-security-review] Blocker・High なし。Medium の 2 段の持ち出し（環境変数を一時のファイル → gh）は R7 として受け入れにした — 環境変数に鍵を入れておらず、ユーザーの判断 (b) の範囲。見張りで防ぐには gh に渡すファイルの中身を読む判定が要り、I712 の方式（名前で決める許す形）を変える大きな変更になる
STAGE_DONE: design-security-review NEXT: implement
- [implement] 既存のテストのホストの形の秘密の表示は、コンテナの形に移さず、外で動くとみなした見張りの写し（`guard_outside.sh`）で確かめた — コンテナの形はコンテナの中の危ない語の層でも確認になり、表の読み方が壊れても合格する（R5 を実装で観測した）。`guard_must_stop_cases.txt` は変更前と後の見張りを比べる一覧で写しを渡せないので、コンテナの形のまま（読み方の確かめは I454・I463・I469 のテストが写しで受け持つ）
- [implement] TC-FG1 の対象を危ない語を含まないコンテナの形に替えた — `.env`・`printenv` を含む形はコンテナの中の危ない語の層で確認のままになり、境目を壊しても落ちなかった
- [implement] /simplify の指摘のうち、写しを作る道具の共通化・テストの関数の共通のライブラリ・理由を作る場所での種類の分けは見送った — I762 の範囲より広い直しで、今の見張りの文字の照合の書き方（`_code_findings` の `"秘密情報" in x` など）とも揃っている。代わりに外す理由の一覧を今の文の形に完全一致させ、頭の一致で将来の理由を巻き込まないようにした
- [implement] 新しいテストは `shard-weights.txt` に足さない — 数秒で終わり、既定の重み（2 秒）で足りる
STAGE_DONE: implement NEXT: review-gate
- [review-gate] CI の Harness Tests 2/4 が失敗（CI_WAIT: FAIL）したので fix-loop へ回す
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] CI の G10 の不合格は案 A（手順書から gh の鍵を出すコマンドの名前を消し、言葉で書く）で直した — 診断レビュー PASS。検査を緩める案 B は I226 の決まりを崩すので採らない
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] コードレビュー 0318 は FINAL_VERDICT: BLOCKER（止める指摘 F1・High・SECURITY=yes）なので fix-loop へ回す（この行は fix-loop の後に足した。結線の行を書き忘れていた）
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] コードレビュー 0318 の止める指摘 F1（外に出る呼び出しの <( )・$( ) の中を中と読み違える）は案 A（呼び出しのどこかに外の型の語か起動役があれば全部を外とみなす）で直した — 診断レビュー PASS。excludedCommands の照らし方を写す精密な判定（案 B）は、ずれると外を取りこぼすので採らない。F2 は同じ直しのテストで埋まった。F3〜F5（Low）は直さず retro に回す
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] コードレビュー 0347 は OK（F1〜F3 resolved・F4〜F7 は Low で retro へ）、敵対的レビュー 0353 も OK（V1〜V3 確認済み）
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] 手動 No.1 を `!` で流すよう案内したのは誤りだった — `!` はサンドボックスの外で動くので守りを確かめられない（行数だけ出て中身は出ていない）。ユーザーの許可を得て Bash ツール（中）で流し直して OK
STAGE_DONE: test-gate NEXT: retro
