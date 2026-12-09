# I733 レビュー: Backend Tests を速くする（pytest の並列化とハーネスの組の重さの直し）

## 変更概要
- CI の Backend Tests で pytest を 4 つのプロセスで並列に流す（pytest-xdist）。並列のプロセスごとに Redis の DB を分け、テストのときだけパスワードの計算を軽くする。ハーネスの組の重さを CI の実測に合わせる

## 変更点
- `.github/workflows/ci.yml`: Backend Tests の `Run pytest` を `pytest -n 4` に（1 行）
- `backend/requirements-dev.in`・`backend/requirements-dev.txt`: pytest-xdist 3.8.0（と execnet 2.1.2）をハッシュつきで追加（`compile-requirements.sh` で作り直した）
- `backend/core/settings_test.py`（新規）: `core.settings` を読み、キャッシュの Redis の DB を並列のプロセスごとに N+1 に替える・`PASSWORD_HASHERS` を MD5 に
- `backend/pytest.ini`: `DJANGO_SETTINGS_MODULE = core.settings_test`
- `backend/core/tests/test_I733_test_settings.py`（新規）: TC-01・TC-02
- `scripts/claude/tests/shard-weights.txt`: CI の値（17 本）に替えた。試算で 4 組が 196〜208 秒
- `docs/reviews/backlog/I727.md`: 同梱した F4 の行を消した
- （fix-loop）`scripts/claude/tests/guard_bash_oracle.py` に `--part K/N`・`--list`、`test_guard_bash_oracle.sh` を part 1/2・新しい `test_guard_bash_oracle_2.sh` を part 2/2、和を確かめる `test_i733_oracle_parts.sh`（TC-03）、`shard-weights.txt` を 2 回の CI の大きい方に直し直した（試算で 4 組とも 223 秒）、`docs/runbooks/danger-ops.md` の見張りを直したら流すテストに 2 本目を足した

## 影響範囲
- Backend: テストの設定と開発用の依存だけ（アプリのコード・サーバーの設定 `core/settings.py` は変えない）
- Frontend/DB: なし
- Config: CI の 1 行・ハーネスの重さの一覧。手元のイメージは作り直すと pytest-xdist が入る

## テスト結果
- 自動: TC-01・TC-02 を手元で Red → Green・失敗の注入も確かめた（`docs/tests/open/I733_auto_test.md`）
- 手動（2026-12-10 test-gate・run 48324438676 の 3 回・9d18f037）: 1・3〜8 は OK。2 は 3 回中 1 回（2 回目 275 秒）が 270 秒を 5 秒超えた（実行環境の速さのぶれ）
- 手動（2026-12-09 test-gate・run 48309833504 の 1 回目・分割の前）: 4〜8 は OK。1 は 1 回分だけ OK（Backend Tests 88 秒）で、`gh run rerun` が GitHub App の権限不足（`Resource not accessible by integration`）で使えず 2・3 回目が取れない。2（一番遅いジョブ 280 秒 > 270 秒）・3（組の差 114 秒 > 90 秒）は NG — 組 1/4 の `test_guard_bash_oracle.sh` 1 本が 259 秒（計画の調査では 208 秒）で、重さの一覧では縮まない

## 計画との差分
- なし

## ロールバック
- `ci.yml` の `-n 4` を外す・`pytest.ini` を `core.settings` に戻す・`settings_test.py` と新しいテストを消す・`requirements-dev.*` から pytest-xdist を外す・`shard-weights.txt` を戻す

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan-review] 計画レビュー（20261209_1900・HIGHRISK）の Warning 5・Info 2 を計画書・テスト文書に反映し、再レビューはしない — 方式・範囲・受け入れ条件の中身を変えない追記・数の固定だけのため（計画変更記録）
- [plan-review] ユーザーの承認: `.github/workflows/ci.yml` の変更と pytest-xdist 3.8.0 の追加（2026-12-09・止めて聞く条件 2）
- [design-security-review] Blocker 0・High 0・Medium 1（テスト用の MD5 が本番に入らないこと）・Low 3。どれも計画の既存の守り（R7・V1・V3・ハッシュつきの固定）で塞がっているので計画は変えない — 必須の条件を計画書の「セキュリティレビュー結果」に書いた
- [implement] 手元の backend のイメージを作り直した（`pip-compile: not found` で依存の固定を作り直せなかったため・`docs/runbooks/dependency-audit.md` の案内どおり）— 計画の手順 5 を先に行った
- [implement] 重さの一覧の `test_i727_harness_shard.sh` を 8 秒にした（計画は「7 秒以上の 16 本」）— 前の重さで組 1/4 に入り、組 1/4 の CI の上位（最小 8 秒）に出ていないので CI では 8 秒以下。手元の 38 秒のまま残すと偏る・消すと既定の 2 秒になり実際より軽く見積もるため、上限の 8 にした
- [implement] /simplify（再利用・簡潔さ・効率・深さの 4 観点）: 採った — `settings_test.py` の URL の付け替えを `urlsplit` で道の部分だけ替える形に（DB の番号の無い URL・問い合わせつきの URL でも壊れない）・明示の `import CACHES` に理由のコメント。見送った — TC-01 の期待値を `worker_redis_location` で作る案（確かめる対象の関数で答えを作るとなぞりになる・V2）／並列でないときも DB 0 から離す案（計画 R3 で「並列にしない手元の pytest は今までどおり DB 0」と決めた振る舞いを変える）／`-n auto`（公開リポジトリの `ubuntu-latest` は 4 CPU で、auto は物理コア数になりうる・計画 9）
- [review-gate] code-review.sh（REVIEWED_COMMIT 40df45e5・FINAL_VERDICT OK・REVIEW_COMPLETE YES）と adversarial-review.sh（REVIEWED_COMMIT 8324769a・1 周・VERDICT OK）は前のセッションで終わっていたので流し直さず、敵対的レビューの PR コメントと結線だけ行った — 後に足したのは記録のコミットだけで、流し直しても周を使うだけのため。台帳の F1（Low・`?db=`/`unix://` の URL）は止める指摘ではないので retro へ
- [test-gate] 手動テスト 2・3 の NG と 1 の流し直し不可を記録して fix-loop へ回す — Claude の手動テストの NG は fix-loop の決まり。組 1/4 は 1 本だけなので R6 の「重さを直す」では直らず、目標か `test_guard_bash_oracle.sh` の扱いの見直しが要る
- [test-gate] 手動テスト 6・7 のために、このワークツリーの backend のコンテナを `docker compose up -d backend` で起こした — 動いていなかったため
- [fix-loop] 手動テスト 2・3 の NG は案 A（`guard_bash_oracle.py` を 2 つの part に分け、part の和が全体と同じことをテストで守る）で直す。診断レビュー PASS（docs/reviews/I733_fix_diagnosis_review_20261209_2306.md）— 案 B（目標を緩める）は CI の待ちを減らさない・案 C（組を 5 つ）は 1 本の下限に効かない。計画の「後に回す」の行を取り込むので、計画を直して計画レビューを通す
- [fix-loop] 流し直しができない件（NG-3）はユーザーに聞く — 直し方がどれも人の手・安全装置（App の権限）・受け入れ条件の変更のどれかで、Claude だけでは決められない（止めて聞く条件 2・3）
- [plan-review] fix-loop の計画変更の再レビュー（20261209_2310・HIGHRISK）の Warning 3 を直し、再レビューはしない — 記録の書き方だけで、方式・範囲・受け入れ条件を変えないため
- [design-security-review] fix-loop の計画変更（見張りの差分テストの分割）の追記分: Blocker 0・High 0・Medium 0・Low 3。どれも R9・V4・TC-03 と手順書の 1 行で塞がるので計画は変えない
- [implement] 新しいファイルは `printf` でシェルから作った — この段階の途中から REPL の write が使えなくなったため（中身は計画の 4-7・4-8 どおり）
- [implement] TC-03 の失敗の注入はテストの中に写しで持たせた（I727 の TC と同じ形）— 手で一度だけ確かめるより、CI で毎回確かめられるため
- [implement] /simplify（4 観点）: 採った — TC-03 の重複した判定（和と空でないことから必ず成り立つ「全体が 1 つより多い」）を消した・範囲の FG を直接比べる形にした。見送った — `_2.sh` を 1 本目から呼ぶ案（1 本目の `--part 1/2` が先に読まれて動かない）・`--list` の並列（数秒）・分ける数を shard.py の重みの一覧で一般化する案（分けるテストが 1 件だけ・2 件目が出たら）・手順書を引数なしの全体の 1 本にする案（計画 4-7 で 2 本を流すと決めた・CI と同じ入口で確かめる）
- [test-gate] 手動テスト 2 の 1 回だけの 5 秒超え（275 秒 > 270 秒）は直さずに受け入れた — ユーザーの指示「BPの観点でベストなやり方で進めて。」（2026-12-10）。共用の実行環境の 3〜4 割のぶれによるもので、組は試算で 223 秒ずつに揃っており、組を増やすと準備の時間と CI の設定の変更が増えて普段の待ちが悪くなるため。目標の決め方（ぶれの見込み）は retro へ
- [retro] 台帳の残り: F1 → #739（アプリ本体）・F2〜F4 → docs/reviews/backlog/I733.md（Low・再現なし）。組み込みのレビューの pip のキャッシュの鍵 → #739
- [retro] 計画の後に回した項目 0 件（分割は fix-loop で取り込んだ。表に「なし」の行を足した）
- [retro] 改善案: P1（App の権限を計画の前提で確かめる）→ #724 に同梱（鍵の渡し方の見直しと同じ場所）・P2（時間の目標の決め方）と P3（段階のスキルの禁止ツールが残る）→ I739（#739）で起票（同梱先が無く、P3 は書いた直後の確かめが走らない穴になるため）・残余リスクは全部 Low で受け入れ（計画書の残余リスク処遇）
- [close] origin/develop（I734 など 25 コミット）を取り込んだ。食い違いは無く、gate-check も OK（取り込んだ変更はこのブランチで変えたファイルに触れていない）

## 振り返り

### かんたんなまとめ
- 良かった点: Backend Tests が 4.5〜7.6 分から約 1.5 分に、CI 全体は最大約 7.6 分から約 4 分になった（料金 0 のまま）。テストの件数も変わらず、並列にしても 3 回とも安定して通った。テストの段階で一番遅い組が 1 本のテストで占められていることを実測で見つけ、そのテストを 2 つに分けて組を揃えた（理由: 測ってから直したので、効く直しだけをした）
- 今回の問題への直接の対処: なし（3 つの問題は、どれも次回から防ぐ側で扱う）
- 同じ問題を次回から防ぐ改善:
  - CI を流し直す権限が私（GitHub App）に無く、ユーザーに画面で 2 回押してもらった。計画で、手元の見張りの許可だけを確かめ、GitHub 側の権限を確かめていなかったため → App の権限の一覧を手順書に書き、計画の「環境の前提」から見るようにする（#724 の鍵の見直しに同梱）
  - CI の時間の目標を 1 回の実測から決め、共用の実行環境の約 4 割のぶれを見込まなかったため、3 回中 1 回が 5 秒超えて止まった → 計画の書き方の決まりに「時間の目標は 3 回以上測った幅から決める」を足す（#739）
  - セキュリティ設計レビューの段階で禁じた「ファイルを新しく作る道具」が、その後の段階でも使えないままになり、シェルで作った。シェルで作ったファイルには、作った直後の自動の確かめが走らない → 禁止の書き方を見直す（#739）

### 詳細
#### 良かった点
- 計画の最初に CI で測り（遅いテストの上位・準備の時間）、並列化と Redis の DB 分けを実測の裏づけで決めた
- test-gate の NG を、診断レビュー → 計画の変更 → 計画レビュー → セキュリティ設計レビュー → 実装 → レビューの順で、決まりどおりに直した
- 和を確かめるテスト（TC-03）に失敗の注入をテストの中に持たせ、CI で毎回確かめる形にした

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 予期しない問題 | 台帳の F1（Redis の URL の形）・組み込みのレビューの pip のキャッシュの鍵が残った | #739 にまとめた（F2〜F4 は docs/reviews/backlog/I733.md） |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| P1 | プロセス | 計画の「環境の前提」の確かめが、手元の許可（見張り）だけで、外部サービス側の権限を確かめる手順が無かった | 手順書に GitHub App の権限の一覧を書き、計画書の書き方の「環境の前提」から参照する（#724 に同梱） | docs/runbooks/github-app-setup.md・docs/runbooks/plan-writing-rules.md |
| P2 | ドキュメント | 計画書の書き方に、時間の目標の決め方（測る回数・ぶれの幅）の決まりが無かった | plan-writing-rules に「時間の目標は同じ条件で 3 回以上測った幅から決め、幅を計画書に書く」を足す（#739） | docs/runbooks/plan-writing-rules.md |
| P3 | スキル・規約 | 段階のスキルの前置きで道具を禁じると、その段階を終えても禁止が残り、別の手段（シェル）で書くことになって、書いた直後の自動の確かめが走らない | 段階のスキルで道具を禁じる書き方をやめるか、禁止が後の段階に残らない形にする（#739） | .claude/skills/design-security-review/SKILL.md |

#### なぜを繰り返す原因分析（5 Whys）
- P1: なぜ流し直せなかったか → App に Actions の書き込みの権限が無い → なぜ計画で気づかなかったか → 見張りの許す形の一覧に入っていることだけを確かめた → なぜ → 計画の「環境の前提」に、外部サービス側の権限を確かめる項目が無い
- P2: なぜ 5 秒超えたか → 実行環境の速さが回によって約 4 割違う → なぜ目標がそれを見込まなかったか → 1 回の実測と試算から決めた → なぜ → 計画の書き方に、時間の目標の決め方の決まりが無い
- P3: なぜシェルで書いたか → Write が使えなかった → なぜ → 前の段階のスキルの前置きの禁止が残った → なぜ → 段階ごとの道具の禁止を、会話の中で効き続ける前置きでかけている

#### 見送り
- TC-03 を Red で流したとき、変える前の本体が知らない引数を黙って無視して全部を流し、10 分かかった: 実装の途中の一度きりの手間で、今は TC-03 が壊れた引数で止まることを確かめているため見送り
- 前のセッションが review-gate の途中（レビューは済み・結線の行の前）で終わった: /proceed で続きから戻れ、手戻りが無かったため見送り

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: fix-loop
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
