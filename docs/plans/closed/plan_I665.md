# I665 計画書: 「公式」の組織と、ひとりの利用者に公式の科目・問題を見せる仕組み

## 基本情報
- **計画書ID**: plan_I665
- **関連イシュー**: #665
- **Draft PR**: #720
- **作成根拠資料**: docs/issues/open/I665.md（起点イシュー・GitHub #665 の本文の写し）・`docs/proposals/organization_signup_design.md` 9・15.2 節
- **実装後評価**: docs/reviews/open/I665_review.md
- **作成日**: 2026-12-08

## 1. 背景/目的
- ひとりの利用者（本人だけの組織・`is_individual=True`）が、サービスの用意する「公式」の科目・問題を、写さずに読むだけで学べるようにする（設計書 9 節）
- `/signup` の「ひとりで使う」を、#666 の「まずの形」（共有の「個人用」組織に入れる）から、本人だけの組織を作る形に切り替える（設計確認メモ）

### 調査結果
**原因の概要**: 科目・問題・学習の記録を読む処理は、どれも「利用者の組織の科目か」だけで絞っていて、別の組織の科目を見せる道が無い。また、どの組織が「公式」かを表す印が無い。

**詳細**:
1. 科目・問題の候補は `backend/problems/services/tenant_scope.py:18`（`available_subjects`）・`:25`（`available_problems`）が `user.organization_id` で絞る。学習の記録（クイズの回・回答・復習のカード・苦手など）は `backend/problems/querysets.py:11`（`scope_to_user_org`）・`:44`（`OrgScopedQuerySet.for_user`）が「記録の科目の組織＝利用者の組織」で絞る
2. ほかに `user.organization_id` で科目を絞る箇所: `backend/core/subject_service.py:83`（`get_user_subjects`・科目の一覧 `GET /api/subjects/`）・`:117`（`get_subject_by_id`）・`:166`（`get_user_selected_subjects`・`GET /api/user/subjects/`）、`backend/problems/selectors.py:25-26`（`visible_media_assets`・問題の画像 `GET /api/media/<id>/`）。それ以外の読み取り（`backend/api/views/user_subjects.py:51`・`backend/problems/serializers.py:57,137`・`backend/problems/services/user_subject_service.py:26`・`backend/problems/services/quiz_service.py:43,48`・`backend/dashboard/selectors.py:167`・`backend/studylogs/services.py:68,144`・`backend/studylogs/views.py:127`・`backend/problems/services/weakness.py:51`）は上の 1 の関数を通る（`grep -rn "organization_id\|available_\|scope_to_user_org\|for_user(" backend` で全件を確かめた）
3. 書き込み: 科目の作成・更新・削除は `backend/problems/views.py:91-96`（`get_permissions` で `IsOrgAdmin`）、問題は `:158`（ViewSet 全体が `IsOrgAdmin`）。`IsOrgAdmin`（`:35`）は `role == 'admin'` だけを見る。以前の `/register`（`backend/accounts/serializers.py:125`）で作られたひとりの利用者は本人の組織の `role='admin'` なので、今は科目・問題を作れる（`backend/problems/views.py:123` は本人ひとりの組織で科目を作ったら学ぶ科目に自動で入れる・I539）
4. `/signup` の「ひとりで使う」は `backend/accounts/signup.py:117-119` で共有の「個人用」組織（`get_shared_personal_organization`）に `role='user'` で入れる。本人だけの組織を作る関数は `backend/accounts/services.py:65`（`create_personal_organization`）にある
5. 組織の印は `backend/accounts/models.py:41`（`Organization`）に `is_individual` まで。「公式」の印は無い
6. ほかの利用者の学習の記録を、組織の管理者が読む API は無い（記録のモデル〔`QuizSession`・`QuizAnswer`・`SpacedRepetitionCard`・`SpacedRepetitionReview`・`LearningAnalytics` など〕の取り出しは、どれも `user=本人` か `for_user(本人)`。`grep -rn "QuizAnswer.objects\|QuizSession.objects\|SpacedRepetition.*objects\|LearningAnalytics.objects" backend` で確かめた。`studylogs/tasks.py` の集計は利用者ごとの通知用で画面に出ない）。全組織の利用者を扱う `AdminUserViewSet` は `is_staff` だけ（公式の組織の管理者とは別）
7. 画面: 学ぶ科目は設定の「学ぶ科目」のカード（`frontend/src/components/settings/LearningSubjectsCard.tsx`・`GET /api/user/subjects/available/` から選ぶ）。選べる科目が 0 件のときの文は、カードが「この組織には選べる科目がありません。組織の管理者に科目の登録を依頼してください」（`:118`）、ダッシュボードが「科目がまだ用意されていません。管理者が科目を用意するまでお待ちください」（`frontend/src/components/dashboard/StartQuizCard.tsx:112`）。画面は利用者がひとりの利用者かを知らない（`/api/auth/me/` の `UserSerializer`〔`backend/accounts/serializers.py:204`〕に印が無い）
8. E2E の TC-25（`e2e/tests/signup.spec.ts:53`）が「ひとりで使う → 学ぶ科目を選ぶ → クイズの問題が出る」の幹を通しで確かめている。科目は `seed_e2e.py` の `_seed_shared_personal_subject` が共有の組織に置く
9. 規約の照合: 組織の境界は `rules/ultimate_django_coding_standards.md` §5（取り出しは `OrgScopedQuerySet.for_user` と `tenant_scope` で決める・組織は `request.user` から決める・他の組織の物は 404）、権限は §10（権限クラスで止める）、制約は §4（`UniqueConstraint`・`CheckConstraint(condition=)`）、テストは §13（他の組織・権限の足りない利用者・空）。画面は `rules/react-coding-standards-integrated.md` §3（API の型は `types/api`）・§7（空の状態）

## 2. 受け入れ条件
- [ ] AC1: ひとりの利用者は、設定画面で公式の科目を学ぶ科目に選べ、公式の組織の科目・問題を一覧・出題・解答で使える（問題の画像も見える）
- [ ] AC2: 組織（`is_individual=False`）の利用者には、公式の科目・問題・画像が一覧にも出題にも出ず、ID を直接指定しても 404 が返る（公式の組織の利用者自身は除く）
- [ ] AC3: ひとりの利用者は、公式以外のほかの組織の科目・問題を見られない（404）。本人の組織に以前作った科目・問題も見えない
- [ ] AC4: ひとりの利用者は、公式の科目・問題を作成・編集・削除できず（403 か 404）、本人の組織にも科目・問題を作れない（`role='admin'` のままの以前の利用者も含む）
- [ ] AC5: 「公式」の組織は 2 つ目を作れない（DB の制約）。公式の組織は本人だけの組織にもなれない（DB の制約）
- [ ] AC6: 開発者は管理コマンドで「公式」の組織と最初の管理者を作れ、管理者は登録用リンクからパスキーを登録してふつうの問題管理・科目管理の画面で公式の科目・問題を作成・編集できる
- [ ] AC7: 「公式」の組織の管理者から、ひとりの利用者の学習の記録（クイズの回・回答・復習のカード・統計）は見えない
- [ ] AC8: ひとりの利用者の解答の記録は本人の組織の利用者の記録として作られ、組織の利用者は公式の問題に解答できない（記録を作る処理で 404）
- [ ] AC9: 公式の科目が 0 件（公式の組織が無い場合を含む）のとき、ひとりの利用者の設定の「学ぶ科目」とダッシュボードに「まだ科目がありません」と出る
- [ ] AC10: `/signup` の「ひとりで使う」で登録した人は、本人だけの組織（`is_individual=True`）に `role='user'` で入り、共有の「個人用」組織には入らない
- [ ] AC11: 次の 5 つの組み合わせを認可のテスト（pytest）で確かめている: ①ひとり×公式＝読める・解答できる ②組織×公式＝見えない・解答できない ③ひとり×公式以外のほかの組織＝見えない・解答できない ④ひとり×公式の作成・編集・削除＝できない ⑤公式の管理者×ひとりの記録＝見えない

## 3. 影響範囲
- Backend: `accounts`（`Organization` の印と制約・マイグレーション・`/signup` のひとりで使う・`/api/auth/me/` の項目・管理コマンド・E2E の種データ）、`problems`（科目・問題・記録・画像を読む組織の決め方・`IsOrgAdmin`）、`core/subject_service.py`
- Frontend: `/api/auth/me/` の型（OpenAPI から作り直し）・設定の「学ぶ科目」のカードとダッシュボードの空の文
- DB: `organizations` に `is_official`（boolean・既定 false）と制約 2 つ（足すだけ・データは動かさない）
- Config/Infra: なし（依存の追加なし・Dockerfile・docker-compose の変更なし）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 「利用者が科目・問題を読む組織」を 1 つの関数 `learning_org_id(user)` で決め、今 `user.organization_id` で科目・問題・記録・画像を絞っている読み取りの箇所（調査結果 1・2 の 6 か所）をすべてこの関数に置き換える。ひとりの利用者は「公式」の組織、それ以外は自分の組織を返す。例外の条件（「`is_individual=True` の利用者 × `is_official=True` の組織 × 読み取り」）はこの関数の 1 か所にだけ書く
- 書き込みは今までどおり「自分の組織」（`user.organization_id`）で決め、さらに `IsOrgAdmin` が本人だけの組織の利用者を断る。これで、ひとりの利用者は公式の科目・問題も本人の組織の科目・問題も書けない
- ひとりの利用者は本人の組織の科目を読まない（設計確認メモ Q3・設計書 9.1「公式の科目・問題だけで学ぶ」）。記録の絞り込みも同じ関数を使うので、ひとりの利用者の記録は公式の科目を指すものだけが見え、組織の利用者・公式の組織の管理者の記録の見え方は変わらない

- **4-1 DB: `Organization.is_official`**（`backend/accounts/models.py`・新しいマイグレーション `backend/accounts/migrations/0028_organization_is_official.py`）
  - `is_official = models.BooleanField(default=False, db_default=False, verbose_name='公式の組織', help_text='サービスが用意する公式の科目・問題を置く組織（全体で 1 つだけ）')`（null 不可。`db_default` は `is_individual` と同じく、列を知らない古いコードが作った行にも false を入れるため）
  - `Meta.constraints`:
    - `UniqueConstraint(fields=['is_official'], condition=Q(is_official=True), name='unique_official_organization')`（2 つ目の公式を DB が断る・AC5）
    - `CheckConstraint(condition=~Q(is_official=True, is_individual=True), name='official_org_not_individual')`（公式の組織は本人だけの組織にならない・AC5。例外の条件の 2 つの印が同じ組織に付くと、ひとりの利用者が自分の組織として公式を書ける形になるので DB で止める）
  - マイグレーションは `AddField` と `AddConstraint` 2 つだけ（スキーマの変更だけ・データは書き換えない）。今の組織は全部 false になる
- **4-1b 招待の引き当てから外す**（`backend/accounts/models.py` の `OrganizationQuerySet.invitable`）: `.exclude(is_official=True)` を足す（9 節・TC-22）
- **4-2 読む組織を決める関数 `learning_org_id`**（`backend/problems/querysets.py`。`tenant_scope.py` の `__all__` にも足して読み取りの決まりの入口をそろえる）
  ```python
  def learning_org_id(user) -> Optional[int]:
      """利用者が科目・問題（とそれを指す記録）を読む組織の id（設計書 9.3・I665）

      テナントの分離の例外はここ 1 か所だけ: 本人だけの組織（is_individual）の利用者は、
      有効な「公式」の組織（is_official）を読む（無ければ None＝何も読めない）。それ以外は自分の組織。
      組織に属さない利用者は None。書き込みの組織には使わない（書き込みは user.organization_id）
      """
      if user.organization_id is None:
          return None
      if not user.organization.is_individual:
          return user.organization_id
      from accounts.models import Organization  # problems.models から import されるので関数の中で読む
      return (Organization.objects.filter(is_official=True, is_active=True)
              .values_list('id', flat=True).first())
  ```
  - `scope_to_user_org` の `user.organization_id` を `learning_org_id(user)` に置き換える（`None` のときの扱いは今の「組織に属さない」と同じ）
- **4-3 読み取りの箇所の置き換え**
  - `backend/problems/services/tenant_scope.py` の `available_subjects`・`available_problems`: `user.organization_id` → `learning_org_id(user)`（`None` なら空）
  - `backend/core/subject_service.py` の `get_user_subjects`（`:62-83`。キャッシュのキー `subjects_org_{org_id}` の `org_id` も読む組織にする。公式の組織の管理者が科目を変えたときの `invalidate_cache(公式の組織の id)` が、ひとりの利用者の読むキャッシュも消す）・`get_subject_by_id`（`:110-117`）・`get_user_selected_subjects`（`:148-166`）: 組織の条件を `learning_org_id(user)` にする
  - `backend/problems/selectors.py` の `visible_media_assets`: 画像の組織と科目の組織の両方を `learning_org_id(user)` にする（ひとりの利用者が公式の問題の画像を見られる・組織の利用者は公式の画像が 404）
- **4-4 書き込みの権限**（`backend/problems/views.py`）
  - `IsOrgAdmin.has_permission`: `role == 'admin'` に加えて、本人だけの組織の利用者を断る（`request.user.organization` が `is_individual` なら False）。`message` は今の「管理者権限が必要です」のまま。科目の作成・更新・削除（`SubjectViewSet.get_permissions`）、問題の全操作・画像のアップロード・AI 生成（`ProblemViewSet`）がこれで 403 になる（AC4）
  - `SubjectViewSet.perform_create` の、本人ひとりの組織で作った科目を学ぶ科目に自動で入れる分岐（`:123-128`）を消す（ひとりの利用者は科目を作れなくなり、通らない分岐になる）
- **4-5 `/signup` の「ひとりで使う」**（`backend/accounts/signup.py`）
  - `complete_signup` の `else` の枝: 共有の組織の代わりに `create_personal_organization(user_id=data['user_id'], category=<個人利用のカテゴリー>)` で本人だけの組織を作り、`role='user'` で入れる（組織で使うの枝と同じ atomic の中。パスキーの検証が失敗したら組織も残らない）
  - カテゴリーは `get_personal_category()`（`backend/accounts/services.py:60`）。無ければ今の `SIGNUP_UNAVAILABLE`（「いまは「ひとりで使う」で登録できません」）で 400（`_shared_org_or_error` を `_personal_category_or_error` に置き換え、`signup_options` の事前の確かめも同じ関数にする）
  - `role='user'` にする理由: ひとりの利用者は科目・問題の管理も、メンバーの管理もしない（設計書 2・9.1）。画面のメニュー（`frontend/src/components/Layout.tsx:75`）・ルートの守り（`OrgAdminRoute`）は `role` で出し分けているので、画面を変えずに管理の入口が出ない
  - 共有の組織・`get_shared_personal_organization`・0027 のマイグレーション・`create_shared_personal_admin` は残す（片付けは #668・設計確認メモ）
- **4-6 `/api/auth/me/` に印**（`backend/accounts/serializers.py` の `UserSerializer`）
  - `organization_is_individual = serializers.BooleanField(source='organization.is_individual', read_only=True, default=False)` を足す（`AdminUserSerializer:292` と同じ書き方。組織の無い利用者は false）。`fields`・`read_only_fields` に足す
  - `backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` を作り直す（`docs/runbooks/common-commands.md` の手順）。手書きの `frontend/src/services/types.ts` の `User` にも `organization_is_individual?: boolean` を足す（今の `can_manage_members` と同じ）
- **4-7 「公式」の組織を作る管理コマンド**（新しいファイル `backend/accounts/management/commands/create_official_organization.py`・本体は `backend/accounts/services.py` の `create_official_organization`）
  - `python manage.py create_official_organization <組織名> <ユーザーID> <メールアドレス>`: 1 つの atomic で、(1) カテゴリー `official`（名前「公式」・`is_active=False`。`/signup` の選択肢〔`is_active=True` だけ〕に出ない）を `get_or_create` (2) 組織（`name=<組織名>`・`slug` は `pick_unused_slug` で `official` から重ならないもの・`type='corporate'`〔`personal` と呼ばない・#665 のコメントの訂正〕・`is_official=True`・`is_individual=False`・`is_active=True`）(3) その組織の `role='admin'`・パスワード無しの利用者 (4) 登録用リンク（`issue_link`）を作り、URL を標準出力にだけ出す（`create_shared_personal_admin` と同じ形。ログに値を出さない）
  - 公式の組織がすでにある・ユーザーIDかメールアドレスが使われている・組織名が空か 100 文字を超える → `CommandError`（何も作らない）。同時に流して DB の一意の制約に当たったときも `IntegrityError` を受けて `CommandError`
  - 操作の記録（設計書 15.3）は作らない（後に回す・#675 と一緒にそろえる）
- **4-8 E2E の種データ**（`backend/accounts/management/commands/seed_e2e.py`）
  - `_seed_shared_personal_subject` を `_seed_official_subject` に置き換え: 公式の組織が無ければ `create_official_organization` と同じ形で作り（リンクは出さない・管理者 `e2e_official_admin`）、科目「E2E ひとり用の科目」と問題 1 問をその組織に置く（TC-25 がそのまま幹を通しで確かめる）。共有の組織には置かない
- **4-9 画面: ひとりの利用者の空の文**（`frontend/src/components/settings/LearningSubjectsCard.tsx`・`frontend/src/components/dashboard/StartQuizCard.tsx`・`frontend/src/pages/Dashboard.tsx`）
  - 選べる科目が 0 件で、`user.organization_is_individual` が true のときは「まだ科目がありません」とだけ出す（組織の利用者には今の文のまま。ひとりの利用者には頼む相手の「組織の管理者」がいないため）
  - ダッシュボードは `StartQuizCard` に `isIndividual` を props で渡す（今の `isOrgAdmin` と同じ渡し方・`Dashboard.tsx:71`）

## 5. 実装手順（ステップ）
1. DB の印と制約（4-1）・`learning_org_id` と読み取りの置き換え（4-2・4-3）・`IsOrgAdmin`（4-4）と認可のテスト（`backend/problems/tests/test_I665_official_content.py`）→ TC-01〜TC-12。テナントの分離の例外の本体なので最初に置き、テスト（5 つの組み合わせ）を先に書いて落ちることを確かめてから直す
2. `/signup` のひとりで使う（4-5）と `/api/auth/me/` の印（4-6）・OpenAPI と画面の型の作り直し → TC-13〜TC-15（ステップ 1 の後。`learning_org_id` が本人だけの組織を前提にするため）
3. 管理コマンド（4-7）→ TC-16（ステップ 1 の後。ステップ 2 と並行してよい）
4. E2E の種データ（4-8）と既存のテストの更新（`test_I666_signup.py`・`test_I539_personal_org_signup.py`・`signup.spec.ts` の説明）→ TC-17・TC-18・TC-21（ステップ 2・3 の後）
5. 画面の空の文（4-9）→ TC-19・TC-20（ステップ 2 の後）

## 6. テスト計画
### 自動
- pytest: 認可の 5 つの組み合わせ（AC11）を API の入口ごとに確かめる（`backend/problems/tests/test_I665_official_content.py`）。DB の制約・管理コマンド・`/signup`（`backend/accounts/tests/test_I665_official_org.py`）。テストのレベルは結合（`APIClient` で API を呼ぶ）。差し替えは使わない
- 既存のテストのうち、ひとりの利用者が科目を作れる前提のもの（`test_I539_personal_org_signup.py` の `test_subject_created_in_individual_org_is_selected`・`test_individual_admins_are_isolated`）と、ひとりで使うが共有の組織に入る前提のもの（`test_I666_signup.py` の TC-11・TC-14・TC-16）を、新しい決まりに書き換える（TC-17・TC-18）
- Vitest: 空の文の出し分け（TC-19・TC-20）
- E2E: TC-25（`e2e/tests/signup.spec.ts`）が、種データを公式の組織に置いた状態で、ひとりで使う → 学ぶ科目を選ぶ → 問題が出る を通しで確かめる（TC-21）
- 詳細は `docs/tests/open/I665_auto_test.md`
### 手動
- `docs/tests/open/I665_manual_test.md`（Claude が開発の画面で、公式の組織の管理者とひとりの利用者・組織の利用者の 3 つの立場を通しで確かめる）

## 7. ロールバック
- PR を戻す（revert）。マイグレーション 0028 は `python manage.py migrate accounts 0027` で戻せる（列と制約を消すだけ。消える情報は「どの組織が公式か」だけで、科目・問題・記録は残る）
- 戻した後、本人だけの組織で登録したひとりの利用者は、本人の組織の `role='user'` のまま残る（科目を読めないが、データは壊れない。本番は無い）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 置き換えの漏れで、どこかの読み取りが `user.organization_id` のまま残り、ひとりの利用者の画面の一部が空になる／逆に置き換えすぎて書き込みにまで例外が広がる | 置き換える箇所を調査結果 2 の grep で全件挙げた（6 か所）。書き込みの箇所（`perform_create`・`perform_update`・`problem_service`）は `user.organization_id` のまま残し、`IsOrgAdmin` でも止める（二重）。TC-01〜TC-12 が入口ごとに読める・書けないを確かめる | 回避 |
| R2: `learning_org_id` が組織の印を読むため、組織の利用者のリクエストでも組織の行を読む問い合わせが 1 回増え、既存のクエリの数のテスト（`django_assert_num_queries`）が落ちる | 増えるのは 1 リクエストで 1 回（`user.organization` はインスタンスに保持される）。落ちたテストは期待値を 1 増やし、理由を計画変更記録に書く。ひとりの利用者は公式の組織の id を読む問い合わせが呼ぶたびに 1 回増える（科目は少なく、測って遅いときに見直す） | 回避 |
| R3: 公式の組織の管理者が、問題ごとの集計などからひとりの利用者の記録を間接に知る | 調査結果 6 のとおり、他人の記録を読む API は今は無い。TC-10 が公式の管理者の記録系の API に本人の分しか出ないことを確かめる。今後、問題ごとの正答率などを足すイシューは、この例外（記録は本人の組織・公式の管理者に見せない）を前提にする必要がある（設計書 9.3 に書いてある） | 回避 |
| R4: 以前の `/register` で作られたひとりの利用者（`role='admin'`）の画面に「問題管理」「科目管理」のメニューが出たまま、押すと 403 のエラーになる | 開発用のデータだけ（設計確認メモ Q3）。#668 で開発用のデータを作り直すと、この利用者はいなくなる | 受け入れ |
| R4b: R4 の利用者が以前作った本人の組織の科目・問題・その記録が見えなくなる（消えはしない） | 設計確認メモ Q3（ユーザーが「移さず、見えなくしてよい」と回答・開発用のデータだけ）。片付けは #668 | 受け入れ |
| R5: 公式の組織が止められた（`is_active=False`）ら、ひとりの利用者は何も読めなくなる | 設計書 9.2 で公式の組織は止める操作の対象外（#675 で守る）。止まった場合は「まだ科目がありません」が出るだけで、記録は消えない | 回避 |
| R6: 共有の「個人用」組織のメンバー（#666 で登録した人）は、このイシューの後も共有の組織の科目を読み続ける | 設計確認メモ Q1（移さない・開発用のデータだけ・片付けは #668。#668 にコメント済み）。共有の組織は公式ではないので、テナントの分離の例外には当たらない | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 共有の「個人用」組織の人・記録・科目は移さない。「公式」の組織は管理コマンドで新しく作る。`/signup` の「ひとりで使う」は本人だけの組織を作る形に切り替える。片付けは #668（Q1）
- ひとりの利用者は、組織のメンバーと同じく設定画面の「学ぶ科目」で公式の科目から選ぶ（Q2）
- 以前の `/register` で作られたひとりの利用者の自分の科目・問題は移さず、見えなくてよい。ひとりの利用者は科目・問題の作成・管理をしない（Q3）
- 例外は「`is_individual=True` の利用者 × `is_official=True` の組織 × 読み取り」だけ。公式は全体で 1 つ（DB の制約）。0 件なら「まだ科目がありません」（イシューの解決方針・設計書 9 節）
- 「公式」の組織の操作の記録は後続の管理コマンドのイシューとそろえる（イシューの実装対象）

Claude が決めた（技術的な選択と理由）:
- 例外の書き場所を `learning_org_id`（`problems/querysets.py`）の 1 か所にし、読み取りの 6 か所をこれに置き換える — 例外の条件を散らすと、後で 1 か所だけ直して境界が食い違う（規約 §5「境界の決まりはここだけ」）。案として「`Q(組織=自分) | Q(組織が公式 かつ 自分がひとり)` を各所に書く」もあったが、条件が 6 か所に散るので採らない
- ひとりの利用者は本人の組織を読まず、公式の組織だけを読む（`learning_org_id` は 1 つの id を返す）— 設計書 9.1・設計確認メモ Q3。1 つの id にすると、科目のキャッシュのキー（組織ごと）・記録の絞り込みの形を今のまま使える
- 書き込みの拒否は `IsOrgAdmin` に入れる — 規約 §10（権限クラスで止める）。`role` を書き換えるマイグレーションは作らない（データを動かさない・設計確認メモ Q1・Q3）
- ひとりの利用者は `role='user'` — 4-5 の理由。メールアドレスの必須・退会・問い合わせ（設計書 2 節）は後続のイシューで `is_individual` を見て決める
- 公式の組織のカテゴリーは `official`（`is_active=False`）を作る — `category` は null 不可（`on_delete=PROTECT`）。「個人利用」を使うと #665 のコメントの「公式を personal と呼ばない」に反し、有効なカテゴリーにすると `/signup` の選択肢に出る
- `type='corporate'` — 種類の選択肢は school・corporate・personal だけで、personal を避ける。種類の見直しは #714
- 管理コマンドは `create_shared_personal_admin` と同じ形（URL は標準出力だけ）— 既存の書き方にそろえる。本体をサービス（`create_official_organization`）に置き、E2E の種データも同じ本体を使う（規約 §7）
- `/api/auth/me/` に `organization_is_individual` を足す — 画面が空の文を出し分けるのに要る。`AdminUserSerializer` と同じ名前・書き方にそろえる
- 空の文は「まだ科目がありません」だけ（イシューの受け入れ条件の文のまま。足す文言を決めない）
- 公式の組織が `is_active=False` のときは無いものとして扱う — 止めた組織の中身を見せない（設計書 13 節の状態の考え方）
- セキュリティ: 入力の検証は今のシリアライザのまま（新しい API の入力は無い）。認可は最小権限（例外は読み取りだけ・ひとりの利用者の書き込みは全部 403）。個人情報: 新しく持つ情報は無い。ログに利用者の値を出さない（管理コマンドは URL を標準出力だけ）。OWASP: 組織をまたぐ読み取り（アクセス制御の不備）が主な脅威で、TC-01〜TC-12 で確かめる。XSS・CSRF・インジェクションに関わる変更は無い（画面は固定の文を足すだけ・ORM だけ）。依存の追加は無い（pip-audit・npm audit の対象の変化なし）。bandit は MEDIUM 以上を直す・LOW は `# nosec` で理由つき、npm audit は high/critical を直す（今までどおり）
- 一覧 I223 B1〜B4・I224 F9（`FILE=-`）: 残す — どれもハーネスのトラックの項目で、このイシューの範囲（アプリ本体）と関係ない
- 公式の問題を消したときの記録: 問題の削除は今の論理削除（`is_deleted=True`）のままで、記録は消さず出題・一覧から外れる。物理の削除（管理画面・データの片付け）のときは今の `CASCADE` で記録も消える。イシューの「公式の問題を消したら、指す記録も消す」は設計書 9.3 の「今の問題の削除と同じ扱い」の意味と解釈した（ふつうの組織の問題と同じ扱い。新しい処理は作らない）
- 「公式」の組織は招待の引き当て（`Organization.objects.invitable()`・`backend/accounts/models.py:31`）から外す — 外さないと、未認証の `GET /api/subjects/public/?slug=<公式の slug>` が公式の科目の名前を返し、組織に共通の招待リンク（`/register/<slug>`）でだれでも公式の組織のメンバーになれる。`can_manage_members` も同じ関数を読むので、公式の組織の管理者にはメンバー管理が出ない（公式の組織はメンバーを持たない・設計書 2 節。2 人目の管理者は #669）→ TC-22
- 設計判断の区別: 上の「イシューに明記」以外はすべて技術的な仮定。要件・UI の価値判断に当たる仮定は無い（空の文はイシューの文のまま・画面の配置は変えない）

Danger Ops（有無）:
- 無。マイグレーションは列と制約を足すだけで、データを消さない・書き換えない。共有の組織の人・記録は動かさない（設計確認メモ Q1）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 「公式」の組織を作る管理コマンドの操作の記録（だれが・いつ・理由を DB に残す・設計書 15.3） | #675 | 幹を先に（I708）。止める／戻すの管理コマンド（#675）と同じ仕組みでそろえる |
| 「公式」の組織を、長く使われないデータの自動削除・止める操作・退会の対象から外す（設計書 9.2） | #673 | 幹を先に（I708）。対象の処理（#673・#675・#676）がまだ無い。各イシューで外す |
| 開発の DB で先に公式の組織を作ると、E2E の種データがその組織に「E2E ひとり用の科目」と問題を足す（コードレビュー F2 の一部・fix-loop で受け入れ） | #721 | `seed_e2e` は DEBUG の環境だけで、開発の DB に E2E 用のデータを足すのと同じ性質。本番には届かない |
| 以前の `/register` で作られたひとりの利用者（`role='admin'`）の画面に管理のメニューが出る（R4） | #668 | 幹を先に（I708）。開発用のデータだけで、#668 の作り直しで無くなる |
| 公式の組織に 2 人目以降の管理者を足す手段 | #669 | 幹を先に（I708）。組織の管理者の管理（#669）で、ふつうの組織と同じ画面で足す |
| 共有の「個人用」組織（とそのメンバー・科目・記録）・0027 のマイグレーション・`create_shared_personal_admin`・`get_shared_personal_organization` の片付け（R6 を含む） | #668 | 設計確認メモ Q1（移さない・片付けは #668。#668 にコメント済み） |
| 組織の種類（`type`）の既定値と選択肢の見直し・「個人用」の呼び名の整理 | #714 | #665 のコメント「訂正」で #714 に分けた（このイシューは `type='corporate'` を使うだけ） |
| ひとりの利用者のメールアドレス必須・退会・問い合わせの権限（`is_individual` で決める・設計書 2 節） | #673 | 幹を先に（I708）。退会（#673）・問い合わせ（#674）・メールアドレスの持ち方（#622）の各イシューで決める |

## 10. データ整合性設計
- DB 制約: `is_official` は NOT NULL・既定 false（`db_default`）。部分の一意の制約 `unique_official_organization`（`is_official=True` の行は 1 つだけ）。CHECK 制約 `official_org_not_individual`
- トランザクション: 管理コマンドは組織・カテゴリー・管理者・リンクを 1 つの atomic で作る（途中で失敗したら何も残らない）。`/signup` のひとりで使うは本人の組織・利用者・パスキーを今の 1 つの atomic で作る（パスキーの検証の失敗で組織も残らない）
- 同時の実行: 管理コマンドを 2 つ同時に流しても、一意の制約で 2 つ目が `IntegrityError` → `CommandError`（TC-16）
- 冪等: 管理コマンドの 2 回目は「公式の組織はすでにあります」で止まり、何も作らない
- マイグレーション: 0028 は `AddField`（`db_default` つき）と `AddConstraint` だけ。今の行は全部 false なので制約に当たらない。戻すと列と制約が消える（7 のロールバック）。後方互換: 古いコードは列を知らなくても `db_default` で false が入る
- 記録の向き: ひとりの利用者の記録（`QuizSession.user`・`QuizAnswer.session`・`SpacedRepetitionCard.user` など）は本人に付き、公式の問題を外部キーで指す。公式の問題の削除は今の論理削除（`is_deleted`）と同じで、記録は消さず出題から外れる（物理の削除は今の `CASCADE` のまま・設計書 9.3「今の問題の削除と同じ扱い」）

## 13. 性能・UX設計
- 性能: 読む組織を決める問い合わせが、組織の利用者は 1 リクエストで 1 回、ひとりの利用者は呼ぶたびに 1 回増える（R2）。科目の一覧のキャッシュは組織ごとのキーのままで、公式の組織の科目は管理者とひとりの利用者が同じキーを使う。N+1 は増えない（一覧の形を変えない）
- 表示の 4 つの状態: 設定の「学ぶ科目」・ダッシュボードの読み込み中・失敗・データありは今のまま。空のときだけ、ひとりの利用者には「まだ科目がありません」
- 削除などの確認の導線: 変更なし（ひとりの利用者に削除の操作は無い）
- アクセシビリティ: 今の `Alert`（`role="status"`）の文を変えるだけ

## 14. 学習効果設計
- 学習の仕組み（出題の順・間隔反復・苦手の判定）は変えない。ひとりの利用者は、組織のメンバーと同じ仕組みで公式の問題を学ぶ（記録の材料は本人の、公式の科目の問題への回答）

## 15. プライバシー・コンプライアンス設計
- テナントの分離の例外: 読み取りだけ・公式の組織の中身だけ・ひとりの利用者だけ（4-2）。ひとりの利用者の記録は本人の組織の利用者に付き、公式の組織の管理者・ほかの組織から見えない（AC7・TC-10）
- 新しく集める個人情報は無い。ひとりの利用者のメールアドレスは今の `/signup` のまま
- 高リスク判定に当たる（テナントをまたぐ参照を作る）。design-security-review の段階の対象
- 品質基準 C2 との食い違いは設計書 17 節のとおり（このイシューで増えない）

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | 組織の利用者（公式以外）が、科目・問題・画像・学ぶ科目・クイズの開始・回答・復習のカードのどの入口からも公式の科目・問題を読めない・記録を作れない（404 か一覧に出ない）。TC-02・TC-03・TC-04 |
| V2 | 1 | 読んで可 | ひとりの利用者が公式の科目・問題・画像を書けず（作成・更新・削除・画像のアップロード・AI 生成）、本人の組織にも作れない（`role='admin'` の以前の利用者を含む）。TC-06・TC-07 |
| V3 | 3 | 読んで可 | 公式の組織の管理者が、ひとりの利用者のクイズの回・回答・復習のカード・統計を、詳細の ID 指定でも一覧でも読めない。TC-10 |
| V4 | 2 | 読んで可 | 例外を広げる誤り（`learning_org_id` が組織の利用者にも公式を返す・`is_individual` の判定を外す）を入れると、TC-02 と TC-05 が落ちる（失敗の注入: TC-02-FG・TC-05-FG） |
| V5 | 3 | 読んで可 | 例外の条件が `learning_org_id` の 1 か所だけで、`user.organization_id` で科目・問題・記録・画像を読む箇所が残っていない（読み取りの全件は調査結果 2）。書き込みの箇所は `user.organization_id` のまま |
| V6 | 1 | 読んで可 | 2 つ目の公式の組織・本人だけの公式の組織を DB が断る。TC-08 |

## 計画変更記録
- 2026-12-08 plan-review: 計画レビュー（20261208_1402）の Blocker 1・Warning 3 に対応 — 後に回す項目の表に 3 行（#668 の片付け・#714 の種類・ひとりの利用者の退会など）、公式の組織を `invitable()` から外す（4-1b・TC-22）、公式の問題の削除の解釈（9 節）、選んだ公式の科目が消された後の空の表示（TC-11b）を足した。計画レビューのやり直し: 要（範囲に 4-1b を足した）
- 2026-12-08 plan-review: 計画レビュー（20261208_1414・HIGHRISK）の Warning 4・Info 1 に対応 — 公式の問題の論理削除の後も記録が残り出題から外れることを TC-11c にした、TC-08 を 1 つの接続での確かめに寄せた、TC-22 の登録の期待値を 400 に決めた、手動テストに公式の科目 0 件の画面（No 1b）を足した、失敗の注入だけ差し替えを使うことを明記した。計画レビューのやり直し: 不要（テストの書き方だけで、方式・範囲・受け入れ条件を変えない）
- 2026-12-08 implement: 計画書の記載: TC-22「科目の一覧は 404」・攻撃シナリオ 5「404／400」 → 採った方法: 公開の科目の一覧は存在しない組織に今も `200・[]` を返すので、期待値を `200・[]` にした — 理由: 計画の意図は「存在しない組織と同じ応答」で、公式の組織の科目が出ないことが守る条件。応答の形を 404 に変えるのは範囲の外。計画レビューのやり直し: 不要（期待値の書き方だけ）
- 2026-12-08 implement: 計画書の記載: 書き換える既存のテストは TC-17（I666）・TC-18（I539） → 採った方法: `backend/accounts/tests/test_I636_member_access.py` の `test_i636_user_serializer_has_no_individual_flag`（I636 が `UserSerializer` から `organization_is_individual` を外したことを守るテスト）も、印がメンバー管理の判定に使われていないことの確かめに書き換えた — 理由: I636 が外した理由は「メンバー管理の判定を 2 つ持たない」で、I665 は空の文の出し分けという別の用途で戻す（4-6）。メニューは今までどおり `can_manage_members` で出す。テストの消費箇所の漏れ。計画レビューのやり直し: 不要（範囲・方式は 4-6 のまま）
- 2026-12-08 implement: `test_I665_official_content.py` の準備で、作った組織の科目の一覧のキャッシュを消す — 理由: テストは開発と同じ Redis を使い、科目の一覧のキャッシュのキーは組織の番号だけなので、テストの DB を作り直した後の実行で前の実行の値に当たった（既存の作りの性質。手元で 2 回目の実行で TC-01・TC-11b が落ちた）。計画レビューのやり直し: 不要
- 2026-12-08 fix-loop（F2）: 計画書の記載: 4-8 の E2E の種データは公式の組織が無ければ作る → 採った方法: 管理者のいない公式の組織には `e2e_official_admin` を足し、開発で公式の組織に入る手順を `docs/runbooks/common-commands.md` に書いた（TC-16c） — 理由: コードレビュー F2（管理者がいないと IntegrityError・E2E が先に作ると入る手順が無い）。計画レビューのやり直し: 不要（範囲・方式は変えない）
- 2026-12-08 fix-loop: 計画書の記載: 書き換える既存のテストは TC-17（I666）・TC-18（I539） → 採った方法: `e2e/tests/auth.spec.ts` の「招待なしの会員登録（I539）」も、公式の科目を選んでクイズを始める流れに書き換えた（TC-23） — 理由: 以前の `/register` の利用者が自分で科目を作る流れを確かめていて、I665 の決めごと（Q3）で CI が落ちた。消費箇所の漏れ。計画レビューのやり直し: 不要（範囲・方式は変えない）
- 2026-12-08 implement: 計画書の記載: 4-9 の 3 ファイル → 採った方法: 「まだ科目がありません」を `frontend/src/constants/subjects.ts` の `NO_OFFICIAL_SUBJECTS` に置き、2 つの部品が読む — 理由: React 規約 §2（定数は `src/constants/`・同じ定数を 2 か所に書かない）。計画レビューのやり直し: 不要
-

## レビュー結果
- [20261208_1414 判定: ✅ 完了](../../reviews/closed/I665_plan_review_20261208_1414.md)
- [20261208_1402 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I665_plan_review_20261208_1402.md)

## セキュリティレビュー結果

**実施日**: 2026-12-08

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| High | マルチテナント | 例外の条件が読み取りの箇所ごとに散ると、1 か所だけ組織の利用者にも公式を返す・書き込みに例外が広がる | 必須: 例外は `learning_org_id` の 1 か所だけ（4-2）。書き込みの組織は `user.organization_id` のまま（`perform_create`・`perform_update`・`problem_service`）。禁止: 書き込みの箇所で `learning_org_id` を使うこと。TC-02・TC-02-FG・TC-05-FG・V5 |
| High | 認証・認可 | 以前の `/register` で作られた本人だけの組織の管理者（`role='admin'`）が、科目・問題・画像・AI 生成の書き込みを通る | 必須: `IsOrgAdmin` が本人だけの組織の利用者を断る（4-4）。TC-06・TC-07 |
| Medium | マルチテナント | 公式の組織が招待の引き当て（`invitable()`）に出ると、未認証の公開の科目の一覧で公式の科目の名前が読め、共通の招待リンクでだれでも公式の組織のメンバーになって公式の管理者側に入れる | 必須: `invitable()` から `is_official` を外す（4-1b）。TC-22 |
| Medium | マルチテナント | 公式の印と本人だけの印が同じ組織に付くと、ひとりの利用者が自分の組織として公式を書ける | 必須: CHECK 制約 `official_org_not_individual`・部分の一意の制約（4-1）。組織の印を書き換える API は無い（`grep` で確かめた。`Organization` を書くシリアライザ・ビューは無く、利用者のシリアライザは `organization` を持たない）。TC-08 |
| Medium | マルチテナント | 科目の一覧のキャッシュはキャッシュが当たったとき組織で絞り直さない（`core/subject_service.py:69-76`）。キーの組織と読む組織がずれると他組織の科目が出る | 必須: キーの組織も `learning_org_id` にする（4-3）。キーと絞り込みに同じ値を使う。TC-01・TC-02・TC-09（キャッシュを使う一覧） |
| Low | 機密情報 | 管理コマンドの登録用リンクがログに残る | 必須: URL は標準出力だけ（4-7・`create_shared_personal_admin` と同じ）。ログに値を出さない |
| Low | マルチテナント | 公式の組織の管理者が科目を物理削除すると、それを指すひとりの利用者の回（`QuizSession.subject` の `CASCADE`）も消える | 今のふつうの組織（管理者が科目を消すとメンバーの回も消える）と同じ扱い（設計書 9.3）。新しい漏れではない。受け入れ（retro で処遇を決める） |
| - | 入力検証 | なし（新しい入力は管理コマンドの引数だけ。組織名の長さ・空、ユーザーID・メールアドレスの重なりを確かめる・4-7） | - |
| - | OWASP Top 10 | IDOR（他組織の ID の直接指定）は上のマルチテナントの項目。XSS: 画面は固定の文を足すだけ。SQLi: ORM だけ。CSRF: 今の JWT のまま | - |
| - | ファイル操作 | なし（画像の配信の絞り込みを読む組織に替えるだけ。アップロードは `IsOrgAdmin` で本人だけの組織を断る） | - |
| - | 外部通信 | なし | - |
| - | 依存ライブラリ | なし（追加なし） | - |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `GET /api/subjects/<id>/`・`/api/problems/<id>/`・`/api/media/<id>/` | 組織の利用者・管理者 | 公式の科目・問題・画像の ID を直接指定 | 404 | Yes: TC-02 | Yes: 手動 6 | なし | High |
| 2 | `POST /api/quiz/`・`submit_answer`・`create_card`・`PUT /api/user/subjects/` | 組織の利用者 | 公式の科目・問題の ID を送って回・回答・カード・学ぶ科目を作る | 400／404 で記録が増えない | Yes: TC-03 | No | なし | High |
| 3 | `POST/PATCH/DELETE /api/subjects/`・`/api/problems/`・`upload_image`・`generate_ai` | ひとりの利用者（`role='user'` と以前の `role='admin'`） | 公式または本人の組織に書き込む | 403・数が変わらない | Yes: TC-06・TC-07 | No | なし | High |
| 4 | `GET /api/quiz/<id>/`・`/api/study/sr-cards/`・`/api/study/sr-reviews/`・`/api/dashboard/overview/`・`/api/members/` | 公式の組織の管理者 | ひとりの利用者の記録を読む | 一覧に出ない・詳細は 404・メンバー管理は 403 | Yes: TC-10 | Yes: 手動 5 | 今後、問題ごとの集計を足すイシューが例外を前提にしないと漏れる（R3） | High |
| 5 | `GET /api/subjects/public/?slug=`・`POST /api/auth/register/<slug>/` | 未認証 | 公式の slug で科目を読む・公式の組織のメンバーになる | 404／400・利用者が増えない | Yes: TC-22 | No | なし | Medium |
| 6 | `GET /api/subjects/<id>/`・`submit_answer` | ひとりの利用者 | 公式以外のほかの組織・本人の組織の以前の科目・問題を読む・答える | 404・記録が増えない | Yes: TC-04 | No | なし | High |
| 7 | 管理コマンド `create_official_organization` | サーバーの利用者（開発者） | 2 つ目の公式を作る・本人だけの公式を作る | `CommandError`／DB の `IntegrityError` | Yes: TC-08・TC-16 | Yes: 手動 1 | 操作の記録は後に回す（#675） | Medium |
| 8 | `/signup` のひとりで使う | 未認証 | 役割・所属を本文で送って管理者・別の組織になる | `role='user'`・新しい本人だけの組織（入力を使わない） | Yes: TC-13・TC-17（I666 TC-11） | No | 大量の登録への対策は後に回す（#667） | Medium |

## レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 2件 | 5件 |
| Medium  | 3件 | 3件 |
| Low     | 2件 | 0件 |

（High・Medium はすべて計画の必須の防御条件と TC で手当て済み）

### 残余リスク処遇
（retro 段階で決定する）
