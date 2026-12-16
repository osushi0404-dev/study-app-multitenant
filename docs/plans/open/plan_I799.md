# I799 計画書: 受け入れ条件の文だけを直した直しでも、差分のレビューで止める指摘を見直す（I773 の台帳の F3・F4 も）

## 基本情報
- **計画書ID**: plan_I799
- **関連イシュー**: #799
- **Draft PR**: #800
- **作成根拠資料**: docs/issues/open/I799.md（起点イシュー・GitHub #799 の本文の写し）
- **実装後評価**: docs/reviews/open/I799_review.md
- **作成日**: 2026-12-17

## 1. 背景/目的
- I798 の grill-me（2026-12-17）で、原因の分かっている小さな直しだけを先に分けた。I773 の効き目の測定に混ざらないよう、変える範囲を最小にする
- 受け入れ条件（計画書・イシューの写しの中）の文だけを直した直しでも、差分のレビューが止める指摘（`STOP=ac:`）を見直し、1 周で閉じられるようにする
- 計画レビュー役と計画の手順書の、依存の脆弱性の扱いの食い違い（I773 の台帳 F3・F4）を無くす

### 調査結果
**原因の概要**: 差分のレビューには「計画書などの記録だけが変わったなら、レビュー役を呼ばずに前の結果を引き継ぐ」近道がある。受け入れ条件は計画書の中にあるので、受け入れ条件の文を直しても誰も見直さず、止める指摘が開いたまま残る。

**詳細**:
1. `scripts/claude/code-review.sh` 1263〜1272 行: 差分のレビュー（`REVIEW_KIND=delta`）で `changed_outside_records "$SINCE" HEAD` が 0（記録の場所の外が変わっていない）なら `NO_DELTA=1`。1442〜1451 行で、`NO_DELTA=1` のときはレビュー役を呼ばず「台帳は前の周のまま」の本文を作る。1315〜1318 行で組み込みの /code-review・/security-review も動かさない
2. `is_record_path()`（138 行）は `docs/{issues,reviews,tests,plans}/` の下（templates を除く）を記録の場所とする。計画書 `docs/plans/open/plan_I###.md` とイシューの写し `docs/issues/open/I###.md` はどちらも記録の場所
3. 受け入れ条件の未達は `STOP=ac:<番号>`（`.claude/agents/code-reviewer.md` 172・177 行。番号はイシューの受け入れ条件の上からの順番）。台帳の `blocking()`（794 行）で止める指摘になる
4. 台帳の更新（`ledger_update`・Python の `update`）は、前の台帳を写してから今回の FINDING 行を合流する。今回書かれなかった指摘は前のまま残る。差分のレビューの入力に見せる「止める指摘」は `ledger_blocking` の全部（1339 行付近）
5. 実例: I773 の review-gate 2 回目で、受け入れ条件の文を直した後も `STOP=ac:` が開いたままになり、手順書の側に文を足す直しをもう 1 周した（#798 のコメント）
6. F3: `.claude/agents/plan-reviewer.md` 66 行「新規パッケージ追加時に `pip-audit` / `npm audit` の実施予定が計画書に明記されているか」。`docs/runbooks/plan-writing-rules.md` 9 行（3) 影響範囲）は「依存の既知の脆弱性と検査の重大度は CI と pre-commit が毎回判定するので、計画に写さない」。指示が逆向き
7. F4（設定を読んで確かめた）: `.pre-commit-config.yaml` に依存の監査は無い。CI（`.github/workflows/ci.yml` 30〜32 行）の `pip-audit -r requirements.txt -r requirements-dev.txt` は全件で落ち、`npm audit --audit-level=high`（139〜140・199〜200 行）は high 以上だけで落ちる。毎日の定期監査（`.github/workflows/dependency-audit.yml`）が同じ条件で develop を見る（`docs/runbooks/dependency-audit.md` 11〜14 行）。手順書の「CI と pre-commit が毎回判定する」は pre-commit の分が誤り
8. 既存のテスト: `scripts/claude/tests/test_i202_ledger_cleanup.sh` の W4（記録の場所だけの変更でレビュー役を呼ばない）と FG-W4（`    NO_DELTA=1; echo "起点の後に` の行を壊す）が近道を固定している。この振る舞い（開いた ac が無いとき）は変えない
9. 高リスクの判定: 変えるファイルは `review-rules.md` の (b) の一覧（`guard_path_trigger()`・`review_mechanism_trigger()`）に当たらない。`code-review.sh`・`.claude/agents/`・`review-rules.md` は変更前の写しの版で動く（I593）ので、新しい振る舞いが効くのはマージの後

## 2. 受け入れ条件
- [ ] 差分のレビューで、起点の後に記録の場所の外が変わっておらず、計画書かイシューの写しが変わっていて、台帳に開いた `STOP=ac:` の止める指摘があるとき、レビュー役が呼ばれ、その指摘の状態（resolved／open）が台帳に反映される
- [ ] 上の見直しの回で、`STOP=ac:` 以外の止める指摘・台帳の残りの指摘の状態は、レビュー役が何を書いても変わらず、新しい指摘も台帳に入らない
- [ ] 開いた `STOP=ac:` が無いとき、または計画書とイシューの写しが変わっていないときは、今までどおりレビュー役も組み込みのレビューも呼ばずに台帳を引き継ぐ
- [ ] `.claude/agents/plan-reviewer.md` が、依存の脆弱性の監査の予定を計画に書くことを求めない（`docs/runbooks/plan-writing-rules.md` 3) と食い違わない）
- [ ] `docs/runbooks/plan-writing-rules.md` 3) の依存の監査の文が、実際の設定（pre-commit に依存の監査は無い・CI の pip-audit は全件・npm audit は high 以上・毎日の定期監査）と矛盾しない

## 3. 影響範囲
- Backend: なし
- Frontend: なし
- DB: なし
- Config/Infra: ハーネス（レビューの入口 `scripts/claude/code-review.sh`・計画レビュー役の定義・手順書 2 本・テスト 1 本の追加）。どれも変更前の写しの版で動くので、このイシューの review-gate は今の版で動く

## 4. 変更点一覧（具体）

### 修正アプローチ
- 近道（`NO_DELTA=1`）はそのまま残し、その中に「受け入れ条件の見直し」の回（`AC_RECHECK=1`）を作る。組み込みのレビューは動かさない（コードは変わっていない）。自作のレビュー役だけを呼び、計画書・イシューの写しの差分と、開いた `STOP=ac:` の指摘だけを見せる
- 台帳への合流は、見直しの対象の番号だけを受け付ける（スクリプトが決定論で絞る）。レビュー役が他の指摘を書き換えても台帳は変わらない。今までの近道の振る舞い（開いた ac が無い・計画書が変わっていない）は変えない
- F3・F4 は文の直しだけ

### 4-1. `scripts/claude/code-review.sh`
- **見直しの対象を選ぶ**: Python（`_LEDGER_PY`）に `ac_open` のモードを足す。台帳の `blocking()` が真で `STOP` が `ac:` で始まる行の番号を 1 行ずつ出す。シェルに `ledger_ac_open() { python3 -I -c "$_LEDGER_PY" ac_open "$1"; }` を足す
- **見直しの回を決める**（1267〜1272 行の `NO_DELTA` の判定の直後）: `NO_DELTA=1` で、`ledger_ac_open "$PREV_LEDGER_FILE"` が 1 行以上を出し、`git diff --name-only "$SINCE" HEAD -- "$PLAN_FILE" "$ISSUE_FILE"`（空のパスは渡さない）が 1 行以上を出すとき `AC_RECHECK=1`。番号の一覧は `$OFFICIAL_DIR/ac_ids` に書く。git の失敗は止める（`⛔` を出して exit 1。今の近道の前後の作りと同じ）
- **見せる差分**: `AC_RECHECK=1` のときの `GIT_DIFF` は `git diff "$SINCE" HEAD -- <計画書> <イシューの写し>`（100KB まで）。変更ファイル一覧もこの 2 つ
- **レビュー役への指示**（`CONTEXT` の「レビューの種類」）: `AC_RECHECK=1` のときは「受け入れ条件の見直し（記録の場所だけの直し）。見るのは下の計画書・イシューの差分と、次の止める指摘（STOP=ac）が直ったかだけ。各指摘について同じ id の FINDING 行を書き直す（STATUS=resolved か open）。ほかの指摘・新しい指摘は台帳に入らない」と書き、止める指摘の節には `ac_ids` の番号の行だけを出す（台帳の残りの節は出さない）
- **呼ぶかどうか**（1450 行付近の `if [ "$NO_DELTA" = "1" ]`。行番号は目安で、実装では文の目印で探す）: `NO_DELTA=1` かつ `AC_RECHECK=0` のときだけ今の「差分なし」の本文にする。`AC_RECHECK=1` はレビュー役を呼ぶ（失敗・時間切れ・空は今までどおり BLOCKER）
- **合流の絞り込み**: `ledger_update` に 6 番目の引数（任意・受け付ける番号の一覧のファイル）を足す。Python の `update` は、引数があるとき、一覧に無い番号の FINDING 行を合流しない（読み飛ばす）。`AC_RECHECK=1` のときだけ `$OFFICIAL_DIR/ac_ids` を渡す。番号の振り直し（`remap`）より前に絞る（振り直した番号で入り込まないように）
- 証跡（`GATE_EVIDENCE`）に「受け入れ条件の見直し: 計画書・イシューの写しだけの直しで、開いた STOP=ac（F1 …）をレビュー役が見直した」の 1 行を足す
- 組み込みのレビュー・`official_security_verdict` は `NO_DELTA` のまま（動かさない・判定は OK）。`REVIEW_COMPLETE`・`REVIEWED_COMMIT`・台帳の周の数え方は今までどおり
- 今の `    NO_DELTA=1; echo "起点の後に記録の場所の外は変わっていないため、レビュー役は呼ばずに台帳を引き継ぎます。"` の行は残す（`test_i202_ledger_cleanup.sh` の FG-W4 が壊す目印）。`AC_RECHECK=1` になったときは続けて「ただし受け入れ条件の止める指摘があり計画書・イシューが変わったので、レビュー役にその指摘だけを見直させます」を出す

### 4-2. `scripts/claude/tests/test_i799_ac_recheck.sh`（新規）
- `test_i202_ledger_cleanup.sh` の本体の通し（gh・claude のスタブ・一時のリポジトリ・`round`）と同じ作りで、計画書 `docs/plans/open/plan_I900.md` を develop に置いたリポジトリを使う。中身は auto_test の TC-01

### 4-3. `docs/runbooks/review-rules.md`
- 39 行「周が収束する」に 1 文足す: 差分のレビューで記録の場所の外が変わっていなければレビュー役を呼ばず台帳を引き継ぐ。ただし計画書かイシューの写しが変わり、台帳に開いた `STOP=ac:` があるときは、レビュー役にその指摘だけを見直させる（ほかの指摘は前のまま・I799）

### 4-4. `.claude/agents/plan-reviewer.md`（F3）
- 66 行「依存関係セキュリティ」を書き換える: 依存を足す・上げる計画は、Dockerfile のインストール対象・`docker-compose.yml` のビルドターゲットへの波及が影響範囲に書かれているかを見る。脆弱性の監査の予定は求めない（CI が毎回判定する・`docs/runbooks/plan-writing-rules.md` 3)）

### 4-5. `docs/runbooks/plan-writing-rules.md`（F4）
- 9 行の括弧の中を「依存の既知の脆弱性〔新しい依存も上げた依存も〕は CI（`ci.yml` の `pip-audit` は全件・`npm audit` は high 以上）と毎日の定期監査が判定するので、計画に写さない。基準の正は `docs/runbooks/dependency-audit.md`」にする（pre-commit を外す）

## 5. 実装手順（ステップ）
1. 4-1 の `ac_open` のモードと `ledger_update` の絞り込み（Python）→ TC-01 の A 群
2. 4-1 のシェルの見直しの回（ステップ 1 の後）→ TC-01 の E 群・FG 群、TC-02
3. 4-2 のテストを書く（ステップ 1・2 と並行してよい。先に書いて落ちることを見る）
4. 4-3〜4-5 の文の直し（ほかのステップと独立）
5. `docs/reviews/backlog/I773.md` の F3・F4 の行を消す（行が無くなればファイルを消す）

## 6. テスト計画
### 自動
- TC-01: 新しいテスト `test_i799_ac_recheck.sh`（台帳の関数と本体の通し・失敗の注入つき）
- TC-02: 近道の既存のテスト `test_i202_ledger_cleanup.sh`（W4・FG-W4 が今までどおり通る＝受け入れ条件 3 の回帰）
- 4-3〜4-5 の文の直しはテストにしない（手順書・レビュー役の文言の書き換えはレビューで見る・`plan-writing-rules.md`「決定論テストの対象の選び方」）
### 手動
- なし（振る舞いは TC-01・TC-02 が決定論で確かめる。文の直しはコードレビューで見る。同じことを見る手動テストは作らない・I659）

## 7. ロールバック
- この PR の revert だけで戻る（データ・設定・ほかのワークツリーへの影響なし）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 見直しの回で、レビュー役が ac 以外の止める指摘を resolved と書き、コードの穴が閉じたことにされる | 合流を ac の番号だけに絞る（4-1）。TC-01 の E2・FG で固定 | 回避 |
| R2: 計画書の受け入れ条件を緩めるだけで止める指摘を閉じられる（目的の穴を文で消す） | 受け入れ条件の変更は計画変更記録と計画レビューのやり直しの決まり（`plan-writing-rules.md`「計画変更記録の形」）が見る。今も記録の場所だけの直しで計画を変えられ、このイシューは見直しの機会を増やすだけで、新しく緩める道は作らない | 受け入れ |
| R3: 近道の今の振る舞い（開いた ac が無いとき）を壊す | 条件を AND で足すだけにし、TC-01 の E3・E4 と TC-02 で固定 | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ・本文）:
- 範囲は STOP=ac の見直しと F3・F4 だけ。I798 の組み直し（高リスクの範囲・周回の重さ・レビューの重なり）は入れない
- STOP=ac 以外の止める指摘と、記録の場所の外の変更の扱いは変えない
- F3 の向きは手順書 3) にそろえる（計画に写さない）
Claude が決めた（技術的な選択と理由）:
- 呼ぶ条件は「計画書かイシューの写しが変わった」（節を絞らない）— 受け入れ条件はイシューの写しと計画書の 2 か所にあり、節の境目を読む処理は壊れやすい。条件が広くても、見るのは ac の指摘だけなので費用は小さい
- 見直しの回は組み込みのレビューを動かさない — コードは変わっておらず、組み込みは受け入れ条件を見ない
- 合流の絞り込みはスクリプトで決定論にする（レビュー役への指示だけにしない）— R1 を指示の守りに頼らないため
- `ac_open` は `blocking()` を使う（STOP の文字だけで選ばない）— 止める判定と同じ集合にするため（止めない ac の行は見直さない）
- 新しいテストは別ファイルにする（`test_i202` に足さない）— `test_i202` は 787 行あり、CI の組の重みが偏るため
- plan-reviewer の行は消さずに書き換える — 依存を足す計画で Dockerfile・compose への波及を見る役目は残す価値がある（手順書 3) の前半と同じ）
- 一覧（`docs/reviews/backlog/`）の照合: 下の行
- 一覧 docs/reviews/backlog/I773.md F3: 同梱 — このイシューの範囲（4-4）
- 一覧 docs/reviews/backlog/I773.md F4: 同梱 — このイシューの範囲（4-5）
- 一覧 docs/reviews/backlog/I208.md F2・F5、I207.md F6・F7、I206.md F4、I212.md F2・F3・F4・F6、I227.md F1・F2・F4・F5・R1、I512.md F2・F3・F6・F14・F15、I547.md F5、I593.md F2・F4、I727.md F1（`code-review.sh`）: 残す — 近道と関係しない箇所。I773 の効き目の測定に混ざらないよう変える範囲を最小にする（I798 の設計確認メモ）
- 一覧 docs/reviews/backlog/I209.md F1、I708.md F3・F6、I659.md F4（`plan-writing-rules.md`）: 残す — 3) の依存の監査の文と関係しない
- 一覧 docs/reviews/backlog/I224.md F9、I223.md B1〜B4（`FILE=-`）: 残す — このイシューと関係しない（bot の停止・別イシューの実測）
Danger Ops（有無）:
- 無

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| なし | なし | 範囲は I798 の grill-me で分けた小さな直しだけで、後に回すものは無い（I798 の組み直しは #798 が持つ） |

## 計画変更記録
- 2026-12-17 plan-review: 計画書の記載: [1442 行の `if [ "$NO_DELTA" = "1" ]`] → 採った方法: [1450 行付近・行番号は目安と明記] — 理由: 計画レビューの Warning（行番号のずれ）。100KB を超える差分のテストは足さない（レビュー役の失敗は BLOCKER で安全側・計画書だけの差分が 100KB を超えることは普通ない）。計画レビューのやり直し: 不要（findings への対応の追記だけ）

## レビュー結果
- [20261217_0317 判定: ✅ 完了](../../reviews/I799_plan_review_20261217_0317.md)
