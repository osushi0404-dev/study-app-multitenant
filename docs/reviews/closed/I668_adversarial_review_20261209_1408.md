# 敵対的レビュー [I668]（別プロセス・2026-12-09 14:08）

- 見た範囲: origin/develop...55d3c1f407b8a7fc2ed33f0095fbd43a35e6503a
- 所要時間: 55 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（20 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I668.md の「## 必ず確かめる項目」（5 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 30 秒 | 0 | 0 | $0.2704 | ― | ― | ― |
| 2 | 報告あり | 51 秒 | 0 | 0 | $0.3047 | ― | ― | ― |
| 3 | 報告あり | 32 秒 | 0 | 0 | $0.3039 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I668] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | ロジック | 0029 の「使われているか」の確認が User・Subject・Problem・MediaAsset の 4 つだけ。`ProblemMediaAsset` も `organization` の外部キーを持ち、`on_delete=CASCADE` である。そのため、問題と画像の結び付き（`ProblemMediaAsset`）の `organization` だけが共有の組織を指し、問題・画像の `organization` は別という行があると、確認をすり抜けて CASCADE で消える。通常のコードでは問題の組織と同じ組織が入るので、起きるのは手で作った不整合な行だけ。 | backend/accounts/migrations/0029_remove_empty_shared_personal_org.py:25-27、backend/problems/models.py:406 | 静的読解。`ProblemMediaAsset` の外部キー先は `grep` で確認した。実験はしていない。 |

反証失敗（Critical/High の新規指摘なし）。探索した仮説は次の 4 つ。
- T3（以前の共通の招待リンクのメンバー）が、公式の組織・管理者・メールの無いメンバー・スーパーユーザー・本人ひとりの組織のメンバーを巻き込むか。
  - 絞り込みは `role='user'`・`is_superuser=False`・`is_individual=False`・`is_official=False`・メールあり・共有の組織を除外、の組み合わせ。
  - 抜けは見つからなかった。
- T2（以前の `/register` のひとりの利用者の組織）が、`/signup` の形（`role='user'`・科目なし）を巻き込むか。
  - `users__role='admin'` または `subjects` ありで絞っているので、`/signup` の形は対象外。
- `DEBUG` が偽のとき、`--execute` がないときの動き。
  - `DEBUG` の確認は消す処理より前にあり、`--execute` がなければ数えるだけ。
  - TC-05 と TC-02 が件数の不変を確かめている。
- 0029 が中身のある共有の組織を消すか。
  - 利用者・科目・問題・画像のどれかがあれば残す。TC-08 は 4 通りを個別に確かめている。
  - 上の Low の 1 件が穴の候補だが、通常のコードでは起きない。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I668] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | false-green | `_legacy_individual_orgs` の条件は「管理者がいる」または「科目を持つ」の OR。テストは両方を満たす 1 組織だけで確かめている。そのため、OR を AND に変えても、管理者だけ・科目だけの組織を誤って残しても、TC-01 は落ちない。ただし「残す」側の `new_solo`（`role='user'`・科目なし）は TC-03 で確かめており、消してはいけないものが消える欠陥は検出できる。 | backend/accounts/tests/test_I668_legacy_cleanup.py:73-78、backend/accounts/legacy_cleanup.py:41-46 | 静的読解。実験は不要と判断した |

指摘は Low の 1 件だけで、新規の Critical/High は無い。

## 探索した仮説
- **TC-04 の変異**: T3 の `is_superuser=False` と `organization__is_official=False` の条件を外すと、`superuser` と `official_member` が削除される。両者とも `role='user'` でメールアドレスを持つので、条件を外せば T3 に該当する。したがって TC-04 は落ち、tautology ではない。
- **TC-01・TC-03 の並び**: 消す対象と残す対象が同じ DB に並ぶ。`execute` が何もしなければ TC-01 が落ち、消しすぎれば TC-03 が落ちる。
- **TC-02・TC-05・TC-06 の確かめ方**:
  - TC-02 と TC-06 は、実行の前後で件数（`_counts`）が変わらないことを確かめている。
  - TC-05 は `DEBUG` を偽にして `CommandError` と件数が変わらないことを確かめている。
  - 出力の `"@" not in out` は、`user_id` が出ていることとあわせて確かめている。
- **TC-08**: 利用者・科目・問題・画像の 4 種を別々の共有組織に 1 つずつ持たせている。このうち、`MediaAsset` を指す `in_use` の確認が欠ければ落ちる。
- **0029 の依存**: `problems.0028_problem_source_optional_explanation` は存在する。`ProblemMediaAsset` も組織を指す外部キーを持つが、問題が無ければ無いので、マイグレーションの `in_use` の確認から外してよい。
- **V4（AllowAny の突き合わせ）**:
  - 未ログインで組織名・科目名・ユーザー ID の有無を返す経路（`validate-slug`・`validate-field`・`subjects/public`・`register`）は、`urls.py` と `views.py` の差分で撤去されている。
  - `backend/` に残る `AllowAny` は、パスキーのログイン、登録用リンク、`signup` の 3 本、メール確認、パスワードリセット、`login` など。いずれも I668 の差分には入っていない既存のもの。
  - test_I446 の `ROUTE_TABLE` と `OUT_OF_SCOPE` からは、撤去した経路の行だけが消えている。
- **test_I127 のテスト専用 URLconf**: `pytest.mark.urls(__name__)` で、プローブ経路に既定の anon スロットルが効く。429 の期待は本物のスロットル実装に依存するので、tautology ではない。「スイッチ off」のテストは、プローブが 200 を返すだけで通る。ただし、元のテストも同じ性質だった。
- **V5**: `invitable()` が `shared_personal()` を除外し続けていることを、差分の読解で確認した。`test_I636_member_access.py` の `admin_shared` の行そのものは入力に無く、確かめていない。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> ITEM: V3 RESULT=read
> ITEM: V4 RESULT=read
> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I668] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 脅威モデル | `POST /api/auth/password-reset/` は未ログインで、メールアドレスがあるかどうかを分かる形で返す（無いと「このメールアドレスのユーザーは存在しません。」の 400）。I668 が撤去した 3 本（validate-slug・validate-field・公開の科目一覧）と同じ種類の入口が 1 本残っている。ただし I668 より前からある。レート制限は 3/15m で、撤去の対象にも入っていない。I668 の範囲外の既存の問題として別イシューにするのがよい。受け入れ条件の「入口を残さない」を広く読む場合の注意として書く。 | backend/accounts/serializers.py:337-342, views.py:398-408, urls.py:41 | 静的読解。AllowAny を全件 grep したところ、残っている未ログインの経路は、パスキーのログイン、登録用リンク、`/signup` の 3 本、メール確認、パスワードのリセット（要求と確定）、`logout`（views.py:535）だった。撤去した 3 本はどれも残っていない。 |
| Low | 脅威モデル | `/signup` の options は、ユーザー ID・メールアドレスの重複をエラーで返す。文言は「使えません」で、`signup_options` の専用のレート制限がある。#666 で決めた設計で、I668 の変更とは関係ない。 | serializers.py:436-445 | 静的読解 |

V4: 読んで確かめた。test_I446 の経路の一覧からは、撤去した経路の行が消えている（register・validate-slug・validate-field・公開の科目一覧）。urls.py と views.py にも、それらの経路は残っていない。未ログインで組織名・科目名を返す経路は無い。メールアドレスの有無を返す経路は、上に書いた既存のパスワードのリセット要求だけが残る。I668 が増やしたものではない。

V5: 読んで確かめた。`invitable()` は `shared_personal()` を除外し続けている。`admin_shared`（共有の組織の管理者）は `can_manage_members` が False の行として、テスト test_I636_member_access.py:55 に残っている。共有の組織の除外を外す変更は、この差分に無い。

探索した仮説:
- 未ログインの経路が残っていないか。AllowAny の一覧を取り、urls.py と突き合わせた。
- 撤去した経路の URL がほかの URLconf に残っていないか。
- `invitable()` の書き換えで除外が外れていないか。`pk__in=shared_personal()` は、`is_individual=False` かつ type=personal かつ slug=personal の組織を除外する。以前の条件と同じ。

> ITEM: V4 RESULT=read
> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 55d3c1f407b8a7fc2ed33f0095fbd43a35e6503a
ROUNDS: 1
VERDICT: OK
