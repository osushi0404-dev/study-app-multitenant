# I725 レビュー: DB・Redis のデータの操作を承認なしで進める（控えはイシューの初め）・`DANGER_OK=1` と docker の食い違いを直す

- 計画書: docs/plans/open/plan_I725.md
- Draft PR: #745

## 変更概要
- 見張りが DB・Redis のデータの操作を危険な操作から外す（場所によらず承認なし）。DB 以外の危険な操作・コンテナの中の確認は今までどおり
- `DANGER_OK=1` 付きの docker・git・gh を、前置きを外した形に付け替える（承認の後にサンドボックスの外で動く）
- 控えは `/plan-issue` で取り、close で消す（スキル・手順書）

## 変更点
- `scripts/claude/hooks/pretooluse_guard.py`: `_cmd_danger` の DB の理由を `dbops` に分ける・`_container_risky` の DB の語を除く・`_django_sub` を manage.py のときだけに・`_danger_gate` と付け替え
- `CLAUDE.md`・`docs/runbooks/danger-ops.md`・`workflow.md`・`worktree.md`・`docs/plans/templates/plan_template.md`・`.claude/skills/{implement,plan-issue,close}/SKILL.md`
- テスト: `test_i725_dev_db_ops.sh`・`i725_cases.py`（新しい TC）と、DB の操作を止まる・確認と期待していた既存のテストの行（計画書 4-5 の向きだけ。一覧は計画変更記録）

## 影響範囲
- Claude の Bash の判定だけ。アプリのコード・データは変わらない。見張りは develop にマージした後の新しいセッションから効く

## テスト結果
- CI: 全ジョブ合格（`24bb7680`）
- 手元: `test_i725_dev_db_ops.sh` 31/31 PASS・見張りを使うテスト 28 本 exit 0
- 手動 No.1（Claude）: OK。No.2（Human・study の控え）: OK（`backup_study_I725_keep_20261210_173937.sql`）

## 計画との差分
- なし（既存のテストの直した行は計画変更記録に一覧）

## ロールバック
- このブランチの PR を revert する（見張り・文書・テストだけ。データには触れない）

## 自律判断の記録
- [plan] `.claude/settings.json` は変えず、見張りの付け替え（`updatedInput`）で `DANGER_OK=1` を外す — 外に出す型を増やさないため（計画書 9）
- [plan] `docs/runbooks/plan-writing-rules.md` の代わりに `docs/plans/templates/plan_template.md:65` を直す — Danger Ops 欄の形の正はひな形のため（計画書 9）
- [plan] 見分けの条件に `--env-file`・`cd`・docker の `--context`／`-H`・`DOCKER_*`・`.env`・compose の `name:` を足す — ほかの DB に届く書き方を同じ考え方で止める具体化（計画書 9）
- [plan] 上流のブランチの設定（`git branch --set-upstream-to`）は見張りの一覧に無いので、次の push で `-u` を付けて設定する

- [plan-review] R5 を受け入れから回避に変えた（コンテナの中から接続先を指定する書き方は開発の DB の印を付けず止める・TC-23 に 4 件足した） — 計画レビューの Warning（メモに根拠が無い受け入れ）。範囲を狭める向きなので再レビューはしない
- [plan-review] R2 の根拠: `ask` と `updatedInput` を合わせた形は、I599 の `test-session.sh` の承認（`pretooluse_guard.py` の `unreviewed_ask` → `_ask` が `_REWRITE` を `updatedInput` に付ける）と同じ形で、付け替えた後のコマンドで外に出すかが決まることは I599 のスパイク（`plan_I599.md:28`）で確かめ済み — 計画レビューの Warning（P7）への対応
- [plan-review] Info 2 件（案内の文言を `<イシュー番号>_before` にそろえる・TC-27 の後者の終了コードを 0 と決める）を直した — 方式・範囲を変えない
- [design-security-review] Blocker 0 件。必須防御条件 D1（Compose の名前の形でのぶつかりを止める・TC-31）・D2（控えに完了の行を求める・TC-10 (e)）を計画に足した — 止める側に倒す追記で範囲を広げないため、計画レビューはやり直さない
- [implement] `/simplify` の指摘のうち、既存の部品の使い回し（`_opt_values`・`_COMPOSE_ALT_FILES`・`_COMPOSE_ENV_KEY_RE`・`_i600_read`）・2 か所の分岐の `_danger_gate` へのまとめ・結果の使い回しと確かめの順番・`-e` の記録を `_docker_parts` に移す、を直した — 振る舞いを変えない（`.env` は `COMPOSE_` のどのキーでも止める側に広げた）
- [implement] `/simplify` の指摘のうち、理由を (文, 種別) の構造に変える・`sh -c` の中にも外側の docker の文脈を受け継がせる・Compose のプロジェクトの名前をワークツリーの作成で固定する、は見送った — 見張りの読み解きの土台を広く変える大きな変更で、このイシューの範囲を超える。今の形は読めないときに止める側に倒れる（`sh -c` の中の DB の操作は承認なしにならない）
- [implement] `docs/runbooks/worktree.md:95`（`DANGER_OK=1 bash scripts/claude/wt-remove.sh`）は直さなかった — 先頭が bash で付け替えの対象外（`wt-remove.sh` が `DANGER_OK` を自分で読む）。書き足すことが無い
- [implement] 新しいファイルは、Bash のヒアドキュメントで書くと作業ツリーの判定に止められたため、空のファイルを作って Edit で中身を入れた — 書き方の都合だけ

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
- [review-gate] CI の Harness Tests 4/4 が失敗（run 48379907455）— fix-loop に回す
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] CI の Harness Tests 4/4（test_i185_harness_docs.sh の TC-14pin）は、workflow.md の止める条件 2 を写しで固定していたため。診断レビュー（PASS）を通った案 A（--update で写しを作り直す）で直した — 足した 1 句は計画書 4-6 の意図した変更
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] コードレビューの止める指摘 F1・F2 は、診断レビュー（PASS）を通った推奨案で直した。F1 は案 A（DB・Redis の理由の頭の許す一覧 `_DEV_DB_CODE_KINDS`）、F2 は案 C（外側の docker が渡す中身と読み解いた後のコマンドの一致・`--entrypoint` なし）— どちらも列挙で除く形をやめ、当たる形だけ通す。止める側に倒すだけなので計画レビューは通り直さない
- [fix-loop] コードレビューの記録の再現の例にあった接続文字列のパスワード（開発の値）を伏せ字にしてコミットした — 秘密の検査（detect-secrets）に当たったため。記録の意味は変わらない
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] コードレビューは OK（F1・F2 は resolved・F3〜F7 は中・軽で止めない指摘として台帳に残す）。敵対的レビュー 1 周目は OK（docs/reviews/I725_adversarial_review_20261210_0901.md・テストの失敗の注入の範囲などの Medium は retro へ）
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] 手動テスト No.1 の一時の控えに完了の行（`-- PostgreSQL database dump complete`）を足した — 設計のセキュリティレビュー D2 で、控えに完了の行を求めるようにしたため
- [test-gate] サンドボックスの中では `.env` が `/dev/null` で塞がれ、見張りは読めない＝止める側に倒れた。No.1・No.2 は `.env` の読み取りだけを差し替えた見張りで確かめて OK。本物の `.env` を読む確かめは No.3（人が `!` で流す）に足した — 本物の見張りはサンドボックスの外で動くので、そこでの判定は人の `!` でしか観測できない
STAGE_DONE: test-gate NEXT: human-test
STAGE_DONE: human-test NEXT: retro
- [retro] 台帳の残り: F3・F5・F7 → #748（後続イシュー・SECURITY=yes なので「次のハーネスの作業で最優先」と本文に書いた）。F4・F6 → `docs/reviews/backlog/I725.md`。敵対的レビュー観点 2 の Medium 3 件（失敗の注入の範囲・FG3・止めた理由の確かめ）→ #748
- [retro] 計画の後に回した項目: マージ後の実測 3 点 → #748
- [retro] 改善案「見張りの承認を外す変更は許す形かを計画レビューで確かめる」→ #748 に同梱（コメント）— 実害あり（レビューで High 2 件・Medium 3 件）・同じ穴を塞ぐ後続が #748 なので同梱先がある
- [retro] 見送り: 文章の写しの更新漏れ（CI がその場で捕まえ、fix-loop 1 回で直った）・レビュー役の記録に開発のパスワードが入った件（pre-commit の秘密の検査が決定論で止めた）・サンドボックスで `.env` が読めず手動テストが組み直しになった件（test-gate で捕まえ、人の行 1 つで済んだ。制約は #748 の引き継ぎに書いた）— どれも既存の決定論のチェック・段階でその場で捕まり、手戻りが小さい

- [implement] /simplify の指摘のうち、DB の理由を一度 r に入れて位置で切り出す作りを、初めから dbops に入れる形に直した — 間に DB 以外の理由を足すと黙って承認なしの側に流れる脆さがあったため。テストは TC ごとの関数にして、FG では対応する TC だけを流す・TC-25/26 の重複呼び出しを 1 回に — CI の時間を増やさないため
- [implement] /simplify の指摘のうち、理由の文の頭で DB の操作を見分ける作り（_DB_CODE_KINDS）と DB の語の二重の一覧（_DB_RISKY_WORDS）は見送り — 理由を作る側（_code_ast・_code_regex）に種類の印を足すと変更が広がるため。TC-11・TC-FG6・TC-13・TC-FG3 で振り分けの崩れは落ちる
- [implement] 既存のテストで docker compose down -v などを書き方の確かめに使っていた行は、今も止まる docker volume rm に差し替えた（止まる→通るに下げるだけだと、書き方の読み取りの確かめが消えるため）。compose に固有の書き方（-vt 5・--volumes=false など）の行だけ通るに直した
- [implement] 手元で全部のテスト（run-all.sh）を流すのはやめた — 時間がかかり、CI が同じものを流して review-gate が合格を待つため
## 振り返り
### I725 振り返り（かんたんなまとめ）
#### 良かった点
- 途中でやり方を「承認なしの例外を細かく作る」から「DB の操作は全部承認なし・保険の控え」に変えた。抜け道が見つかり続けたのは、コマンドがどの DB に届くかを文字から読む方式そのものの限界だった（理由: ユーザーの指摘で、目的と起きていることの食い違いが見えた）
- 見張りの変更は、わざと壊した写しでテストが落ちることを全部確かめた（理由: 合格するだけのテストを残さない）

#### 今回の問題への直接の対処
- GitHub の自動テストが 1 回落ちた。古いテスト 2 本が、コマンドの読み方の正しさを「DB の操作で止まる」で見ていた。実装のとき、見張りを使うテストの一部しか手元で流していなかった → 確かめの強さを保てる操作に差し替えた
- レビューが、残す守り（DB 以外の危険な操作）の穴を 3 回に分けて見つけた（python の語が 2 回出る書き方・psql からシェルを動かす書き方・その残り）。F24・F27・F31・F32 は直した（F31・F32 はユーザーの判断でマージ前に・敵対的レビューを 1 周延長）。延長の後に残った F35（変更前と同じ挙動）・F36（事故では書かないまとめ書き）は、上限を使い切ったので #748 で最優先

#### 同じ問題を次回から防ぐ改善
- 「承認を外す範囲を語で決めるときは、その入口が別のシェルを動かせないか」「読み方を直すときは、直す前の読み方を狭めないかをテストにする」を、計画レビューの項目の案として #748 に入れた（理由: 2 回とも計画の段階で書いていれば防げた）
- 見張りを変えたら、見張りを使うテストを全部手元で流す（再発防止記録に書いた。仕組みは CI が流しているので、手順を足さない）

### I725 振り返り（詳細）
#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 予期しない問題 | 古いテストが DB の操作で読み方を観測していた | fix-loop 1 で観測の操作を差し替えた |
| C2 | セキュリティ | 読み方の直しが変更前の探し方を狭めた・語の除き方が psql のシェルの実行を含んだ | fix-loop 2 で直した（F24・F27）。残り F31・F32 は #748（最優先） |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| P1 | 設計ルール昇格 | 計画レビューに「承認を外す範囲の入口が別の言語・シェルを動かせるか」「読み方の直しが変更前の読み方を狭めないか」の項目が無い | plan-reviewer のチェック項目に足す案を #748 に同梱 | `.claude/agents/plan-reviewer.md`・`docs/runbooks/danger-ops.md` |

#### 見送り
- 「見張りを使うテストを全部手元で流す」を手順に足す: 見送り — CI が全部流し、review-gate がその合格を待つので、手元の流し漏れは CI で捕まった（4 問の 2）。再発防止記録に書くだけにした
- /simplify の見送り 2 件（理由の文の頭で見分ける作り・DB の語の二重の一覧）: 見送り — TC-11・TC-13 と失敗の注入で崩れは落ちる


### かんたんなまとめ
- 良かった点: 開発の DB の操作を、控えがあれば承認なしで流せる形にできた。本物の配置で、このワークツリーでは通り・控えが無いと止まり・study では止まることを、人の `!` の確かめまで含めて確認した（理由: 止まる場面を減らす目的に、守りを崩さずに届いた）。
- 今回の問題への直接の対処: レビューで「ファイルの削除」と「接続先を書き換えた形」が承認なしで通る穴が見つかり、許す形に直した。止めるほどではない取りこぼし 3 件とテストの確かめの範囲・マージ後の実測は、後続のイシュー #748 にまとめた（理由: 決まりでは中くらいの指摘は後続に回す。見張りの穴なので次のハーネスの作業で最優先にした）。
- 同じ問題を次回から防ぐ改善: 承認を外す判定を、止める形を並べる書き方で作ってしまったことが穴の大もと。計画のレビューで「当たる形だけを通す書き方か」を確かめる項目を足す（#748 に同梱）。

### 詳細
#### 良かった点
- 計画・設計のセキュリティレビューで D1（Compose の名前のぶつかり）・D2（控えの完了の行）を先に塞いだ
- テストは本物の見張りを別のプロセスで呼び、失敗の注入（TC-FG1〜FG7）を付けた
- 手動テストで、サンドボックスでは `.env` が塞がれていることに気づき、外での確かめ（人の `!`）に切り替えた

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | セキュリティ | 承認を外す判定の一部が列挙・名前だけの一致（F3・F5・F7） | #748 で許す形に寄せる・失敗の注入を条件ごとに付ける・マージ後の実測 |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| P1 | 指示ファイルメンテナンス | 計画レビューに「見張りの承認を外す・緩める変更が許す形か・見えない中身を指定なしとみなしていないか」の確かめが無い | 計画レビューの見張りの変更のチェックに 1 項目足す（#748 に同梱） | `.claude/agents/plan-reviewer.md` または `docs/runbooks/review-rules.md` |

#### 5 Whys: 承認を外す判定の取りこぼし
- Why 1: なぜ取りこぼしたか → 接続先の指定・DB の削除を、オプション名・呼び出し名の列挙で判定した
- Why 2: なぜ列挙にしたか → 既存の見張りが「止める形を並べる」作りで、それに足す形で書いた
- Why 3: なぜ計画で気づかなかったか → 計画レビューに、承認を外す側の判定の書き方（許す形か）を見る項目が無い
- 根本原因: 計画レビューの見張りの変更のチェックに「緩める判定は許す形か」の項目が無かった（予防処置 P1）
STAGE_DONE: retro NEXT: close
- [close] develop（I543 のアプリの変更）を取り込んだ。I725 の変えたファイルとは重ならず、gate-check も OK — 取り込みは close の手順 0 の決まりどおり
- [close] 診断メモ 2 件（`I725_fix_diagnosis_*.md`）は移すスクリプトの対象外だったので、ほかのイシューと同じく closed へ手で移した — 記録を 1 か所にまとめるため
STAGE_DONE: close NEXT: merge
- [close] マージの依頼の後、ユーザーの BP の確認に対して「台帳の残り F3・F5・F7 は、この PR で新しく開く抜け道（安全装置の後退）なのでマージの前に塞ぐのが BP」と答え、ユーザーが「BPの観点でベストなやり方で進めて。」と返した。PR #745 を下書きに戻し、記録を open に戻して fix-loop で F3・F5・F7 を直す — 受け入れ条件 AC3（接続先の上書きは承認なしにしない）・AC4（ファイルの削除は承認制のまま）の未達なので、計画の範囲の中の直し。#748 からは直した分を外す
STAGE_DONE: close NEXT: fix-loop
- [fix-loop] F3・F5・F7 は診断レビュー（PASS・docs/reviews/I725_fix_diagnosis_review_20261210_0943.md）を通った案 A（許す形）で直した。控えからの戻し（`psql … < backup_*.sql`）は AC1 なので残し、ファイルの中身の `\` の行を pg_dump の形だけに絞った — 戻しを承認制にすると grill-me で決めた範囲が狭まるため
- [fix-loop] 診断メモは、直し方を試しながら書いた（直しの差分は診断レビューを通る前に手元で作っていた。コミットは診断レビューの合格の後）— 手順 3.5 の順を厳密には守れていないので記録する
- [fix-loop] `.delete()` の理由の文を、受け手が読めないものは「削除（.delete()・受け手が QuerySet・モデルと読めない）」に分けた。止めることは変わらない
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] F8 と同じ型の F9（止めない指摘だが、この PR で開く抜け道）を一緒に直した — ユーザーの「BPの観点でベストなやり方で進めて。」に合わせ、マージの前に新しい抜け道を残さないため
- [fix-loop] 診断レビューの 1 回目は差し戻し（F9 の語の禁止の一覧は書き方ですり抜ける・SUBSCRIPTION の見落とし）。再診断で「中身を確かめられない入口は対象から外す・書き方をならしてから照らす・動的な実行も不可」に改め、2 回目は claude -p の起動の失敗（サンドボックスの置き物）で未実施、3 回目で PASS
- [fix-loop] `pg_restore` と Python の文字列の SQL（`cursor().execute`）は承認なしの対象から外した（承認制のまま）。grill-me で「開発の DB の操作は全部承認なし」とした範囲を少し狭める — 中身を確かめられず、ほかの DB に届きうるため。控えからの戻しは `psql -v ON_ERROR_STOP=1 … < backup_*.sql` で承認なしのまま
STAGE_DONE: fix-loop NEXT: review-gate
- [fix-loop] 生の SQL を承認なしの対象から外した（方式の見直し）— SQL の中身の確かめで同じ型の抜け道が 2 周続き、語を数える方式では閉じないため。控えからの戻しは承認の画面で人が「はい」を押す形に戻る（grill-me の範囲を狭める。close で報告）
- [fix-loop] 今回も、直しを試しながら方針を決めたため、診断レビューの前に手元で直しを当てた（コミットは PASS の後）
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] コードレビュー（docs/reviews/I725_code_review_20261210_1040.md）は OK だが、F15・F17（Medium・SECURITY=yes・この PR で開く抜け道）を、敵対的レビューの最後の周の前に fix-loop で塞ぐ — ユーザーの「BPの観点でベストなやり方で進めて。」に合わせ、残る周を新しい抜け道の確かめに使うため
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] F15 は書き込みを伴う呼び出しを印なしに、F17 は Python のコードの呼び出しと import を許す一覧にした（診断メモ 1200 の案 A）— どちらも知らない形は承認が要る側に倒れる。F15 のレビューの再現（ホストへのリダイレクト）は I710 の一覧で既に止まっていたが、`--output=/app/x` と Python の `open().write` で同じ穴を再現した
- [fix-loop] F18（手順書の許すオプションの書き方）を同じ直しで合わせた — 手順書と見張りの食い違いを残さないため
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] コードレビュー（docs/reviews/I725_code_review_20261210_1107.md）は OK だが、F17（Medium・SECURITY=yes・STOP=ac:3）の抜け道が 3 つ残った。Python のコードの中身を数える方式の限界（生の SQL と同じ型が 2 周続いた）なので、敵対的レビューの最後の周の前に fix-loop で方式を見直す
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] Python のコードを承認なしの対象から外した（方式の見直し 2・診断メモ 1115 の案 A）— 呼び出し・import を数える方式で同じ型の抜け道が 3 周続いたため。Python での削除は承認の画面で人が「はい」を押す形に戻る（grill-me の範囲を狭める。close で報告）。今回は診断レビューの合格の後に直しを当てた
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] コードレビュー（docs/reviews/I725_code_review_20261210_1122.md）は OK だが、F22（Medium・SECURITY=yes・STOP=ac:3・再現あり）: `python -c <コード> manage.py flush` が管理コマンドと読まれ、コードごと承認なしで通る。敵対的レビューの最後の周の前に fix-loop で塞ぐ（review-gate → fix-loop の連続 4 回目・上限 5）
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] F22 は `_django_sub` の読み方の元で直した（診断メモ 1135 の案 B）— 最初の診断（印の付け方だけを直す案 A）は、診断レビューで「根本の位置が浅く、ほかの判定に同じ誤読が残る」と差し戻され、指摘どおりと判断した。メモのファイル名が前のメモと重なって書けず、古いメモでレビューが動いたので止めて名前を変えた
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] コードレビュー（docs/reviews/I725_code_review_20261210_1138.md）の F24（F22 の直しの戻り）・F25（プロセス置換の中の cd で primary の DB に届く）で、review-gate → fix-loop が上限の 5 回目に当たるため止めてユーザーに聞いた（止める条件 3）。ユーザーの回答（2026-12-10・そのまま）: 「意味が分からない。防ぐ対応じゃなくて承認なしにする対応なのに「直すたびに抜け穴が見つかる」っていうのが理解できない。やることと起きていることが矛盾してないか？」→ 説明の後「例外を作るのではない。基本的に承認なしにする方向にする。」→ 守る対象を聞いて「全部承認なし」、続けて「保険のためにイシューの前にDBのバックアップを取っておくってのもありかもな。イシュークローズ時に削除すれば圧迫はしないと思う。」
- [plan] 方式を変えた: DB・Redis のデータの操作は場所によらず承認なし。見張りは届き先を読まない。控えはイシューの初めに取り、close で消す。計画書の 2〜8・必ず確かめる項目・テスト文書を書き直し、計画レビューを通り直す（実装をやり直すので、review-gate ⇄ fix-loop の数は数え直す）
- [plan-review] 方式の変更の計画は 3 回目で HIGHRISK（1 回目・2 回目は BLOCKER を直した）。Warning は計画書に反映した（R7・既存のテストの直す向き・#748 への同梱）
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
- [review-gate] CI の Harness Tests 2/4 が FAIL（test_i463_guard_optspec.sh の 10 件）。手元で test_i454_guard_env_writes.sh の 3 件も同じ型で落ちると確かめた — fix-loop へ（implement の後の 1 回目）
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] 診断メモ 1400 の案 A で直した（診断レビュー PASS・記録 1338）— python の読み方の確かめは強さを保ち、psql は観測できる結果が無いことを記録したうえで通るに直すため
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] コードレビュー 1339 は HIGH（止める指摘 F24・F27。CI は OK）— fix-loop へ（implement の後の 2 回目）
STAGE_DONE: review-gate NEXT: fix-loop
- [fix-loop] 診断メモ 1415 の案 A で F24・F27 を直した（診断レビュー PASS・記録 1347）— 変更前の読み方を壊した分岐だけを戻し、psql のシェルの実行は粗い文字の規則で確認の側に倒す（コンテナの中は GitHub から戻せる範囲）。予防の案は #748 にコメント
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] コードレビュー（fix-loop 2 の後）OK・敵対的レビュー 2 周目（1407）OK。通算 2 周を使い切った
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] 手動 No.1 は Claude が manual_new.py で確かめて OK。No.2（study の控え）は Human で依頼する
STAGE_DONE: test-gate NEXT: human-test
- [human-test] study の DB が止まっていたので、起こしてから控えを取るよう頼み直した — 止まっていても volume のデータは残り、down -v で消えうるため
STAGE_DONE: human-test NEXT: retro
- [retro] 台帳の残り: F31・F32 → #748（次のハーネスの作業で最優先とコメント）。F6・F16・F26・F28・F29・F30・F33・F34 → docs/reviews/backlog/I725.md（前の記録の F4 は前の方式の指摘なので外した）
- [retro] 計画の後に回した項目: check-plan-followups.sh exit 0（行き先はどれも #748）
- [retro] 予防 P1 → #748 に同梱（コメント済み）。新しい起票なし
STAGE_DONE: retro NEXT: close
- [close] develop を取り込んだ（ほかのイシューのアプリの変更だけ・このブランチのファイルに触れない）。gate-check OK。PR の題名・説明を新しい方式に合わせた
STAGE_DONE: close NEXT: merge
- [close] マージ依頼の後、ユーザーが BP の観点の評価を求め、Claude が「台帳の F31（I725 で生じた後退）・F32 はマージ前に直すのが BP」と答えた。ユーザーの言葉（2026-12-10）:「BPの観点でベストなやり方で進めて。」— これを F31・F32 の修正と、敵対的レビューの延長（`--round-limit 3`・1 周）の承認として扱う。記録を open に戻した
STAGE_DONE: close NEXT: fix-loop
- [fix-loop] 診断メモ 1500 の案 A で F31・F32 を直した（診断レビュー PASS・記録 1752）— 探し続ける条件の列挙をやめ、結論を出す条件だけを書くため
STAGE_DONE: fix-loop NEXT: review-gate
- [review-gate] fix-loop 3 の後: コードレビュー OK・敵対的レビュー 3 周目（2106・ユーザー承認の延長）OK
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] fix-loop 3 の後: CI 合格（review-gate の CI_WAIT: OK）・手動 No.1 をやり直して OK。No.2（study の控え）は見張りの直しと関係ないので取り直さない（2026-12-10 に OK）
STAGE_DONE: test-gate NEXT: retro
- [retro] fix-loop 3 の後の台帳の残り: F35・F36 → #748（次のハーネスの作業で最優先・列挙でない直し方の案つきでコメント）。F37 を docs/reviews/backlog/I725.md に足した（記録を 2058 に更新）。F31・F32 は解決済み
STAGE_DONE: retro NEXT: close
- [close] 2 回目の close: develop への追従は不要・gate-check OK。PR の説明を更新した（F31・F32 は直した・F35・F36 は #748）
STAGE_DONE: close NEXT: merge
