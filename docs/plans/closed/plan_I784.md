# I784 計画書: 溜まった Dependabot の PR を仕分けて、気づける仕組みを入れる

## 基本情報
- **計画書ID**: plan_I784
- **関連イシュー**: #784
- **Draft PR**: #788
- **作成根拠資料**: docs/issues/open/I784.md（起点イシュー）
- **実装後評価**: docs/reviews/open/I784_review.md
- **作成日**: 2026-12-17

## 1. 背景/目的
- 開いたままの Dependabot の PR が 24 本（#384 を除く）溜まっている。手順書の表どおりに 1 本ずつ仕分けて片付け、今後は開いている本数が作業の始めに目に入るようにする

### 調査結果
**原因の概要**: 手順書には「届いた PR をどう扱うか」は書いてあるが、「届いたことに気づく」場面がどこにも無い。ユーザーも Claude も見ないまま、PR が 7 週間溜まった。

**詳細**:
1. 今の数（2026-12-17・`gh pr list --author app/dependabot --state open`）: 24 本。CI は、緑 17 本・赤 7 本（#503 API Types・#405 Backend Lint & Security・#389/#365 の 4 段・#382 Backend Lint & Security・#373 Frontend Type Check・#372 Frontend Tests）。前回は CI が流れている途中だった #741・#743 は緑で終わった
2. 古さ: 30 日を超えたもの（Dependabot が自動で取り込み直さない）は #406・#405・#408 と 10-29 の 11 本。#406（frontend の npm の minor・patch・11-04）と #405（pre-commit の minor・patch・11-04）の CI の結果は 6 週間前の develop に対するもの。#405 は I783（ruff を 0.17.6 にそろえた）より前で、今の develop と中身がずれている見込み
3. 作業の始めの表示: `scripts/claude/hooks/sessionstart_context.py` の `collect()`（`scripts/claude/hooks/sessionstart_context.py:207`）が `gh pr list`（マージ済み）・`gh issue list` を流し、`format_context()`（同 `:84`）が番号と I### だけを 1 行ずつ出す。GitHub の題名の文は出さない決まり（I185 の security-review）。既存の試験は `scripts/claude/tests/test_sessionstart_context.sh`（偽の `gh` を PATH の先頭に置いて引数ごとに答えを返す）
4. Dependabot の公式の説明（2026-12-17 に読んだ）:
   - `@dependabot recreate` は PR を作り直す（手で足した変更は消える）・`@dependabot rebase` は取り込み直す
   - 閉じただけのときの扱いは公式の説明に無い。major の版をもう出させないのは `@dependabot ignore this major version`（リポジトリの中に見えない形で保存される。複数人のリポジトリでは `dependabot.yml` の `ignore` を勧める、と公式）
   - pre-commit の Dependabot（`dependabot-core` の `pre_commit` の README）は「開発中」とあり、`rev:` を SHA で書いて行末に版を書く形（`# frozen: v0.17.6`）を上げられるかの説明は無い
5. Dependabot のコマンドを GitHub App（osushi0404-claude）のコメントで受け付けるかは公式の説明に無い（未実証。実装ステップ 1 で確かめる）
6. `.git/config.lock` が残っているため、`git push -u` の上流の設定だけが書けなかった（push は成功）。上流を付けずに `git push origin <ブランチ>` で送る（`.git/config.lock` は前からある返事待ちのもので触らない）

## 2. 受け入れ条件
- [ ] 24 本すべてに仕分けの結果がある（仕分けの表が `docs/reviews/open/I784_review.md` にあり、本数が 24 で一致する）。Claude の作業の完了: マージするものはユーザーへのマージ依頼まで（依頼した PR の番号を記録）／イシューに置き換えるもの（major・CI が赤のもの）は起票と、PR にイシューの番号をコメントして閉じるまで／閉じるだけのものは理由のコメントをつけて閉じるまで
- [ ] 作業の始めの表示に、開いている Dependabot の PR の本数と番号が出て、本数が `gh pr list --author app/dependabot --state open` の本数と一致する。題名の文は出ない
- [ ] 依頼したマージがされないまま残ったとき・新しい PR が届いたときの扱いが手順書にある
- [ ] 手順書の「届いた PR の通し方」に、気づく仕組みと溜まったときの片付け方が書かれ、major の行が「イシューを立て、番号をコメントして閉じる」になっている
- [ ] pre-commit の `rev` を SHA で固定しない理由（または固定のしかた）が手順書にある

## 3. 影響範囲
- Backend: なし（この PR では変えない。マージを依頼する Dependabot の PR は別の PR）
- Frontend: なし（同上）
- DB: なし
- Config/Infra: `scripts/claude/hooks/sessionstart_context.py`（作業の始めの表示に 1 行足す）・`scripts/claude/tests/test_sessionstart_context.sh`・`docs/runbooks/dependency-audit.md`・`docs/reviews/backlog/I213.md`（F2 の行を消す）。`.github/dependabot.yml`・`.pre-commit-config.yaml` は変えない（9 の判断）
- GitHub の上の操作（PR ではない）: Dependabot の PR へのコメント・閉じ、major・赤の PR の系統ごとのイシューの起票

## 4. 変更点一覧（具体）

### 修正アプローチ
- 気づく場面は「作業の始めの表示」1 か所にする。どの作業（アプリ・ハーネス・相談だけ）でも毎回 Claude の目に入り、新しい段階を足さずに済む。close の報告に足す案は、流れを通らない会話で見落とし、スキルの書き換えも要るので採らない。定期の点検の手順に入れる案は、点検をしない間に溜まる（今回の原因そのもの）ので採らない
- 表示には番号だけを出し、行の終わりに手順書の節の名前を書く。Claude がその行を見て手順書の扱い（仕分け・マージの再依頼）に進めるようにする
- 溜まった 24 本は、手順書の表に沿って仕分ける。マージを頼む PR は、CI を今の develop で流し直してから頼む

### 変更 1: 作業の始めの表示に Dependabot の PR の行を足す（`scripts/claude/hooks/sessionstart_context.py`）
- 達成すること: 開いている Dependabot の PR の本数と番号が毎回のセッションの始めに出る。題名の文は出さない
- `collect()` で `gh pr list --author app/dependabot --state open --limit 100 --json number` を流す（ほかの gh と同じ `_gh_json`・5 秒で打ち切り）。互いに関係しない gh の 3 本は `concurrent.futures.ThreadPoolExecutor` で同時に流す（足しても最悪の時間が伸びないように・fix-loop で追加）
- `format_context()` に引数 `dependabot: list | None = None` を足す（既定値で既存の呼び出しを壊さない）。出す行:
  - 取れた: `開いている Dependabot の PR: N 本（#a #b …）→ 受け取り方は docs/runbooks/dependency-audit.md「届いた PR の通し方」`。0 本なら `開いている Dependabot の PR: 0 本`
  - 番号は `_number()` と同じく int だけを出す（bool・文字は `#-`）。並べるのは最大 30 個で、超えたら `…`。100 本取れたら本数を `100 本以上` とする（`--limit` の上限に当たった）
  - 取れない: `開いている Dependabot の PR: 取得できませんでした`
- 定数 `DEPENDABOT_LIMIT = 100`・`DEPENDABOT_SHOW = 30` を置く（値を書き散らさない）

### 変更 2: 試験を足す（`scripts/claude/tests/test_sessionstart_context.sh`）
- 達成すること: 表示の要（本数と番号が出る・題名の文が出ない・取れないときも止まらない）が壊れたら CI で止まる
- 偽の `gh` に `pr list --author app/dependabot --state open --limit 100 --json number` の答えを足す（TC-11f の既存の偽の gh に 1 行）
- 新しい TC は 9 の「決定論テストの選び方」に沿って 2 つだけ: TC-12a（偽の gh の 3 本が `3 本（#740 #741 #743）` と出る）・TC-12b（題名に指示の文を入れても出ない・bool の番号・0 本・100 本以上・31 本の切り詰め）

### 変更 3: 手順書（`docs/runbooks/dependency-audit.md`「Dependabot（版上げの PR）」）
- 達成すること: 届いたことに気づいてから片付けるまでが手順書だけで進められる
- 「届いた PR の通し方」の表の major の行を「マージしない。Claude が issue-bootstrap でイシューを立て（同じ系統は 1 本にまとめる）、PR にイシューの番号をコメントして閉じる」に書き換える。理由（開いたまま置くと本数が減らず、新しい PR に気づけない）も書く。セキュリティの修正は major でもこの行に入れない（今の表の 1 行目の例外を残す）
- 新しい節「気づき方と片付け方（I784）」:
  - 気づく場面: 作業の始めの表示の `開いている Dependabot の PR` の行
  - 1 本以上出たら、Claude はその会話で最初にユーザーへ報告して止まるとき（マージ依頼・人の手動テストの依頼・相談の答え）までに、まだ仕分けていない PR を表のとおり仕分ける（major・赤はイシューを立てて閉じる。同じ系統のイシューが開いていれば、新しく立てずにそのイシューに PR の番号をコメントして閉じる）
  - マージを頼んだ PR が開いたまま残っていたら、報告の最後に「マージ待ちの Dependabot の PR: #a #b」の 1 行を添えて頼み直す（ほかの依頼と混ぜず、1 行だけ）
  - 30 日を超えた PR・CI の結果が古い PR は、マージを頼む前に `@dependabot recreate`（30 日を超えたもの）か `@dependabot rebase`（それ以外）で今の develop で CI を流し直す（ステップ 1 の結果で、コメントで動かないなら別の方法を書く）
  - セキュリティの修正かの見分け方: PR の題・本文・ラベルに security の印があるか、`gh api repos/{owner}/{repo}/dependabot/alerts` で開いた通知の対象の依存か（App に読む権限が無く失敗したら、毎日の依存監査〔`gh run list --workflow=dependency-audit.yml`〕の最新の結果が緑なら、今の版の pip・npm に既知の穴は無いとみなす）
  - 溜まったとき: 上と同じ表で 1 本ずつ仕分け、結果の表をそのイシューの記録に残す。GitHub への書き込み（コメント・閉じ・起票）は 1 件ずつ順に流し、まとめて並べて流さない（短時間の大量の書き込みで App が止められないように・I223 の前例）
- 「固定の決まり」に pre-commit の `rev` を足す: タグのまま書く。理由: pre-commit の Dependabot は公式の説明で「開発中」で、SHA と `# frozen:` の版の書き方を上げられるかの説明が無い。上げられないまま SHA にすると、版上げの PR が来なくなり、古い版で止まったことに気づけない（タグの付け替えの危険より大きい）。公式の説明が出たら見直す
- `docs/reviews/backlog/I213.md` の F2 の行を消す（上の理由で決着・行が無くなればファイルは残りの行のまま）

### 変更 4: 24 本の仕分け（GitHub の上の操作・記録は `docs/reviews/open/I784_review.md`「## 仕分けの表」）
- 達成すること: 24 本すべての行き先が決まり、Claude の分の操作が終わる
- 区分の確定の最初に、major・赤の各 PR がセキュリティの修正を含むかを変更 3 の見分け方で確かめる。含むものは閉じず、表の 1・2 行目（セキュリティの修正）の扱いにする（緑ならマージ依頼・赤なら優先度を上げてイシュー）
- 書き込みは 1 件ずつ順に流す（変更 3 と同じ）
- 今の見込み（実装で CI を流し直して決める）:

| PR | 中身 | 区分 | CI | 行き先（見込み） |
|---|---|---|---|---|
| #741 | backend pip minor・patch（openai） | minor | 緑 | マージ依頼 |
| #740 | e2e npm minor・patch（@playwright/test 1.65.2） | patch | 緑 | マージ依頼（#685 と一緒に・I432 F2） |
| #685 | docker-compose playwright イメージ 1.65.2 | patch | 緑 | マージ依頼（#740 と一緒に） |
| #687 | docker-compose nginx 指紋 | 指紋 | 緑 | マージ依頼 |
| #686 | frontend Dockerfile nginx 指紋 | 指紋 | 緑 | マージ依頼 |
| #628 | docker-compose redis 指紋 | 指紋 | 緑 | マージ依頼（流し直してから） |
| #627 | GitHub Actions minor・patch（setup-uv） | minor | 緑 | マージ依頼（流し直してから） |
| #584 | backend Dockerfile python 指紋 | 指紋 | 緑 | マージ依頼（流し直してから） |
| #406 | frontend npm minor・patch 4 件 | minor | 緑（古い） | recreate → 緑ならマージ依頼・赤ならイシュー |
| #405 | pre-commit minor・patch 2 件 | minor | 赤（古い） | recreate → 緑ならマージ依頼・赤ならイシュー |
| #380・#383・#385・#386 | GitHub Actions major | major | 緑 | イシュー A に 1 本・閉じる |
| #381・#382 | pre-commit major（0.x の minor） | major | 緑・赤 | イシュー B に 1 本・閉じる |
| #365・#389 | MUI 5→9 | major | 赤 | イシュー C に 1 本・閉じる |
| #372・#373 | 画面のテスト・型（user-event 14・@types/node 26） | major | 赤 | イシュー D に 1 本・閉じる |
| #503 | tools/api-types の TypeScript 7 | major | 赤 | イシュー E・閉じる |
| #743 | gunicorn 27 | major | 緑 | イシュー F・閉じる |
| #408 | psutil 7 | major | 緑 | イシュー G・閉じる |
| #626 | e2e の dotenv 18 | major | 緑 | イシュー H・閉じる |

- 起票は issue-bootstrap で行う（1 系統 1 本。本文に PR の番号・今の版と上げる版・CI の結果・赤の段の名前を書く。優先度はアプリの着手順の「版の更新は後」・ハーネスの系統〔A・B〕はハーネスのトラック）
- 閉じるときのコメント: 「#<イシュー> で扱うため閉じます（I784・docs/runbooks/dependency-audit.md「届いた PR の通し方」）」。`@dependabot ignore` は使わない（見えない場所に保存され、イシューを片付けた後に戻し忘れる）。同じ major の新しい版の PR が届いたら、変更 3 の手順でイシューにコメントして閉じる

## 5. 実装手順（ステップ）
1. 未知の確かめ: #405（30 日を超えた PR）に `@dependabot recreate`、#628（流し直しが要る緑の PR）に `@dependabot rebase` をコメントし、Dependabot が受け付けるか（Dependabot の返事・ブランチの更新）を確かめる → TC-M1。動かなければ `gh pr update-branch`（develop を取り込む。以後は Dependabot が取り込み直さないが、マージ依頼までの間だけなので許す）に替え、手順書の書き方もそれに合わせる。ステップ 4 はこの結果の後
2. 変更 1・変更 2（表示と試験）→ TC-01。ステップ 1 と並行してよい
3. 変更 3（手順書・backlog の行）。ステップ 1 の結果の後
4. 変更 4（仕分け）: 流し直し → 区分の確定 → 起票（issue-bootstrap・最大 8＋赤の minor の分）→ PR へのコメントと閉じ → 仕分けの表を記録 → TC-M2・TC-M3。ステップ 1 の後
5. 作業の始めの表示を実際に流し、本数を突き合わせる → TC-M4。ステップ 2・4 の後

## 6. テスト計画
### 自動
- `bash scripts/claude/tests/test_sessionstart_context.sh`（TC-01。TC-12a・TC-12b を足す。失敗の注入: 行を出さない写し・題名を出す写しで落ちることを確かめる）
- 手順書の文言はテストにしない（plan-writing-rules「決定論テストの対象の選び方」）
### 手動
- `docs/tests/open/I784_manual_test.md`（TC-M1〜M4・すべて Claude）

## 7. ロールバック
- 表示: この PR を戻す（`sessionstart_context.py` の 1 行が消えるだけ。ほかの行は変わらない）
- 閉じた PR: GitHub で開き直せる（Dependabot のブランチは閉じると消えるが、`@dependabot recreate` か次の週の実行で作り直される）。立てたイシューは閉じられる

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: gh の呼び出しが 1 つ増え、作業の始めの表示が遅くなる | 5 秒で打ち切る（既存と同じ）。外のコマンドは git 2 本・gh 3 本・git worktree list の 6 本で、順に流すと最悪 30 秒（上限と並ぶ）。gh の 3 本を同時に流し、最悪 20 秒にする（TC-12c） | 回避 |
| R2: 題名の文が文脈に入り、指示の書き込みの入口になる | `--json number` だけを取り、番号は int だけを出す（TC-12b） | 回避 |
| R3: GitHub App のコメントを Dependabot が受け付けない | ステップ 1 で先に確かめ、`gh pr update-branch` に替える | 回避 |
| R4: 古い CI の結果のままマージを頼み、develop が壊れる | マージ依頼の前に今の develop で CI を流し直す（変更 4） | 回避 |
| R5: 閉じた major の新しい版の PR がまた届き、本数が増える | 手順書で「同じ系統のイシューにコメントして閉じる」と決める | 受け入れ（届くたびに 1 本ずつ閉じる手間。ignore を使うと見えない場所に残るため） |
| R6: pre-commit の `rev` がタグのままで、上流が付け替えると別の中身が動く | 手順書に理由を書き、公式の説明が出たら見直す | 受け入れ（SHA にすると版上げが止まって気づけない危険のほうが大きい・I213 F2） |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- major の PR はイシューを立て、番号をコメントして閉じる（通知として開いたまま置かない）
- major のイシューは同じ系統ごとにまとめる（目安 8 本）。優先度は「版の更新は後」
- マージはユーザーがする。Claude はマージ依頼まで
- major の版上げそのものはこのイシューでしない
Claude が決めた（技術的な選択と理由）:
- 気づく場面は作業の始めの表示だけ（4 の修正アプローチ）
- 表示は番号だけ・30 個まで・取得は 100 件まで（R2・行の長さ）
- `@dependabot ignore` を使わず閉じるだけにする（R5）
- `.github/dependabot.yml` は変えない: 系統ごとのまとめ方（I432 F2 の playwright の 2 つの対象を 1 つの PR に）は、`groups` が対象の種類（docker-compose と npm）をまたげないため設定では解けない。#740 と #685 を一緒にマージしてもらう運用で足りる
- `.pre-commit-config.yaml` は変えない（変更 3 の理由・R6）
- 仕分けの表は review 文書に置く（記録の場所・新しいファイルを増やさない）
- セキュリティ: アプリのコードの変更なし。表示の文脈に外の文を入れない（R2）。依存の版上げは Dependabot の PR で、マージ前に CI（pip-audit・npm audit を含む）が流れる。P3/P5/P8 影響なし・P6 影響なし・P9 影響なし
- 一覧 docs/reviews/backlog/I213.md F2: 同梱 — pre-commit の SHA 固定の見直しそのもの（変更 3 で決着して行を消す）
- 一覧 docs/reviews/backlog/I432.md F2: 残す — 設定では解けない（上）。運用（一緒にマージ）は今回の仕分けで行う
- 一覧 docs/reviews/backlog/I213.md F6・F11: 残す — 設定の写し・例外の範囲の話で、このイシューの範囲（気づき方・仕分け）と別
- 一覧 docs/reviews/backlog/I219.md F2〜F6・I221.md F10・I569.md F3: 残す — 作業の始めの表示の別の行（primary の早送り・I### の読み方）の話で、足す行と関係しない
- 一覧 FILE=- の行（I223 B1〜B4・I224 F9）: 残す — 別のイシューの後始末で関係しない
Danger Ops（有無）:
- 無（PR を閉じるのは開き直せる。マージはユーザーがする。`.github/`・`.pre-commit-config.yaml`・見張りを変えない）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| major・赤の版上げそのもの（系統 A〜H） | #789 | イシューの範囲外（設計確認メモ）。仕分けで #789〜#794 の 6 本を起票した（代表の番号だけを書く） |
| pre-commit の `rev` を SHA で固定するかの見直し（Dependabot の公式の説明が出たとき） | #790 | 今は公式の説明が無く確かめられない（R6） |
| E2E の TC-30（`e2e/tests/registration-link.spec.ts:139` の通知と項目の重なりの確かめ）が、変更と関係しない PR #686 で 3 回とも落ちた不安定さ | #643 | I784 の範囲（気づき方・仕分け）と別の、E2E の試験の問題 |

## 計画変更記録
- 2026-12-17 fix-loop: 計画書の記載: 「最悪 3 本 × 5 秒＝15 秒」→ 採った方法: gh の 3 本を同時に流し、最悪 20 秒（TC-12c で確かめる） — 理由: R1 は数え違い（外のコマンドは 6 本で最悪 30 秒＝上限と並ぶ・コードレビュー F1）。マージ依頼の後、ユーザーの確認と指示でこの PR の中で直す。比べた案は診断メモ `docs/reviews/I784_fix_diagnosis_20261217_0303.md`（全体の締め切り・上限を延ばす・行を外すより、根本の「順に流す」を直す案が単純で確実）。計画レビューのやり直し: 不要（指摘への対応で、方式・範囲・受け入れ条件は変えない）
- 2026-12-17 plan-review: 計画レビューの Warning 4 件を反映（セキュリティの修正の見分け方と例外・recreate も TC-M1 で確かめる・書き込みは 1 件ずつ・後に回す項目に pre-commit の見直しを足す）— 理由: 指摘への対応の追記だけで、方式・範囲・受け入れ条件は変えない。計画レビューのやり直し: 不要
- 2026-12-17 implement: 計画書の記載: 「`@dependabot recreate`（30 日を超えたもの）か `@dependabot rebase`（それ以外）で今の develop で CI を流し直す」→ 採った方法: `gh pr update-branch`（ステップ 1 の代わりの方法） — 理由: GitHub App の名義のコメントを Dependabot が受け付けなかった（TC-M1）。計画のステップ 1 に書いた分岐のとおり。計画レビューのやり直し: 不要
- 2026-12-17 implement: 計画書の記載: 系統 D「画面のテスト・型（#372・#373）」をイシューにする → 採った方法: イシューにせず理由をコメントして閉じた。系統 F・G（gunicorn・psutil）は 1 本（#792）にまとめた。イシューは 6 本（#789〜#794） — 理由: develop の frontend/package.json はすでに user-event ^14.6.14・@types/node ^24.19.4 で、2 本は古い設定で作られた中身の古い PR だった。gunicorn と psutil は同じ backend の pip の系統。設計確認メモの「目安 8 本・最終のまとめ方は仕分けの表で決める」の範囲。計画レビューのやり直し: 不要
- 2026-12-17 implement: #686（frontend/Dockerfile の nginx 指紋）は E2E が赤だが、E2E は `frontend/Dockerfile.dev` で動きこの PR の変更を使わないので、イシューにせず「落ちた段の流し直し → マージ」をユーザーに頼む — 理由: 赤は変更と関係しない不安定さで、イシューにしても直すものが無い。Bot には流し直しの権限が無い（403）。計画レビューのやり直し: 不要

## レビュー結果
- [20261217_0106 判定: ✅ 完了](../../reviews/closed/I784_plan_review_20261217_0106.md)
