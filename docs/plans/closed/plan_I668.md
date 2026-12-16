# I668 計画書: 今の /register と共通の招待リンク /register/<slug> の撤去・開発用のデータの作り直し

## 基本情報
- **計画書ID**: plan_I668
- **関連イシュー**: #668
- **Draft PR**: #722
- **作成根拠資料**: docs/issues/open/I668.md（起点イシュー・GitHub #668 の本文の写し。設計確認メモと GitHub のコメント 2 件の同梱を含む）
- **実装後評価**: docs/reviews/open/I668_review.md
- **作成日**: 2026-12-09

## 1. 背景/目的
- 登録の入口を `/signup` の 1 つにまとめ、メンバーは 1 人ずつの登録用リンク（#620）だけで招くと決めた（設計書 `docs/proposals/organization_signup_design.md` 11.1・18 節）。古い入口（`/register`・`/register/<slug>`）の画面と API、それを支える API を消す
- 古い入口・共有の「個人用」組織（#666 の「まずの形」）で作られた開発用のデータを片付け、テスト用・確かめ用の利用者を新しい決まり（メンバーはメールアドレスなし・管理者とひとりの利用者はあり）で作り直す

### 調査結果
**原因の概要**: 新しい入口（`/signup`・登録用リンク）ができたのに、古い登録の画面と API、それだけが使う API、古い仕組みで作った開発用のデータが残っている。

**詳細**:
1. 画面: `frontend/src/App.tsx:64-65` の `/register/:organizationSlug`・`/register` が `frontend/src/pages/Register.tsx` を出す。Register だけが使う部品: `frontend/src/hooks/usePublicSubjects.ts`・`frontend/src/utils/validation.ts`・`frontend/src/components/PasswordStrengthIndicator.tsx`・`SubjectService.getSubjects`（`frontend/src/services/subjectService.ts:16`）・`authService.register`（`frontend/src/services/auth.service.ts:24`）・`AuthContext.register`（`frontend/src/contexts/AuthContext.tsx:19,217,376`）・`RegisterRequest`（`frontend/src/services/types.ts:44`）。`frontend/src/services/api.ts:193` の `publicPaths` に `'/register'` がある（grep で全件を確かめた。`SubjectsRetryRow` はほかの画面も使うので残す）
2. API: `backend/accounts/urls.py:36-37`（`auth/register/`・`auth/register/<slug>/` → `UserRegistrationView`・`backend/accounts/views.py:369`）。Register だけが使う、認証なしの API が 3 つある:
   - `organizations/validate-slug/<slug>/`（`OrganizationSlugValidationView`・`views.py:506`）: slug から組織名を返す（共通の招待リンクの画面用）
   - `auth/validate-field/`（`FieldValidationView`・`views.py:842`）: メールアドレス・ユーザー ID が使われているかを返す（Register の入力中の確かめ用）
   - `subjects/public/`・`organizations/subjects/public/`（`SubjectViewSet.public`・`backend/problems/views.py:63`）: slug を知る人に組織の科目名を返す（共通の招待リンクの登録画面用）
   - 3 つとも共通の招待リンク・古い登録だけのために作られた（#446 の設計確認メモ・`backend/core/tests/test_I446_cross_api_tenant_isolation.py` の OUT_OF_SCOPE の理由欄）。招待リンクが無くなると、組織名・科目名・アドレスの有無を認証なしで返す理由が無くなる
3. `UserRegistrationSerializer`（`backend/accounts/serializers.py:20`）は `AdminUserViewSet.create`（`views.py:752`・運営の画面）も使う。運営の画面は #677 で消すので、ここでは残す。`FieldValidationView` を消すと使うのは `AdminUserViewSet.create` だけ
4. 共有の「個人用」組織（`slug='personal'`・`type='personal'`・`is_individual=False`）: マイグレーション `0027_ensure_shared_personal_org.py` が新しい DB に必ず作る。`get_shared_personal_organization`（`backend/accounts/services.py:66`）は管理コマンド `create_shared_personal_admin.py` とテスト（`test_I666_signup.py` の TC-01〜03・`test_I666_shared_personal_admin_command.py`）だけが使う。#665 から `/signup` の「ひとりで使う」は本人だけの組織を作るので、誰も入らない。`OrganizationQuerySet.invitable()`（`backend/accounts/models.py:31`）は共有の組織を外す条件を持ち、`User.can_manage_members`（`models.py:199`・メンバー管理の権限）が使う
5. 開発の DB（app-1・2026-12-09 に読むだけで確かめた）:
   - 共有の「個人用」組織: 1 つ（利用者 4 人・科目 1 つ。`tg_i666_solo`・`e2e_solo_<時刻>` など #666 の確かめで作った人）
   - 本人ひとりの組織で `role='admin'` の利用者（以前の `/register` で作られた人）: 21 人（`i539_<時刻>`・`i539_mcp1`・`i620_solo` など過去のテストで作った人。うち多くが自分の科目を 1 つ持つ）と `e2e_solo`。#665 の後の `/signup` はひとりの利用者を `role='user'` で作る（`backend/accounts/signup.py:121-125`）
   - 組織（ひとりでない）のメンバー（`role='user'`）でメールアドレスを持つ人: `verify_i487`・`e2e_user_c`・`e2e_staff`（種のデータ）と `trial_org_1116`・`i539_mt_school`（以前の共通の招待リンクで作った人）と共有の組織の人
   - メールアドレスの無い組織の管理者: 0 人
6. 種のデータ: `backend/accounts/management/commands/seed_e2e.py` は `e2e_user_c`・`e2e_staff`（メンバー）にメールアドレスを付け、利用者をメールアドレスで探して消す。`e2e_solo` は本人ひとりの組織の `role='admin'`。`backend/dashboard/verify_data.py:262-269` は `verify_i487` をメールアドレスで探し、付けて作る。E2E は `e2e/global-setup.ts:32`・`e2e/tests/auth.spec.ts:41` で `e2e_user_c@example.com` でログインする。`e2e/tests/auth.spec.ts:81-128` は `/register` で登録する E2E（ひとりで使う流れは `e2e/tests/signup.spec.ts` の TC-25 が同じことを確かめる）
7. ログイン: パスワードのログインは「ユーザーIDまたはメールアドレス」を受ける（`UserLoginSerializer`・`backend/accounts/serializers.py:148`。`@` が無ければユーザー ID で探す・`accounts.backends.EmailOrUserIdBackend`）。メールアドレスの無いメンバーもユーザー ID とパスワードで入れる
8. 画面のルート: どこにも当たらない道筋は `path="*"` で `/` に移り（`App.tsx:92`）、ログインしていなければ `ProtectedRoute` がログイン画面に移す。ルートを消せば受け入れ条件 1 を満たす
9. ほかに `/register` を書いている文書: `docs/runbooks/worktree.md:259`（勉強用のワークツリーの作り方で `/register` で会員登録すると書いている）・`docs/runbooks/frontend-verify.md:35-39,99`（確かめ用アカウントの表がメールアドレス）
10. `/api/auth/register/` を叩く・撤去する API を使うテスト（grep で全件）: `accounts/tests/test_I140_personal_org_fallback.py`（4 件とも登録 API）・`accounts/tests/test_I131_org_id_rename.py`（6 件とも validate-slug と登録 API）・`problems/tests/test_I115_public_unauth.py`（全部が公開の科目一覧）・`accounts/tests/test_I539_personal_org_signup.py`（登録 API・validate-slug・公開の科目一覧の部分）・`core/tests/test_I437_no_pii_in_logs.py`（登録 API と `send_verification_email` の 2 件）・`core/tests/test_I446_cross_api_tenant_isolation.py`（経路の一覧）・`core/tests/test_I127_throttling.py`（未認証のスロットルの確かめに公開の科目一覧を使う）・`problems/tests/test_I665_official_content.py`（TC-22 が公開の科目一覧と登録 API で公式の組織に入れないことを確かめる）・`accounts/tests/test_I636_member_access.py:100-110`（seed_e2e の e2e_staff・e2e_solo をメールアドレスで探す）・`dashboard/tests/test_I513_seed_dashboard_verify.py`（`USER_EMAIL` で探す）。画面: `frontend/src/pages/__tests__/Register.test.tsx`
11. 消す仕組みの外部キー（`on_delete`）: 組織 → 利用者・科目・問題・画像は CASCADE、利用者 → 学習の記録・パスキー・登録用リンクは CASCADE。`OrganizationCategory` だけが PROTECT（組織側の外部キー。組織を消すのは止めない）。`ProblemMediaLink.asset` が RESTRICT だが、同じ削除で画像も消えるので止まらない

## 2. 受け入れ条件
- [ ] AC1: `/register` と `/register/<slug>` を開くと、ログインしていなければログイン画面、ログイン中ならダッシュボードになる（登録の画面は出ない）
- [ ] AC2: API の `auth/register/`・`auth/register/<slug>/` が 404 を返す。古い登録だけが使っていた認証なしの API（`organizations/validate-slug/<slug>/`・`auth/validate-field/`・`subjects/public/`・`organizations/subjects/public/`）も 404 を返し、未ログインで組織名・科目名・アドレスの有無を返す入口が残らない
- [ ] AC3: 開発用のデータが新しい決まり（メンバーはメールアドレスなし・管理者とひとりの利用者はあり）で作られる。メンバー役のテスト用・確かめ用の利用者（`e2e_user_c`・`e2e_staff`・`verify_i487`）はユーザー ID とパスワードでログインでき、E2E が通る。テスト用のひとりの利用者 `e2e_solo` は `/signup` と同じ `role='user'` で作られる
- [ ] AC4: app-1 の開発の DB に、共有の「個人用」組織と、以前の `/register` で作られたひとりの利用者（とその組織・科目・問題）、以前の共通の招待リンクで作られたメールアドレス付きのメンバーが残っていない。「公式」の組織とその科目・問題、ほかの組織と管理者、`/signup`・登録用リンクで作った利用者は残る
- [ ] AC5: 新しい DB（CI・E2E）に、中身の無い共有の「個人用」組織が残らない。中身のある共有の組織（片付けのコマンドを流さないワークツリー）は消さず、メンバー管理の対象にもならない

## 3. 影響範囲
- Backend: 登録の API と、それだけが使う認証なしの API 3 つの撤去・共有の組織の関数と管理コマンドの撤去・古いデータを消す管理コマンドの追加・種のデータ（`seed_e2e`・`verify_data`）の変更・テストの直し
- Frontend: 登録の画面と、それだけが使う部品・関数・型の撤去
- DB: スキーマの変更なし。データのマイグレーション 1 つ（中身の無い共有の組織を消す）。app-1 の開発の DB で古いデータを消す（Danger Ops）
- Config/Infra: E2E（`e2e/global-setup.ts`・`e2e/tests/auth.spec.ts`）・OpenAPI（`backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` の作り直し）
- Docs: `docs/runbooks/frontend-verify.md`（確かめ用アカウントの表）・`docs/runbooks/worktree.md:259`

## 4. 変更点一覧（具体）

### 修正アプローチ
- 古い登録の入口は、画面・API・それだけが使う部品とテストをまとめて消す（残すと、認証なしで組織名・科目名・アドレスの有無を返す入口が残る）
- 古いデータは、マイグレーションでなく、開発の DB でだけ手で流す管理コマンドで消す（設計確認メモ。develop を取り込んだほかのワークツリー〔勉強用〕で自動で消えないように）。消す対象は「古い仕組みでしか作られない形」で決め、新しい仕組みで作ったものと公式の組織は消さない
- 中身の無い共有の組織だけは、データのマイグレーションで消す（中身が無いので失うものが無く、新しい DB に残らない。マージしたマイグレーション 0027 は書き換えない・Django 規約 §4）
- 種のデータは、メンバーからメールアドレスを外し、利用者をユーザー ID で探す形にする

### 4.1 Frontend: 登録の画面の撤去（AC1）
- `frontend/src/App.tsx`: `Register` の `lazy` の import と `/register/:organizationSlug`・`/register` の 2 つの Route を消す
- 消すファイル: `frontend/src/pages/Register.tsx`・`frontend/src/pages/__tests__/Register.test.tsx`・`frontend/src/hooks/usePublicSubjects.ts`・`frontend/src/utils/validation.ts`・`frontend/src/components/PasswordStrengthIndicator.tsx`
- `frontend/src/services/subjectService.ts`: `getSubjects`（公開の科目一覧を呼ぶ）を消す。`normalizeSubjectsResponse`・`isValidSubject` がほかから使われなければ一緒に消す
- `frontend/src/services/auth.service.ts`: `register` と `RegisterRequest` の import を消す。`frontend/src/services/types.ts`: `RegisterRequest` を消す
- `frontend/src/contexts/AuthContext.tsx`: `register` の型・関数・値を消す（ほかの部品・テストのモックが `register` を持っていれば一緒に消す）
- `frontend/src/services/api.ts:193`: `publicPaths` から `'/register'` を消す

### 4.2 Backend: 登録の API と、それだけが使う API の撤去（AC2）
- `backend/accounts/urls.py`: `auth/register/`・`auth/register/<slug:organization_slug>/`・`auth/validate-field/`・`organizations/validate-slug/<slug:slug>/` の 4 行を消す
- `backend/accounts/views.py`: `UserRegistrationView`（`send_verification_email` を含む）・`OrganizationSlugValidationView`・`FieldValidationView` を消す。使われなくなった import（`get_personal_category` など）を消す
- `backend/problems/views.py`: `SubjectViewSet.public` の action と、`get_permissions` の `public` の分岐を消す（`subjects/public/`・`organizations/subjects/public/` の 2 経路が無くなる）
- `backend/accounts/serializers.py`: `UserRegistrationSerializer` は `AdminUserViewSet.create` のために残す（#677 で消す）。`FieldValidationView` だけが使う関数があれば消す
- `backend/core/middleware.py:80-81`: 道筋に `register` を含むときの分類（ログの種類の名前）は、ほかの道筋（`registration-links` など）も当たるので残す
- OpenAPI: `backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` を `docs/runbooks/common-commands.md` の手順で作り直す

### 4.3 Backend: 共有の「個人用」組織の仕組みの片付け（AC5・GitHub のコメント 1・2 の同梱）
- 消す: `backend/accounts/management/commands/create_shared_personal_admin.py`・`backend/accounts/tests/test_I666_shared_personal_admin_command.py`・`get_shared_personal_organization`（`backend/accounts/services.py:66`）
- 残す: `Organization.SHARED_PERSONAL_SLUG` と `invitable()` の除外の条件（片付けのコマンドを流さない DB〔勉強用〕に中身のある共有の組織が残るので、その管理者にメンバー管理を開かないため）。`invitable()` の docstring から「招待リンク（/register/<slug>）で引き当てる」を消し、今の用途（メンバー管理を使える組織）に書き直す
- 追加: `backend/accounts/migrations/0029_remove_empty_shared_personal_org.py`（データのマイグレーション・`RunPython`・戻しは `noop`）
  - 共有の組織（`slug='personal'`・`type='personal'`・`is_individual=False`・`is_official=False`）のうち、利用者・科目・問題・画像（`MediaAsset`）を 1 つも持たないものだけを消す。中身のあるものは残す
  - 過去のモデル（`apps.get_model`）で書く（0027 と同じ）。0027 は書き換えない（マージ済み・Django 規約 §4）
  - 新しい DB では 0027 が作り、0029 が消す

### 4.4 Backend: 古いデータを消す管理コマンド（AC4）
- 追加: `backend/accounts/management/commands/cleanup_legacy_register_data.py`（本体は `backend/accounts/legacy_cleanup.py` に置き、コマンドは引数と出力だけ・Django 規約 §2・§6 の薄い入口）
- 流せる環境: `settings.DEBUG` が真のときだけ（偽なら `CommandError`・`seed_e2e` と同じ守り）
- 既定は数えるだけ（何も消さない）。`--execute` を付けたときだけ消す。どちらも対象ごとの件数と、対象の利用者の `user_id` を標準出力に出す（メールアドレスは出さない・規約 §11）
- 消す対象（「公式」の組織〔`is_official=True`〕とそこに属する人・物は、どの対象からも外す）:
  - T1: 共有の「個人用」組織（`slug='personal'`・`type='personal'`・`is_individual=False`）。組織ごと消す（中の利用者・科目・問題・学習の記録は CASCADE で消える）
  - T2: 以前の `/register` で作られたひとりの利用者の組織 = 本人ひとりの組織（`is_individual=True`）のうち、`role='admin'` の利用者がいるもの、または科目を持つもの。組織ごと消す（`/signup` のひとりの利用者は `role='user'` で科目を持たないので当たらない）
  - T3: 以前の共通の招待リンクで作られたメンバー = 組織（`is_individual=False`・`is_official=False`）の `role='user'` の利用者のうち、メールアドレスが空でない人（`is_superuser` は外す）。利用者だけを消す（登録用リンクで作ったメンバーはメールアドレスを持たないので当たらない。種のデータの `e2e_user_c`・`e2e_staff`・`verify_i487` は当たり、種のコマンドで作り直す）
- まとめて 1 つの `transaction.atomic` の中で消す（途中で失敗したら全部戻る）。2 回目は対象 0 件で何もしない（冪等）

### 4.5 種のデータ（AC3）
- `backend/accounts/management/commands/seed_e2e.py`:
  - 利用者を消して作り直すときの探し方を、メールアドレスから `user_id` に変える（`e2e_user_a`・`e2e_user_b`・`e2e_user_c`・`e2e_staff`・`e2e_solo`）。`_seed_quiz_session` の `User.objects.get(email=...)` も `user_id` に
  - メンバー（`e2e_user_c`・`e2e_staff`）はメールアドレスを付けずに作る（`email=None`）
  - `e2e_solo` を `role='user'` で作る（`/signup` のひとりの利用者と同じ・`backend/accounts/signup.py:125`）
- `backend/dashboard/verify_data.py`: `USER_EMAIL` を消し、`verify_i487` を `user_id` で探す。作るときはメールアドレスを付けない。すでにいる（パスワードを付け直す）ときは、メールアドレスも空にする（片付けのコマンドを流さない DB でも、次の起動から決まりに合う）。組織が違うときのエラーの文は `user_id` で書く
- E2E: `e2e/global-setup.ts` の `e2e_user_c` のログインを `e2e_user_c`（ユーザー ID）に、`e2e/tests/auth.spec.ts` の `loginAsUserC` も同じに変える（ログインの入力欄は「ユーザーIDまたはメールアドレス」）。`global-setup.ts` の配列のキー名 `email` を `login` に変える
- `e2e/tests/auth.spec.ts`: 「招待なしの会員登録（I539・I665）」の describe（`/register` で登録する E2E）を消す（ひとりで使う流れは `signup.spec.ts` の TC-25 が確かめる）。使われなくなる import（`randomBytes`）も消す

### 4.6 テストの直し（撤去に合わせる）
- 消す: `backend/accounts/tests/test_I140_personal_org_fallback.py`（4 件とも登録 API）・`backend/accounts/tests/test_I131_org_id_rename.py`（6 件とも撤去する API）・`backend/problems/tests/test_I115_public_unauth.py`（全部が公開の科目一覧）
- `backend/accounts/tests/test_I539_personal_org_signup.py`: 登録 API・validate-slug・公開の科目一覧を叩くテストを消す。`invitable()` の判定・マイグレーション 0023・`UserRegistrationSerializer` の context のテストは残す
- `backend/accounts/tests/test_I666_signup.py`: TC-01〜03（マイグレーション 0027 と `get_shared_personal_organization`）と、その import を消す
- `backend/core/tests/test_I437_no_pii_in_logs.py`: 登録 API の 1 件と `send_verification_email` の 1 件を消す
- `backend/core/tests/test_I446_cross_api_tenant_isolation.py`: 登録・validate-field・validate-slug・公開の科目一覧の経路の行（と `REGISTER_FIELDS`）を消す（この表は「すべての経路が分類されている」ことを確かめるので、経路を消したら表からも消す）
- `backend/core/tests/test_I127_throttling.py`: 未認証のスロットルの確かめに使う経路を、既定のスロットルが効く認証なしの `POST /api/auth/verify-email/`（不正な token で 400）に変える。期待値は「3 回は 429 でない（400）・4 回目が 429」
- `backend/problems/tests/test_I665_official_content.py` TC-22: 撤去した経路の代わりに、「公式」の組織が `Organization.objects.invitable()` に入らないこと（＝その管理者にメンバー管理を開かない）を確かめる形にする
- `backend/accounts/tests/test_I636_member_access.py:100-110`: seed_e2e の利用者を `user_id` で探し、`e2e_staff` はメールアドレスが空・`e2e_solo` は `role='user'` を確かめる
- `backend/dashboard/tests/test_I513_seed_dashboard_verify.py`: `USER_EMAIL` を `USER_ID` に変え、作った利用者のメールアドレスが空であることを確かめる

### 4.7 文書
- `docs/runbooks/frontend-verify.md`「5. ログイン」の表: アカウントの列を `user_id` にする（管理者とひとりの利用者はメールアドレスでも入れると書く）。`e2e_solo` の役割を「ひとりの利用者（メンバー）」に、使いどころを「ひとりの利用者の画面（公式の科目で学ぶ・管理のメニューが出ない）」に。§11 の `verify_i487@example.com` を `verify_i487` に
- `docs/runbooks/worktree.md:259`: 勉強用のワークツリーの作り方の「`/register` で会員登録する（本人ひとりの組織ができ、本人がその管理者になる）」を、「`/signup` の『組織で使う』で登録する（組織ができ、本人がその管理者になる。自分の科目・問題を作れる）」に直す（#665 から、ひとりの利用者は科目・問題を作れない）

## 5. 実装手順（ステップ）
1. 片付けの管理コマンド（4.4）とそのテストを先に書く（TDD。消す対象・残す対象の判定が要。→ TC-01〜TC-06）
2. 中身の無い共有の組織を消すマイグレーション 0029（4.3）とそのテスト（→ TC-07・TC-08）。共有の組織の関数・管理コマンドとそのテストを消す（4.3）。ステップ 1 の後（T1 と同じ組織の判定を使う）
3. 種のデータ（4.5 の backend 側）とテストの直し（4.6 の test_I636・test_I513）（→ TC-09・TC-10）。ステップ 1・2 と並行してよい
4. 登録の API と、それだけが使う API の撤去（4.2）・テストの直し（4.6 の残り）・OpenAPI の作り直し（→ TC-11・TC-12）。ステップ 2 の後（test_I666_signup・test_I539 を同じ流れで直す）
5. 登録の画面の撤去（4.1）（→ TC-13）。ステップ 4 の後（OpenAPI の型の作り直しの後に型チェックを通す）
6. E2E（4.5 の E2E 側）と文書（4.7）（→ TC-14）。ステップ 3 の後
7. test-gate で、app-1 の開発の DB の控えを取り、片付けのコマンドを数えるだけで流して件数を確かめ、ユーザーの承認の後に `DANGER_OK=1` で消し、種のデータを作り直して確かめる（9 の Danger Ops・手動テスト M-01〜M-06）。実装後に backend・frontend の再起動が要る（消したファイル・ルートを読み直すため）

## 6. テスト計画
### 自動
- テストのレベル: 片付けのコマンド・マイグレーション・種のデータは pytest の結合テスト（DB を使う）。撤去は経路の一覧のテスト（test_I446）が、残った経路の分類漏れを止める。画面は型チェックと既存の Vitest。E2E は既存の spec を直して流す（CI）
- 片付けのコマンドは、消す対象と残す対象を同じ DB に並べて流し、消えたものと残ったものを具体的に確かめる（データを壊さない・公式の組織とほかの組織に触れない・規約「範囲は幹を先に」の省かない側）
- 再発防止のテスト: 撤去した経路の 404 は常設のテストにしない（消すのは意図的な変更でしか起きない・`plan-writing-rules.md`「決定論テストの対象の選び方」。経路を足し直すと test_I446 の分類漏れで止まる）。手動テスト M-02 で 1 回確かめる
- 詳細は `docs/tests/open/I668_auto_test.md`
### 手動
- `docs/tests/open/I668_manual_test.md`（実施者はすべて Claude。片付けの実行の前に、ユーザーの承認で 1 回止まる）

## 7. ロールバック
- コード: PR の revert（GitHub）。撤去した画面・API・管理コマンドが戻る
- マイグレーション 0029: 戻しは `noop`（消した中身の無い組織は戻らない。中身が無いので失うものは無い）
- app-1 の開発の DB: 片付けの前に `bash scripts/claude/db-backup.sh I668_before` で控えを取る。戻すときは控えの `backup_I668_before_<日時>.sql` を `psql` で流し込む（それ自体が危険操作・ユーザーの承認）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| 片付けのコマンドの判定が広すぎて、公式の組織・ほかの組織の管理者・新しい仕組みで作った利用者を消す。T3 の形（組織の `role='user'` でメールアドレスあり）は、運営の画面（`AdminUserViewSet.create`）で手で作ったメンバーにも当たりうる（古い仕組みだけの形ではない） | 対象を古い仕組みで作られる形で決め（4.4）、T3 は流す前の数えるだけの出力の `user_id` を見込みの一覧と突き合わせ、ユーザーに示して承認を受ける（M-03。見込みの外の人がいれば流さない）、公式の組織を全対象から外す。消す・残すを並べたテスト（TC-01〜TC-04）。流す前に数えるだけで件数と `user_id` を出して確かめ、控えを取る | 回避 |
| 片付けのコマンドを本番や勉強用のワークツリーで流す | `DEBUG` が偽なら止める（TC-05）。既定は数えるだけ。勉強用では流さない（設計確認メモ）。手で流すコマンドでマイグレーションにしない | 回避 |
| 0029 が中身のある共有の組織を消す（勉強用など） | 利用者・科目・問題・画像のどれかがあれば消さない（TC-08） | 回避 |
| 種のデータの利用者（`e2e_user_c` など）が片付けで消え、E2E・画面の確かめでログインできない | 片付けの後に種のコマンドを流し直す（手順 7・M-04）。開発の起動のたびに `verify_i487` は作り直される | 回避 |
| E2E のログインがユーザー ID で通らない | ログインの API はユーザー ID を受ける（調査結果 7）。E2E を CI で流して確かめる（TC-14） | 回避 |
| 撤去する API を、まだ画面の別の場所が使っている | 画面の参照を grep で全件確かめた（調査結果 1）。型チェックと Vitest が残った参照を止める（TC-13） | 回避 |
| R1: 勉強用のワークツリーの DB には、共有の組織と以前の `/register` の利用者が残る（設計確認メモで流さないと決めた）。勉強用の利用者が以前の `/register` で作られていれば、#665 の後は自分の科目が見えない（#665 の変更で、このイシューでは変えない） | 残るのは使われないデータだけで動きに影響しない。共有の組織は `invitable()` で外し、メンバー管理を開かない。根拠: 設計確認メモ Q2（ユーザー 2026-12-09） | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 古いデータだけを選んで消す管理コマンドを作り、app-1 の開発の DB でだけ手で流す（流す前に承認・Danger Ops）。マイグレーションで消さない。DB を丸ごと空にしない
- 勉強用のワークツリーでは流さない
- メンバー役のテスト用アカウント（`e2e_user_c`・`e2e_staff`・`verify_i487`）からメールアドレスを外し、ユーザー ID とパスワードでログインする形にする。管理者（`e2e_user_a`・`e2e_user_b`）とひとりの利用者（`e2e_solo`）はメールアドレスを持つ
- `/register` を開いたときは、どこにも当たらない道筋と同じく、ログイン画面（ログイン中ならダッシュボード）に移る
- 共有の「個人用」組織の仕組み（0027・管理コマンド・`get_shared_personal_organization`）の片付け（GitHub のコメント 1・2 の同梱）
- plan-review の後の確認（2026-12-09）: 消す範囲を設計確認メモより広げる 3 点（T2 をアカウントと組織ごと・T3 のメール付きメンバー・0029 で中身の無い共有の組織を消す）について、ユーザーの答えは「BP の観点でベストなやり方で進めて」。Claude は計画どおりを BP として採った — 古い入口で作ったテストのアカウントを残さない（残すと管理のメニューが出る人・決まりに合わない人が残る）・控えを取り、流す前に一覧を示して承認を受ける・0029 は中身の無い行だけを消し、0027 は書き換えない（Django 規約 §4）
Claude が決めた（技術的な選択と理由）:
- 以前の `/register` のひとりの利用者は、科目だけでなくアカウントと組織ごと消す — 開発の DB で 21 人とも過去のテストのアカウント（調査結果 5）。役割が `admin` のまま残すと管理のメニューが出る（GitHub のコメント 2）。grill-me（2 回目）で報告済み
- 以前の共通の招待リンクで作られたメールアドレス付きのメンバー（T3）も消す — 新しい仕組み（登録用リンク）のメンバーはメールアドレスを持たない。開発の DB では `trial_org_1116`・`i539_mt_school` と種のデータだけ（調査結果 5）で、種のデータは作り直す。メールアドレスを空にするだけの案は、古い入口で作られたアカウントが残るので採らない
- `e2e_solo` を `role='user'` にする — `/signup` のひとりの利用者と同じ形にする（決まりに合わせる。使いどころは「管理のメニューが出ない」を確かめる形のまま成り立つ）
- 認証なしの API 3 つ（validate-slug・validate-field・公開の科目一覧）も撤去する — 古い登録の画面だけが使い（調査結果 1・2）、組織名・科目名・アドレスの有無を認証なしで返す。受け入れ条件「登録の API の撤去」の一部とみなす（設計書 18 節「`/register/<slug>` をなくす」の支えの API）
- `UserRegistrationSerializer` は残す — `AdminUserViewSet.create`（運営の画面）が使い、運営の画面の撤去は #677
- `EmailVerificationView`（`auth/verify-email/`）と `/verify-email` の画面は残す — 古い登録が送ったトークンを確かめる入口で、`/signup` のメールの確認（#716）で扱いを決める（後に回す項目）
- 中身の無い共有の組織は 0029 のデータのマイグレーションで消す。0027 は書き換えない — 規約 §4（マージしたマイグレーションは書き換えない）。中身が無いので失うものが無く、設計確認メモの「消す処理はマイグレーションにしない」（ほかのワークツリーのデータを消さない）に反しない
- `invitable()` の共有の組織の除外と `SHARED_PERSONAL_SLUG` は残す — 勉強用の DB には中身のある共有の組織が残りうる。外すと、その管理者がメンバー管理を開ける
- 片付けの本体は `backend/accounts/legacy_cleanup.py`、コマンドは引数と出力だけ — 規約 §2（業務の処理はサービス側・入口は薄く）。既定を数えるだけにし、`--execute` で消す — 流す前に件数と対象を確かめるため
- test_I127 の未認証のスロットルの経路を `POST /api/auth/verify-email/` に変える — 撤去後、既定のスロットル（未認証）が効く認証なしの経路はこれだけ（ほかは専用のスロットル・`django-ratelimit`）。`ratelimit` はビューの中で効くので DRF のスロットルが先に返す
- 撤去した経路の 404 を常設のテストにしない — `plan-writing-rules.md`「決定論テストの対象の選び方」（消すのは意図的な変更でしか起きない）。経路の足し直しは test_I446 が止める。手動テスト M-02 で 1 回確かめる
- `docs/runbooks/worktree.md:259` を `/signup` の「組織で使う」に直す — `/register` が無くなるため。勉強用は自分の科目・問題を作るので組織の管理者の形が合う
- 一覧 docs/reviews/backlog/I586.md S1（`FILE=docs/runbooks/frontend-verify.md`）: 残す — `--secrets` の書き方を §9 へ移す話で、このイシューの確かめ用アカウントの表とは別。一覧（backlog）にすでに載っているので、後に回す項目の表には足さない
- 一覧 docs/reviews/backlog/I224.md F9・I223.md B1〜B4（`FILE=-`）: 残す — ハーネス・bot のアカウントの話で、このイシューと関係が無い
- 要件適合性: 受け入れ条件の範囲を超える仕様の追加は無い（認証なしの API 3 つの撤去は、受け入れ条件 2 の「登録の API」の支えとして AC2 に書いた）。テナントの範囲: 片付けのコマンドは組織をまたいで消す開発用の道具で、`DEBUG` のときだけ・手で流す。公式の組織を全対象から外す。状態の遷移は無い
- セキュリティ: 認証なしの API を 5 経路減らす（攻撃面が減る。組織名・科目名・アドレスの有無の列挙の入口が無くなる）。新しい入力は管理コマンドの `--execute` だけ（ほかの値を受け取らない）。出力に個人情報（メールアドレス）を出さない。認可の追加・変更は無い（`invitable()` の判定は変えない）。依存の追加・更新は無い（pip-audit・npm audit の対象の変化なし）。bandit は MEDIUM 以上を直す・LOW は `# nosec` で理由を書く。npm audit は high/critical を直す
- P3/P5/P8: DB のスキーマの変更なし。データのマイグレーション 1 つ（10 に書く）。外部 API・非同期処理なし。新しいインフラなし
- P6: 画面は撤去だけで、新しい表示は無い（読み込み・空・失敗の表示の変更なし）。破壊的な操作は開発用の管理コマンドで、画面からは呼ばない（確認は「既定は数えるだけ」と Danger Ops の承認）。性能: 片付けは開発の DB の数十件
- P9: 個人情報を新しく扱わない。開発の DB の過去のテストのアカウント（メールアドレスを含む）を消す。新しい保存・送信は無い
- 設計品質: Fat View を足さない（入口は薄く・本体は `legacy_cleanup.py`）。メールアドレスの空は `None` にそろえる（`create_user` が空を `None` で保存する形・`backend/accounts/models.py:118-123`）。定数（`SHARED_PERSONAL_SLUG` など）はモデルの定数を使い、0029 だけは過去のモデルの規約で値を書く（0027 と同じ）
- 判断のうち要件・基本設計・UI/UX の仮定: なし（画面は撤去だけで、移り先は設計確認メモで確定）

Danger Ops（有り）:
- 影響範囲: app-1 の開発の DB だけ。T1〜T3 の組織・利用者と、その科目・問題・学習の記録・パスキー（CASCADE）。2026-12-09 の時点で、T1 の組織 1 つ（利用者 4 人・科目 1 つ）・T2 の組織 22（`e2e_solo` を含む）・T3 の利用者 5 人（`verify_i487`・`e2e_user_c`・`e2e_staff`・`trial_org_1116`・`i539_mt_school`）の見込み。実際の件数は流す前に数えるだけで出す
- 代替案: (1) DB を丸ごと空にして種で作り直す（手で作ったほかのデータも消える。設計確認メモで採らない）(2) メールアドレスを空にして役割を直すだけ（古い入口のアカウントが残る）
- ロールバック: 控え `backup_I668_before_<日時>.sql`（`bash scripts/claude/db-backup.sh I668_before`）を `psql` で流し込む（ユーザーの承認）
- 実行コマンド（test-gate・ユーザーの承認の後）: 数えるだけ `docker compose exec -T backend python manage.py cleanup_legacy_register_data` → 消す `DANGER_OK=1 docker compose exec -T backend python manage.py cleanup_legacy_register_data --execute`
- 承認: 方式は設計確認メモ（2026-12-09・案A）でユーザーが決めた。実行の直前に件数を示して改めて承認を受け、承認の言葉と日付を `docs/reviews/open/I668_review.md` に残す

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| `auth/verify-email/`（`EmailVerificationView`）と `/verify-email` の画面・`AuthContext` の `verifyEmail`・`resendEmailVerification` の扱い（古い登録だけがトークンを作っていた） | #716 | `/signup` のメールの確認（#716）で作り直すか消すかを決める。幹を先に（I708） |
| `UserRegistrationSerializer`（運営の画面の利用者の作成だけが使う）の撤去 | #677 | 運営の画面の撤去（#677）と一緒に消す |
| 勉強用のワークツリーの利用者が以前の `/register` で作られていた場合、#665 の後は自分の科目が見えない。組織の管理者のアカウントへの移し方 | #726 | このイシューの範囲（app-1 の開発の DB）の外。勉強用の環境を使うときに確かめる |

## 10. データ整合性設計
- DB 制約: 変更なし（スキーマの変更なし）
- トランザクション境界: 片付けのコマンドは T1〜T3 の削除を 1 つの `transaction.atomic` で行う（途中で失敗したら全部戻る）。0029 は Django のマイグレーションのトランザクション（PostgreSQL）の中
- 冪等性: 片付けのコマンドは 2 回目に対象 0 件で何もしない（TC-06）。0029 は条件に当たる組織が無ければ何もしない
- 同時更新: 開発の DB で手で流すだけ。流す間に登録が並行しても、新しい仕組みの利用者は対象の形に当たらない
- マイグレーションの安全性: 0029 は中身の無い組織だけを消し、戻しは `noop`。0027 は書き換えない。依存は `('accounts', '0028_organization_is_official')` と、`MediaAsset`・`Subject`・`Problem` を読むため `('problems', '0028_problem_source_optional_explanation')`

## 13. 性能・UX設計
- 画面は撤去だけ。消した道筋は既存の `path="*"` でログイン画面（ログイン中はダッシュボード）に移る。読み込み・空・失敗の表示、破壊的な操作の導線の変更はない
- 性能: 片付けは開発の DB の数十件で、関連の削除は Django の CASCADE に任せる

## 15. プライバシー・コンプライアンス設計
- 開発の DB の過去のテストのアカウント（メールアドレスを含む）を消すだけで、新しく個人情報を持たない・送らない
- 片付けの出力は件数と `user_id` だけ（メールアドレスを出さない・規約 §11）
- 組織をまたいで消す道具だが、`DEBUG` のときだけ・手で流す・公式の組織を外す。本番のデータには使わない

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | 片付けのコマンドが、公式の組織・ほかの組織の管理者・メールアドレスの無いメンバー・`/signup` のひとりの利用者（`role='user'`・科目なし）を消さないこと。TC-01〜TC-04 が同じ DB に消す対象と残す対象を並べて確かめているか |
| V2 | 1 | 読んで可 | 片付けのコマンドが `DEBUG` が偽のとき・`--execute` の無いときに何も消さないこと（TC-05・TC-02） |
| V3 | 1 | 読んで可 | 0029 が中身（利用者・科目・問題・画像）のある共有の組織を消さないこと（TC-08） |
| V4 | 3 | 読んで可 | 撤去の後、未ログインで組織名・科目名・メールアドレスやユーザー ID の有無を返す経路が残っていないこと（test_I446 の経路の一覧の AllowAny の行と、`backend/*/urls.py` の突き合わせ） |
| V5 | 3 | 読んで可 | `invitable()` の共有の組織の除外が残り、中身の残る共有の組織の管理者にメンバー管理が開かないこと（`test_I636_member_access.py` の `admin_shared` の行） |

## 計画変更記録
- 2026-12-09 plan-review: 計画書の記載: 「依存は … `problems` の最新のマイグレーション」・M-03/M-04 の基準 → 採った方法: 依存のマイグレーション名を書いた・M-03 の件数を上限に、M-04 の確かめを ORM の式と期待の出力にした・T3 のリスクの文言を直した — 理由: 計画レビューの Warning・Info への対応。計画レビューのやり直し: 不要（findings への対応の追記だけ）

- 2026-12-09 implement: 計画書の記載: 4.6 の直すテストの一覧 → 採った方法: `backend/dashboard/tests/test_I524_dashboard_verify_volume.py` も直した（確かめ用の利用者を `USER_EMAIL` で探していたので `USER_ID` に）— 理由: 4.5 の verify_data の変更で、このテストが使う定数が無くなるため。計画レビューのやり直し: 不要（同じ変更の波及で、方式・範囲・受け入れ条件は変えない）
- 2026-12-09 implement（/simplify）: 計画書の記載: test_I127 の未認証の経路を `POST /api/auth/verify-email/` に変える → 採った方法: テストの中だけの URLconf に、既定のスロットルだけが効く小さな経路を置いて確かめる — 理由: verify-email は #716 で扱いを決める経路で、本物の経路に頼ると撤去のたびにテストが壊れる。django-ratelimit を止める細工も要らなくなる。計画レビューのやり直し: 不要（テストの組み方だけで、確かめる中身〔429・Retry-After・統一の形〕は同じ）
- 2026-12-09 implement（/simplify）: 計画書の記載: 共有の組織の判定は片付けの処理に書く → 採った方法: `OrganizationQuerySet.shared_personal()` を足し、`invitable()` の除外と片付けの T1 の両方から使う。`frontend/src/utils/apiResponseUtils.ts` の、`getSubjects` を消して使われなくなった 4 つの関数（`normalizeToArray` など）とそのテストも消した — 理由: 同じ決まりを 1 か所に書く・撤去で死んだコードを残さない。計画レビューのやり直し: 不要（内部の整理で、振る舞いは変えない）

## レビュー結果
- [20261209_1124 判定: ✅ 完了](../../reviews/closed/I668_plan_review_20261209_1124.md)

## セキュリティレビュー結果

**実施日**: 2026-12-09

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | マルチテナント | 片付けのコマンド（`cleanup_legacy_register_data`）は組織をまたいで消す。本番や `DEBUG` を誤って真にした環境で流すと、ほかの組織のメンバー・組織を消しうる | 必須: `settings.DEBUG` が偽なら何も消さずに `CommandError`（TC-05）。既定は数えるだけ・`--execute` でだけ消す（TC-02）。消す対象を引数（組織・利用者の ID・slug）で受け取らない（受ける引数は `--execute` だけ）。公式の組織を全対象から外す（TC-03・TC-04）。1 つの `transaction.atomic` |
| Low | マルチテナント | マイグレーション 0029 の「中身の無い」の判定が、組織を指す外部キーを取りこぼすと、CASCADE でデータを消す | 必須: 組織を指す外部キーは `User.organization`・`Subject.organization`・`Problem.organization`・`MediaAsset.organization`・`ProblemMediaLink.organization`（問題が無ければ無い）だけ（2026-12-09 に `backend/*/models.py` を grep で確かめた）。前の 4 つのどれかがあれば消さない（TC-08） |
| Low | 機密情報 | 片付けの出力・ログにメールアドレスを出すと、開発の画面・ログに個人情報が残る | 禁止: 出力は件数と `user_id` だけ（TC-02 がメールアドレスの不在を確かめる）。`logger` を使うときも `user_id`・件数だけ（規約 §11） |
| Low | 認証・認可 | 撤去した経路の分類を test_I446 の表から消し忘れる・新しく足した認証なしの経路が分類されない | 必須: 経路の一覧のテスト（TC-11）を通す。撤去の後に残る認証なしの経路は、ログイン・パスキー・登録用リンク・`/signup`・パスワードの再設定・メールの確認だけ（V4） |
| Low | 認証・認可 | `seed_e2e` が利用者を `user_id` で消して作り直す。同じ `user_id` の本物の利用者がいる環境で流すと消える | 既存の守り（`DEBUG` が偽なら止まる・`seed_e2e.py` の `handle`）を残す。`user_id` は `e2e_` で始まる決まった値だけ |
| なし | 入力検証 | 新しい利用者の入力は無い（管理コマンドの `--execute` だけ） | なし |
| なし | OWASP Top 10 | 認証なしの API を 5 経路減らす（組織名・科目名・アドレスの有無の列挙の入口が無くなる）。新しい画面・HTML の扱いは無い | なし |
| なし | ファイル操作 | 画像は DB にあり（I587）、組織の削除で CASCADE。ファイルの削除は無い | なし |
| なし | 外部通信 | 無い（`send_verification_email` を消すので、メールを送る経路が 1 つ減る） | なし |
| なし | 依存ライブラリ | 追加・更新なし | なし |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `POST /api/auth/register/`・`/api/auth/register/<slug>/` | 未認証 | 撤去後も古い登録 API で利用者・組織を作る | 404 を返し、利用者・組織を作らない | No（意図的な撤去は常設テストにしない。経路の足し直しは TC-11 が止める） | Yes: M-02 | なし | Low |
| 2 | `GET /api/organizations/validate-slug/<slug>/`・`GET /api/(organizations/)subjects/public/` | 未認証 | slug を総当たりして組織名・科目名を集める | 404 を返す（経路が無い） | Yes: TC-11（一覧に無い） | Yes: M-02 | なし | Low |
| 3 | `POST /api/auth/validate-field/` | 未認証 | メールアドレス・ユーザー ID の有無を列挙する | 404 を返す | Yes: TC-11 | Yes: M-02 | 同じ列挙は `/signup` の入力の確かめにもある（#667 の範囲） | Low |
| 4 | `manage.py cleanup_legacy_register_data` | サーバーの操作者 | `DEBUG` が偽の環境で流して本物のデータを消す | `CommandError`・何も消さない | Yes: TC-05 | No | `DEBUG` を誤って真にした本番では守れない（本番はまだ無い・`check --deploy` が `DEBUG` を止める） | Medium |
| 5 | 同上 | サーバーの操作者 | 公式の組織・ふつうの組織の管理者・新しい仕組みの利用者を巻き込んで消す | 公式の組織と、古い形でない人・組織は残る | Yes: TC-01・TC-03・TC-04 | Yes: M-03（流す前の一覧をユーザーに示す） | 運営の画面で手で作ったメール付きメンバーは T3 に当たる（M-03 で見込みの外を止める） | Medium |
| 6 | マイグレーション 0029 | なし（デプロイ時に自動） | 中身のある共有の組織（勉強用など）を消す | 中身があれば消さない | Yes: TC-08 | No | なし | Low |
| 7 | メンバー管理（`IsOrgMemberManager`） | 共有の組織に残った管理者 | 片付けを流さない DB で、共有の組織のメンバーを管理する | `invitable()` が共有の組織を外し、`can_manage_members` が偽 | Yes: 既存の `test_I636_member_access.py` の `admin_shared` | No | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 1件 | 2件 |
| Low     | 4件 | 5件 |

### 残余リスク処遇
（retro 段階で決定する）
