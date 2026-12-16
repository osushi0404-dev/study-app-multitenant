# I783 計画書: ruff の版を 1 か所に決め、CI・手元・開発用の環境でそろえる

## 基本情報
- **計画書ID**: plan_I783
- **関連イシュー**: #783
- **Draft PR**: #785
- **作成根拠資料**: docs/issues/open/I783.md（起点イシュー・GitHub #783 の本文の写し）
- **実装後評価**: docs/reviews/open/I783_review.md
- **作成日**: 2026-12-16

## 1. 背景/目的
- Python の lint の道具 ruff の版を、リポジトリの 1 か所（`.pre-commit-config.yaml` の `rev`）だけで決める。CI の lint・手元のコミットの検査が同じ版（0.17.6）で動き、別の版の ruff が開発用の環境に残らないようにする
- 止まっている Dependabot の PR #384 を、理由をつけて閉じる

### 調査結果
**原因の概要**: ruff の版を 2 か所に書いていて、CI とコミットの検査は片方（0.15.12）、開発用のコンテナはもう片方（0.17.6）を使っていた。Dependabot は 2 か所を別々の PR で上げるので、片方の PR（#384）がマージされないまま残ると食い違ったままになる。

**詳細**:
1. 版を書いている場所（2026-12-16）: `.pre-commit-config.yaml:18-19`（`astral-sh/ruff-pre-commit`・`rev: v0.15.12`・フックの名前は `ruff`）と `backend/requirements-dev.in:3`（`ruff==0.17.6`）・`backend/requirements-dev.txt`（ハッシュつきの固定）
2. ruff を動かしている場所（`grep -rn -i ruff` を `.github/`・`scripts/`・`docs/runbooks/`・`.claude/`・`backend/Dockerfile`・`docker-compose*.yml`・`Makefile` に流した）:
   - CI: `.github/workflows/ci.yml:26-29` の `backend-lint` が `pre-commit/action` で pre-commit を全ファイルに流す（ruff は pre-commit が `rev` の版で自分の環境に入れる。`requirements-dev.txt` の ruff は使わない）
   - 手元のコミット: `git commit` で pre-commit が `rev` の版で流す。ホストには ruff が無い（`which ruff` が見つからない）
   - 開発用のコンテナ: `backend/Dockerfile:24-25` が `requirements-dev.txt` を入れるので、コンテナの中に ruff 0.17.6 がある。これを使う手順は手順書・スキル・レビュー役に無い（`.claude/` と `docs/runbooks/` に ruff を動かす手順は無い。当たったのは `docs/runbooks/pre-commit.md:15` のフックの一覧と `docs/runbooks/branch-protection-setup.md:174` の例だけ）。見張りのテスト（`scripts/claude/tests/test_pretooluse_container_guard.sh:494・518・590・616` など）にある `docker compose exec backend ruff …` は、見張りが通すかどうかを見る文字列で、ruff が入っていることには頼らない
   - `backend/core/tests/test_I703_lock_pins.py:44` の `ruff==0.17.6` は、ロックのファイルの読み方を確かめる作りのデータで、本物の `requirements-dev.txt` を読まない（変えなくてよい）
3. ツールの実測（grill-me・2026-12-16）: `backend/` で ruff 0.15.12・0.17.4・0.17.6 を `backend/pyproject.toml` の設定で流し、3 つとも違反は 0 件（migrations を除く）。版をそろえるためのコードの直しは要らない
4. pre-commit の ruff のフックの名前: 手元の pre-commit の控え（v0.15.12 の `.pre-commit-hooks.yaml`）に `ruff-check`・`ruff-format`・`ruff`（名前は「ruff (legacy alias)」）がある。今の `ruff` は古い名前の別名。`ruff-check` は 0.15.12 にもあるので、名前を変えても今の版で動く
5. スパイク（未成立）: サンドボックスの中から GitHub に届かず（通信の拒否）、`v0.17.6` のタグで pre-commit の環境を作れなかった。タグがあることと `ruff-check` で動くことは、実装のステップ 1 で `git commit`（サンドボックスの外で動く）の失敗の注入で確かめる（TC-03）。PyPI の ruff 0.17.6 はある（調査結果 3 で入れて流した）。ruff-pre-commit は ruff の版ごとに同じ名前のタグを作る（#384 の説明の「Mirror: 0.17.4」などのコミット）
6. Dependabot: `.github/dependabot.yml:148-161` の `pre-commit` が `.pre-commit-config.yaml` の `rev` を、`pip`（`/backend`）が `requirements-dev.in` の ruff を、それぞれ別に上げる。`requirements-dev` から ruff を外せば、ruff の版上げは `pre-commit` の PR の 1 本だけになり、`.github/dependabot.yml` は変えなくてよい
7. #384（2026-10-29 作成・v0.15.12 → 0.17.4）: CI の 8 つのチェックがすべて緑（2026-11-15 の実行）。30 日を超えて Dependabot の自動の取り込み直しが止まっている。マージされなかったのは「ユーザーがやっていなかっただけ」（設計確認メモ）
8. 依存の固定の作り直し: 正は `backend/scripts/compile-requirements.sh`（`docs/runbooks/dependency-audit.md:53-57`）。今の固定を出力先に置いたまま流すので、入力から外した ruff の行だけが消え、ほかの版は変わらない。CI の「Lock files match inputs」（`.github/workflows/ci.yml:34-`）が入力と固定の食い違いを止める
9. 監査: `pip-audit -r requirements.txt -r requirements-dev.txt`（`ci.yml:32`・`dependency-audit.yml:50`）は ruff を監査しなくなる（8 の R2）

## 2. 受け入れ条件
<!-- イシューの受け入れ条件 1・2 は「計画で選んだ案に合わせて 1 本に絞る」とあるので、選んだ案（9）に合わせた形で書く -->
- [ ] ruff の版が `.pre-commit-config.yaml` の `rev` の 1 か所だけで決まる。`backend/requirements-dev.in`・`backend/requirements-dev.txt` に ruff が無い
- [ ] CI の lint（pre-commit）と手元のコミットの検査が、その版（v0.17.6）の ruff で `backend/` を検査し、違反があればコミットと CI が止まる（失敗の注入で確かめる）。開発用のコンテナに別の版の ruff が入らない
- [ ] v0.17.6 で `backend/` の ruff が通る（CI の Backend Lint & Security が合格）
- [ ] #384 が、置き換えた理由（I783・PR #785 で v0.17.6 にした）をコメントに書いて閉じられている
- [ ] 版の正の場所（`.pre-commit-config.yaml` の `rev`）・版上げは Dependabot の `pre-commit` の PR をユーザーがマージする形であること・手で ruff を流す方法が手順書に書かれている

## 3. 影響範囲
- Backend: コードの変更なし（3 つの版とも違反 0 件・調査結果 3）。`backend/requirements-dev.in`・`backend/requirements-dev.txt` から ruff を外す。backend のイメージ（`backend/Dockerfile:24-25`）は次に作り直したとき ruff が入らなくなる（ほかの依存は変わらない）。`docker-compose.yml` のビルドの対象は変わらない
- Frontend: なし
- DB: なし
- Config/Infra: `.pre-commit-config.yaml`（`rev` と フックの名前）。`.github/`（`dependabot.yml`・`ci.yml`）は変えない
- 手順書: `docs/runbooks/pre-commit.md`・`docs/runbooks/dependency-audit.md`

## 4. 変更点一覧（具体）

### 修正アプローチ
- 版の正を pre-commit の `rev` にする（イシューの案 (c)）。CI もコミットの検査もすでに pre-commit で ruff を動かしているので、そこを正にすれば動かし方を変えずに済む。開発用の依存の ruff はどこからも使われていないので外す
- ruff の版上げは Dependabot の `pre-commit` の PR の 1 本だけになる（`pip` の PR に ruff が入らなくなる）。ユーザーがマージする今の流れのまま
- #384 は、この PR で 0.17.4 より新しい v0.17.6 にするので、理由を書いて閉じる

### 4-1. pre-commit の ruff のフック（`.pre-commit-config.yaml`）
達成すること: CI と手元のコミットが v0.17.6 の ruff で `backend/` を検査する。
- `astral-sh/ruff-pre-commit` の `rev: v0.15.12` を `rev: v0.17.6` に
- フックの名前 `id: ruff` を `id: ruff-check` に（古い名前の別名をやめる・調査結果 4）。`args: [--fix]`・`files: ^backend/`・`exclude: ^backend/.*/migrations/` は今のまま
- フックの上にコメントを 1 行: `# ruff の版はこの rev だけで決める（requirements-dev には入れない・I783）`

### 4-2. 開発用の依存（`backend/requirements-dev.in`・`backend/requirements-dev.txt`）
達成すること: 別の版の ruff が開発用の環境に入らない。
- `requirements-dev.in` から `ruff==0.17.6` の行を消す。冒頭のコメントに「ruff は入れない（版は `.pre-commit-config.yaml` の rev・I783）」を足す
- `requirements-dev.txt` は手で直さず、`backend/scripts/compile-requirements.sh` で作り直す（`docs/runbooks/dependency-audit.md:55` のコマンド）。差分は ruff の行とハッシュの行だけになる（調査結果 8）

### 4-3. 手順書
- `docs/runbooks/pre-commit.md`: フックの一覧の `ruff` を `ruff-check` に。一覧の下に「ruff の版は `.pre-commit-config.yaml` の `rev` だけで決める（開発用の依存に入れない・I783）。手で流すときは `pre-commit run ruff-check --all-files`（ホスト。backend のコンテナには ruff が無い）」を足す
- `docs/runbooks/dependency-audit.md`「Dependabot（版上げの PR）」の「見張るもの・見張らないもの」に「ruff は `pre-commit` の PR だけで上がる（`pip` には入れない・版の正は `.pre-commit-config.yaml`・I783）」を足す。「backend の依存の固定（I499）」の「人が直すのは入力のファイルだけ」の項に「ruff は入れない（I783）」を足す

### 4-4. #384（close の段階）
- close の段階で `gh pr close 384 --comment "<理由>"` で閉じる。理由: 「I783（PR #785）で ruff の版の正を `.pre-commit-config.yaml` の rev にし、0.17.4 より新しい v0.17.6 にしたため。今後の ruff の版上げはこの pre-commit の PR で届く」。閉じても開き直せる

## 5. 実装手順（ステップ）
1. 4-1 を直し、失敗の注入で v0.17.6 の `ruff-check` が動いて止めることを確かめる（未知リスク先行・調査結果 5）→ TC-03。不成立（タグが無い・フックの名前が無い）なら計画をやり直す
2. 4-2 の入力を直し、固定を作り直す（ステップ 1 と並行してよい）。作り直しは `docs/runbooks/dependency-audit.md:55` の `docker compose run --rm --no-deps -T backend sh -c "…"` を単体で流す（docker はサンドボックスの外で動き、使い捨てのコンテナが PyPI に届く）→ TC-02
3. 4-3 の手順書を直す（ステップ 1・2 の後。名前と版が決まってから）
4. 4-4 は close の段階（マージ依頼の前）→ TC-04

## 6. テスト計画
### 自動
- テストのレベル: 設定と依存の変更だけで、アプリのコードは変えない。pytest・Vitest・E2E は足さない（CI が今のテストを流す）
- TC-01: CI の Backend Lint & Security（pre-commit の `ruff-check` v0.17.6 を全ファイルに）が合格
- TC-02: CI の「Lock files match inputs」が合格・`requirements-dev.txt` の差分が ruff の行だけ
- TC-03: 失敗の注入（ステップ 1 で 1 回）: `backend/` の既存のファイルに直せない違反を一時的に入れて `git commit` し、`ruff check` のフックで止まる
- 常設のテストは足さない: 「ruff を `requirements-dev` に戻さない」は戻すのが意図的な変更でしか起きず、レビューで見る（plan-writing-rules「決定論テストの対象の選び方」の作らない側）。版の文字列を写して照らすテストも作らない
- 一覧は `docs/tests/open/I783_auto_test.md`
### 手動
- 無し（確かめは CI と失敗の注入・#384 の状態を gh で見る〔TC-04〕で済む。画面の変更は無い）

## 7. ロールバック
- PR を戻す（revert）。`.pre-commit-config.yaml` と `requirements-dev.*`・手順書が戻る。#384 は開き直せる（`gh pr reopen 384`）。backend のイメージは作り直すと ruff 0.17.6 が戻る

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: `v0.17.6` のタグか `ruff-check` の名前が無く、フックが動かない、または `files` の指定の誤りで ruff が何も検査しないまま CI が緑になる | ステップ 1 の失敗の注入（TC-03）で、違反を入れたコミットが `ruff check` のフックで止まることを確かめる | 回避 |
| R2: `requirements-dev` から外すと、ruff が `pip-audit` の監査に入らなくなる | ruff は手元と CI で検査に使う道具で、アプリの実行や配る物に入らない。版は Dependabot の `pre-commit` の PR が毎週上げる | 受け入れ |
| R3: backend のコンテナで `ruff` を直接流していた人の手順が使えなくなる（作り直したイメージに ruff が無い） | その手順は手順書・スキルに無い（調査結果 2）。手で流す方法（`pre-commit run ruff-check --all-files`）を `pre-commit.md` に書く | 回避 |
| R4: Dependabot の `pre-commit` の PR がまた止まると、ruff が古いまま残る（食い違いは起きない） | 開いたままの PR に気づける仕組みは I784（#784）で扱う | 受け入れ |
| R5: 固定の作り直しで ruff 以外の版が変わる | 今の固定を置いたまま作り直す（調査結果 8）。TC-02 で差分が ruff の行だけであることと CI の食い違いの確かめを見る | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- そろえる版は 0.17.6。3 つの版とも違反 0 件で、コードの直しは要らない
- 版上げは、これまでどおり Dependabot の PR をユーザーがマージする形
- 扱うのは ruff だけ。ほかの Dependabot の PR と気づく仕組みは I784（#784）
- #384 の受け取りか閉じは、選んだ案と合わせて計画で決める
Claude が決めた（技術的な選択と理由）:
- 案 (c)（pre-commit の `rev` を正にし、`requirements-dev` から ruff を外す）を選ぶ — CI もコミットも今すでに pre-commit で ruff を動かしていて、開発用の依存の ruff はどこからも使われていない（調査結果 2）。動かし方を変えずに 1 か所になり、`.github/` を変えずに済む。比べた案: (a) `repo: local`・`language: system` はホストに ruff が無いので手元のコミットが落ちる（コンテナで流す入口を作るとフックの起動役・スクリプトが増える）。(b) 2 か所のまま CI で照らすと、Dependabot の PR は片方しか上げないので、ruff の版上げの PR が毎回 CI で落ちる
- 受け入れ条件 1・2 を案 (c) の形にした（「両方の `ruff --version` の一致」は、開発用の環境に ruff が無くなるので「別の版が入らない」と「その版で止まる」の確かめに替えた）— イシューに「計画で選んだ案に合わせて 1 本に絞る」とある
- フックの名前を `ruff-check` にする — `ruff` は古い名前の別名（調査結果 4）。後の版で別名が消えてもフックが動く
- #384 は閉じる（受け取らない）— 0.17.4 で、この PR の v0.17.6 より古い。受け取ってから上げ直すと PR が 2 本になる。閉じるのは close の段階（PR の説明と一緒に、ユーザーがマージする前）
- 常設のテストは足さない — 調査結果と 6 のとおり、守る決まりは CI の lint そのものが毎回確かめる。戻すのは意図的な変更だけ
- 一覧 docs/reviews/backlog/I213.md F2（check-jsonschema の `rev` がタグのまま）: 残す — pre-commit の `rev` を中身（SHA）で固定するかは全部のフックの方針で、本イシューの外。ruff の `rev` も今のままタグで書く（ほかのフックとそろえる）
- 一覧 docs/reviews/backlog/I213.md F11（ci.yml の例外の範囲）: 残す — ruff と関係しない
- 一覧 docs/reviews/backlog/I223.md B1〜B4・I224.md F9（`FILE=-`）: 残す — bot・別のイシューの話で本イシューの外
要件適合性: 受け入れ条件の外の仕様の追加は無い。組織の境界・状態の遷移に関わらない
セキュリティ・BP: 認証・認可・機密データの扱いの変更は無い。依存は外すだけで足さない（足す依存の脆弱性の確かめは不要）。ruff が監査から外れる点は 8 の R2。bandit の重大度の基準は今のまま（MEDIUM 以上を直す・LOW は `# nosec`）。セキュリティ影響なし
P3/P5/P8 影響なし（DB・外部 API・新しいインフラの変更なし。依存のファイルの変更は Dockerfile のインストールの対象から ruff が消えるだけで、docker-compose.yml のビルドの対象は変わらない）
P6 影響なし（画面・性能の変更なし）
P9 影響なし（個人情報を扱わない）
設計判断の区別: 上の「Claude が決めた」はどれも技術的な選択。要件・UI/UX の仮定は無い
承認が要る変更（制約・引き継ぎ情報）: `requirements-dev.*` の変更と、高リスクの対象（`.pre-commit-config.yaml`）の変更。計画レビューの後にユーザーの承認を取る
Danger Ops（有無）:
- 無（データ・スキーマ・GitHub の設定を変えない。#384 を閉じるのは開き直せる）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| Dependabot の `pre-commit` の PR（ruff の版上げ）が開いたまま止まったときに気づく仕組み（8 の R4） | #784 | 範囲の外（起票済み・ほかの Dependabot の PR の仕分けと一緒に扱う） |
| ruff の規則を足す（`G004`・`BLE001`・`B006`・`T20`・`DJ`） | #563 | 範囲の外（起票済み・版をそろえた後に足す） |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 2 | 読んで可 | TC-03 の失敗の注入が、`ruff-check` のフック（v0.17.6）そのものが違反で止めたことを確かめているか（ほかのフックの失敗・pre-commit の環境作りの失敗を合格と読んでいないか） |
| V2 | 3 | 読んで可 | ruff を `requirements-dev` から外して、動かなくなる手順・スクリプト・CI の段が無いか（調査結果 2 の探し方に漏れが無いか） |
| V3 | 1 | 読んで可 | `requirements-dev.txt` の作り直しで ruff 以外の行が変わっていないか（TC-02） |

## 計画変更記録
- 2026-12-16 plan-review: 計画書の記載: [後に回す項目は「なし」の 1 行・ステップ 2 に作り直しの実施環境が無い] → 採った方法: 表に #784・#563 の 2 行を書き、ステップ 2 に作り直しを docker の単体のコマンドで流すと書いた — 理由: 計画レビューの Warning 2 件への対応。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件を変えない）

## レビュー結果
- [20261216_0917 判定: ✅ 完了](../../reviews/closed/I783_plan_review_20261216_0917.md)

## セキュリティレビュー結果

**実施日**: 2026-12-16

バックエンド・フロントエンドのコード変更なし（変えるのは `.pre-commit-config.yaml` の ruff の `rev` とフックの名前・`requirements-dev.*` から ruff を外す・手順書）。高リスクの理由（`.pre-commit-config.yaml` の変更）に合わせ、検査の守りと依存の出どころを見た。

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Low | 依存ライブラリ | ruff の `rev` は付け替えられるタグ（`v0.17.6`）のままで、上流がタグを付け替えると別の中身が CI と手元で動く（今の `v0.15.12` も同じ・ほかのフックも同じ） | 中身（SHA）で固定するかは全部のフックの方針で本イシューの外（docs/reviews/backlog/I213.md F2 に残す・9）。本イシューで新しく弱めるものではない |
| Low | 依存ライブラリ | ruff が `pip-audit` の対象から外れる | 8 の R2（受け入れ）。ruff は検査に使う道具で、アプリの実行・配る物に入らない |
| Low | セキュリティ設定ミス | `.pre-commit-config.yaml` を書き換えるときに、ほかのフック（`detect-secrets`・`bandit`・`check-dependabot`）を誤って外す・弱める | 禁止: ruff の 1 ブロック（`rev`・`id`・コメント）の外を変えない。review-gate の差分のレビューで、ほかのブロックが変わっていないことを見る |
| Low | セキュリティ設定ミス | フックの名前の変更・`files` の誤りで ruff が何も検査しないまま CI が緑になる | 8 の R1・TC-03 の失敗の注入（必須防御条件: 違反を入れたコミットが `ruff check` のフックで止まる） |

認証・認可・マルチテナント・入力検証・機密情報・ファイル操作・外部通信: なし（コード・API・データの扱いを変えない）

### 攻撃シナリオレビュー
攻撃シナリオなし（コード変更なし。公開・変更するエンドポイント・機能は無い）

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 0件 | 0件 |
| Low     | 4件 | 0件 |

### 残余リスク処遇
（retro 段階で決定する）
