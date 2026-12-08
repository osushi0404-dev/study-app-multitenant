# I666 計画書: /signup の登録の流れ（シンプルな形・組織で使う／ひとりで使う・パスキー）

## 基本情報
- **計画書ID**: plan_I666
- **関連イシュー**: #666
- **Draft PR**: #715
- **作成根拠資料**: docs/issues/open/I666.md（起点イシュー。設計確認メモ 2026-12-08）
- **実装後評価**: docs/reviews/open/I666_review.md
- **作成日**: 2026-12-08

## 1. 背景/目的
- 画面の操作だけで「新しい組織を作って管理者として使い始める」「ひとりで使い始める」入口が無い。学習アプリを動かす最低限として、この流入経路を先に作る（幹を先に・`docs/runbooks/plan-writing-rules.md`「範囲は幹を先に」・I708）
- 形は設計確認メモ（2026-12-08）のシンプルな形: `/signup` → 組織で使う／ひとりで使う → 入力 → その場でパスキーの登録 → ログインした状態でダッシュボード。メールの確認・列挙を防ぐ応答・復旧などは後に回す

### 調査結果
**原因の概要**: 利用者が自分で組織を作る入口（画面と API）がまだ無い。今あるのは、組織を指定しないパスワード式の会員登録（`/register`）と、管理者が発行する登録用リンク（`/passkey-setup`）だけ。

**詳細**:
1. 公開の画面: `frontend/src/App.tsx:62-68`（`/login`・`/register/:organizationSlug`・`/register`・`/password-reset`・`/verify-email`・`/passkey-setup`）。ログイン画面の新規登録のリンクは `/register`（`frontend/src/pages/Login.tsx:203-207`「アカウントをお持ちでない方はこちら」）
2. パスキーの登録の部品は揃っている: options を作る `build_registration_options`（`backend/accounts/passkeys.py:114`。WebAuthn の user.id に `User.id.bytes` を使う）・challenge の発行と 1 回きりの消費 `issue_challenge`／`consume_challenge`（`backend/accounts/passkeys.py:70`・`:78`）・応答を確かめてパスキーを作る `verify_and_create_passkey`（`backend/accounts/passkeys.py:153`）・ログインの応答 `complete_login`（`backend/accounts/passkeys.py:259`）。ログイン前に登録する前例は登録用リンク（`backend/accounts/registration_links.py:130-153`・ビュー `backend/accounts/views.py:186-221`。`AllowAny`・`authentication_classes = []`・`AppScopedRateThrottle`）
3. 登録用リンクは「先に利用者がいて、後からパスキーを付ける」形。今回は利用者がまだいないので、組織と利用者を作る前に options を出す必要がある。`WebAuthnChallenge`（`backend/accounts/models.py:283`）は利用者（null 可）しか持てず、登録の入力を持つ欄が無い
4. 利用者の作成: `UserManager.create_user`（`backend/accounts/models.py:98`）は `password=None` で使えない印のパスワードにする（`create_member`・`backend/accounts/registration_links.py:156` の前例）。`UserSettings`・`StudyStreak` は post_save のシグナルが作る（`backend/accounts/signals.py:26-32`）
5. 一意の制約: `User.user_id` は全体で一意（`backend/accounts/models.py:129`）。`User.email` も今は一意（`unique=True, null=True`・`backend/accounts/models.py:128`。重なりを許すのは #622）。`Organization.slug` は一意でない（`backend/accounts/models.py:56`）。重ならない slug を選ぶ部品 `pick_unused_slug`（`backend/accounts/services.py:23`）がある
6. 組織の種類 `Organization.TYPE_CHOICES`（`school`・`corporate`・`personal`・`backend/accounts/models.py:46-50`）。カテゴリーはマイグレーションが作る 4 つ（教育・資格・ビジネス〔`0016`〕・個人利用 `personal`〔`0017`〕）。カテゴリーを返す API は無い
7. 共有の「個人用」組織（`slug='personal'`・`type='personal'`・`is_individual=False`・`Organization.SHARED_PERSONAL_SLUG`・`backend/accounts/models.py:44`）は、マイグレーション `0014` が「組織の無い利用者がいたとき」にだけ作る（`backend/accounts/migrations/0014_make_organization_required.py:11-25`）。新しい DB（CI・E2E）には無い。I539 で利用者を本人だけの組織へ移したので、今は利用者 0 人の空の組織（I539 の設計確認メモ）
8. 共有の組織は招待（`/register/<slug>`）の登録先にならない（`OrganizationQuerySet.invitable`・`backend/accounts/models.py:30-38`）。科目・問題の範囲は利用者の組織で絞る（`backend/problems/services/tenant_scope.py:18-39`）ので、共有の組織のメンバーはその組織の科目・問題だけを扱える（特別な分岐は要らない）
9. 学ぶ科目は利用者が設定の画面で選ぶ（`backend/problems/services/user_subject_service.py:21`・I494）。ダッシュボードは「科目はあるが学ぶ科目が未選択」のとき「学ぶ科目を選ぶ」の案内、「組織の科目 0 件で管理者」のとき「まず科目と問題を作りましょう」の案内を出す（`frontend/src/components/dashboard/StartQuizCard.tsx:97-123`）。登録後の行き先をダッシュボードにすれば、どちらの登録でも次にすることが画面に出る
10. 型の契約: 契約の API は `backend/core/openapi.py:6` の `CONTRACT_PATHS`。足したら `backend/openapi.yaml` と `frontend/src/types/api/schema.d.ts` を作り直す（`docs/runbooks/common-commands.md`「API の形を変えたとき」）
11. テストの道具: パスキーの応答はテスト用の認証器 `backend/accounts/tests/webauthn_soft_authenticator.py`（`SoftAuthenticator`）で本物の検証を通せる（差し替え不要）。E2E は CDP の仮想の認証器で登録できる（`e2e/tests/registration-link.spec.ts:35-47`）
12. 規約の照合: フォームは規約では React Hook Form＋Zod だが、yup からの移行は #552 の行（`rules/react-coding-standards-integrated.md` §16）なので、このイシューでは今の画面と同じ yup（`frontend/src/pages/Login.tsx:17-19`）を使う。一覧の API はページ分けする（`rules/ultimate_django_coding_standards.md` §6）。回数の制限は DRF のスロットル（同 §10・`backend/core/throttling.py:31`）。ログに個人情報を出さない（同 §11）
13. 台帳の残り: 実装対象のファイルに当たる行は無い。`FILE=-` の行（I223 B1〜B4・I224 F9）はハーネスの別件。I684 の一覧（設計書）の F3 は #666 に関わる（下の 9 で扱いを書く）

## 2. 受け入れ条件
- [ ] AC1: ログイン画面の「使い始める」から `/signup` に進み、「組織で使う」で組織名・種類・カテゴリー・ユーザーID・メールアドレスを入れてパスキーを登録すると、新しい組織と、その組織の管理者（`role='admin'`）の利用者が作られ、ログインした状態でダッシュボードが開く
- [ ] AC2: 「ひとりで使う」でユーザーID・メールアドレスを入れてパスキーを登録すると、共有の「個人用」組織（`slug='personal'`）のメンバー（`role='user'`）の利用者が作られ、ログインした状態でダッシュボードが開き、その組織の科目を学ぶ科目に選んでクイズを始められる
- [ ] AC3: パスキーの登録を終えなかったとき（ブラウザでやめた・応答が確かめられない・challenge が期限切れか使用済み）は、組織も利用者もパスキーも作られない
- [ ] AC4: 新しい組織の `slug` は、既存のどの組織の `slug` とも重ならない
- [ ] AC5: 登録で作った組織の管理者からは、ほかの組織の科目・問題・利用者が見えない・触れない。ひとりで使う人からは、共有の「個人用」組織のもの以外の科目・問題が見えない
- [ ] AC6: 送った値で役割・所属・運営の権限を変えられない（`role`・`organization`・`is_staff` などを送っても、組織で使う＝新しい組織の `admin`、ひとりで使う＝共有の組織の `user`・`is_staff=False` になる）
- [ ] AC7: 入力の誤り（使われているユーザーID・メールアドレス、空・長すぎる組織名、選べない種類・カテゴリー）は、その欄の下に理由が出て、パスキーの登録へ進まない
- [ ] AC8: E2E で、組織で使う・ひとりで使うの登録の流れを、仮想の認証器で通している

## 3. 影響範囲
- Backend: あり（登録の API 3 本・登録のサービス・`WebAuthnChallenge` に入力の欄・スロットルの設定・開発の人向けの管理コマンド・E2E の種データ）
- Frontend: あり（`/signup` の画面・ログイン画面のリンク・認証の Context に 1 関数・API の型）
- DB: あり（`webauthn_challenges` に null 可の列 1 つと選択肢 1 つ。共有の「個人用」組織が無い DB に 1 行足すデータマイグレーション）
- Config/Infra: あり（`backend/core/settings.py` のスロットルのレート 2 つ。依存の追加なし・Dockerfile・docker-compose.yml への波及なし）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 登録用リンクと同じ「options → ブラウザでパスキーを作る → complete」の 2 往復にする。options では入力を確かめ、作る予定の利用者の UUID と入力を challenge の行に持たせる。complete で challenge を 1 回だけ使い、1 つのトランザクションの中で「組織（組織で使うときだけ）→ 利用者 → パスキー」を作る。パスキーの検証が失敗したら全部が巻き戻るので、ログインできない組織・利用者が残らない
- ひとりで使う人は、共有の「個人用」組織に `role='user'` で入れる。組織の分離の仕組みは今のまま（例外を作らない）
- 入力・役割・所属はサーバーが決める。リクエストからは種類（組織で使う／ひとりで使う）と入力欄だけを受け、`role`・`organization` は受け付けない

### 4-1. 共有の「個人用」組織を必ずある状態にする（データマイグレーション）
- 何を達成するか: どの DB（CI・E2E・開発）でも、ひとりで使う人の入れ先がある
- `backend/accounts/migrations/0027_ensure_shared_personal_org.py`（新規・`RunPython`・戻す処理は `noop`）: `slug='personal'`・`type='personal'`・`is_individual=False` の組織が無ければ、名前「個人利用」・カテゴリー `personal`（無ければ `0017` と同じ値で作る）・`is_active=True` で 1 つ作る。あって無効（`is_active=False`）なら有効に戻す。名前などほかの欄は書き換えない（fix-loop F2）。過去のモデル（`apps.get_model`）で書く
- `backend/accounts/services.py`: `get_shared_personal_organization() -> Organization | None`（上の条件で `is_active=True`・`order_by('id').first()`）を足す

### 4-2. challenge に登録の入力を持たせる（スキーマのマイグレーション）
- 何を達成するか: 利用者を作る前に options を出し、complete で同じ入力を使う（画面から入力を送り直させない＝options と complete の間で入力を差し替えさせない）
- `backend/accounts/models.py` `WebAuthnChallenge`:
  - `Purpose.SIGNUP = 'signup'` を足す（`max_length=16` に収まる）
  - `signup_data = models.JSONField(null=True, blank=True)`（登録の入力。`purpose='signup'` の行だけが持つ。中身: `{"kind": "organization"|"individual", "user_uuid": "<UUID 文字列>", "user_id": str, "email": str, "organization_name": str|null, "organization_type": "school"|"corporate"|null, "category_id": int|null}`）
- `backend/accounts/migrations/0026_webauthnchallenge_signup.py`（新規・`makemigrations` が作る `AddField`＋`AlterField`〔選択肢〕）。null 可の列の追加なので、既存の行・古いコードを壊さない

### 4-3. 登録のサービス（`backend/accounts/signup.py`・新規）
- 何を達成するか: 入力の確かめ・options・組織と利用者とパスキーの作成を 1 か所に置く（ビューを薄く保つ。規約 §6・§7）
- `ORGANIZATION_SLUG_PREFIX = 'o-'`。`new_organization_slug()`: `pick_unused_slug('o-' + secrets.token_hex(6) …)`（推測されない・既存と重ならない。本人だけの組織の `p-` と同じ作り）
- `signup_options(*, data: dict) -> tuple[WebAuthnChallenge, dict]`: 呼ぶ前にシリアライザで形を確かめた値を受け、ひとりで使うときは `get_shared_personal_organization()` が無ければ `ValidationError({'kind': [SIGNUP_UNAVAILABLE]})`。`user_uuid = uuid.uuid4()` を決め、`passkeys.issue_challenge(purpose=SIGNUP)` の行に `signup_data` を保存し、`passkeys.build_signup_registration_options(user_uuid=..., user_id=..., challenge=...)` で options を作る
- `complete_signup(*, challenge_id, credential, user_agent) -> dict`:
  1. `passkeys.take_challenge(challenge_id=..., purpose=SIGNUP, user=None)` で行を消して取り出す（自分の atomic でコミット。失敗した試行でも 2 度使わせない＝今の `consume_challenge` と同じ考え）。行が無い・期限切れ・`signup_data` が無いなら `PasskeyError(VERIFY_FAILED)`
  2. `transaction.atomic()` の中で: 組織で使うなら、カテゴリーを `select_for_update()` で「有効・personal でない」の条件で引き直し（無ければ `ValidationError({'category_id': ['選べないカテゴリーです']})`・fix-loop F3）、`Organization.objects.create(name, slug=new_organization_slug(), type, category, is_individual=False, is_active=True)`。ひとりで使うなら `get_shared_personal_organization()`（無ければ `ValidationError({'kind': [SIGNUP_UNAVAILABLE]})`）
  3. 同じ atomic の中のセーブポイントで `User.objects.create_user(id=user_uuid, user_id=..., email=..., password=None, organization=org, role='admin' か 'user')`。`IntegrityError` なら、`user_id` と `email` のどちらが使われているかを確かめて、その欄の `ValidationError`（`DUPLICATE_USER_ID`・`DUPLICATE_EMAIL`）を投げる（外側の atomic ごと巻き戻る）
  4. 同じ atomic の中で `passkeys.verify_and_create_passkey(user=..., challenge=bytes(row.challenge), credential=..., user_agent=...)`（手順 1 で取り出した行の challenge を bytes で渡す）。失敗（`PasskeyError`）なら atomic ごと巻き戻る
  5. atomic の後で `logger.info('signup completed user_id=%s organization_id=%s kind=%s', user.pk, org.pk, kind)`（メールアドレス・ユーザーIDは出さない。`user.pk` は UUID）し、`passkeys.complete_login(user=user)` を返す
- 文（利用者向け・定数）: `DUPLICATE_USER_ID = 'このユーザーIDは使えません'`・`DUPLICATE_EMAIL = 'このメールアドレスは使えません'`・`SIGNUP_UNAVAILABLE = 'いまは「ひとりで使う」で登録できません'`

### 4-4. パスキーの部品（`backend/accounts/passkeys.py`）
- 何を達成するか: 利用者の行が無くても、作る予定の UUID とユーザーIDで登録の options を出す。challenge の行ごと取り出す
- `take_challenge(*, challenge_id, purpose, user) -> WebAuthnChallenge`: 今の `consume_challenge` の本体を移す（`select_for_update` で取り、消してコミットし、無い・期限切れなら `PasskeyError(VERIFY_FAILED)`）。`consume_challenge` は `bytes(take_challenge(...).challenge)` を返す形に変える（呼ぶ側・振る舞いは変えない）
- `build_registration_options` の中の `generate_registration_options(...)` の呼び出しを `_registration_options_for(*, user_handle: bytes, name: str, challenge: WebAuthnChallenge, exclude: list)` に出し、`build_signup_registration_options(*, user_uuid, user_id, challenge)` が `exclude=[]` で使う（設定・認証器の要件は今と同じ）

### 4-5. API（`backend/accounts/views.py`・`serializers.py`・`urls.py`）
すべて `permission_classes = [permissions.AllowAny]`（ログインの前に使う登録の入口のため。理由をコメントに書く）・`authentication_classes = []`（古いトークンが付いていても 401 にしない。登録用リンクと同じ）。エラーの本文は `core.exceptions.custom_exception_handler` の形 `{"error": {"main_message": "入力内容にエラーがあります", "sub_message": "<最初の理由>", "details": {"<欄>": ["<理由>"]}}}`。

| URL | メソッド | 入力 | 成功 | 失敗 |
|---|---|---|---|---|
| `/api/auth/signup/categories/` | GET | なし | 200 `PaginatedSignupCategoryList`（`{"count", "next", "previous", "results": [{"id": int, "name": str, "description": str}]}`。`is_active=True` で `slug != 'personal'`・`display_order, name` 順・ページ分けは既定の 20 件） | 429（`AppScopedRateThrottle`・scope `signup_options`） |
| `/api/auth/signup/options/` | POST | `SignupOptionsSerializer`（下） | 200 `WebAuthnOptionsSerializer`（`{"challenge_id": UUID, "options": {...}}`） | 400（欄ごとの理由）・429（scope `signup_options`） |
| `/api/auth/signup/complete/` | POST | `WebAuthnCredentialSerializer`（`challenge_id`・`credential`） | 200 `LoginResponseSerializer`（`{"access", "refresh", "user"}`） | 400（`VERIFY_FAILED`「パスキーを確かめられませんでした。もう一度お試しください」・`user_id`／`email` の重複・`kind` の `SIGNUP_UNAVAILABLE`）・429（scope `signup`） |

- `SignupCategorySerializer`（`OrganizationCategory` の `id`・`name`・`description`）。`SignupCategoryListView(generics.ListAPIView)`・`filter_backends = []`
- `SignupOptionsSerializer`（`serializers.Serializer`。知らない欄は使わない＝`role` などは捨てる）:
  - `kind`: `ChoiceField(['organization', 'individual'])`
  - `user_id`: `CharField(min 3, max 30)`・`^[a-zA-Z0-9_]+$`（`User.user_id` と同じ文）・使われていれば `DUPLICATE_USER_ID`
  - `email`: `EmailField(max 254)`・`UserManager.normalize_email` で整えた値が使われていれば `DUPLICATE_EMAIL`（`email__iexact` で確かめる）
  - `organization_name`: `CharField(max 100, required=False, allow_blank=True, trim_whitespace=True)`
  - `organization_type`: `ChoiceField(['school', 'corporate'], required=False)`
  - `category_id`: `IntegerField(required=False)`。`OrganizationCategory` の `is_active=True` かつ `slug != 'personal'` に無ければ「選べないカテゴリーです」
  - `validate()`: `kind='organization'` なら組織名（空なら「組織名を入力してください」）・種類（「組織の種類を選んでください」）・カテゴリー（「カテゴリーを選んでください」）を必須にする。`kind='individual'` なら 3 つは無視する（`None` にする）
- `SignupOptionsView`・`SignupCompleteView(generics.GenericAPIView)`: シリアライザで確かめてサービスを呼ぶだけ。`extend_schema` を付ける
- `backend/accounts/urls.py`: 上の 3 本（`name='signup_categories'`・`'signup_options'`・`'signup_complete'`）
- `backend/core/openapi.py` `CONTRACT_PATHS`: 3 本を足す（コメント `# I666: /signup の登録`）。`backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` を作り直す。`frontend/src/types/api/index.ts` に `SignupCategory`・`PaginatedSignupCategoryList`・`SignupOptionsRequest` の短い名前を足す
- `backend/core/settings.py` `DEFAULT_THROTTLE_RATES`: `'signup_options': '20/min'`・`'signup': '10/min'`（認証なしで challenge の行を増やされないようにする。登録用リンクと同じ値・同じ理由）

### 4-6. 開発の人が共有の組織の管理者を作る管理コマンド
- 何を達成するか: 開発側が、ふつうの科目管理・問題管理の画面で、ひとりで使う人向けの科目・問題を登録できるようにする
- `backend/accounts/management/commands/create_shared_personal_admin.py`（新規）: 引数 `user_id`・`email`。共有の「個人用」組織に `role='admin'`・パスワード無しの利用者を作り、`issue_link(target=user, issued_by=None)` の登録用リンクを標準出力に出す（`issue_registration_link` と同じ出し方。値はログに出さない）。組織が無い・ユーザーID／メールアドレスが使われているときは `CommandError`

### 4-7. 画面
- `frontend/src/constants/routes.ts`: `SIGNUP_PATH = '/signup'`
- `frontend/src/App.tsx`: 公開のルートに `<Route path={SIGNUP_PATH} element={<Signup />} />`（`lazy` で読み込む）
- `frontend/src/pages/Login.tsx`: 「アカウントをお持ちでない方はこちら」（`/register`）を「使い始める」（`SIGNUP_PATH`）に変える。今の `/register` の画面は URL で開けるまま残す（撤去は #668）
- `frontend/src/services/signup.service.ts`（新規）: `categories(): Promise<SignupCategory[]>`（`results` を返す）・`options(body: SignupOptionsRequest): Promise<WebAuthnOptions>`・`complete(challengeId, credential): Promise<LoginResponse>`
- `frontend/src/hooks/useSignupCategories.ts`（新規）: TanStack Query（キー `['signup-categories']`・`staleTime: Infinity`）
- `frontend/src/contexts/AuthContext.tsx`: `completeSignup({ challengeId, credential })`（`signupService.complete` の応答で `establishSession`。`completeRegistrationLink` と同じ形）
- `frontend/src/pages/Signup.tsx`（新規・画面の段の切り替えだけ）と `frontend/src/components/signup/SignupKindChooser.tsx`・`frontend/src/components/signup/SignupForm.tsx`（新規）:
  - 段 1「どのように使いますか」: 2 つの大きなボタン（`minHeight: 44` 以上）
    - 「組織で使う」— 添え書き「自分たちの問題を作って、メンバーと使います」
    - 「ひとりで使う」— 添え書き「用意された問題で学びます」
    - 下に「アカウントをお持ちの方は ログイン」（`/login`）
  - 段 2（入力）: 見出し「組織で使う」または「ひとりで使う」。欄の順: （組織で使うときだけ）組織名 → 組織の種類（ラジオ: 学校／企業）→ カテゴリー（選択。API の `results` の `name`）→ ユーザーID（添え書き「半角英数字と _（アンダースコア）の 3〜30 文字。ログインした後の画面に出ます」）→ メールアドレス（添え書き「大事なお知らせに使います」）
  - 主のボタン「パスキーを登録して始める」・副のボタン「選び直す」（段 1 に戻る。入力は捨てる）。パスキーの説明は登録用リンクの画面と同じ `MULTI_DEVICE_GUIDE`
  - 検証: yup・`mode: 'onTouched'`。画面の検証の文はサーバーと同じ（ユーザーID の形・組織名の必須と 100 文字・メールアドレスの形・種類とカテゴリーの必須）。サーバーの 400 の `error.details` は `setError` でその欄に出す。欄に当たらない誤り（`VERIFY_FAILED` など）はフォームの上の `Alert`（`role="alert"`）に `registrationErrorText(caught)` で出す
  - 送る流れ: `signupService.options(...)` → `createPasskeyCredential(options)` → `completeSignup(...)` → トースト「登録しました」（`NotificationContext` 経由）→ `navigate('/dashboard', { replace: true })`。送信中はボタンを止め、`CircularProgress`（`aria-label="登録しています"`）を出す
  - ブラウザがパスキーに対応していないときは、ボタンを止めて `PASSKEY_UNSUPPORTED` を出す
  - カテゴリーの読み込み: 読み込み中はカテゴリーの欄の代わりに `CircularProgress`、失敗は「カテゴリーを読み込めませんでした」と［再読み込み］（`refetch`）、0 件は「選べるカテゴリーがありません」（このとき組織で使うの送信ボタンを止める）

### 4-8. E2E の種データ（`backend/accounts/management/commands/seed_e2e.py`）
- 何を達成するか: ひとりで使う流れの E2E で、共有の組織の科目を選んでクイズを始められる
- 共有の「個人用」組織（`get_shared_personal_organization()`）に、科目「E2E ひとり用の科目」と問題 1 問を `get_or_create` で作る（今の `_seed_quiz_session` の作り方にそろえる）

## 5. 実装手順（ステップ）
1. 裏側の土台: 4-2 のモデルとマイグレーション・4-1 のデータマイグレーションとサービスの関数・4-4 のパスキーの部品 → TC-01〜TC-03
2. 登録の API（4-3・4-5 の裏側）とスロットルの設定・型の契約の作り直し → TC-04〜TC-16（ステップ 1 の後）
3. 管理コマンド（4-6）→ TC-17（ステップ 1 の後。2 と並行してよい）
4. 画面（4-7）→ TC-18〜TC-23（ステップ 2 の後。型を使うため）
5. E2E の種データ（4-8）と E2E → TC-24・TC-25（ステップ 2・4 の後）

## 6. テスト計画
### 自動
- pytest（`backend/accounts/tests/test_I666_signup.py`・新規）: 本物の WebAuthn の検証を `SoftAuthenticator` で通す（差し替えない）。必ず書くテスト（規約 §13）: 認証なしで使える・古いトークン付きでも 401 にならない・入力の誤り（400 と `error` の形）・使われている値・正常（状態コードと本文・DB の値）・他の組織が見えない・送った値で役割を変えられない・巻き戻り（パスキーの検証の失敗・期限切れ・使用済み・目的違いの challenge）・ログに個人情報が出ない
- pytest（`backend/accounts/tests/test_I666_shared_personal_admin_command.py`・新規）: 管理コマンド
- Vitest（`frontend/src/pages/__tests__/Signup.test.tsx`・新規・`Login.test.tsx` に 1 件）: 段の切り替え・欄の出し分け・検証・サーバーのエラーの欄への出し方・成功の流れ・非対応のブラウザ・カテゴリーの 4 つの状態。API の差し替えは今の画面のテストと同じ（`vi.mock` で service を差し替える。MSW への移行は #511）
- E2E（`e2e/tests/signup.spec.ts`・新規）: 組織で使う・ひとりで使うの登録を仮想の認証器で通す（CI の e2e が流す）
- 決定論ゲート: 作らない（守る決まりは pytest・Vitest・E2E が CI で毎回確かめる。手順書の文言の確かめは無い）
### 手動
- 画面確認（Claude・Playwright MCP）: `/signup` の 2 段の見え方（幅 1280px・360px）・入力の誤りの出方・仮想の認証器での登録からダッシュボードまで（`docs/tests/open/I666_manual_test.md`）

## 7. ロールバック
- PR を revert する。マイグレーション `0026` は null 可の列の追加と選択肢の追加なので、`python manage.py migrate accounts 0025` で戻せる（`signup_data` の列が消えるだけ。使う前の登録の途中の challenge は期限 5 分で消えるもの）。`0027` の戻す処理は `noop`（足した共有の組織の行は残す。I539 から「残す」決まりの組織で、残しても害が無い）
- 登録で作った組織・利用者は、ふつうの組織・利用者と同じ形なので、revert しても使える

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: パスキーの登録に失敗したのに、組織や利用者が残ってログインできない | 組織・利用者・パスキーを 1 つの atomic で作り、パスキーの検証の失敗で全部を巻き戻す（4-3）。TC-09・TC-10 | 回避 |
| R2: options の後に入力を差し替えて、確かめていない値で作られる | 入力は challenge の行に置き、complete では受けない（4-2）。TC-12 | 回避 |
| R3: 送った値で `admin`・`is_staff`・ほかの組織に入る | シリアライザは決まった欄だけを受け、役割と所属はサーバーが決める（4-5）。TC-11 | 回避 |
| R4: 同じユーザーID・メールアドレスで同時に登録して、二重に作られる・500 になる | DB の一意の制約で止め、`IntegrityError` を欄の 400 にする（4-3 の 3）。TC-13 | 回避 |
| R5: 新しい組織の slug を、同時に作った別の組織と重ねる（確かめてから作るまでの間） | 48 ビットの乱数で、重なる確率は無視できる。`slug` に一意の制約は今の重なったデータがありうるので付けない | 受け入れ |
| R6: challenge の行に、メールアドレス・ユーザーIDが期限（5 分）を過ぎても、次に誰かが challenge を作るまで残る | 期限切れの行は次の発行で消える（`issue_challenge` の片付け）。行は登録の途中のデータで、外に出さない。ログには出さない（TC-15） | 受け入れ |
| R7: 共有の「個人用」組織の管理者（開発側）から、ひとりで使う人の一覧と学習の記録が見える | 本番・プレ本番に出さない間だけ受け入れる（設計確認メモ 2026-12-08）。公開前に #665 で設計書 9 節の形へ移す | 受け入れ |
| R8: 入力の誤りの文で、メールアドレス・ユーザーIDが登録済みかが分かる（列挙） | 後に回す（設計確認メモ・2026-12-07 のコメント。設計書 12.4 は第 3 段で入れる） | 受け入れ |
| R9: 同じメールアドレスで「組織で使う」と「ひとりで使う」の両方を持てない（設計書 5 節と違う） | `User.email` の重なりを許す変更は #622 で行う。今は「このメールアドレスは使えません」で止める | 受け入れ |
| R10: だれでも組織・利用者を大量に作れる | 後に回す（#667）。今はスロットル（20/min・10/min）と全体の未認証 60/min だけ | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 組織で使う・ひとりで使うの両方を作る。ひとりで使う人は共有の「個人用」組織（`slug='personal'`）のメンバー（`role='user'`）。組織をまたぐ例外は作らない。まずの形で、公開前に #665 で設計書 9 節の形へ移す
- メールの確認・列挙を防ぐ応答・復旧・パスキーの失敗時の案内は後に回す。メールアドレスは入力・保存だけ
- 組織とアカウントはパスキーの登録が成功した時点でまとめて作る
- 画面の文言の細部・ひとりで使う人の登録後の行き先・共有の組織の管理者の用意のしかた・`User.email` の重なりとの関係は、BP・UI/UX で Claude が決める（ユーザーの指示 2026-12-08「BP の観点でベストなやり方で進めて」）

Claude が決めた（技術的な選択と理由。UI/UX は上の指示に基づく）:
- 入力を challenge の行（`WebAuthnChallenge.signup_data`）に持つ — 新しい表（未確認の登録）は第 3 段のメールの確認で設計書 4.3 の形で作るので、今は増やさない。options と complete の間で入力を差し替えさせない（R2）。仮定で決めた
- 利用者の UUID を options の時点で決め、WebAuthn の user.id にする — パスキーの user handle と `User.id` を一致させ、ログイン（`authenticate_passkey`）を今のまま使う。仮定で決めた
- 共有の「個人用」組織はデータマイグレーションで用意する（登録の処理の中で作らない）— 参照データは DB の変更として 1 回で入れ、同時の登録で 2 つ作らない。仮定で決めた
- 新しい組織の slug は `o-` と 12 桁の 16 進 — 本人だけの組織の `p-` と同じ作り。URL に出さないので覚えやすさは要らない（設計書 4.3）。仮定で決めた
- `User.email` の一意の制約は変えず、重複は「このメールアドレスは使えません」で止める — 重なりを許すと、メールアドレスで利用者を引く今の処理（パスワードの再設定など）が複数件で壊れうる。直すのは #622。仮定で決めた
- 組織で使う人は `role='admin'`、ひとりで使う人は `role='user'` — 設計書 2 節（組織の管理者）と、共有の組織の管理者は開発側（設計確認メモ）。イシューに明記
- 登録後の行き先はどちらもダッシュボード — ダッシュボードが「まず科目と問題を作りましょう」（管理者）・「学ぶ科目を選ぶ」（メンバー）を出し分ける（調査結果 9）。「はじめにすること」の案内は #678。UI/UX（ユーザーの指示に基づく）
- 画面の文言（4-7 の見出し・ボタン・添え書き・誤りの文）— 設計書 4.2 の言葉（「組織で使う」「ひとりで使う」・できることを 1 行）に合わせ、ひとりで使う側は「公式」の語を使わず「用意された問題」とする（#714 で呼び名をそろえるまで、画面に新しい呼び名を出さない）。UI/UX（ユーザーの指示に基づく）
- フォームは yup — 規約 §16 で Zod への移行は #552 の行なので、ほかのイシューで先に入れない
- カテゴリーの API もページ分けする — 規約 §6（上限なしの全件の応答を作らない）
- スロットルの scope を 2 つ足す — 認証なしの API で challenge の行を増やされないため（登録用リンクと同じ）。回数で悪用するものへの本格的な対策（#667）とは別の、今の入口の作りにそろえるもの
- 開発側の管理者は管理コマンドで作る — 画面からは作れない役（設計書 2 節「開発者は管理コマンド」）。登録用リンクの仕組みでパスキーを付けるので、新しい認証の経路を作らない
- テストは差し替えずに `SoftAuthenticator` で本物の検証を通す — 計画書の決まり 6（差し替えは設計の歪みのしるし）
- `/register` は残す — 撤去は #668（スコープの外）

セキュリティ・BP の確かめ:
- 入力の検証: シリアライザで型・長さ・形・選べる値を確かめる（4-5）。組織名は React が文字として出す（`dangerouslySetInnerHTML` を使わない）
- 認証・認可: 新しい API は `AllowAny`（登録の入口のため）。役割・所属はサーバーが決める（R3）。作った利用者の範囲は今の組織の絞り込みに乗る（AC5・TC-14）
- 機密データ: パスワードは作らない（`password=None`）。トークンは今のログインと同じ応答（置き場所の直しは #553・#501）。ログにメールアドレス・ユーザーIDを出さない（TC-15）
- OWASP: XSS は React の既定の文字の出力、CSRF は JWT のヘッダー認証で Cookie を使わない（今と同じ）、SQL はすべて ORM
- 依存の追加なし（pip-audit・npm audit の対象の変化なし）。bandit は MEDIUM 以上を直す・LOW は `# nosec` と理由。npm audit は high・critical を直す

設計判断の出どころ: 上の「イシューに明記」と「Claude が決めた（仮定で決めた）」の区別のとおり。仮定のうち UI/UX に当たるもの（行き先・文言）は、ユーザーの指示（BP・UI/UX で Claude が決める）に基づくので、計画レビューの前に止めない

台帳の残りの一覧:
- 一覧 I223 B1〜B4: 残す — ハーネスの別件（`FILE=-`）で、このイシューの実装対象に当たらない
- 一覧 I224 F9: 残す — ハーネスの別件（`FILE=-`）
- 一覧 I684 F3: 残す — 設計書 4.2 の最終の形（ボタンの時点で作る）の失敗時の扱いで、このイシューのシンプルな形（パスキーの成功で作る）では起きない。メールの確認を入れる第 3 段のイシューで設計書を直して決める
- 一覧 I684 F4〜F13: 残す — 大量作成の対策・退会・止める操作などの節で、このイシューの範囲の外

Danger Ops（有無）:
- 無（`0026` は null 可の列の追加、`0027` は無いときだけ 1 行を足す。既存の行の削除・書き換えなし）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| メールの確認（24 時間・1 回きりのリンク・未確認の登録） | #716 | 幹を先に（I708） |
| アカウントの列挙を防ぐ応答（設計書 12.4） | #716 | 幹を先に（I708） |
| 端末をなくしたときの復旧 | #671 | 幹を先に（I708） |
| パスキーの登録の失敗・中断のときの案内とやり直しの導線（I684 の一覧 F3 を含む） | #717 | 幹を先に（I708） |
| ひとりで使う人を設計書 9 節の形（本人だけの組織・「公式」の組織）へ移す | #665 | 幹を先に（I708）・設計確認メモ（2026-12-08） |
| 同じメールアドレスで複数のアカウントを持てるようにする | #622 | 幹を先に（I708） |
| 大量作成の対策（ボット対策・使い捨てのアドレス・上限） | #667 | 幹を先に（I708） |
| 今の `/register` の撤去 | #668 | 幹を先に（I708） |
| 登録後の「はじめにすること」の案内 | #678 | 幹を先に（I708） |
| 利用規約・プライバシーポリシーへの同意（15 節） | #680 | 幹を先に（I708） |
| トークンの置き場所の直し・ログアウト後の無効化（9 節「機密データ」） | #553 | 幹を先に（I708）・#501 も同じ直し |
| 画面・コードの「個人用」の呼び名をそろえる（9 節「画面の文言」） | #714 | 幹を先に（I708） |

## 10. データ整合性設計
- DB 制約: `WebAuthnChallenge.signup_data` は `JSONField(null=True, blank=True)`（`purpose='signup'` の行だけが持つ。ほかの行は null）。利用者の一意（`user_id`・`email`）と組織の外部キー（`User.organization` は `CASCADE`・`Organization.category` は `PROTECT`）は今のまま
- トランザクション境界: challenge の取り出しは自分の atomic で先にコミット（失敗した試行でも 2 度使わせない）。組織・利用者・パスキーの作成は 1 つの atomic（4-3）。利用者の作成はセーブポイントの中で、`IntegrityError` を欄の 400 に変えて外側ごと巻き戻す
- 冪等性・同時更新: 同じ challenge の 2 回目は行が無いので 400（作らない）。同じユーザーID・メールアドレスの同時の登録は一意の制約で片方だけが通る（R4）
- マイグレーションの安全性: `0026` は null 可の列の追加（行の書き換えなし・古いコードは列を読まないので壊れない）。`0027` はデータのマイグレーションで、スキーマの変更と分ける（規約 §4）。戻せる（7 のロールバック）

## 13. 性能・UX設計
- 性能: 一覧はカテゴリー（数件）だけ。登録は 1 件ずつの作成で N+1 は無い
- 表示: カテゴリーの読み込み中・失敗（再読み込み）・0 件・あり（4-7）。送信中はボタンを止める。誤りは欄の下（`helperText`）とフォームの上の `Alert`
- 破壊的操作: 無い（「選び直す」は入力を捨てるだけで、保存したものを消さない）
- アクセシビリティ: 欄は `label` 付きの MUI の部品、ボタンは 44px 以上、ラジオは `FormLabel` で組の名前を付ける、誤りの `Alert` は `role="alert"`

## 15. プライバシー・コンプライアンス設計
- 集めるのは、組織名・種類・カテゴリー・ユーザーID・メールアドレスだけ（品質基準 C2・設計書 4.2）。氏名は集めない
- メールアドレスは保存するだけで、送らない（確認は第 3 段）。ログに出さない（TC-15）
- テナントの分離: 新しい組織は今の組織の絞り込みに乗る。ひとりで使う人どうしは、同じ共有の組織のメンバーでも、お互いの一覧・記録を見る画面が無い（メンバー管理は管理者だけ・共有の組織では出ない〔`OrganizationQuerySet.invitable`〕）。共有の組織の管理者（開発側）から見えることは R7 で受け入れ
- 未成年データ: 年齢を集めない。同意（規約・ポリシー）は #680（公開前）

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | パスキーの検証が失敗・期限切れ・使用済み・目的違いの challenge のとき、組織・利用者・パスキーが 1 行も残らない（TC-09・TC-10。TC が本当に件数の前後を比べているか） |
| V2 | 1 | 読んで可 | 送った `role`・`organization`・`is_staff`・`is_superuser` で役割・所属・権限を変えられない（TC-11） |
| V3 | 1 | 読んで可 | options の後に complete の本文で入力を差し替えられない（complete が入力を受けない・TC-12） |
| V4 | 3 | 読んで可 | 登録で作った組織の管理者・ひとりで使う人が、ほかの組織の科目・問題・利用者を読めない・書けない（TC-14） |
| V5 | 2 | 読んで可 | 巻き戻りのテストが、差し替えで検証を飛ばさず、本物の検証（`SoftAuthenticator`）の失敗で巻き戻ることを確かめている（TC-09） |
| V6 | 3 | 読んで可 | 認証なしの 3 本の API が、利用者・組織の情報（ほかの人のユーザーID・組織名など）を返さない（TC-04・TC-05・TC-08） |

## 計画変更記録
- 2026-12-08 plan-review: 計画書の記載: [4-3 手順 4 の `challenge=...`] → 採った方法: `challenge=bytes(row.challenge)` と明記。TC-14 にひとりで使う人の `/api/members/`・`/api/admin/users/` を足し、手動テスト No4 の期待結果を 1 つに決めた — 理由: 計画レビュー（20261208_1000）の Warning 3 件への対応。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-08 implement: 計画書の記載: [TC-01「マイグレーション後（テストの DB）に」] → 採った方法: pytest は `--no-migrations` で流れるので、テストでマイグレーション 0027 の関数を直接呼んで確かめる（何度呼んでも 1 行・既にあれば作らない）— 理由: テストの DB にマイグレーションのデータは入らない。計画レビューのやり直し: 不要（確かめる中身は同じ）
- 2026-12-08 implement: 計画書の記載: [4-7 トースト「登録しました」（`NotificationContext` 経由）] → 採った方法: `showSuccessToast`（`components/ErrorToast`・`AuthContext` と同じ）— 理由: `NotificationContext` には学習の通知の関数だけでトーストの関数が無い。計画レビューのやり直し: 不要（画面に出る文と動きは同じ）
- 2026-12-08 implement: 計画書の記載: [4-7 の部品は `SignupKindChooser`・`SignupForm`] → 採った方法: カテゴリーの欄（読み込み中・失敗・0 件・あり）を `frontend/src/components/signup/SignupCategoryField.tsx` に分けた — 理由: `SignupForm` を 200 行の目安に収める（規約）。計画レビューのやり直し: 不要（画面の動きは同じ）
- 2026-12-08 implement: 計画書の記載: [影響範囲に無い `frontend/src/services/api.ts`] → 採った方法: 期限切れでログイン画面へ移さない公開の画面の一覧（`publicPaths`）に `SIGNUP_PATH` を足し、`api.refresh.test.ts` に TC-23d を足した — 理由: E2E（TC-25）で、ログインしていない人が `/signup` を直に開くと 401 の後にログイン画面へ移されて登録できなかった（`/passkey-setup` と同じ扱いが要る）。AC1・AC2 を満たすための必要な直しで、範囲は変えない。計画レビューのやり直し: 不要
- 2026-12-08 implement: 計画書の記載: [4-8 E2E の種データ] → 採った方法: 今の場面 `quiz_session` の終わりで共有の組織の科目・問題を作る（新しい場面は足さない）— 理由: E2E の流し方（`docker-compose.yml`・`.github/workflows/e2e.yml`）を変えずに済む。計画レビューのやり直し: 不要
- 2026-12-08 fix-loop: 計画書の記載: [影響範囲に無い `e2e/tests/auth.spec.ts`] → 採った方法: I539 の会員登録の E2E の入口を、ログイン画面の古い文を押す形から `page.goto('/register')` にした。`toHaveURL(/\/register$/)` の確かめは、直前の `goto` と同じことを確かめるだけになるので消した（確かめの数 31→30）— 理由: ログイン画面の入口を「使い始める」（`/signup`）に変えたため（4-7）。ログイン画面の入口は TC-18（Vitest）・TC-24（E2E）が確かめる。`/register` の E2E は撤去（#668）まで残す。計画レビューのやり直し: 不要（範囲・受け入れ条件は同じ）
- 2026-12-08 fix-loop: 計画書の記載: [4-1 の 0027「あれば何もしない」・4-3 の complete の組織の作り方] → 採った方法: 0027 は無効の共有組織を有効に戻す（TC-02b）。complete はカテゴリーを行ロックで引き直し、無効化・削除されていれば 400（TC-07b）— 理由: コードレビュー（I666_code_review_20261208_0950）の F2・F3。0027 の目的（入れ先が使える状態の保証）と判定を合わせる。options と complete の間の状態の変化で、止めたカテゴリーの組織ができる・500 になるのを防ぐ。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件は同じ。確かめの強化）

## レビュー結果
- [20261208_0900 判定: ✅ 完了](../../reviews/closed/I666_plan_review_20261208_0900.md)
- [20261208_0859 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I666_plan_review_20261208_0859.md)

## セキュリティレビュー結果

**実施日**: 2026-12-08

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | 認証・認可 | complete が役割・所属をリクエストから決めると、だれでも `admin`・ほかの組織に入れる | 必須: `role`・`organization` は challenge の行の `signup_data["kind"]` だけから決める（組織で使う＝新しい組織の `admin`、ひとりで使う＝共有の組織の `user`）。complete はシリアライザで `challenge_id`・`credential` だけを受ける。`is_staff`・`is_superuser` は `create_user` に渡さない（既定の False）。TC-11・TC-12 |
| Medium | 認証・認可 | 目的の違う challenge（ログイン・登録用リンク）で登録を終えられる | 必須: `take_challenge(purpose=SIGNUP, user=None)` で目的と利用者なしを条件に取り出す。TC-10(c) |
| Medium | マルチテナント | 共有の「個人用」組織に多くの人が入るので、メンバーどうしで記録・一覧が見えると、知らない人どうしの情報が混ざる | 確認済み: 学習の記録は本人で絞る（`backend/problems/querysets.py:44-52` の `for_user` が `user` と組織の両方で絞る）。メンバーの一覧は管理者だけ（`IsOrgMemberManager`）・共有の組織では管理者にも出ない（`invitable`）。運営の一覧は `IsAdminUser`。必須: TC-14 でひとりで使う人の `/api/members/`・`/api/admin/users/` が 403 |
| Low | マルチテナント | 共有の組織の管理者（開発側）から、ひとりで使う人の一覧と記録が見える | R7 で受け入れ（設計確認メモ）。公開前に #665 |
| Low | 入力検証 | 組織名に前後の空白・制御文字・スクリプトの文字列 | 必須: `trim_whitespace=True`・1〜100 文字。画面は React の文字の出力だけで出し、`dangerouslySetInnerHTML` を使わない |
| Low | 入力検証 | メールアドレスの大文字・小文字違いで、同じ人のアカウントが 2 つできる（DB の一意は大文字・小文字を区別する） | 必須: options と complete の作成前に `email__iexact` で確かめる。同時の登録の取りこぼしは、ログインがパスキーでメールアドレスを識別子にしないので害が小さい（#622 で持ち方を見直す） |
| Low | 機密情報 | `signup_data` のメールアドレス・ユーザーIDが、期限の後も次の発行まで行に残る | R6 で受け入れ。応答・ログに出さない（TC-15）。options の応答は `challenge_id`・`options` だけ（TC-05） |
| Low | OWASP（設定ミス） | `authentication_classes = []` を広げすぎると、ほかの API の認証が外れる | 禁止: 新しい 3 本のビューだけに付ける（全体の設定・ほかのビューを変えない） |
| Low | OWASP（資源の消費） | 認証なしで challenge の行・利用者を大量に作られる | スロットル（`signup_options` 20/min・`signup` 10/min）と全体の未認証 60/min。本格的な対策は #667（R10 で受け入れ） |
| - | ファイル操作 | なし | - |
| - | 外部通信 | なし（メールは送らない） | - |
| - | 依存ライブラリ | なし（追加しない） | - |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `/api/auth/signup/options/`・`complete/` | 未認証 | `role: admin`・`is_staff: true`・`organization: <他の組織>` を足して登録 | 組織で使う＝新しい組織の admin・ひとりで使う＝共有の組織の user・`is_staff=False` | Yes: TC-11 | No | なし | Medium |
| 2 | `complete/` | 未認証 | options の後に complete の本文で `user_id`・`kind` を差し替える | complete は入力を受けず、行の値で作る | Yes: TC-12 | No | なし | Medium |
| 3 | `complete/` | 未認証 | 同じ challenge で 2 回登録する・期限切れ・ログインの challenge を使う | 行は 1 回で消え、目的と期限を確かめる。作るものが 0 件 | Yes: TC-10 | No | なし | Medium |
| 4 | `complete/` | 未認証 | 別の origin・別の challenge で作った応答を送る | py_webauthn が challenge・origin・RP ID を確かめ、失敗なら全部を巻き戻す | Yes: TC-09 | No | なし | Medium |
| 5 | 登録後の API（科目・問題・メンバー） | 新しい組織の管理者 | ほかの組織の科目・問題・利用者を読む・ID で開く | 今の組織の絞り込みで 0 件・404 | Yes: TC-14 | No | なし | Medium |
| 6 | 登録後の API（メンバー・運営の一覧） | ひとりで使う人 | 共有の組織のほかのメンバーを一覧する | 403 で、ほかの人のユーザーIDを返さない | Yes: TC-14 | No | なし | Medium |
| 7 | `options/` | 未認証 | ユーザーID・メールアドレスを順に送り、登録済みかを調べる | 後に回す（設計書 12.4 は第 3 段） | No | No | 登録済みかが分かる（R8 で受け入れ） | Low |
| 8 | `options/`・`complete/` | 未認証 | 自動で組織・利用者を大量に作る | スロットル | No | No | 1 つの IP で 10 件/分まで作れる（R10・#667） | Low |
| 9 | `/signup` の画面 | 未認証 | 組織名に `<script>` を入れ、ダッシュボードなどの表示でスクリプトを動かす | React の文字の出力（`dangerouslySetInnerHTML` を使わない） | No（フレームワークの既定の守り・計画書の決まり） | Yes: 手動テスト No3 で入れた組織名がそのまま文字で出る | なし | Low |
| 10 | 3 本の API | 古いトークンを持つ未認証 | 壊れた `Authorization` を付けて呼び、401 で登録できない | `authentication_classes = []` で認証を読まない | Yes: TC-16 | No | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 3件 | 6件 |
| Low     | 6件 | 4件 |

### 残余リスク処遇
（retro 段階で決定する）
