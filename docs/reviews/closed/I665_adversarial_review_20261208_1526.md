# 敵対的レビュー [I665]（別プロセス・2026-12-08 15:26）

- 見た範囲: origin/develop...b991bfaeb2785c32b37243cf92fc1a9b8ef5a589
- 所要時間: 47 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（18 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I665.md の「## 必ず確かめる項目」（6 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V6 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 40 秒 | 0 | 0 | $0.3600 | ― | ― | ― |
| 2 | 報告あり | 24 秒 | 0 | 0 | $0.2478 | ― | ― | ― |
| 3 | 報告あり | 43 秒 | 0 | 0 | $0.3447 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I665] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次の 3 本です。

1. **読み取りの抜け道（V1）**
   - `Subject.objects`・`Problem.objects`・`MediaAsset.objects`・`.for_user(` を `backend` の全体で grep しました。
   - 科目・問題・画像・記録の読み取りは、すべて `learning_org_id` を通る関数に集約されていました。具体的には `tenant_scope`・`SubjectService`・`visible_media_assets`・`scope_to_user_org`・`OrgScopedQuerySet` です。
   - `learning_org_id` は次のとおり動きます。
     - 組織の利用者には自分の組織を返します。
     - ひとりの利用者には、有効な公式の組織だけを返します。
     - 公式の組織が無いときは `None` を返し、どの呼び出し側も `none()` か `None` を返します。
   - 科目の一覧のキャッシュのキーは、読む組織の id と同じ値です。ほかのキャッシュ（クイズの復習のカード・出題）は利用者の id が入っていて、組織をまたいで混ざりません。
   - `/api/subjects/public/` と登録用の科目は `invitable()` を通ります。`invitable()` は公式の組織を外すので、未認証の利用者は公式の科目を読めません。
   - 読み取りの抜けは見つかりませんでした。

2. **書き込みの抜け道（V2）**
   - 科目の作成・更新・削除と、問題の ViewSet 全体（画像のアップロード・AI 生成を含む）は `IsOrgAdmin` を通ります。
   - `IsOrgAdmin` は `role='admin'` に加えて、本人だけの組織の利用者を断ります。`role='admin'` の以前の利用者も 403 になります。
   - `role='user'` のひとりの利用者は、もともと `IsOrgAdmin` で止まります。
   - 書き込みの組織は `user.organization_id` のままです。公式の管理者だけが公式に書けて、その向きは意図どおりです。
   - 学ぶ科目の PUT は `available_subjects` で絞られ、公式以外の科目は 400 になります。
   - 抜けは見つかりませんでした。

3. **DB の制約（V6）**
   - `UniqueConstraint(fields=['is_official'], condition=Q(is_official=True))` で、公式の組織は 2 つ目を作れません。
   - `CheckConstraint(~Q(is_official=True, is_individual=True))` で、公式かつひとりの組織を作れません。
   - マイグレーション 0028 で、どちらの制約も足されています。
   - 公式の組織を無効にしても制約は残ります。そのためひとりの利用者は何も読めず、2 つ目の公式を作る抜け道にもなりません。
   - 抜けは見つかりませんでした。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> ITEM: V6 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I665] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 2 | TC-02-FG と TC-05-FG は `pytest.raises(AssertionError)` だけで落ちたことを確かめる。そのため、意図した確かめ（公式の科目が見えてしまう等）以外の assert で落ちても通る。ただし、注入した誤りが実際に落とす箇所は読んで確認できた。 | `backend/problems/tests/test_I665_official_content.py` の `test_tc02_fg_*`・`test_tc05_fg_*` | 静的読解 |

V4 の確認結果（読んで確かめた）:
- **TC-02-FG**
  - `_patch_learning_org_id` は `querysets`・`tenant_scope`・`selectors` の 3 モジュールの `learning_org_id` を差し替える。
  - `core/subject_service.py` は関数の中で毎回 `from problems.querysets import learning_org_id` を実行する。差し替えはこの経路にも効く。
  - 全員に公式の組織を返すと、`_assert_org_user_cannot_see_official` の最初の `"公式の科目" not in _names(...)` が落ちる。
  - 実装を直接変える場合も同じ。`learning_org_id` が組織の利用者にも公式を返すと、TC-02 の本体が落ちる。
- **TC-05 本体**
  - `member` が `school` の id になること、`solo` が `official` の id になることを実装に直接 assert している。
  - `is_individual` の判定を外す誤りを入れると、`member` の assert が落ちる。
- **TC-05-FG**
  - `user.organization_id` を返す関数は `solo` の assert で落ちる。
  - 常に公式を返す関数は `member` の assert で落ちる。

tautology は見つからなかった。期待値は DB の fixture の id と比べていて、実装の再計算にはなっていない。

反証失敗（新規指摘なし）。探索した仮説:
- 差し替えが `subject_service` の関数内 import に効かず、FG が空振りする。
- キャッシュで差し替えが無効になる。fixture が `invalidate_cache` を呼ぶので、これは起きない。
- TC-05 が実装の写しになっている。

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I665] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次の 3 つ。

1. **V3: 公式の管理者がひとりの利用者の記録を読めるか。**
   - 公式の組織の管理者は `learning_org_id` が公式の組織になる。ひとりの利用者の回・回答も公式の科目を指す。そのため、記録の取り出しが「組織」だけで絞られていれば、管理者に見える。
   - 読んで確かめた結果、`OrgScopedQuerySet.for_user`（`querysets.py:69`）が先に `filter(user_path=user)` で持ち主を本人に絞っている。
   - `QuizSessionViewSet.get_queryset` も `for_user` から始まる。回答の Prefetch は回の `for_user` に従うので、他人の回答は入らない。
   - `studylogs` の復習のカード・復習の記録・期限のカードも `for_user` を使っている。
   - `scope_to_user_org` を単独で呼ぶのは `views.py:706` だけで、上の Prefetch に限られる。
   - ID 指定の詳細・一覧のどちらも、同じ `get_queryset` を通る。

2. **V5: `user.organization_id` で読む箇所が残っていないか。**
   - 非テストの `user.organization(_id)` を全件 grep した。
   - 残っているのは次の箇所だった。
     - 書き込み側: `views.py:114/134/139/253/306`、`accounts/views.py` のメンバー管理。
     - ログ出力: `user_subject_service.py:43`。
     - キャッシュのキー: `studylogs/services.py:43`。ここは `user.id` も入るので、利用者をまたいで混ざらない。
     - `subject_service.py` の `if not user.organization_id` は、組織の有無の確認だけ。その後の絞り込みは `learning_org_id` を使う。
   - 読み取りで残っている箇所は見つからなかった。

3. **キャッシュと無効化のずれ。**
   - 科目一覧のキャッシュは `learning_org_id` をキーにしている。
   - 公式の管理者の書き込みは `user.organization_id`（＝公式の組織）で無効化する。
   - ひとりの利用者が読むキーと、無効化されるキーが一致する。

> ITEM: V3 RESULT=read
> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: b991bfaeb2785c32b37243cf92fc1a9b8ef5a589
ROUNDS: 1
VERDICT: OK
