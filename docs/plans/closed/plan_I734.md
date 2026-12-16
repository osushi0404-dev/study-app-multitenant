# I734 計画書: 個人で使う人を公式の組織のメンバーにする（本人ひとりの組織を作らない）

## 基本情報
- **計画書ID**: plan_I734
- **関連イシュー**: #734
- **Draft PR**: #736
- **作成根拠資料**: docs/issues/open/I734.md（起点イシュー）
- **実装後評価**: docs/reviews/open/I734_review.md
- **作成日**: 2026-12-09

## 1. 背景/目的
- `/signup` の「ひとりで使う」で登録した人を、本人だけの見えない組織（`is_individual=True`）ではなく、「公式」の組織（`is_official=True`）の一般のメンバー（`role='user'`）にする。本人ひとりの組織は作らない（2026-12-09 ユーザー判断）
- 公式の組織のメンバーに見えるのは自分の情報だけ。運営の管理者（公式の組織の `role='admin'`）は、メンバー管理の画面で一覧（ユーザー ID・メールアドレス・役割）を見るだけ（招待・ログインのやり直しの操作は出さない・API でも断る）。学習の記録は見えない

### 調査結果
**原因の概要**: 今は「ひとりで使う」を選ぶと、その人だけの見えない組織を作り、科目・問題は公式の組織のものを例外で読ませている。ユーザーの想定（公式の組織と、組織 A・B・C …）と違い、「同じ組織の全員」に効く決まり（I543 など）が個人で使う人に届かない。

**詳細**:
1. 登録: `backend/accounts/signup.py:121-125`（`complete_signup`）が「ひとりで使う」で `create_personal_organization`（`backend/accounts/services.py:71`）を呼び、`is_individual=True` の組織を作って `role='user'` で入れる。options（`signup.py:57-58`）は「個人利用」カテゴリが無ければ 400（`SIGNUP_UNAVAILABLE`）
2. 読む組織の例外: `backend/problems/querysets.py:13`（`learning_org_id`）が、本人ひとりの組織の利用者にだけ公式の組織の id を返す。使う所は `backend/core/subject_service.py:69`・`:120`・`:172`、`backend/problems/selectors.py:21`、`backend/problems/services/tenant_scope.py:21`・`:33`、記録の絞り込み `scope_to_user_org`（`querysets.py:33`）。書き込みの組織は `user.organization_id`
3. 管理をさせない判定: `backend/problems/views.py:35-48`（`IsOrgAdmin`）が、本人ひとりの組織の管理者を断る
4. メンバー管理: `backend/accounts/models.py:39`（`OrganizationQuerySet.invitable`）が本人ひとりの組織・公式の組織・共有の personal 組織を外す。`User.can_manage_members`（`models.py:207`）→ `IsOrgMemberManager`・`IsOrgSettingsManager`（`backend/accounts/permissions.py:17`・`:25`）→ `MemberViewSet`（`backend/accounts/views.py:334`）。公式の組織の管理者は今、メンバー管理も組織の情報の編集も使えない。`MemberSerializer`（`backend/accounts/serializers.py:232`）はメールアドレスを返さない。画面は `frontend/src/pages/MemberManagement.tsx`（201 行）・メニューは `frontend/src/components/Layout.tsx:86`
5. 画面の出し分け: `organization_is_individual`（`backend/accounts/serializers.py:213`・`:298`）を、`frontend/src/pages/Dashboard.tsx:76`→`frontend/src/components/dashboard/StartQuizCard.tsx:107`（公式の科目が 0 件のときの文）・`frontend/src/components/settings/LearningSubjectsCard.tsx:120`・`frontend/src/components/members/StaffCredentialsCard.tsx:24`・`frontend/src/pages/UserEdit.tsx:36`・`frontend/src/services/types.ts:30` が読む。運営の登録用リンクは `backend/accounts/registration_links.py:55` が本人ひとりの組織の人を 400（`INDIVIDUAL_TARGET`）で断る
6. DB: `is_individual` の列（`models.py:79`）と制約 `official_org_not_individual`（`models.py:117`）。組織を指す外部キーは `User.organization`・`Subject`・`Problem`・`MediaAsset`・`ProblemMediaAsset` の `organization`（どれも CASCADE）。学習の記録（`QuizSession`・`QuizAnswer`・studylogs）は組織を指さず、利用者と科目・問題を指す。トークンに組織は入っていない（`backend/accounts/` に独自の claim なし）
7. ほかに `is_individual` を前提にした所: `backend/accounts/legacy_cleanup.py:36`・`:46`（I668 の T2・T3）、`models.py:36`（`shared_personal`）、`backend/accounts/serializers.py:62-68`・`:124-129`（`UserRegistrationSerializer` の個人用の組織を作る道。I668 で `/register` を撤去した後は、どの画面からも context の `personal_category` が渡らない）、`backend/accounts/management/commands/seed_e2e.py:133-145`（`e2e_solo`）、`docs/runbooks/frontend-verify.md:38`
8. テスト（直す・消す対象）: `grep -rln "is_individual\|create_personal_organization\|organization_is_individual" backend frontend/src` の結果のテスト 10 本（`backend/accounts/tests/test_I539_personal_org_signup.py`・`test_I620_registration_links.py`・`test_I636_member_access.py`・`test_I665_official_org.py`・`test_I666_signup.py`・`test_I668_legacy_cleanup.py`・`test_I678_organization_settings.py`・`backend/dashboard/tests/test_I678_getting_started.py`・`backend/problems/tests/test_I665_official_content.py`、`frontend/src/components/members/__tests__/StaffCredentialsCard.test.tsx`・`frontend/src/components/settings/__tests__/LearningSubjectsCard.test.tsx`・`frontend/src/pages/__tests__/Dashboard.test.tsx`）。I539 のデータマイグレーション 0023 のテスト（TC-14・TC-15）は今のモデルで 0023 の関数を呼ぶので、列を消すと動かない
9. 開発の DB の今の数は、サンドボックスの中から `docker compose` が `.env` を読めず数えられなかった（実装の前に数えず、移すマイグレーションが件数をログに出す）

## 2. 受け入れ条件
- [ ] AC1: `/signup` で「ひとりで使う」を選んで登録した人は、公式の組織の一般の利用者（`role='user'`）になり、新しい組織は作られない
- [ ] AC2: その人は、公式の組織の科目・問題でクイズができ、ダッシュボードに自分の記録が出る
- [ ] AC3: その人には、公式の組織のほかのメンバーの情報（一覧・記録・ダッシュボード）が見えない。メンバーの一覧の API は 403、ほかのメンバーの記録を ID で指定しても 404
- [ ] AC4: その人は、科目・問題の作成・編集・削除ができない（403）
- [ ] AC5: 運営の管理者は、メンバー管理の画面で公式の組織のメンバーの一覧（ユーザー ID・メールアドレス・役割）を見られる
- [ ] AC6: 公式の組織のメンバー管理には「メンバーを追加」・登録用リンク・パスキーの操作が出ず、API で呼んでも 403 になる
- [ ] AC7: 運営の管理者は、個々のメンバーの学習の記録（API・ダッシュボード）を見られない
- [ ] AC8: ほかの組織（組織 A・B…）の利用者には、今までどおり公式の科目・問題が見えない（一覧に出ず、ID 指定で 404）。ほかの組織のメンバー管理は今までどおり使える
- [ ] AC9: 公式の組織がまだ無いときは、「ひとりで使う」で登録できない（400・「いまは『ひとりで使う』で登録できません」）
- [ ] AC10: マイグレーションの後、ひとりで使う人（本人ひとりの組織で科目を持たない組織の一般の利用者）はみな公式の組織の一般の利用者になり、空になった本人ひとりの組織は残らない。`is_individual` の列は無くなる。学習の記録・パスキーは失われない
- [ ] AC11: 設計書の 2 節・9 節が新しい形になっている（退会の対象は「公式の組織のメンバー」）

## 3. 影響範囲
- Backend: accounts（モデル・マイグレーション 2 本・登録・メンバー管理の権限と一覧・運営の登録用リンクの相手の判定・古い登録のシリアライザ・I668 の片付け・E2E の種データ）、problems（読む組織の決め方・`IsOrgAdmin`）、core（`subject_service` のコメント）、OpenAPI（`backend/openapi.yaml`）
- Frontend: メニュー・メンバー管理（見るだけの一覧を足す）・ダッシュボードとクイズの科目選び・設定の学ぶ科目・運営のユーザー編集の出し分けのフラグの差し替え、`frontend/src/types/api/schema.d.ts`・`frontend/src/services/types.ts`
- DB: データマイグレーション（ひとりで使う人を公式の組織へ移し、空の本人ひとりの組織を消す）とスキーマのマイグレーション（制約と `is_individual` の列を消す）。Danger Ops（9 節）
- Docs: `docs/proposals/organization_signup_design.md`（2 節・9 節）、`docs/runbooks/frontend-verify.md`（`e2e_solo` の行）
- Config/Infra: なし

## 4. 変更点一覧（具体）

### 修正アプローチ
- 「ひとりで使う人＝公式の組織の一般のメンバー」にすれば、読む組織の例外が要らなくなる。例外を消して、テナントの分離を「自分の組織だけ」に戻す
- 公式の組織の管理者には「メンバーを見る」だけを開ける。メンバー管理の権限を「見る（一覧）」と「管理する（作成・登録用リンク・パスキー）」に分け、公式の組織は見るだけにする。組織の情報の編集・はじめにすること（`IsOrgSettingsManager`）は今までどおり公式を外す
- 「ひとりで使う人か」は組織の印でなく「公式の組織の `role='user'`」で決める（`User.is_individual_user`）。画面と API は `organization_is_individual` の代わりにこれを返す
- 今の開発の DB のひとりで使う人は、データマイグレーションで公式の組織へ移す（役割は必ず `user` にする。古い形の管理者を公式の管理者にしない）。科目などを持つ古い本人ひとりの組織は動かさない（データを消さない）

### 4.1 モデル・マイグレーション（`backend/accounts/models.py`・`backend/accounts/migrations/`）
- `Organization.is_individual` と制約 `official_org_not_individual` を消す。`is_official` のコメントの「本人ひとりの組織の利用者だけが…読む」を「公式の組織のメンバーは自分の組織として読む」に直す
- `OrganizationQuerySet.shared_personal()` の `is_individual=False` を外す（列が無くなるため。種類と slug で見分ける）。`invitable()` は `filter(is_active=True, is_official=False)`（共有の personal は今までどおり外す）
- `User.can_view_members`（property・bool）を足す: `can_manage_members`、または `role == 'admin'` かつ組織が有効な公式の組織（`is_official=True, is_active=True`）。`can_manage_members` は今のまま（`invitable()`）
- `User.is_individual_user`（property・bool）を足す: `role == 'user'` かつ組織が公式の組織（`organization.is_official`。`is_active` は見ない — 公式の組織を止めても、その人がひとりで使う人であることは変わらず、運営の登録用リンクの対象外のままにする）。読むのは `self.organization`（呼ぶ側の一覧は `select_related('organization')` 済み）
- `0030_move_individual_users_to_official.py`（RunPython・`reverse_code=migrations.RunPython.noop`）: 依存は `accounts.0029` と、`problems` の最新のマイグレーション（科目・画像の有無を見るため）
  ```python
  def move_individual_users_to_official(apps, schema_editor):
      Organization = apps.get_model('accounts', 'Organization')
      User = apps.get_model('accounts', 'User')
      official = Organization.objects.filter(is_official=True).first()
      if official is None:
          # 公式の組織が無い DB では動かさない。移せなかった人の数を警告のログに出す（R6）
          return
      # 科目・問題・画像を持つ古い本人ひとりの組織は動かさない（中身を消さない）
      targets = (Organization.objects.filter(is_individual=True, is_official=False)
                 .filter(subjects__isnull=True, problems__isnull=True, media_assets__isnull=True,
                         problemmediaasset__isnull=True))
      moved = User.objects.filter(organization__in=targets, is_staff=False, is_superuser=False) \
          .update(organization=official, role='user')
      Organization.objects.filter(pk__in=targets.values('pk'), users__isnull=True).delete()
  ```
  （逆向きの名前は今のモデルで確かめた: `Subject.organization` の `related_name='subjects'`（`backend/problems/models.py:38`）・`Problem.organization` の `'problems'`（`:92`）・`MediaAsset.organization` の `'media_assets'`（`:298`）・`ProblemMediaAsset.organization` は related_name なし＝既定の `problemmediaasset`（`:405`）。組織を指す外部キーはこの 4 つと `User.organization` だけ（`grep "accounts.Organization'\|Organization," backend --include=models.py`）。件数は `logging.getLogger(__name__)` で `moved=%s deleted=%s` を info に、公式の組織が無くて移せなかった人の数を `not_moved=%s` で warning に出す。個人情報は出さない）
- `0031_remove_organization_is_individual.py`: `RemoveConstraint(official_org_not_individual)`・`RemoveField(is_individual)`（`makemigrations` で作る）

### 4.2 登録（`backend/accounts/signup.py`・`backend/accounts/services.py`・`backend/accounts/serializers.py`）
- `signup.py`: `_personal_category_or_error` を `_official_organization_or_error()`（有効な公式の組織を返す。無ければ `logger.error('signup unavailable reason=official_org_missing')` と 400 `{'kind': [SIGNUP_UNAVAILABLE]}`）に置き換える。options の確かめ（`signup.py:57`）と `complete_signup` の「ひとりで使う」（`organization = _official_organization_or_error(); role = 'user'`）で使う。モジュールの先頭の説明とコメントを新しい形に直す。組織で使うの `is_individual=False` の引数を消す
- `services.py`: `create_personal_organization`・`new_personal_org_slug`・`personal_org_name`・`PERSONAL_ORG_SLUG_PREFIX` を消す（使う所が無くなる。マイグレーション 0023 は自分の中に写しを持つ）。モジュールの説明を直す。`get_personal_category` は `/signup` の選べるカテゴリの除外（`services.py:118`）が `PERSONAL_SLUG` を使うだけなので、使う所が無くなれば消す
- `serializers.py` の `UserRegistrationSerializer`: 個人用の組織を作る道（`personal_category`）を消し、context の `organization` を必須にする（無ければ `ImproperlyConfigured`）。`create` は `role='user'` だけ。`UserSerializer`: `organization_is_individual` を消し、`can_view_members`（bool）と `is_individual_user`（bool）を足す。`AdminUserSerializer`: `organization_is_individual` を `is_individual_user` に置き換える。`MemberSerializer`: `email` を足す（読み取りだけ・null 可）

### 4.3 読む組織と管理の判定（`backend/problems/`・`backend/core/subject_service.py`）
- `querysets.py` の `learning_org_id(user)`: 例外を消し、`user.organization_id`（無ければ None）を返す。説明を「読む組織＝自分の組織。例外は無い（I734 で公式の組織の例外をなくした）」に直す。呼ぶ所の数を減らす作り替えはしない（関数は 1 か所の決まりとして残す）
- `selectors.py`・`services/tenant_scope.py`・`core/subject_service.py` のコメントの「本人ひとりの組織の利用者は『公式』の組織・I665」を消す（振る舞いは関数の側で変わる）
- `views.py` の `IsOrgAdmin`: 本人ひとりの組織の判定を消し、`role == 'admin'` だけにする（ひとりで使う人は `role='user'` なので断られる）

### 4.4 メンバー管理（`backend/accounts/permissions.py`・`backend/accounts/views.py`・`backend/accounts/registration_links.py`）
- `permissions.py`: `IsOrgMemberViewer`（`user.can_view_members`。message `'メンバーを管理する権限がありません'` は `IsOrgMemberManager` と同じ）を足す
- `views.py` の `MemberViewSet`: `get_permissions()` を上書きし、`self.action == 'list'` のときだけ `[IsAuthenticated(), IsOrgMemberViewer()]`、ほかは `super().get_permissions()`（`permission_classes = [IsAuthenticated, IsOrgMemberManager]` と、書き込みの action の `HasRecentReauth`）。`member_passkeys`（GET）も管理する側にする。説明を直す
  | URL | メソッド | 権限 | 応答 |
  |---|---|---|---|
  | `/api/members/` | GET | `IsAuthenticated`・`IsOrgMemberViewer` | 200 `{count, next, previous, results: [MemberSerializer]}`（20 件ごと） |
  | `/api/members/` | POST | `IsAuthenticated`・`IsOrgMemberManager` | 201 `MemberSerializer`／公式の管理者は 403 `{"error": {"main_message": "メンバーを管理する権限がありません", …}}` |
  | `/api/members/<id>/passkeys/` | GET | 同上 | 200／公式の管理者は 403 |
  | `/api/members/<id>/passkeys/<passkey_id>/` | DELETE | 同上＋`HasRecentReauth` | 204／公式の管理者は 403 |
  | `/api/members/<id>/registration-link/` | POST・DELETE | 同上＋`HasRecentReauth` | 201・204／公式の管理者は 403 |
  （URL の正は `backend/accounts/urls.py` のルーターの登録。実装で確かめて違えば直す。エラーの形は `core.exceptions.custom_exception_handler`）
- `registration_links.py` の `ensure_target`: 運営の範囲で断る相手を `target.organization.is_individual` から `target.is_individual_user` に変える（文 `INDIVIDUAL_TARGET` はそのまま）。`backend/accounts/views.py:576` のコメントを直す

### 4.5 片付け・種データ（`backend/accounts/legacy_cleanup.py`・`backend/accounts/management/commands/seed_e2e.py`）
- `legacy_cleanup.py`: T2（以前の `/register` の本人ひとりの組織）は列が無くなり見分けられないので、対象から外す（データマイグレーションは科目のある古い本人ひとりの組織を動かさず、ふつうの組織として残す）。T3 の `organization__is_individual=False` を消す（公式は `is_official=False` で外れたまま）。説明と管理コマンドの出力の行を合わせる
- `seed_e2e.py`: `e2e_solo` を公式の組織の `role='user'` で作る（公式の組織は `_seed_official_subject` と同じ方法で用意する。共通の取り出しの関数にまとめる）。`e2e-org-solo` は作らない

### 4.6 画面（`frontend/src/`）
- `types/api/schema.d.ts`・`backend/openapi.yaml`: 作り直す（`docs/runbooks/common-commands.md` の手順）
- `services/types.ts`: `organization_is_individual` を消し、`can_view_members?: boolean`・`is_individual_user?: boolean` を足す
- `components/Layout.tsx:86`: メニューの「メンバー管理」を `user?.can_view_members` で出す
- `pages/MemberManagement.tsx`: `can_manage_members` なら今の画面、`can_view_members` だけなら新しい部品 `components/members/MemberListReadOnly.tsx`、どちらでもなければ今の `NO_ACCESS`。見出しは同じ「メンバー管理」
- `components/members/MemberListReadOnly.tsx`（新規）: `useMembers(viewerId, page).list` の一覧を、列「ユーザーID」「メールアドレス」（無ければ「—」）「役割」で出す。追加のボタン・登録用リンク・パスキー・操作の列は出さない。4 つの状態（読み込み中の Skeleton・失敗のときの「メンバーを読み込めませんでした」と［再読み込み］・0 件の「メンバーはまだいません」・一覧）とページ分けは今の画面と同じ
- `pages/Dashboard.tsx:76`: `isIndividual={user?.is_individual_user === true}`
- `components/settings/LearningSubjectsCard.tsx:120`: `user?.is_individual_user`
- `components/members/StaffCredentialsCard.tsx:16`・`:24`・`pages/UserEdit.tsx:36`: `organization_is_individual` を `is_individual_user` に

### 4.7 文書
- `docs/proposals/organization_signup_design.md`: 2 節の表の「ひとりの利用者」を「公式の組織の一般のメンバー（`role='user'`）」に。9.1〜9.3 を、公式の組織のメンバーとして自分の組織の科目・問題を読む形に書き換える（テナントの分離の例外・組織をまたぐ参照・5 つの組み合わせの認可テストを、新しい組み合わせに直す）。運営の管理者はメンバーの一覧だけを見る・学習の記録は見えない、ひとりで使う人どうしは見えない、退会の対象は「公式の組織のメンバー」と書く
- `docs/runbooks/frontend-verify.md:38`: `e2e_solo` の組織を「公式の組織（`role='user'`）」に

## 5. 実装手順（ステップ）
1. **DB とマイグレーション**（未知のリスクを先に）: 4.1 のモデル・2 本のマイグレーション・`is_individual_user`・`can_view_members`。移す処理のテスト → TC-01〜TC-04
2. **登録と読む組織**（ステップ 1 の後）: 4.2・4.3。ひとりで使う人が公式の組織に入り、公式の科目でクイズができる → TC-05〜TC-11
3. **メンバー管理**（ステップ 1 の後。2 と並行してよい）: 4.4 の権限と一覧の API、4.6 のメニュー・`MemberManagement`・`MemberListReadOnly`、OpenAPI と型の作り直し → TC-12〜TC-17、TC-22・TC-23
4. **画面のフラグの差し替え**（ステップ 2・3 の後）: 4.6 の残り（Dashboard・LearningSubjectsCard・StaffCredentialsCard・UserEdit）と 4.4 の `ensure_target` → TC-18・TC-19・TC-24
5. **片付け・種データ・既存のテストの直し**（ステップ 1〜4 の後）: 4.5、1 の詳細 8 のテストの直しと消し（0023 の TC-14・TC-15 は消す。理由をテストのファイルの先頭の説明に書く） → TC-20・TC-21
6. **文書**: 4.7 → レビューで見る
- 実装後にサービスの再起動が要る（マイグレーションを流すため。流す前に Danger Ops の控えと承認）

## 6. テスト計画
### 自動
- テストの階層: モデル・マイグレーション・権限・登録はユニット／結合（pytest。`backend/accounts/tests/test_I734_official_members.py`・`backend/problems/tests/test_I734_official_reads.py`）。画面の出し分けは Vitest（`frontend/src/components/members/__tests__/MemberListReadOnly.test.tsx`・`frontend/src/pages/__tests__/MemberManagement.test.tsx`・`frontend/src/components/__tests__/Layout.test.tsx` のうち当たるもの）。通しは今の E2E（`e2e/tests/signup.spec.ts` の TC-25 が、ひとりで使う人の登録からクイズまでを通す）
- 認可とテナントの境界のテスト（規約 §13）: 公式の管理者・公式の一般のメンバー・ほかの組織の管理者・ほかの組織のメンバー・認証なしの 5 者で、メンバーの一覧・作成・登録用リンク・科目の作成・公式の科目の読み取りを確かめる（TC 一覧は auto_test）
- データマイグレーションは本体の関数 `move_users_to_official` を今のモデルで呼び、移す・動かさない・消す・消さないを確かめる（TC-01〜TC-04・TC-03b。計画変更記録を参照）
- 詳細は `docs/tests/open/I734_auto_test.md`
### 手動
- `docs/tests/open/I734_manual_test.md`（Claude が Playwright MCP で画面を確かめる）

## 7. ロールバック
- コード: PR を戻す（revert）
- DB: マイグレーション 0031 は逆向きで列を `False` で戻せる。0030 は逆向きは何もしない（移した人は公式の組織の一般のメンバーのまま。戻した古いコードでも、公式の組織の一般のメンバーは自分の組織＝公式を読むので、学べる。消した空の組織は中身が無い）。完全に戻すときは Danger Ops の控え（`backup_I734_before_*.sql`）を流し込む（それ自体が危険操作）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 移すときに古い形の本人ひとりの組織の管理者（`role='admin'`）が公式の組織の管理者になり、公式の科目を書き換えられる | 移すときに役割を必ず `user` にする（TC-02） | 回避 |
| R2: 科目・問題・画像を持つ古い本人ひとりの組織を消して中身が失われる | 中身のある組織は動かさない。消すのは利用者が 0 人になった中身の無い組織だけ（TC-03・TC-03b） | 回避 |
| R3: 公式の組織のメンバーどうし・運営の管理者に、ほかの人の学習の記録が見える | 記録の取り出しは今までどおり本人の分だけ（`OrgScopedQuerySet.for_user`）。実装のステップ 3 で、学習の記録・クイズ・ダッシュボード・統計の API（`backend/studylogs/urls.py`・`backend/problems/urls.py`・`backend/dashboard/urls.py` の全部）を洗い出し、利用者で絞る方法を 1 本ずつレビュー文書の自律判断の記録に書く。メンバーの一覧は一般のメンバーに 403（TC-12〜TC-16）。設計書 9 節を直し、敵対的レビューの V1〜V3 で確かめる | 回避 |
| R4: 公式の組織の管理者が、メンバー管理の作成・登録用リンクで公式の組織に人を入れたり、一般のメンバーのパスキーを消したりできる | 見るのは `IsOrgMemberViewer`、ほかは `IsOrgMemberManager`（公式は外れたまま）。一覧以外の全 action で 403 を確かめる（TC-13） | 回避 |
| R5: 例外を消したことで、ほかの組織の利用者に公式の科目が見える | 読む組織は自分の組織だけになるので、公式は公式のメンバーにしか当たらない。ほかの組織の利用者の一覧・ID 指定の 404 を確かめる（TC-10） | 回避 |
| R6: 公式の組織が無い DB（ほかのワークツリー）では、ひとりで使う人が移らず、その人は列が消えた後に空の自分の組織だけを読む（何も学べない） | 開発の DB だけの話で、本番は無い。公式の組織は管理コマンドで作れ、作った後は新しい登録が公式に入る。移らなかった人は、管理コマンドを作らず、必要なら作り直してもらう。0030 は移せなかった人の数を警告のログに出し、気づけるようにする。受け入れの根拠: 設計確認メモ（2026-12-09 ユーザー判断「推奨で」・docs/issues/open/I734.md） | 受け入れ |
| R7: 0030 の逆向きが何もしないので、戻しても移した人は公式の組織に残る | 古いコードでも公式の一般のメンバーは公式の科目を読めて学べる。完全に戻すのは控えから（7 節） | 受け入れ |
| R8: マイグレーションはコンテナの起動で自動で流れ、ほかのワークツリーの DB でも人が移る | 移すのは「中身の無い本人ひとりの組織の一般の利用者」だけで、データは消えない（組織の行だけが消える）。受け入れの根拠: 設計確認メモ（2026-12-09 ユーザー判断「推奨で」・docs/issues/open/I734.md） | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- ひとりで使う人は等しくみんな公式の組織に属する。本人ひとりの組織は作らない
- 公式の組織のメンバーに見えるのは自分の情報だけ。退会の仕組みは #673
- 運営の管理者はメンバーの一覧を見られる（見るだけ。招待・管理者にする・ログインのやり直しは出さない・API でも断る）。学習の記録は見られない
- 開発の DB のひとりで使う人は公式の組織へ移し、本人ひとりの組織は消す。公式の組織が無いときは「ひとりで使う」で登録できない
Claude が決めた（技術的な選択と理由）:
- `is_individual` の列は消す — 列を残すと読む所の無い印が残り、次に読む人が「本人ひとりの組織」がまだあると誤読する。Danger Ops は移す処理と合わせて 1 回で済む
- 移すのはデータマイグレーション（RunPython）で行う。I668 の片付けは管理コマンドにしたが、今回は列を消すマイグレーションの前に必ず移しておく必要があり、順を DB の仕組みで保証できるマイグレーションにした。消すのは中身の無い組織の行だけで、利用者と記録は残る
- 移すときは役割を `user` にし、運営（`is_staff`・`is_superuser`）は動かさない — R1
- 中身（科目・問題・画像）のある古い本人ひとりの組織は動かさない — R2。I668 の T2 は列が無くなって見分けられないので片付けの対象から外す
- 権限は「見る」（`IsOrgMemberViewer`・`can_view_members`）と「管理する」（今の `IsOrgMemberManager`・`can_manage_members`）に分ける — 公式の組織に開けるのは一覧だけにし、作成・登録用リンク・パスキーと、組織の情報の編集・はじめにすること（`IsOrgSettingsManager` は `can_manage_members` のまま）は開けない（最小権限）
- 「ひとりで使う人か」は `User.is_individual_user`（公式の組織の `role='user'`）で決め、API の項目名も `is_individual_user` にする — 組織の印が無くなるので、組織でなく利用者の性質として表す
- `learning_org_id` は関数として残し、中身を `user.organization_id` にする — 呼ぶ所（6 か所）を変えずに例外だけを消せる。名前は今の使い方（読む組織）に合っている
- メンバーの一覧の API に `email` を足す（組織で使うの管理者にも返る）— 運営の管理者が問い合わせに使う。組織で使うの管理者にとっても自分の組織のメンバーで、登録用リンクのメンバーはメールアドレスを持たない（null）。組織で使うの画面の列は変えない
- 見るだけの一覧は別の部品 `MemberListReadOnly` にする — `MemberManagement.tsx` は 201 行で、規約 §4 の 200 行を超えるので、管理の画面に条件を足さず分ける
- `UserRegistrationSerializer` の個人用の組織を作る道を消す — 渡す画面が無く（I668 で `/register` を撤去）、`create_personal_organization` を消すと動かない道になる。運営のユーザー作成の 500（#548）はこのイシューで直さない
- I539 の 0023 のテスト（TC-14・TC-15）は消す — 今のモデルで過去のマイグレーションの関数を呼ぶ形で、列を消すと動かない。0023 は流し終えた過去のマイグレーション
- セキュリティ: 入力は今までどおりシリアライザで確かめる（登録の `kind` は `ChoiceField`）。組織は `request.user` と公式の組織の行から決め、リクエストの値から決めない。ログに個人情報を出さない（利用者は UUID・件数だけ）。XSS・CSRF・インジェクションに関わる新しい入力・出力は無い（メールアドレスは React の既定の文字の出力）。依存の追加なし。bandit は MEDIUM 以上・npm audit は high/critical を直す対象
- P3/P5/P8: DB の変更あり（10 節）。外部 API・非同期処理なし（11 節は不要）。新しいインフラ・費用なし（12 節は不要）
- P6: 画面の変更あり（13 節）
- P9: 個人情報・テナントのデータを扱う（15 節）
- 一覧 I224 F9・I223 B1〜B4: 残す — ハーネスの別の話（`FILE=-`）で、このイシューの変更と関係しない
- 一覧 I586 S1（`docs/runbooks/frontend-verify.md`）: 残す — `--secrets` の書き方の置き場所の話で、今回直す `e2e_solo` の行と関係しない
- 一覧 I684 F3〜F7・F9〜F13（`docs/proposals/organization_signup_design.md`）: 残す — 4・5・6・10・12〜15・19 節の話で、今回直す 2 節・9 節と関係しない
Danger Ops（有）:
- **何を**: マイグレーション 0030（ひとりで使う人を公式の組織へ移し、中身の無い本人ひとりの組織の行を消す）と 0031（制約と `is_individual` の列を消す）を、この作業ツリーの開発の DB に流す（コンテナの起動・`migrate`）
- **影響範囲**: 開発の DB の本人ひとりの組織とその利用者（`e2e_solo` と、`/signup` で作った確かめ用の人）。ほかのワークツリーの DB にも、develop を取り込んだ後の起動で同じことが起きる（R8）
- **代替案**: 列を残して印を読まないだけにする（Danger Ops を避けられるが、読まない印が残り誤読のもと）／管理コマンドで手で移す（I668 の形。列を消すマイグレーションとの順を人が守る必要がある）
- **ロールバック**: 流す前に `bash scripts/claude/db-backup.sh I734_before` で控えを取る（`backup_I734_before_<日時>.sql`）。戻すときはその控えを `psql` で流し込む（危険操作・承認が要る）
- **実行コマンド**: `bash scripts/claude/db-backup.sh I734_before` の後、`DANGER_OK=1 docker compose exec backend python manage.py migrate accounts`
- **承認**: 設計確認メモ（2026-12-09 ユーザー判断「推奨で」・docs/issues/open/I734.md。ほかのワークツリーへの影響〔R6・R8〕を含めて受け入れ）。その前の答え「BPの観点でベストなやり方で進めて。」で、マイグレーションでの移し替え（控えを取ってから流す・冪等・データを消さない）を進め方として任された。実行（`DANGER_OK=1` の `migrate`）の承認画面は、その時点でユーザーが押す

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 運営の管理者が、迷惑な使い方をする公式の組織のメンバーを止める・外す操作 | #675 | 幹を先に（I708）。設計確認メモで後のイシューと決めた |
| 公式の組織のメンバーの退会 | #673 | 設計確認メモ（仕組みは #673。#673 にコメント済み） |
| 公式の組織が無い DB で移らなかった本人ひとりの組織の利用者の扱い（R6） | #737 | 幹を先に（I708）。開発の DB だけの異常系 |
| 新しい科目を同じ組織の全員の学ぶ科目に入れる・ひとりで使う人の登録で公式の科目を全部入れる | #543 | 設計確認メモ（このイシューの後に進める） |
| 運営のユーザー作成（`POST /api/admin/users/`）の 500 | #548 | このイシューの範囲外（`UserRegistrationSerializer` に組織を渡していない既存の不具合。個人用の組織を作る道を消しても 500 のまま変わらない） |

## 10. データ整合性設計
- 制約: `official_org_not_individual`（CHECK）を消す（列ごと無くなる）。`unique_official_organization` は残す。`User.organization` は CASCADE のまま（消す組織は利用者 0 人を確かめてから消す）
- トランザクション: 0030 は Django のマイグレーションの 1 つのトランザクション（PostgreSQL）の中で、移す `update` と消す `delete` を流す。途中で失敗すれば全部が戻る
- 冪等: 2 回目は移す相手が無く（本人ひとりの組織が残っていない）、何も変えない（TC-04）
- 同時更新: マイグレーションはアプリの起動の前に流れる。同時の登録は考えない
- 安全性: 0030（データ）と 0031（スキーマ）を分ける（規約 §4）。0031 は `is_individual` を読むコードを全部消した後に流れる（同じ PR）。古いコードに戻したとき列は `db_default=False` で戻る
- 記録の整合: 移した人の学習の記録は公式の組織の問題を指していた（I665 の組織をまたぐ参照）。移した後は自分の組織の問題になり、絞り込み（`scope_to_user_org`）でそのまま読める（TC-11）

## 13. 性能・UX設計
- N+1: メンバーの一覧は今の `get_queryset`（注釈つき・20 件ごと）のまま。`email` は同じ行の列。`can_view_members`・`is_individual_user` は 1 人分の判定で、`/api/auth/me/` に 1 回の `exists()` が増えるだけ。運営のユーザーの一覧は `select_related('organization')` 済み
- 公式の組織のメンバーは多くなりうるが、一覧は 20 件ごとのページ分け（今のまま）
- 4 つの状態: `MemberListReadOnly` は読み込み中（Skeleton・`aria-label="メンバーを読み込み中"`）・失敗（Alert と［再読み込み］）・0 件（「メンバーはまだいません」）・一覧を出し分ける
- 削除などの壊す操作: 見るだけの画面には無い
- アクセシビリティ: 表は今の画面と同じ（`aria-label="メンバーの一覧"`・横に流れる枠に名前と `tabIndex`）。列の見出しは `th`

## 15. プライバシー・コンプライアンス設計
- 個人で使う人の学習の記録は本人だけが見る。公式の組織の一般のメンバーはメンバーの一覧の API に 403。運営の管理者は一覧（ユーザー ID・メールアドレス・役割）だけを見て、記録・ダッシュボードの数字は見ない（記録を見る画面・API は無い。設計書 9 節に書く）
- メールアドレスを運営の管理者に見せるのは、ユーザーの判断（問い合わせ・迷惑な使い方への対処）
- テナントの混在: ひとりで使う人の記録は公式の組織のメンバーの記録として、公式の組織の中に閉じる。ほかの組織とは今までどおり混ざらない
- 保持期間・削除権: 退会（#673）で扱う。このイシューでは変えない
- 高リスク判定: 認可・テナントの境界・マイグレーションを変えるので高リスクに当たる見込み（design-security-review の対象）

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | 公式の組織の一般のメンバー（ひとりで使う人）が、ほかのメンバーの一覧・記録（クイズのセッション・回答・学習の記録・ダッシュボード）を API で取れない。TC-12・TC-14・TC-15 が当たる |
| V2 | 1 | 読んで可 | 運営の管理者が、メンバー管理の一覧以外（作成・登録用リンク・パスキーの一覧と削除・組織の情報の編集・はじめにすること）を使えず、メンバーの学習の記録を取れない。TC-13・TC-16・TC-17 が当たる |
| V3 | 3 | 読んで可 | 読む組織の例外を消した後、ほかの組織の利用者が公式の科目・問題・画像を読めず、公式の組織のメンバーがほかの組織のものを読めない。TC-10 が当たる |
| V4 | 2 | 読んで可 | データマイグレーションのテストが、古い形の管理者を `user` にすること・中身のある組織を動かさないこと・運営を動かさないことを、直す前の処理（役割を変えない・中身を見ない）で落ちる形で確かめている。TC-01〜TC-04 が当たる |
| V5 | 3 | 読んで可 | `is_individual`・`organization_is_individual`・`create_personal_organization` を読む所がコード（マイグレーションの過去の版を除く）に残っていない。残れば CI が落ちる（列を読むと pytest の `FieldError`、画面の型から項目を消すので `tsc`）。決定論の grep の TC は作らない（plan-writing-rules「決定論テストの対象の選び方」: 壊れると CI で気づける） |

## 計画変更記録
- 2026-12-09 fix-loop（コードレビュー F1）: 計画書の記載: [I668 の T3 は今までどおり（T2 だけを外す）] → 採った方法: [T3 から本人ひとりの組織（`type='personal'` かつ `slug` が `p-` で始まる）のメンバーを外した。テストは `test_I668_legacy_cleanup.py` の `world` に移らなかったひとりで使う人を足し、`test_tc20_solo_org_exclusion_needs_personal_type_and_prefix` を足した（名前の TC-20 はテスト文書の TC-20〔片付けのテストの直し〕の一部の意味。番号のそろえは後続のイシュー）] — 理由: 0030 で公式の組織へ移らなかったひとりで使う人（R6）が T3 に当たり、片付けのコマンドで消えたため。計画レビューのやり直し: 不要（受け入れ条件「公式の組織の一般のメンバーは T3 に数えない」を守る側の直しで、方式・範囲は変えない）
- 2026-12-09 implement（/simplify）: 計画書の記載: [`OrganizationQuerySet.member_viewable()` を足し、`can_view_members` はそれで判定する] → 採った方法: [`member_viewable()` は足さず、`can_view_members` を `can_manage_members or (admin かつ組織が有効な公式)` で判定する。画面のメンバーの一覧の外枠（読み込み中・失敗・0 件・表・ページ送り）は `MemberListBody` にまとめ、`MemberManagement` と `MemberListReadOnly` が列と行だけを渡す] — 理由: 使う所が 1 か所の QuerySet と入れ子の問い合わせが要らず、組織の行はすでに読み込んでいる。画面は同じ外枠の写しをなくし、文言・a11y のずれを防ぐ。判定の結果・画面の表示は同じ（TC-07・TC-14・TC-22・TC-23 で確かめる）。計画レビューのやり直し: 不要（内部の整理で、方式・範囲・受け入れ条件は変えない）
- 2026-12-09 implement: 計画書の記載: [I539 の 0023 のテスト（TC-14・TC-15）を消す] → 採った方法: [I539 の 0023 のテスト（TC-14〜TC-16）に加え、I668 の 0029 のテスト（`test_I668_legacy_cleanup.py` の TC-07・TC-08）も消す。理由はそれぞれのファイルの先頭の説明に書いた] — 理由: 0029 の関数も `is_individual=False` で絞るので、今のモデル（列なし）で呼ぶと動かない（0023 と同じ理由）。0029 は流し終えた過去のマイグレーションで、中身は変えない。計画レビューのやり直し: 不要（消すテストの理由が計画書の既存の判断と同じで、方式・範囲・受け入れ条件は変えない）
- 2026-12-09 implement: 計画書の記載: [データマイグレーションは `MigrationExecutor` で 0029 → 0030 を流し、移す・動かさない・消す・消さないを確かめる（TC-01〜TC-04）] → 採った方法: [0030 の本体を `move_users_to_official(*, organization_model, user_model, content_models, individual)` に分け、テストは今のモデルと対象の組織の QuerySet を渡して呼ぶ。本人ひとりの組織の選び方（`is_individual=True`）はマイグレーションの薄い関数に残し、手動テスト 1 で開発の DB に流して確かめる] — 理由: `backend/pytest.ini` が `--no-migrations` で、テストの DB は今のモデル（`is_individual` の列なし）から作られる。`MigrationExecutor` で過去の状態に戻すと、記録の無い DB に全マイグレーションを流し直すことになり動かない。テストの手段だけの変更で、確かめる中身（TC-01〜TC-04・TC-03b）は同じ。計画レビューのやり直し: 不要（テストの手段の変更で、方式・範囲・受け入れ条件は変えない）
- 2026-12-09 plan-review（2 回目）: 計画書の記載: [Danger Ops の承認の根拠・R3 の洗い出し] → 採った方法: [承認の根拠を設計確認メモに揃えた。R3 に記録の API の洗い出しをステップ 3 で行い記録すると足した。TC-16 に運営の管理者の記録の API を足した] — 理由: 計画レビュー 2 回目の Warning への対応。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-09 plan-review: 計画書の記載: [R6・R8 の受け入れの根拠「BPの観点でベストなやり方で進めて。」] → 採った方法: [R6・R8 の具体的な影響をユーザーに聞き、「推奨で（どちらも受け入れる）」の答えを設計確認メモ（イシューの写し）に書き、根拠を差し替えた。あわせて #548 を後に回す項目の表へ・0030 の逆向きの名前の確定・TC-03 の拡張と TC-03b・`is_individual_user` は `is_active` を見ない] — 理由: 計画レビューの Blocker 2 件と Warning への対応。計画レビューのやり直し: 要（受け入れのリスクの根拠を変えた）

## レビュー結果
- [20261209_1943 判定: ✅ 完了](../../reviews/closed/I734_plan_review_20261209_1943.md)
- [20261209_1939 判定: 差し戻し（Blocker 2件）](../../reviews/closed/I734_plan_review_20261209_1939.md)

## セキュリティレビュー結果

**実施日**: 2026-12-09

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| High | 認可・マルチテナント | 今までひとりで使う人は自分だけの組織にいたので、「組織で絞る（利用者で絞らない）」読み取りがあっても他人は混ざらなかった。公式の組織に全員が入ると、組織だけで絞る API が 1 つでもあれば、ほかのメンバーの記録・利用者が見える | 必須: 実装のステップ 3 で、学習の記録・クイズ・ダッシュボード・統計・学ぶ科目の API（`backend/studylogs/urls.py`・`backend/problems/urls.py`・`backend/dashboard/urls.py`・`backend/api/views/user_subjects.py`）を洗い出し、記録は利用者で絞る（`for_user`・`request.user`）ことを 1 本ずつ自律判断の記録に書く。組織だけで絞る記録の API が見つかれば、このイシューで利用者で絞る形に直す（R3・TC-15・TC-16b） |
| High | 認可 | ひとりで使う人が公式の組織のメンバーになるので、`role` を見ずに `user.organization_id` へ書き込む入口があれば、公式の科目・問題・画像を書き換えられる | 確かめた: 科目の作成・更新・削除は `IsOrgAdmin`（`backend/problems/views.py:63-68`）、問題・画像・AI 生成・取り込みは `ProblemViewSet` の `[IsAuthenticated, IsOrgAdmin]`（`:122`・action の上書き無し）。`IsOrgAdmin` は `role == 'admin'` を必ず見る。禁止: `IsOrgAdmin` から `role` の判定を外すこと。TC-09 で 4 つの書き込みが 403 |
| High | 認可（権限の昇格） | データマイグレーションで、古い形の本人ひとりの組織の管理者（`role='admin'`）が公式の組織の管理者になると、公式の科目を書き換えられ、メンバーの一覧（メールアドレス）も見える | 必須: 移すときは `role='user'` にそろえる。`is_staff`・`is_superuser` は動かさない（R1・TC-02・TC-03b） |
| Medium | 機密情報 | 運営の管理者に、ひとりで使う人のメールアドレスを見せる（新しい個人情報の取り扱い） | ユーザーの判断（設計確認メモ）。見せるのは `can_view_members` の管理者だけで、一般のメンバーは 403（TC-12）。ログにメールアドレスを出さない（マイグレーション・登録のログは件数と UUID だけ） |
| Medium | 認可 | `MemberViewSet` で「見る」と「管理する」を分けるとき、`get_permissions` の上書きで書き込みの action の `HasRecentReauth` や `IsOrgMemberManager` が外れる | 必須: `list` のときだけ `IsOrgMemberViewer` に替え、ほかは `super().get_permissions()`（mixin の `HasRecentReauth` を残す）。規約 §6 の `get_permissions` の注意。TC-13 で一覧以外の全 action が 403 |
| Low | 認証 | だれでも `/signup` から公式の組織に入れる（前は本人だけの組織だったので、入っても他人に影響が無かった） | 入っても `role='user'` で、見えるのは自分の情報と公式の科目・問題だけ（読むだけ）。大量の登録の対策は #667（第 3 段）。今の `signup` のスロットルはそのまま |
| — | 入力検証 | なし（新しい入力は無い。登録の `kind` は今のシリアライザで確かめる。組織はリクエストの値から決めない） | — |
| — | OWASP Top 10 | なし（新しい HTML の出力・SQL の組み立て・CSRF の対象は無い。IDOR は上の認可の行と TC-15・TC-16b で見る） | — |
| — | ファイル操作 | なし（画像の扱いは変えない。公式の画像の配信は `visible_media_assets` が自分の組織＝公式で絞る） | — |
| — | 外部通信 | なし | — |
| — | 依存ライブラリ | なし（追加なし） | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `GET /api/members/` | ひとりで使う人（公式の一般） | ほかのメンバーの一覧・メールアドレスを取る | 403 | Yes: TC-12 | Yes: 手動 4 | なし | High |
| 2 | クイズのセッション・回答・学習の記録の詳細 | ひとりで使う人 | ほかのメンバーの記録を ID で指定して読む | 404（利用者で絞る） | Yes: TC-15 | No | 洗い出しの漏れ（設計レビューの 1 行目で全 API を確かめる） | High |
| 3 | `POST /api/subjects/`・`/api/problems/`・画像・AI 生成 | ひとりで使う人 | 公式の科目・問題を作る・書き換える | 403（`role == 'admin'`） | Yes: TC-09 | No | なし | High |
| 4 | `POST /api/members/`・登録用リンク・パスキーの削除 | 運営の管理者 | 公式の組織に人を作る・ほかの人のパスキーを消す・登録用リンクで乗っ取る | 403 | Yes: TC-13 | Yes: 手動 5 | なし | High |
| 5 | 記録の詳細・ダッシュボード | 運営の管理者 | ひとりで使う人の学習の記録を読む | 404・本人の数字だけ | Yes: TC-16b | No | なし | Medium |
| 6 | 組織の情報の編集・はじめにすること | 運営の管理者 | 公式の組織の名前を変える | 403（今までどおり） | Yes: TC-16 | Yes: 手動 6 | なし | Low |
| 7 | 科目・問題・画像の一覧と詳細 | 組織 A の利用者 | 公式の科目・問題・画像を読む（例外を消した後） | 一覧に出ない・ID 指定は 404 | Yes: TC-10 | No | なし | High |
| 8 | 科目・問題の詳細 | ひとりで使う人 | 組織 A の科目を ID で読む | 404 | Yes: TC-10 | No | なし | High |
| 9 | マイグレーション 0030 | （起動時） | 古い形の管理者が公式の管理者になる・中身のある組織が消える | 役割は user・中身のある組織は残す | Yes: TC-01〜TC-04・TC-03b | Yes: 手動 1 | なし | High |
| 10 | `POST /api/auth/signup/complete/` | 未認証 | `signup_data` を書き換えて公式の組織の管理者として入る | 役割は `kind` だけから決め、ひとりで使うは `role='user'` 固定（`signup_data` はサーバーの行で、リクエストから受けない） | Yes: TC-05 | No | なし | Medium |
| 11 | `POST /api/admin/users/<id>/registration-link/` | 運営（`is_staff`） | ひとりで使う人に登録用リンクを出して乗っ取る | 400（`is_individual_user`） | Yes: TC-18 | No | なし | Medium |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 3件 | 7件 |
| Medium  | 2件 | 3件 |
| Low     | 1件 | 1件 |

### 残余リスク処遇
（retro 段階で決定する）
