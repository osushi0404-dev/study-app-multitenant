# I725 レビュー: 開発の DB の操作を承認なしで進める（控えの確かめつき）・`DANGER_OK=1` と docker の食い違いを直す

- 計画書: docs/plans/open/plan_I725.md
- Draft PR: #745

## 変更概要
（実装後に記入）

## 変更点
（実装後に記入）

## 影響範囲
（実装後に記入）

## テスト結果
（test-gate で記入）

## 計画との差分
（実装後に記入）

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
