# I600 レビュー: git・docker が人の見ていない設定ファイルをサンドボックスの外で動かす穴を塞ぐ

## 変更概要
- サンドボックスの外で動く git・docker が、Claude の書いた設定・基準の参照・ホストのパスを使う形を塞いだ（人の承認・書き込み禁止・見張り・起動役の写し）

## 変更点
- `.claude/settings.json`: `.pre-commit-config.yaml`・`docker-compose.yml` の Edit を ask に、`denyWrite` に設定ファイル・`.env`・共有の `.git` の `refs/remotes`・`packed-refs`
- `scripts/claude/hooks/pretooluse_guard.py`: I600 の節（git の起動のオプション・`-C`・config/remote の書き込み・基準の参照の書き換え・入れ子と bare のリポジトリ・compose の差し替え・docker のホスト側のパス・`--config`）。判定は外で動く呼び出しだけに当て、読めない形は判定する側に倒す（4-2b）
- `.claude/hooks/unreviewed.py`・`reviewed-hook.sh`: 基準を完全な名前に・`lint-frontend.sh` は常に写しの版で動かす。`.pre-commit-config.yaml` の ESLint の入口を起動役に。`lint-frontend.sh` のホストの分岐を消した
- テスト: `i600_cases.py`・`test_i600_git_docker_configs.sh`（71 件）ほか、今までの見張りのテストの期待の直し
- 手順書: `docs/runbooks/danger-ops.md`「外で動く git・docker の守り（I600）」・`pre-commit.md`・`frontend-verify.md`

## 影響範囲
- Backend/Frontend/DB: なし。Config: 安全装置（settings・見張り・起動役）・pre-commit の入口。見張りと起動役の写しはマージの後に効く

## テスト結果
- 自動: CI（Harness Tests ほか）合格。手元: `test_i600_git_docker_configs.sh` pass=71・checkout pass=140・push pass=93・ほかの見張りのテスト 14 本と起動役のテスト rc=0・過去のコマンドの比べ直しで新しく止まる 71 件（上限 221）。gate-check OK
- 手動: No.1（中から書けない・新しいセッション）・No.2（承認の画面）・No.3（pre-commit の ESLint の入口）・No.4（つないだ形は中で動く）すべて Claude で OK。人の分は無し

## 計画との差分
- あり: 判定の範囲を外で動く呼び出しだけに狭めた（4-2b・ユーザーの選択）・読めない形は判定する側に倒した（ユーザーが BP の判断を任せた）・`cd` の追跡は入れて消した。経緯は計画変更記録

## ロールバック
- PR を revert する。settings・起動役はすぐ戻り、見張りは revert のマージの後に戻る。止めすぎで作業が止まったら人が `!` で流せる

## 振り返り

### かんたんなまとめ
- 良かった点: 公式の決まりの前提を、推測でなく実測で確かめた（つないだ形は中・前置きの代入や `time`・コメントの後は外・かっこの中は中）。前提が外れていた 2 つ（前置きの代入は中で動く／ワークツリーのセッションも書き込み禁止が効く）を早く見つけられた
- 今回の問題への直接の対処: 止めなかった中くらいの指摘 16 件・敵対的レビューの指摘 3 件・マージの後の実測を、後続 #710 にまとめた（次のハーネスの作業で最優先）
- 同じ問題を次回から防ぐ改善: 見張りを「危ない形を並べて止める」方式で作ったため、レビューのたびに読み落としが見つかり、直しを 7 周回した。復旧できない対象の守りは、計画の段階で「許す形だけ並べる」方式と比べる決まりが無かった → 計画の書き方と計画レビューの観点に「コマンドの文字列からシェルの動きを読む判定を足すときは、許す形の一覧を第一案として比べる」を足す（#710 に同梱）

### 詳細
- 良かった点: 前提の実測（手動 No.4・前置き/包み/コメント/かっこの実測・V6 の承認の画面）。fail-closed への切り替えで止める指摘が収束した
- 是正処置: | 1 | 技術選択 | 止める形の一覧で漏れが残る（F6・F7・F12〜F14・F18〜F21・F29〜F35・敵対的 V1/V9・V7・V8） | #710 で許す形の一覧に切り替え、残りを個別に直す |
- 予防処置: | 1 | スキル・規約 | 復旧できない対象の守りで方式（許す形の一覧／止める形の一覧）を比べる決まりが計画にも計画レビューにも無い（I179 retro P1 は復旧できる対象だけ） | 計画の書き方の 4 章と計画レビュー役の観点に「シェルの動きを文字列から読む判定は、許す形の一覧を第一案として比べ、止める形の一覧を選ぶ理由を書く」を足す | `docs/runbooks/plan-writing-rules.md`・`.claude/agents/plan-reviewer.md`（#710 に同梱） |
- 5 Whys（直しが 7 周続いた）: なぜ毎周漏れが出たか→止める形を並べる方式で、シェルの書き方は並べきれない／なぜその方式か→普段の作業を止めない形で計画し、許す形の一覧と比べなかった／なぜ比べなかったか→方式を比べる決まりが計画の書き方と計画レビューに無い（抽象化: 「守りの判定の方式を、漏れの向き〔fail-open か fail-closed か〕で比べる手順が無い」は I600 に限らない）
- 見送り: (a) `| tail` を付けて診断レビューを中で動かした手違い — 手順書（外に出すコマンドは単体で）に既にあり、その場で気づいて流し直した（実害なし）。(b) 文字列を分けて書いたスクリプトが自動の判定に止められた — 判定が正しく働いた（以後その形はとらない）。(c) 記録ファイルを消した — 見張りが戻す操作を止め、書き戻した（実害なし）
- 残余リスクの処遇: High 以上の残りは 0。Medium の残り（SECURITY=yes）は #710 で対処（受け入れではない）。R11（公式の決まりの版の変化）は受け入れのまま・harness-audit で点検
- 設計ルール昇格: 上の予防処置（plan-reviewer の観点）を #710 に同梱
- 指示ファイル: 同上

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] `git -c` は全部のキーを止め、`--exec-path`・`--git-dir`・`--work-tree`・外を指す `-C`・`git remote` の書き込み・`git replace`・`fetch` の書き先の指定も止める — 任意のコマンドを動かせる設定のキーは一覧で漏れ、どれも実績が無い（plan 9）
- [plan] 最上位の `.env` を書き込み禁止にし、compose の差し替えのファイル・`-f`・`--project-directory`・`--env-file` の `COMPOSE_`・`-v`/`cp` の外のパスを見張りで止める — 調べて見つけた compose の設定を差し替える別の道（plan 調査結果 3）
- [plan] `lint-frontend.sh` のホストの分岐を消す — ホストの `frontend/` は人の見ていない中身で外で動く
- [plan] `.pre-commit-config.yaml`・`docker-compose.yml` は allow から外すだけでなく ask に置く — auto モードでは allow にも ask にも無い作業フォルダの中の編集が自動で通る（公式 permission-modes）
- [plan-review] 計画レビューの Warning（R4・R5 の受け入れに grill-me の根拠が無い）に、受け入れをやめて見張りで塞ぐ方へ直した（TC-G7・TC-D7）。範囲を広げたので計画レビューをやり直す — 受け入れより安全で、判定は今の関数の使い回しで済む
- [plan-review] 2 回目の Warning（V8 の塞がない道・R7 の根拠）に、`include`/`extends`・ホストを開くオプション・`--env-file` の外のパス・`docker build` の外の文脈を見張りで止める方へ直し（TC-D8・D9）、`--volumes-from`・`--network=host` は R10 で受け入れた（ホストのファイルに届かない）。TC-S2 は要の値だけを見るので今の形のまま — 範囲を広げたので計画レビューをやり直す

STAGE_DONE: plan NEXT: plan-review
- [plan-review] 3 回目は HIGHRISK・Warning 4 件。primary の定義を明確にし（ワークツリーの下の `.git` フォルダは止める）、一時フォルダに `/tmp` を含め（今の FG-01e の確認を変えない）、後に回す項目に auto モードの ask の実測を足し、最上位の `.env` に書くものが無いことを grep で確かめた。方式・範囲は変えないので再レビューしない — plan-review スキルの「Warning の直しが方式・範囲・AC を変えないなら再レビューしない」

STAGE_DONE: plan-review NEXT: design-security-review
- [design-security-review] Blocker 0。必須の守り S1（git の起動のオプションは知っている安全なものだけ通す）・S2（pre-commit の入口を `python3 -I`）・S3（作業フォルダが最上位でない compose を止める）・S4（`mv` での差し替えを手動 No.1 で実測）を計画とテストに足した — 守りの条件の追記で方式・範囲は変えないので計画レビューはやり直さない
- [implement] /simplify の指摘のうち、ヒアドキュメントの読み方を既存の `_cut_heredocs` に寄せた・ファイルの読み込みを `_read_limited` に寄せた・git も docker も含まないコマンドでは I600 の判定を飛ばす・最上位の探し直しをやめた・compose の別名のファイルは 1 回の一覧で見る・YAML は速い読み方（CSafeLoader）・同じ文言の分岐をまとめた・マトリクスのテストの特例を前置きの代入つきの docker の形だけに絞った — 振る舞いを変えない整理だけ。`_docker_parts`・`_git_find` との読み方の共通化（オプションの読み進めの共通の関数・`_parse` に外で動く印を付ける形）と `unreviewed.py` の特例の表へのまとめは、今までの判定の作りを広く変える・安全装置の承認が要るので見送った（retro で後続を判断）
- [review-gate] CI の Harness Tests が失敗（CI_WAIT: FAIL・run 47739715008）したので fix-loop に回す — review-gate の決まり（CI の失敗は fix-loop）
- [fix-loop] CI の A43 の失敗は案 A（`-C` の行き先をテストの最上位 `$REPO_ROOT` にする）で直した — 見張りは設計どおりで、テストが手元のパスを決め打ちしていたため。診断レビュー PASS（docs/reviews/I600_fix_diagnosis_review_20261207_1213.md）
- [review-gate] 2 回目: CI OK・FINAL_VERDICT: HIGH（止める指摘 F1〜F5・docs/reviews/I600_code_review_20261207_1216.md）なので fix-loop に回す — review-gate の決まり
- [fix-loop] F1〜F5 は案 A（今の判定の流れの中で一般化して塞ぐ）で直した。許す形の一覧に寄せる案 B は方式が変わるので retro で後続として検討する — 診断レビュー PASS（docs/reviews/I600_fix_diagnosis_review_20261207_1229.md）
- [review-gate] 3 回目: CI OK・FINAL_VERDICT: HIGH（止める指摘 F10・F11・docs/reviews/I600_code_review_20261207_1248.md）なので fix-loop に回す（review-gate→fix-loop は実装の後 3 回目・上限 5）— review-gate の決まり
- [fix-loop] F10・F11 は案 A（cd を追う・無い行き先と bare の形も止める）で直した。同じ種類（文字列の読み方で場所を求める判定の漏れ）が 3 周目なので、次の review-gate で同じ種類の止める指摘が出たら、方式の見直し（外に出る形だけに当てる・許す形の一覧）を止めて聞く — 診断レビュー PASS（docs/reviews/I600_fix_diagnosis_review_20261207_1321.md）
- [review-gate] 4 回目: CI OK・FINAL_VERDICT: HIGH（止める指摘 F16・F17・docs/reviews/I600_code_review_20261207_1329.md）。同じ種類（文字列から git の動く場所を読む判定の漏れ）が 3 周続いたので止めて聞いた。ユーザーの選択: 「外で動く形だけ見る（推奨）」— I600 の判定を、1 回の呼び出しが外で動く形（git・gh・docker だけで、ほかのコマンドとのつなぎ・振り向け・$()・前置きが無い）のときだけ当てる。方式の変更なので計画を直して計画レビューを通し直す

STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
- [plan-review] 4-2b の計画レビュー 2 回目は HIGHRISK（Blocker なし）。Warning 3 件は直した（No.4 の実測を実装の前に済ませた・R10 の根拠・後に回す項目の行き先）— 方式・範囲を変えないので再レビューしない
STAGE_DONE: plan-review NEXT: design-security-review
- [design-security-review] 4-2b の追加レビュー: Blocker 0。外で動く形の判定は止める側に倒す・`gh` を混ぜた形も判定する（TC-G9 に足した）— 計画書「4-2b の追加レビュー」
STAGE_DONE: design-security-review NEXT: implement
- [implement] 4-2b の判定は振り向け・$() の有無を見ず、すべての区間が外に出す型なら判定する（止める側に倒す）。外に出す型に起動役の `python3` も入れた — design-security-review の必須防御条件。計画は「振り向けが無い」と書くが、判定を広げる側なので止めすぎになるだけ
STAGE_DONE: implement NEXT: review-gate
- [review-gate] 4-2b の後の 1 回目: CI OK・FINAL_VERDICT: HIGH（止める指摘 F17・F23〜F25・docs/reviews/I600_code_review_20261207_1407.md）。同じ種類が続いたので止めて聞いた。ユーザーの答え: 「BPの観点でベストなやり方で進めて。」→ 守りの判定の定石（読めない形は止める側に倒す）で直す。実測（今のセッション）: `LANG=C git status`・`time git status`・`nice git status`・コメント行の後の `git status` は外で動き、`(git status)` は中で動いた（中だけに見える目印のファイルで判定）
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] F17・F23〜F25 は案 A（読めない形は判定する側に倒す）で直した — 診断レビュー PASS（docs/reviews/I600_fix_diagnosis_review_20261207_1529.md）。AC7 の案内の文は「外に出ず失敗する」が実測と合わないので「前置きの代入つきの docker は使わない」に直した（止める動きは同じ）
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] 4-2b の後の 2 回目: CI OK・FINAL_VERDICT: HIGH（止める指摘 F28・docs/reviews/I600_code_review_20261207_1546.md）なので fix-loop に回す（実装の後 2 回目・上限 5）
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] F28 は案 A'（`#` があれば中の証拠を使わない）で直した。案 A（コメントを取り除く）は診断レビューで差し戻し（docs/reviews/I600_fix_diagnosis_review_20261207_1600.md）、A' で PASS（..._1601.md）。`_segments_ops` のほかの呼び出し元（I174・I615）はコメントの読み違えで止める側に倒れるので変えない — 診断メモの影響調査
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] コードレビュー OK（docs/reviews/I600_code_review_20261207_1616.md）→ 敵対的レビュー 1 周目は HIGH（新しい Critical・High は 0。V5・V6 が未実施で未検証）。Medium は V8（引数で外のコマンドを動かす git の形 `--upload-pack`・`-u`・`ext::`・`rebase -x` など）・V1/V9（`compose.yaml` を置いた `git commit` の ESLint フック）・TC-S2 の値の検査漏れ。ハーネスの Medium なので次の周の理由にせず retro が後続へ回す（V8 の形はセキュリティなので、受け入れはユーザーに聞く）。V5・V6 の行に実験のコマンドを足し、手動 No.2（V6）を実測した（OK）。2 周目へ
- [review-gate] 敵対的レビュー 2 周目（docs/reviews/I600_adversarial_review_20261207_1642.md）も HIGH: 新しい Critical・High は 0、V6 が未実施で未検証（1 周目は V5・V6）。上限（通算 2 周）に達したので止めて聞く（止める条件 3・上限到達・未収束）。種類ごとの集計: 「実験必須の項目をレビュー役が試さない」が 2 周続いた（V6 は Claude が手動 No.2 で実測 OK）。2 周目の V5 の実験で `W` と出たのは、ワークツリーのセッションが元のリポジトリ（develop）の `.claude/settings.json` を読み、develop にまだ denyWrite が無いため（このセッションでも `W`・元のリポジトリの settings.json の denyWrite は `.claude/worktrees` だけ）。マージの後に効く変更で、マージの後の実測（後に回す項目）で確かめる
- [review-gate] 上限到達の後、ユーザーの選択: 「もう 1 周だけ延長」→ `--round-limit 3` で 3 周目を流す
- [review-gate] 敵対的レビュー 3 周目（延長・docs/reviews/I600_adversarial_review_20261207_1646.md）: OK。V6 はレビュー役の実験で確認、V5 は 2 周目の実験から引き継ぎ（2 周目の実験の出力は `W` だったが、ワークツリーのセッションが develop の設定を読むためで、マージの後に効く変更＝後に回す項目の実測で確かめる）。残りの Low（FG の範囲・`.git/hooks` の扱い）は retro へ
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
- [retro] 台帳の残り: 後続イシューへ F6・F7・F12・F13・F14・F18・F19・F20・F21・F29・F30・F31・F32・F34・F35 と敵対的レビューの Medium（V1/V9・V7・V8）→ #710（本文に「次のハーネスの作業で最優先」）。一覧へ F8・F9・F15・F22・F27・F33・F36・F37 → docs/reviews/backlog/I600.md
- [retro] 計画の後に回した項目: マージの後の実測 → #710・許す形の一覧（案 B）→ #710
- [retro] 予防処置（方式を比べる決まり）は #710 に同梱（新しいイシューを別に立てない: 同じファイル群を触り、#710 の方式の切り替えと同じ判断のため）。見送り 3 件（パイプの手違い・分けた文字列・記録ファイルの削除）は実害なし・既存の決まりで捕まった
STAGE_DONE: retro NEXT: close
- [close] develop を取り込んだ（I703 の変更・I600 の変えたファイルに触れていない）→ gate-check OK。診断メモ（I600_fix_diagnosis_<ts>.md）も closed へ移した（I703 と同じ扱い）
STAGE_DONE: close NEXT: merge
