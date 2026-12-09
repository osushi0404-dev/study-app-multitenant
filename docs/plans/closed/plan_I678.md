# I678 計画書: 登録後の「はじめにすること」の案内と組織の情報の編集

## 基本情報
- **計画書ID**: plan_I678
- **関連イシュー**: #678
- **Draft PR**: #730
- **作成根拠資料**: docs/issues/open/I678.md（起点イシュー・GitHub #678 の本文の写し）
- **実装後評価**: docs/reviews/open/I678_review.md
- **作成日**: 2026-12-09

## 1. 背景/目的
- `/signup`（I666）で組織を作った管理者が、次に何をすればよいかが分からない。組織名などを後から直す方法も無い
- 目的: 組織の管理者のダッシュボードに「はじめにすること」（3 項目）を出し、設定の画面で組織名・種類・カテゴリーを直せるようにする（設計書 `docs/proposals/organization_signup_design.md` 4.2 節。シンプルな形・イシューの設計確認メモのとおり）

### 調査結果
**原因の概要**: 登録の後の案内と組織の情報を直す画面・API が、まだ作られていない。

**詳細**:
1. 組織の情報を書き換える API は無い。`/api/organizations/` は科目（`SubjectViewSet`）の入口だけ（`backend/core/urls.py:22-34`）。`/api/auth/me/`（`backend/accounts/views.py:489` の `UserProfileView`）は利用者の欄だけで、組織名は読むだけ（`backend/accounts/serializers.py:205` の `organization_name`）
2. 対象の組織の管理者の判定はすでにある: `User.can_manage_members`（`backend/accounts/models.py:207`）＝ `role=admin` で、組織が `Organization.objects.invitable()`（`backend/accounts/models.py:39`。使える・`is_individual=False`・`is_official=False`・共有の「個人用」組織でない）。権限クラス `IsOrgMemberManager`（`backend/accounts/permissions.py`）と画面の `user.can_manage_members`（`frontend/src/components/Layout.tsx:86`）が同じ判定を読む（I636）。イシューの設計確認メモの「出すのはメンバーを招けるふつうの組織の管理者だけ」と同じ範囲なので、これを使う
3. 登録の入力の確かめ: `SignupOptionsSerializer`（`backend/accounts/serializers.py:422`）。組織名は最大 100 文字・前後の空白を除く・空は「組織名を入力してください」、種類は `personal` を除いた `school`／`corporate`（`ORGANIZATION_TYPE_CHOICES`）、カテゴリーは `is_active=True` で `slug != personal`（`validate_category_id`・`backend/accounts/serializers.py:447`）。同じ条件の一覧が `SignupCategoryListView`（`backend/accounts/views.py:226`）にもある（2 か所に同じ条件）
4. 組織の欄: `name`（max 100）・`slug`・`type`（既定 `personal`）・`is_active`・`is_individual`・`is_official`・`category`（`PROTECT`・必須）（`backend/accounts/models.py:50-100`）。種類を指定せずに作られた組織は `type=personal` のままで、`invitable()` に入る（`backend/accounts/tests/test_I636_member_access.py` の `personal_other_slug`）。この組織の管理者が開くと、今の種類は選べる値に無い
5. 科目・問題と組織: 科目は `Subject.organization`（`backend/problems/models.py:33`）。問題は `Problem.subject`・`Problem.organization`（null 可・移行中）・`is_deleted`（論理削除）（`backend/problems/models.py:86-113`）。問題の組織は科目の組織で数える（null の行を取りこぼさない）
6. メンバーの数え方: メンバー管理の一覧（`MemberViewSet.get_queryset`・`backend/accounts/views.py:338`）は、組織の利用者のうち `is_staff=False, is_superuser=False`。「自分以外のメンバー」も同じ条件で数える。メンバーの追加（`registration_links.create_member`）は利用者の行を作るので、リンクを出した時点で 1 人と数える（設計確認メモのとおり）
7. 画面: ダッシュボード（`frontend/src/pages/Dashboard.tsx`・128 行）。設定（`frontend/src/pages/Settings.tsx`・640 行。カードは `components/settings/` に分けている〔`PasskeysCard`・`LearningSubjectsCard`〕）。登録の画面の部品 `SignupCategoryField`（読み込み中・失敗・0 件・ありの出し分け）と組織の種類の選択肢 `ORGANIZATION_TYPES`（`frontend/src/components/signup/SignupForm.tsx:31`）がある。道筋の定数は `frontend/src/constants/routes.ts`（`SUBJECT_MANAGEMENT_PATH`・`QUIZ_MANAGEMENT_PATH`・`MEMBER_MANAGEMENT_PATH`）
8. ログイン中の人の情報は `AuthContext`（`frontend/src/contexts/AuthContext.tsx`）が持ち、組織名を画面が使う（`frontend/src/pages/SubjectManagement.tsx:136`）。読み直す関数は無い（`updateProfile` は利用者の欄の更新だけ）
9. フォームの道具: 規約は React Hook Form＋Zod だが、Zod は入っておらず yup（`frontend/package.json:26`）。yup → Zod は規約 §16 の #552 で移すので、このイシューでは既存と同じ yup を使う（規約 §16「その行のイシューで直し、ほかのイシューで先に入れない」）。MUI 5・React 18 も同じ扱い（#561・#560）。テストの API の差し替えは今の `vi.mock('../../services/api')`（#511 で MSW へ）
10. 今のダッシュボードの「学習を開始」のカード（`StartQuizCard`）は、組織の科目が 0 件の管理者に「まず科目と問題を作りましょう」と出している（`e2e/tests/signup.spec.ts:45`）。この案内はこのイシューでは変えない
11. 軽い指摘の一覧（`docs/reviews/backlog/`）で当たったのはハーネスの行（`FILE=-`）だけ（9 節）

## 2. 受け入れ条件
- [ ] AC1: メンバーを招けるふつうの組織の管理者がダッシュボードを開くと、上に「はじめにすること」（科目を作る・問題を取り込む・メンバーを招く）が出る。組織のデータから判定して、済んだ項目には「済み」の文字と印が付く。3 つとも済んだら出ない
- [ ] AC2: 「科目を作る」「メンバーを招く」から科目管理・メンバー管理の画面へ行ける。「問題を取り込む」は押せず、「準備中」の文字と、問題管理の画面へのリンク（「今は『問題管理』で 1 問ずつ作れます」）が出る
- [ ] AC3: その管理者は、設定の画面の「組織の情報」で組織名・種類（学校／企業）・カテゴリーを直して保存でき、保存した値が画面に残る。メンバー・ひとりの利用者・公式の組織と共有の「個人用」組織の管理者には、案内も「組織の情報」も出ず、API でも断られる（403）
- [ ] AC4: どの利用者も、ほかの組織の情報を読めず・直せない。「はじめにすること」の判定は自分の組織のデータだけで決まる
- [ ] AC5: 入力の確かめが登録と同じ（組織名 1〜100 文字・種類は学校／企業だけ・有効なカテゴリーだけ）で、`slug`・`is_individual`・`is_official`・`is_active` などほかの欄は、何を送っても変わらない。誤った入力で組織の行は変わらない

## 3. 影響範囲
- Backend: あり（`accounts`: 組織の情報の API・権限・サービス／`dashboard`: はじめにすることの API）
- Frontend: あり（ダッシュボードの案内のカード・設定の「組織の情報」のカード・認証の文脈の読み直し・API の型）
- DB: なし（マイグレーションなし。組織の行の 3 つの欄を更新するだけ）
- Config/Infra: なし（依存の追加なし）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 「だれに出すか」は既存の `can_manage_members`（API の権限と画面が同じ判定を読む・I636）に揃え、新しい判定を作らない
- 組織の情報の API は「自分の組織」だけを指す（URL・本文に組織の ID を取らない）。入力用と出力用のシリアライザーを分け、入力は 3 つの欄だけを持つ（ほかの欄は受けても使われない）
- 「はじめにすること」の済みの判定はサーバーで数え、画面は真偽値を 3 つ受け取るだけにする（数え方を 1 か所に置く）
- 選べるカテゴリーの条件は、登録と組織の情報で 1 つの関数を使う（今 2 か所にある条件をまとめる）

### 4.1 Backend: 選べるカテゴリーの条件を 1 か所に（達成: 登録と編集で同じ条件）
- `backend/accounts/services.py`: `selectable_categories() -> QuerySet[OrganizationCategory]` を足す（`is_active=True` で `slug != OrganizationCategory.PERSONAL_SLUG`、並びは `display_order, name`）
- `backend/accounts/views.py` の `SignupCategoryListView.queryset` と `backend/accounts/serializers.py` の `SignupOptionsSerializer.validate_category_id` を、これを使う形に置き換える（振る舞いは同じ）

### 4.2 Backend: 組織の情報の API（達成: AC3・AC4・AC5）
- `backend/accounts/permissions.py`: `IsOrgSettingsManager(IsOrgMemberManager)` を足す。判定は親と同じ（`user.can_manage_members`）で、`message = '組織の情報を扱う権限がありません'` だけを変える
- `backend/accounts/serializers.py`:
  - `OrganizationSettingsSerializer`（出力）: `name`（str）・`type`（`'school' | 'corporate' | null`）・`category_id`（int | null）。今の値が選べる値に無いとき（`type=personal`・選べないカテゴリー）は `null` にする（画面は空の選択から選び直させる）
  - `OrganizationSettingsUpdateSerializer`（入力）: `name = CharField(max_length=100, trim_whitespace=True)`（空・空白だけは `'組織名を入力してください'`）・`type = ChoiceField(choices=SignupOptionsSerializer.ORGANIZATION_TYPE_CHOICES)`・`category_id = IntegerField()`（`selectable_categories()` に無ければ `SIGNUP_UNSELECTABLE_CATEGORY` の「選べないカテゴリーです」）。3 つとも必須
- `backend/accounts/services.py`: `update_organization_settings(*, organization: Organization, name: str, type: str, category_id: int) -> Organization`。3 つの欄を入れて `save(update_fields=['name', 'type', 'category', 'updated_at'])`（ほかの欄を書かない）
- `backend/accounts/views.py`: `OrganizationSettingsView(generics.GenericAPIView)`
  - `permission_classes = [permissions.IsAuthenticated, IsOrgSettingsManager]`・`filter_backends = []`・`pagination_class = None`・`http_method_names = ['get', 'put', 'head', 'options']`
  - 組織は `request.user.organization` だけ（規約 §5）
  - `GET /api/organization/` → 200 `{"name": "…", "type": "school", "category_id": 3}`
  - `PUT /api/organization/`（本文 `{"name", "type", "category_id"}`）→ 200 で更新後の同じ形。入力の誤りは 400 `{"error": {"main_message": "入力内容にエラーがあります", "sub_message": …, "details": {"name": ["…"]}}}`（`core.exceptions.custom_exception_handler`）
  - 認証なし 401・対象外の利用者 403 `{"error": {"main_message": …, …}}`（message は「組織の情報を扱う権限がありません」）
- `backend/accounts/urls.py`: `path('organization/', views.OrganizationSettingsView.as_view(), name='organization_settings')`

### 4.3 Backend: はじめにすることの API（達成: AC1・AC4）
- `backend/dashboard/selectors.py`: `build_getting_started(user) -> dict[str, bool]`
  - `has_subject`: `Subject.objects.filter(organization_id=user.organization_id).exists()`
  - `has_problem`: `Problem.objects.filter(subject__organization_id=user.organization_id, is_deleted=False).exists()`
  - `has_other_member`: `User.objects.filter(organization_id=user.organization_id, is_staff=False, is_superuser=False).exclude(pk=user.pk).exists()`（メンバー管理の一覧と同じ条件）
- `backend/dashboard/serializers.py`: `GettingStartedSerializer`（3 つの `BooleanField`）
- `backend/dashboard/views.py`: `GettingStartedView(views.APIView)`、`permission_classes = [permissions.IsAuthenticated, IsOrgSettingsManager]`
  - `GET /api/dashboard/getting-started/` → 200 `{"has_subject": false, "has_problem": false, "has_other_member": false}`／401／403
- `backend/dashboard/urls.py`: `path('dashboard/getting-started/', GettingStartedView.as_view(), name='dashboard-getting-started')`

### 4.4 API の型
- `backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` を `docs/runbooks/common-commands.md` の手順で作り直す
- `frontend/src/types/api/index.ts`: `OrganizationSettings`・`OrganizationSettingsUpdateRequest`・`GettingStarted` の短い名前を足す

### 4.5 Frontend: はじめにすることのカード（達成: AC1・AC2）
- `frontend/src/services/dashboard.service.ts`: `getGettingStarted(): Promise<GettingStarted>`（`GET /dashboard/getting-started/`）
- `frontend/src/hooks/useGettingStarted.ts`: `useGettingStarted(userId: string, enabled: boolean)`。キー `['dashboard', 'getting-started', userId]`（利用者が変わったら別のキー・規約 §5）。`toLoadState` で返す
- `frontend/src/components/dashboard/GettingStartedCard.tsx`（新規）:
  - 見出し（`h2`）「はじめにすること」。項目は上から「科目を作る」「問題を取り込む」「メンバーを招く」
  - 済んだ項目: チェックの印（`CheckCircle`）と「済み」の文字（色だけで示さない）。済んでいない項目: 空の丸の印（`RadioButtonUnchecked`）と「まだ」の文字
  - 「科目を作る」「メンバーを招く」: 項目名を `SUBJECT_MANAGEMENT_PATH`・`MEMBER_MANAGEMENT_PATH` へのリンク（`RouterLink`）にする（済んだ後も開ける）
  - 「問題を取り込む」: 項目名は押せない（`role="link"`・`aria-disabled="true"`・`href` なし・フォーカスに入らない）。文字の色を薄く（`text.disabled`）し、カーソルを当てると禁止の形（`cursor: 'not-allowed'`）。横に「準備中」の文字の印（`Chip`）を常に出す。下に「今は『問題管理』で 1 問ずつ作れます」を出し、「問題管理」を `QUIZ_MANAGEMENT_PATH` へのリンクにする。済みの判定は `has_problem`
  - 3 つとも済んだら何も出さない（`null`）。読み込み中は何も出さない（3 つとも済んだ組織で枠が一瞬出て消えないように）。失敗のときは「はじめにすることを読み込めませんでした」と「再読み込み」のボタン（`Alert`）
- `frontend/src/pages/Dashboard.tsx`: 見出し（`h1`）の下・科目の選択の上に、`user?.can_manage_members` のときだけ `<GettingStartedCard />` を置く（取得もそのときだけ）

### 4.6 Frontend: 設定の「組織の情報」のカード（達成: AC3・AC5）
- `frontend/src/constants/organization.ts`（新規）: `ORGANIZATION_TYPES`（`{ value: 'school', label: '学校' }`・`{ value: 'corporate', label: '企業' }`）を `SignupForm.tsx` から移し、両方が読む（同じ定数を 2 か所に書かない・規約 §2）
- `frontend/src/services/organization.service.ts`（新規）: `get(): Promise<OrganizationSettings>`（`GET /organization/`）・`update(body: OrganizationSettingsUpdateRequest): Promise<OrganizationSettings>`（`PUT /organization/`）
- `frontend/src/hooks/useOrganizationSettings.ts`（新規）: 取得（キー `['organization-settings', userId]`）と保存（`useMutation`。成功で同じキーを `invalidateQueries`）
- `frontend/src/contexts/AuthContext.tsx`: `refreshUser(): Promise<void>` を足す（`authService.getCurrentUser()` で読み直し、`setUser` と保存している利用者の値を入れ替える）。組織名を保存した後に呼び、科目管理の見出しなどの組織名を新しくする
- `frontend/src/components/settings/OrganizationInfoCard.tsx`（新規）:
  - 見出し（`h2`）「組織の情報」。欄は「組織名」（`TextField`）・「組織の種類」（`RadioGroup`。学校／企業。`FormLabel` で名前を結ぶ）・「カテゴリー」（`SignupCategoryField` を使い回す。候補は `useSignupCategories`）・ボタン「保存」
  - 検証は yup（組織名: 前後の空白を除いて必須・100 文字以内／種類: 必須／カテゴリー: 必須。文は登録と同じ）・`mode: 'onTouched'`・送信中はボタンを止める（`isSubmitting`）
  - 初めの値は API の値（`type`・`category_id` が `null` なら空にして選ばせる）
  - 保存の成功: 「組織の情報を保存しました」の通知（`toast.success`。`PasskeysCard` と同じ）・`refreshUser()`。400 の欄ごとの理由（`details.name`・`details.type`・`details.category_id`）はその欄に、ほかの失敗はカードの上の `Alert` に出す
  - 読み込み中は `CircularProgress`、取得の失敗は `Alert`「組織の情報を読み込めませんでした」＋「再読み込み」
- `frontend/src/pages/Settings.tsx`: 「アカウント情報」「学習設定」の次（パスキーの前）に、`user?.can_manage_members` のときだけ `<Grid item xs={12}><OrganizationInfoCard /></Grid>` を置く
- `frontend/src/components/signup/SignupForm.tsx`: `ORGANIZATION_TYPES` を `constants/organization.ts` から読む（振る舞いは同じ）

## 5. 実装手順（ステップ）
1. 組織の情報の API（4.1・4.2・urls）とテスト → TC-01〜TC-06
2. はじめにすることの API（4.3）とテスト → TC-07〜TC-09（ステップ 1 の `IsOrgSettingsManager` の後）
3. OpenAPI と画面の型の作り直し（4.4）→ TC-10（ステップ 1・2 の後）
4. はじめにすることのカード（4.5）とテスト → TC-11・TC-12（ステップ 3 の後）
5. 組織の情報のカード（4.6）とテスト → TC-13・TC-14（ステップ 3 の後。ステップ 4 と並行してよい）
6. E2E（登録の後の案内と組織名の変更）→ TC-15（ステップ 4・5 の後）
- 各ステップは「API ＋ 画面」で縦に貫く順にしたいが、画面の型（ステップ 3）が API の確定に頼るため、API の 2 本を先に置く。認可（権限クラス）は、守る対象の API と同じステップで入れる

## 6. テスト計画
### 自動
- pytest（`backend/accounts/tests/test_I678_organization_settings.py`・`backend/dashboard/tests/test_I678_getting_started.py`）: 認証なし 401・対象外の利用者 403（メンバー・ひとりの利用者・公式の組織の管理者・共有の「個人用」組織の管理者・止まった組織の管理者）・入力の誤り 400 と `error` の形・ほかの欄が変わらない・ほかの組織の行が変わらない・ほかの組織のデータを数えない・0 件のとき・正常（具体的な値）（規約 §13）
- Vitest（`frontend/src/components/dashboard/__tests__/GettingStartedCard.test.tsx`・`frontend/src/components/settings/__tests__/OrganizationInfoCard.test.tsx`・既存の `Dashboard.test.tsx`・`Settings.test.tsx` に出し分けを足す）: 見えるものと操作（`getByRole`）
- E2E（`e2e/tests/signup.spec.ts` の TC-24 を伸ばす）: 組織で登録 → ダッシュボードに「はじめにすること」→ 設定で組織名を変えて保存 → 科目管理の見出しに新しい名前
- 決定論ゲート（自動実走）: なし（守る決まりは pytest・Vitest・E2E が CI で毎回確かめる。`plan-writing-rules.md`「決定論テストの対象の選び方」）
### 手動
- Claude が Playwright MCP で画面を確かめる（`docs/runbooks/frontend-verify.md`）: ダッシュボードの案内（明るい・暗いの表示・スマホの幅・「問題を取り込む」にカーソルを当てたときの形・キーボードでの移り方）、設定の「組織の情報」の保存。詳細は `docs/tests/open/I678_manual_test.md`

## 7. ロールバック
- PR の revert だけで戻る（マイグレーションなし・データの形は変えない）。戻した後も、すでに直した組織名などはそのまま残る（元の値に戻す必要はない）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 入力に無い欄（`slug`・`is_official` など）を送られて書き換わる | 入力用のシリアライザーは 3 つの欄だけを持ち、サービスは `update_fields` で 3 つだけ書く。TC-03 で送っても変わらないことを確かめる | 回避 |
| R2: 対象外の管理者（公式の組織など）が直せる | `can_manage_members` と同じ判定の権限クラス。TC-04・TC-09 で 5 種類の対象外を確かめる | 回避 |
| R3: 2 人の管理者が同時に保存すると、後に保存した値が残る（先の変更が消える） | 手を打たない。3 つの欄だけで、どちらの値も正しい組織の情報になり、壊れたデータは残らない。消えるのは直前に入れた組織名などだけで、直し直せば済む（学習の記録などのユーザーのデータは失わない） | 受け入れ |
| R4: 種類を指定せずに作った古い組織（`type=personal`）を開くと、種類が空で出る | 出力で `null` にし、画面で選び直させる。TC-02 で確かめる | 回避 |
| R5: はじめにすることの済みの印が、科目などを作った後に古いまま | キャッシュの既定（画面を開くたびに取り直す）に任せる。ダッシュボードに戻ると新しい値になる | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 案内は 3 項目（科目を作る・問題を取り込む・メンバーを招く）。「2 人目の管理者を招く」は #669 に同梱
- 済みの判定はデータから自動（科目 1 つ以上・問題 1 問以上〔作り方を問わない〕・自分以外のメンバー 1 人以上〔リンクを出した時点〕）。全部済んだら出さない
- 「問題を取り込む」は押せない表示・カーソルを当てると禁止の形・「準備中」を文字で常に出す・問題管理へのリンクを添える・`aria-disabled`。取り込みの機能は #729
- 組織の情報は設定の画面の「組織の情報」の欄。種類は学校／企業、カテゴリーは登録と同じ候補
- 出すのは、メンバーを招けるふつうの組織（`Organization.objects.invitable()`）の管理者だけ。API でも断る
- 組織は request.user から決める・ほかの欄は変えられない・入力の確かめは登録と同じ
Claude が決めた（技術的な選択と理由）:
- 対象の判定に既存の `can_manage_members` を使う — イシューの範囲（`invitable()` の管理者）とちょうど同じで、画面と API が同じ判定を読む仕組みが I636 で作られている。権限クラスは判定を継承し、断る文だけを変える（メンバー管理の文を組織の情報で出さない）
- 組織の情報は `GET`・`PUT /api/organization/`（単数）— 「自分の組織」だけを指し、URL に ID を取らない（他の組織を指す道を作らない・規約 §5）。3 つの欄を毎回まとめて送るので `PUT`（部分の更新は要らない）
- 入力と出力のシリアライザーを分ける — 出力は選べない今の値を `null` にする、入力は 3 つの欄だけ、と役目が違う（規約 §6）
- はじめにすることの API を `dashboard` に置く — ダッシュボードの表示のための集計（`selectors.py` の置き場所・規約 §2）。科目・問題・利用者のアプリをまたいで数えるため、`accounts` に置くと `problems` への依存が生まれる
- 問題は科目の組織で数える — `Problem.organization` は null を許す移行中の列で、取りこぼしうる（調査 5）
- 選べるカテゴリーの条件を `selectable_categories()` にまとめる — 登録と編集で条件がずれないように（同じ条件が 2 か所にあった・調査 3）
- フォームは yup — Zod は入っておらず、移すのは #552（規約 §16）
- 通知は `toast.success`（`PasskeysCard`・`Settings.tsx` と同じ）— `NotificationContext` は通知の許可（ブラウザの通知）の文脈で、トーストの入口になっていない。規約 §1 の「NotificationContext 経由」との差は、今のコードとの差として後に回す項目に書く
- 組織名を保存した後に `refreshUser()` でログイン中の人の情報を読み直す — 組織名を画面の各所が `user.organization_name` から読むため（調査 8）
- 読み込み中の案内のカードは何も出さない — 3 つとも済んだ組織（多くの組織）で、枠が一瞬出て消えるのを防ぐ。失敗のときは出す（規約 §7 の失敗の出し分け）
- 済んでいない項目にも「まだ」の文字を出す — 済み／まだを印の形と色だけで示さない（C3）
- 画面の文言・配置の細部（済み／まだ・準備中・保存・「組織の情報を保存しました」・置き場所）— ユーザーが「UI/UX 的に最適な形にしておいて」と任せた（2026-12-09 の grill-me）。登録の画面と同じ言葉・既存のカードと同じ形にそろえた
Danger Ops（有無。有りのときは 影響範囲・代替案・ロールバック・実行コマンド を書く。条件と手順は docs/runbooks/danger-ops.md）:
- 無（マイグレーション・データの一括の書き換えなし）

要件適合性・業務ロジック:
- 範囲を超える追加なし（案内・編集・権限・確かめだけ）。マルチテナントの範囲: 読む・直すのは `request.user.organization` だけ（4.2）。はじめにすることも自分の組織だけを数える（4.3）。状態の遷移は無い
- 境目: 組織名 100 文字は通る・101 文字は 400・空白だけは 400・種類 `personal` は 400・止めたカテゴリー・個人利用のカテゴリー・無いカテゴリーは 400。削除済みの問題だけの組織は「問題」が済みにならない。運営（`is_staff`）の利用者は「メンバー」に数えない

セキュリティ・ベストプラクティス:
- 入力の検証: シリアライザーで 3 つの欄を検証（4.2）。出力は React が文字として出す（`dangerouslySetInnerHTML` を使わない）
- 認可: `IsAuthenticated`＋`IsOrgSettingsManager`（最小の範囲＝対象の組織の管理者だけ）。権限はビューの `if` でなく権限クラス（規約 §10）
- 機密データ: 扱わない（組織名・種類・カテゴリー・真偽値だけ）。ログに組織名を出さない
- OWASP: インジェクションは ORM だけ・CSRF は JWT のヘッダー認証で Cookie を使わない（既存と同じ）・XSS は React の既定の出し方
- 依存の追加なし（pip-audit・npm audit の対象の変化なし）。重大度の基準は bandit: MEDIUM 以上を直す・LOW は `# nosec`、npm audit: high/critical を直す

テスト計画: 新しい振る舞いの追加でバグ修正ではない（再発防止テストは無し）。テストのレベルは 6 節（API は pytest・部品は Vitest・登録から編集までの流れは E2E）。認可・テナントの境目は TC-04・TC-06・TC-08・TC-09

P3/P5/P8: DB 変更なし・外部 API・非同期処理なし・新しいインフラなし（10〜12 節は無し）
P6: 13 節に書く
P9: 15 節に書く（個人情報は扱わないが、テナントのデータ〔組織の情報〕を扱う）

設計品質: ビューは薄く、書き込みはサービス・数えるのはセレクタ（Fat View にしない）。部品は 200 行を超えないよう、カードを `components/` に分ける（`Settings.tsx` にこれ以上書き足さない）。null は「選べる値に無い」の意味だけに使う（出力の `type`・`category_id`）。定数（種類の選択肢・道筋）は `constants/` から読む

設計判断の区別: 上の「イシューに明記されている」「Claude が決めた」のとおり。要件・UI/UX の仮定のうち、ユーザーに確かめていないものは無い（細部はユーザーが任せた）

一覧（`docs/reviews/backlog/`）:
- 一覧 I224.md F9: 残す — ハーネスの行（`FILE=-`）で、このイシューの変更と関係しない
- 一覧 I223.md B1〜B4: 残す — ハーネスの行（bot のアカウントの片付け）で、このイシューの変更と関係しない

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 「はじめにすること」を手で閉じる操作 | #732 | 幹を先に（I708）・細かい使い勝手（設計確認メモ） |
| 「2 人目の管理者を招く」の項目と 2 人目の勧めの文 | #669 | 今のアプリにメンバーを管理者にする操作が無い（設計確認メモ・#669 にコメント済み） |
| 「問題を取り込む」を押せるようにする（画面からの取り込み機能） | #729 | 取り込みの機能が無い（設計確認メモ・起票済み） |
| ダッシュボードの「学習を開始」のカードの「まず科目と問題を作りましょう」と、はじめにすることの案内の重なりの整理 | #732 | 幹を先に（I708）・細かい使い勝手。どちらも正しい案内で、壊れていない |
| 組織の情報の保存の通知を `NotificationContext` 経由にする（規約 §1 との差） | #732 | 幹を先に（I708）・今のコードとの差。`NotificationContext` にトーストの入口が無く、ほかの画面も `toast` を直接呼ぶ |
| 組織の情報の保存の回数の制限 | #732 | 幹を先に（I708）・回数や量で悪用するものへの対策 |
| 組織名の制御文字（改行など）を、登録と編集の両方で断る | #717 | 幹を先に（I708）・今は組織名をメールに使わず、登録と同じ確かめにそろえる（セキュリティレビュー Low） |
| 設定の「組織の情報」のカテゴリーの選択肢を、登録用（ログイン前・アドレスごとの回数制限）の `GET /api/auth/signup/categories/` でなく、ログイン後の経路（または `GET /api/organization/` の応答）から読む | #717 | 幹を先に（I708）・implement の `/simplify` の指摘。今は選べるカテゴリーの決まりを `selectable_categories()` 1 か所にしており、登録の経路も同じ値を返す。同じアドレスの登録の流れと回数の制限を分け合う不便は、回数や量に当たる対策として後に回す |

## 13. 性能・UX設計
- クエリ: はじめにすることは `exists()` の 3 回（件数を数えない・N+1 無し）。組織の情報は 1 行の読み書き。ページ分けは不要（1 件の応答）
- 表示の状態: 案内のカード＝読み込み中は出さない・失敗は `Alert`＋再読み込み・3 つとも済んだら出さない・それ以外は 3 項目。組織の情報＝読み込み中 `CircularProgress`・失敗 `Alert`＋再読み込み・カテゴリーの欄は `SignupCategoryField` の 4 つの出し分け（読み込み中・失敗・0 件・あり）
- 破壊的な操作: 無い（保存は上書きだけで、直し直せる。確認のダイアログは置かない）
- アクセシビリティ: 見出しは `h1` の下に `h2`。済み／まだ・準備中は文字で出す（色・印だけにしない）。押せない項目は `role="link"`＋`aria-disabled="true"` でフォーカスに入れない。リンクはキーボードで順に移れる。組織の種類は `FormLabel`＋`RadioGroup` の `aria-labelledby`（規約 §13）
- スマホの幅: カードは全幅（`xs=12`）で、項目は縦に並べる

## 15. プライバシー・コンプライアンス設計
- 扱うのはテナントのデータ（組織の名前・種類・カテゴリー）と、科目・問題・メンバーの有無（真偽値）だけ。個人情報・未成年のデータは扱わない
- テナント横断の混在の禁止: 読む・数える・直すのは `request.user.organization` だけ（AC4・TC-06・TC-08）
- ほかの管理者・メンバーの個人の情報（ID・人数）を応答に出さない（真偽値だけ）

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | 対象外の 5 種類（メンバー・ひとりの利用者・公式の組織の管理者・共有の「個人用」組織の管理者・止まった組織の管理者）が、組織の情報の GET・PUT とはじめにすることの GET で 403 になる（TC-04・TC-09）。権限クラスを外すと TC が落ちること |
| V2 | 1 | 読んで可 | PUT の本文に `slug`・`is_individual`・`is_official`・`is_active`・`id`・`organization_id` を入れても、自分の組織のそれらとほかの組織の行が変わらない（TC-03・TC-06） |
| V3 | 3 | 読んで可 | はじめにすることの 3 つの判定が、ほかの組織の科目・問題・利用者を数えない（TC-08）。削除済みの問題・運営の利用者の扱い（TC-07） |
| V4 | 2 | 読んで可 | 画面のテストが、押せない「問題を取り込む」に `href` が無く `aria-disabled="true"` であること・「準備中」の文字があることを、役割と名前で確かめている（TC-11） |

## 計画変更記録
- 2026-12-09 plan-review: 計画書の記載: [TC-04・TC-09 の対象外の利用者] → 採った方法: 403 の根拠（`can_manage_members` が false になる理由）を TC に書き、テストで assert する。TC-13 に取得の失敗（f）を足し、失敗の文を「組織の情報を読み込めませんでした」に決めた — 理由: 計画レビューの Warning（P4・P6）への対応。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-09 implement: 計画書の記載: [4.4 `backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` を作り直す] → 採った方法: あわせて `backend/core/openapi.py` の `CONTRACT_PATHS` に `/api/organization/`・`/api/dashboard/getting-started/` を足す — 理由: 契約に入れた道筋だけがスキーマに出る仕組みで、足さないと型が作られない（`docs/runbooks/common-commands.md`「API の形を変えたとき」の手順どおり）。計画レビューのやり直し: 不要（手順のファイルの書き漏れの追記だけ）
- 2026-12-09 implement: 計画書の記載: [4.1 種類の欄は ChoiceField] → 採った方法: 選べる種類を `accounts/serializers.py` のモジュールの定数 `ORGANIZATION_TYPE_CHOICES` に出し、`backend/core/settings.py` の `ENUM_NAME_OVERRIDES` に `OrganizationTypeEnum` を足し、読む側の `type` に `extend_schema_field` で型を付けた — 理由: 登録と組織の情報の 2 か所で同じ選択肢を使うと spectacular が列挙の名前の重複を警告し `--fail-on-warn` で落ちるため。振る舞いは変わらない。計画レビューのやり直し: 不要（スキーマの名前の付け方だけ）
- 2026-12-09 implement: 計画書の記載: [4.5 `getGettingStarted()`] → 採った方法: 応答の 3 つのキーが真偽値かを確かめ、違えば投げる — 理由: 既存の `getOverview` と同じく、欠けたキーを「まだ」と取り違えて出さない（C7）。計画レビューのやり直し: 不要（失敗の扱いを既存にそろえただけ）
- 2026-12-09 implement: 計画書の記載: [4.6 保存の後に `refreshUser`] → 採った方法: 読み直しの失敗は保存の失敗として出さず、別の通知（「組織名の表示を新しくできませんでした。画面を読み直してください」）にする — 理由: 保存はできているのに失敗と見せると二重に直されるため。計画レビューのやり直し: 不要（失敗の時の文の追加だけ）
- 2026-12-09 implement: 計画書の記載: [3 影響範囲に無い `backend/core/tests/test_I446_cross_api_tenant_isolation.py`] → 採った方法: 全経路の表に `GET api/dashboard/getting-started/`・`GET api/organization/`（一覧の確かめ・組織の管理者で呼ぶ）と `PUT api/organization/`（範囲の外・境界は I678 のテスト）を足した — 理由: 表に無い経路があると落ちる仕組み（I446）で、新しい経路を足したら 1 行足す決まり。組織をまたいで中身が出ないことの確かめが増える。計画レビューのやり直し: 不要（既存の決まりに沿った表の追記）
- 2026-12-09 implement: 計画書の記載: [4.6 フォームの検証・400 の欄ごとの理由・カテゴリーの読み込みの状態] → 採った方法: `/simplify` の指摘で、登録の画面と同じものを共通にした（検証の決まりは `constants/organization.ts` の `organizationFieldRules`、400 の欄ごとの理由は `utils/apiError.ts` の `fieldErrorsFrom`、カテゴリーの状態は `hooks/useSignupCategories.ts` の `toCategoryLoad`）。保存の後は取り直さず、応答でキャッシュを書き換える（`setQueryData`）— 理由: 写しの食い違いを防ぐ・保存のたびの余分な取得をなくす。振る舞いは変わらない（登録の画面のテストも通る）。計画レビューのやり直し: 不要（内部の整理）

## レビュー結果
- [20261209_1646 判定: ✅ 完了](../../reviews/closed/I678_plan_review_20261209_1646.md)

## セキュリティレビュー結果

**実施日**: 2026-12-09

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | 認証・認可 | 新しい 2 つの API の権限が、画面の出し分け（`can_manage_members`）だけに頼り、API を直接呼ばれると通る | 必須: 両方のビューに `permission_classes = [IsAuthenticated, IsOrgSettingsManager]` を書く（既定の `DEFAULT_PERMISSION_CLASSES` は空〔`backend/core/settings.py:162`〕なので、書き忘れると誰でも通る）。`get_permissions()` を上書きしない。TC-04・TC-09 で 6 種類を確かめる |
| Medium | マルチテナント | 本文・URL の組織の指定（`id`・`organization_id`）で、ほかの組織を書き換える（IDOR） | 禁止: 組織をリクエストの値から決めること。必須: `request.user.organization` だけを読む・書く。入力のシリアライザーに組織を指す欄を持たない。TC-03・TC-06 |
| Medium | 入力検証 | 入力に無い欄（`slug`・`is_official`・`is_individual`・`is_active`・`category` の代わりの別名）の一括代入で、公式の組織の印などを立てる | 禁止: `ModelSerializer` の `fields='__all__'`・入力用と出力用を同じシリアライザーにすること。必須: 入力は `name`・`type`・`category_id` の 3 つだけ、保存は `update_fields` で 3 つだけ。TC-03 |
| Low | 入力検証 | 組織名に改行などの制御文字が入り、将来メールの件名（#669 の「〇〇（組織名）の管理者から外されました」）に使うと崩れる | 今は組織名をメール・ログに使っていない。Django のメールは件名の改行を断る（`BadHeaderError`）。登録（`/signup`）と同じ確かめにそろえるため、このイシューでは足さない。後に回す項目に「組織名の制御文字を、登録と編集の両方で断る」を足す |
| Low | OWASP Top 10 | 組織名に HTML・スクリプトを入れて、画面で動かす（XSS） | 必須: 画面は React の既定の出し方で文字として出す。`dangerouslySetInnerHTML` を使わない（規約 §11）。CSRF は JWT のヘッダー認証で Cookie を使わないので当たらない（`backend/core/settings.py:159`）。SQLi は ORM だけ |
| Low | OWASP Top 10 | 保存の回数の制限が無く、組織名を短い間に何度も変えられる | 自分の組織の 1 行の上書きだけで、ほかの組織・データに及ばない。後に回す項目（回数の制限）に書いてある |
| なし | 機密情報 | — | 応答は組織名・種類・カテゴリーの ID と真偽値 3 つだけ。利用者の ID・人数・メールアドレスを出さない。ログに組織名を出さない |
| なし | ファイル操作 | — | ファイルの受け渡しは無い |
| なし | 外部通信 | — | 外部 API・Webhook は無い |
| なし | 依存ライブラリ | — | 依存の追加は無い |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `PUT /api/organization/` | 未認証 | トークン無しで組織名を変える | 401・どの組織も変わらない | Yes: TC-04 | No | なし | Medium |
| 2 | `PUT /api/organization/` | 一般（組織のメンバー） | 自分の組織の名前・カテゴリーを変える（権限の昇格） | 403・組織が変わらない | Yes: TC-04 | Yes: 手動 No.10（画面に出ない） | なし | Medium |
| 3 | `PUT /api/organization/` | 管理者（公式の組織・共有の「個人用」組織・止まった組織）・ひとりの利用者 | 公式の組織の名前を変え、ひとりの利用者全員に見える名前を変える | 403・組織が変わらない | Yes: TC-04 | No | なし | Medium |
| 4 | `PUT /api/organization/` | 管理者（組織 A） | 本文に `id`・`organization_id` で組織 B を指して書き換える（IDOR） | 組織 B が変わらない・組織 A だけが変わる | Yes: TC-03・TC-06 | No | なし | Medium |
| 5 | `PUT /api/organization/` | 管理者（組織 A） | 本文に `is_official: true`・`is_individual: true`・`slug`・`is_active: false` を入れる（一括代入） | それらの欄が変わらない | Yes: TC-03 | No | なし | Medium |
| 6 | `PUT /api/organization/` | 管理者（組織 A） | 止めたカテゴリー・個人利用のカテゴリー・存在しない ID・`type=personal` を入れる | 400・組織が変わらない | Yes: TC-05 | No | なし | Low |
| 7 | `GET /api/organization/`・`GET /api/dashboard/getting-started/` | 管理者（組織 A） | ほかの組織の名前や、科目・問題・メンバーの有無を読む | 自分の組織の値だけが返る | Yes: TC-06・TC-08 | No | なし | Medium |
| 8 | `GET /api/dashboard/getting-started/` | 一般・未認証・対象外の管理者 | 組織にメンバーがいるかなどを探る | 401・403 | Yes: TC-09 | No | なし | Low |
| 9 | 設定の「組織の情報」・ダッシュボード | 管理者（組織 A） | 組織名に `<script>` を入れて、科目管理の見出しなどで動かす（XSS） | 文字として出る | No（React の既定で守る。規約 §11・テストの対象の選び方「フレームワークが既定で守ることだけを確かめるもの」は作らない） | Yes: 手動 No.7 で組織名に `<b>x</b>` を入れ、見出しに文字のまま出ることを見る | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 3件 | 6件 |
| Low     | 3件 | 3件 |

### 残余リスク処遇
- Medium 3 件（権限クラスの書き忘れ・IDOR・一括代入）: 計画の必須の防御と TC-01〜TC-09 で覆い、敵対的レビュー（1 周目 OK）でも確かめた。残りなし
- Low（組織名の制御文字）: #717 に同梱（今は組織名をメールに使わない。メールに入れる前に直す）
- Low（XSS）: 手動 No.9 で文字のまま出ることを確かめた（2026-12-09・コミット 4a98fa97）。残りなし
- High 以上: なし
