# 敵対的レビュー [I734]（別プロセス・2026-12-09 23:28）

- 見た範囲: origin/develop...6cdbbc6200466f678eff337b842ddb4dca22e850
- 所要時間: 48 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（18 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I734.md の「## 必ず確かめる項目」（5 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 46 秒 | 0 | 0 | $0.3535 | ― | ― | ― |
| 2 | 報告あり | 32 秒 | 0 | 0 | $0.2654 | ― | ― | ― |
| 3 | 報告あり | 30 秒 | 0 | 0 | $0.2877 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I734] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次の 3 本です。

1. **公式の組織を全員が共有するので、組織単位のキャッシュやクエリで他人の記録が混ざる。**
   - `for_user` は `user_path=user` で本人に絞ってから組織で絞る（`querysets.py:58-64`）。
   - 復習カードのキャッシュのキーは `due_cards_{limit}_org{org}` だが、取得側が `self.user.id` も渡している（`studylogs/services.py:43-44`）。他人の分と混ざらない。
   - 復習カードと復習記録の ViewSet は `for_user` を通る。
   - ダッシュボードの集計は組織単位の数え方が `getting_started`（`dashboard/selectors.py:333-338`）だけ。その入口は `IsOrgSettingsManager` で守られている。
2. **`MemberViewSet.get_permissions` の `list` 分岐から、公式の管理者が管理系の操作に入れる。**
   - `list` 以外は `permission_classes`（`IsOrgMemberManager`）に戻る。
   - mixin の `get_permissions` は `super()` 経由で本人確認の権限を足す。
   - 作成・パスキー一覧・パスキー削除・登録用リンクの発行と失効は、公式の管理者だと `can_manage_members` が偽なので 403 になる。
   - 設定の編集と「はじめにすること」は `IsOrgSettingsManager` で、これも `can_manage_members` に依存する。
   - 運営側（`staff` スコープ）は、公式の組織の管理者をひとりで使う人として拒まない。ひとりで使う人は `role=='user'` だけで判定している。
3. **マイグレーション 0030 で、古い形の管理者が `admin` のまま残る、中身のある組織が動く、運営が動く。**
   - 役割は `update(role='user')` で必ず `user` にしている。
   - 中身（科目・問題・画像・問題と画像の結び付き）のある組織は `with_content` で除いている。
   - 運営（`is_staff`・`is_superuser`）は `general` の絞り込みで除いている。
   - 運営を含む組織は `exclude(pk__in=remaining)` で消されない。

実験は不要と判断しました。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I734] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 2 | 実際のマイグレーションの関数 `move_individual_users_to_official` は、どのテストも呼ばない。この関数は `is_individual=True, is_official=False` で対象の組織を選び、`apps.get_model` で 4 つのモデル名を引く。テストは `Organization.objects.filter(pk__in=...)` を直接渡して本体だけを確かめる。そのため、選び方の誤り（`is_individual` の取り違え、`is_official` の除外漏れ）やモデル名の誤りは、テストでは落ちない。計画変更記録にあるとおり、列が無い今のモデルでは構造上避けられない。 | 0030:49-58、test_I734_official_members.py:`_move` | 静的読解。ただし `problems.models` に `MediaAsset`（276 行）と `ProblemMediaAsset`（393 行）があり、どちらも `organization` の FK を持つ（293・405 行）。名前の誤りは見当たらない。 |
| Low | 2 | TC-03 で中身ありとして確かめるのは Subject・Problem・MediaAsset だけ。`ProblemMediaAsset` だけを持つ組織のケースは無い。`content_models` から `ProblemMediaAsset` を外しても落ちない。 | test_I734_official_members.py:`test_tc03_orgs_with_content_or_only_staff_are_kept` | 静的読解 |

V4 の確認結果は次のとおり。
- TC-02 は、古い管理者が `user` になることを確かめる。役割を変えない実装なら `old_admin.role == "user"` で落ちる。
- TC-03 は、科目・問題・画像のどれかを持つ組織と、運営だけの組織について、組織が残ること、人が動かないこと、`admin` のままであることを確かめる。中身を見ない実装なら落ちる。
- TC-03b は、運営と一般の人が同じ組織にいるとき、運営が動かないことと組織が消えないことを確かめる。`is_staff` を除外しない実装なら落ちる。
- TC-01 は、戻り値 `(2,2)`・移動後の所属・組織の削除・学習の記録が減らないことを確かめる。
- TC-04 は、2 回目が何も変えないことと、公式の組織が無いときに何も動かさず、警告のログに人の情報を出さないことを確かめる。

tautology（実装の再確認になっているだけ）は見当たらない。期待値は実装の式の写しではなく、独立した値で書かれている。

反証失敗（新規の High・Critical なし）。探索した仮説:
- 役割を変えない実装でも通るか
- 中身を見ない実装でも通るか
- 運営を除外しない実装でも通るか
- 本体を呼ぶだけで、実際のマイグレーションの選び方を迂回していないか
- 画像だけを持つ組織の取りこぼし

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I734] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 新規指摘なし | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次の 3 つです。

1. **V3: 読む組織の例外が残っていないか。**
   - `backend/problems/querysets.py:13-21` の `learning_org_id` は `user.organization_id` を返すだけです。
   - `scope_to_user_org` と `OrgScopedQuerySet` が、すべてこの関数を通って組織で絞っています。
   - `backend/` の本体コード（tests・migrations を除く）で `is_official` を読む所は、次の 4 種類だけでした。読み取りの絞り込みに使う所はありません。
     - 招待の対象から外す（`invitable`）
     - 一覧を見る権限（`can_view_members`）
     - 登録の入り口（`signup`）
     - 片付けのコマンドと seed
   - 公式の科目・問題・画像は「自分の組織の中身」としてだけ読まれます。ほかの組織の利用者が公式のものを読む道も、公式の組織のメンバーがほかの組織のものを読む道もありません。
   - `core/subject_service.py` と `problems/selectors.py` も、同じ `learning_org_id` を使っています。
2. **V5: 旧名の取り残しがないか。**
   - `is_individual`・`organization_is_individual`・`create_personal_organization` を `backend/` と `frontend/` で grep しました。
   - 本体コードに残りはありません。残りはマイグレーションの過去の版（0017〜0029 と、0030・0031 の説明）とコメントだけです。
   - `test_I678_organization_settings.py:107` に `"is_individual": True` が残っています。これは PUT に余計な項目を送り、無視されることを確かめる入力で、列を読んではいません。
3. **移行の穴（V3 に関わる周辺）。**
   - 0030 は役割を `user` に固定し、中身のある組織と運営（`is_staff`・`is_superuser`）を動かしません。
   - 公式の組織が無い DB では何もしません。移せなかった人は、`legacy_cleanup` の `_legacy_solo_orgs()` で T3（以前の共通の招待リンクのメンバー）の削除対象から外されます。
   - 移せなかった人の中身のある古い組織は、ふつうの組織として残ります。データが消える道はありません。

> ITEM: V3 RESULT=read
> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 6cdbbc6200466f678eff337b842ddb4dca22e850
ROUNDS: 1
VERDICT: OK
