# 敵対的レビュー [I665]（別プロセス・2026-12-09 02:49）

- 見た範囲: b991bfaeb2785c32b37243cf92fc1a9b8ef5a589...7758ee02fdd4901a6c4a78343b32fa21c81f6be9
- 所要時間: 55 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（22 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I665.md の「## 必ず確かめる項目」（6 項目）
- 引き継ぎ: 引き継がない（I665_adversarial_review_20261208_1526.md の REVIEWED_COMMIT b991bfaeb2785c32b37243cf92fc1a9b8ef5a589 から HEAD までに記録の場所の外が変わった: .claude/agents/plan-reviewer.md .claude/hooks/reviewed-hook.sh .claude/hooks/unreviewed.py .claude/skills/close/SKILL.md backend/problems/serializers.py backend/problems/tests/test_I665_official_content.py backend/problems/views.py docs/runbooks/danger-ops.md docs/runbooks/plan-writing-rules.md scripts/claude/close-move-records.sh scripts/claude/hooks/pretooluse_guard.py scripts/claude/lint-frontend.sh scripts/claude/tests/guard_bash_oracle.py scripts/claude/tests/guard_corpus_diff.py scripts/claude/tests/guard_must_stop_cases.txt scripts/claude/tests/guard_no_i710.sh scripts/claude/tests/i599_cases.py scripts/claude/tests/i600_cases.py scripts/claude/tests/i710_cases.py scripts/claude/tests/test_i182_secret_gates.sh scripts/claude/tests/test_i200_guard_narrowing.sh scripts/claude/tests/test_i468_lint_frontend.sh scripts/claude/tests/test_i569_issue_number_digits.sh scripts/claude/tests/test_i710_guard_allowlist.sh scripts/claude/tests/test_pretooluse_checkout_guard.sh scripts/claude/tests/test_pretooluse_container_guard.sh scripts/claude/tests/test_pretooluse_guard_matrix.sh scripts/claude/tests/test_pretooluse_push_guard.sh scripts/claude/tests/test_pretooluse_worktree_guard.sh scripts/claude/tests/test_review_commit_lifecycle.sh scripts/claude/tests/test_settings_permissions.sh）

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
| 1 | 報告あり | 37 秒 | 0 | 0 | $0.3822 | ― | ― | ― |
| 2 | 報告あり | 29 秒 | 0 | 0 | $0.3054 | ― | ― | ― |
| 3 | 報告あり | 49 秒 | 0 | 0 | $0.4896 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I665] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次の 3 本です。実験は実行していません。

1. **V1: 読み取りの入口に、公式を読めてしまう道や、公式の外を読む道が残っていないか。**
   - `learning_org_id`（`querysets.py:13-28`）が例外の唯一の場所です。公式以外の利用者は自分の組織だけを返し、`is_individual` の利用者だけが有効な公式（`is_official` かつ `is_active`）を返します。
   - 公式が無いときは `None` を返すので、何も読めません。
   - 次の入口はすべて `learning_org_id` か `scope_to_user_org` を通っていました。
     - 画像: `visible_media_assets`（組織と科目の両方を絞っている）
     - クイズの回・回答: `QuizSessionViewSet` の `get_queryset`
     - 学ぶ科目: `available_subjects`
     - 科目のサービス: `subject_service`
   - `user.organization_id` を読み取りに使う箇所は、キャッシュキー `studylogs/services.py:43` だけでした。ひとりの利用者の組織は本人専用なので、ほかの利用者に漏れません。
   - `ProblemSerializer` から `created_by` と `created_by_username` を外した変更で、公式の管理者の情報が返らなくなっています。

2. **V2: ひとりの利用者が、公式や自分の組織に書き込めてしまう道が残っていないか。**
   - `IsOrgAdmin`（`views.py:35-48`）は、`role='admin'` でも `organization.is_individual` なら断ります。
   - これが `SubjectViewSet` の create・update・partial_update・destroy と、`ProblemViewSet` 全体（AI 生成・画像を含む）に付いています。
   - 書き込みは `user.organization_id` のままです。そのため、ひとりの利用者が公式に書く道はありません。
   - 外から見たときの書き込み入口は、`Problem.objects.create` と `MediaAsset.objects.create` が `problem_service` にあり、どちらも `ProblemViewSet` の中からしか呼ばれません。

3. **V6: DB が公式の重複や、公式とひとりの利用者の組み合わせを断るか。**
   - マイグレーション 0028 に `UniqueConstraint(fields=['is_official'], condition=is_official=True)` があり、2 つ目の公式を断ります。
   - `CheckConstraint` の `NOT(is_individual AND is_official)` が、本人だけの公式の組織を断ります。
   - どちらも `models.py:104-109` に反映されています。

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
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解（実験なし） |

反証失敗（新規指摘なし）。探索した仮説は次の 3 つ。

1. **TC-02-FG が別の理由で落ちて通っている（false-green）**
   - FG は `learning_org_id` を `lambda user: official_id` に差し替え、`_assert_org_user_cannot_see_official` を `pytest.raises(AssertionError)` で包む（`test_I665_official_content.py:182-186`）。
   - 差し替えは `querysets`・`tenant_scope`・`selectors` の 3 モジュールに当たる。
   - 広げた例外では、`member` と `school_admin` の `/api/subjects/` に「公式の科目」が出る。詳細と media が 404 でなくなる。`/api/problems/` に公式の問題が出る。どれも本物の `assert` が落ちる。
   - 差し替えが効かない場合は `pytest.raises` が `Failed` を出し、`AssertionError` ではないので、テストは赤になる。空振りで緑にはならない。
   - TC-02 本体は同じ関数を差し替えなしで流す。FG と本体で同じ確認を共有しているので、実装の写しではない。

2. **TC-05-FG が弱い**
   - 1 つ目の偽関数は `is_individual` の判定を外した形（`user.organization_id` を返す）。`fn(solo)==official.id` で落ちる。
   - 2 つ目の偽関数は全員に公式を返す形。`fn(member)==school.id` で落ちる。
   - TC-05 本体は、公式の `is_active=False`、`is_official=False`、組織なしの利用者、公式の組織の管理者も確かめる。
   - 偽関数が `official_id` を使い、DB の状態を変えるのは `is_active` の更新だけ。ループの中で `is_active=True` に戻している。

3. **ほかの tautology（新しく足した TC-24）**
   - `created_by` と `created_by_username` のキーが無いことを再帰で確かめている。
   - その前に `problem.id` が応答に入っていることを確かめるので、空の応答では通らない。
   - 管理者の `user_id` と `email` が応答の文字列に無いことも確かめている。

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

1. **V3: 公式の組織の管理者が、ひとりの利用者の記録を読める道。**
   - クイズの回は `QuizSession.objects.for_user(user)` が `user=user` で絞る（`problems/views.py:702`）。回答の prefetch も回ごとの持ち主の範囲に収まる。
   - 復習のカード・レビュー・統計・分析は、`studylogs/views.py` と `services.py` の全件が `for_user` か `user=self.user` で絞る。
   - 復習のカードのキャッシュのキーは `user.id` と `organization_id` の組。公式の管理者と、ひとりの利用者のキーは混ざらない。
   - `MemberViewSet` は `organization_id=request.user.organization_id` で絞る。ひとりの利用者は公式の組織の `organization_id` を持たないので出ない。
   - `AdminUserViewSet` は `User.objects` を全件見る。ただし `IsAdminUser`（`is_staff`）だけの運営用の入口で、組織の管理者は通らない。公式の管理者を `is_staff` にしないことは、この周では確かめきれていない。
2. **V5: `user.organization_id` で読む箇所の残り。**
   - 読み取りは `learning_org_id` に一本化されている（`subject_service`・`selectors`・`tenant_scope`・`scope_to_user_org`）。
   - 残っているのは書き込みだけ（`views.py:114,134,139,253,306`）。
   - 科目のキャッシュのキーは `subjects_org_{learning_org_id}`。無効化は書き込み側の組織 id で行うので、公式の組織の管理者の更新が、ひとりの利用者の読む公式のキャッシュを無効にする。
3. **`created_by` を外した変更の漏れ。**
   - `created_by` を返すシリアライザは `ProblemSerializer` だけだった。それを外した。
   - フロントに `created_by` の参照は無い。
   - `select_related` の整理で N+1 や例外が出ることは無い。

> ITEM: V3 RESULT=read
> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 7758ee02fdd4901a6c4a78343b32fa21c81f6be9
ROUNDS: 1
VERDICT: OK
