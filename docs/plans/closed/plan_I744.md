# I744 計画書: 登録用リンクから登録する生徒が、登録の画面で学ぶ科目を選べるようにする

## 基本情報
- **計画書ID**: plan_I744
- **関連イシュー**: #744
- **Draft PR**: #747
- **作成根拠資料**: docs/issues/open/I744.md（起点イシュー・GitHub #744 の本文の写し）
- **実装後評価**: docs/reviews/open/I744_review.md
- **作成日**: 2026-12-10

## 1. 背景/目的
- 管理者の「メンバーを追加」で発行した登録用リンクから登録した生徒は、学ぶ科目が 0 件のまま（I543 の後も、メンバーを追加する前に作った科目は入らない）で、設定画面で選ぶまでクイズを始められない
- 目的: 初めて登録する生徒が、登録用リンクの画面（`/passkey-setup`）で組織の科目を選んで登録し、登録の直後からその科目でクイズを始められるようにする

### 調査結果
**原因の概要**: 登録用リンクの登録はパスキーを作ってログインさせるだけで、学ぶ科目を作らない。以前の登録の画面（パスワード）にあった科目を選ぶ欄を I668 で撤去したとき、代わりを作らなかった。

**詳細**:
1. `backend/accounts/registration_links.py:137` `complete_link_registration` はパスキーの作成・リンクの使用済み・`passkeys.complete_login` だけを行い、`UserSubjectAccess` に触れない。クイズ・ダッシュボードの候補は `UserSubjectAccess` だけで絞る（`backend/core/subject_service.py:132` `get_user_selected_subjects`）
2. options（`registration_links.py:130` `link_registration_options`・`backend/accounts/views.py:188` `RegistrationLinkOptionsView`）は `AllowAny`・`authentication_classes = []` で、本人はリンクの値（`_usable_link`）で決まる。応答は `challenge_id`・`options`・`user_id` だけ（`backend/accounts/serializers.py:265`）
3. 同じリンクの仕組みは、登録済みの人のパスキーの作り直しにも使う（`issue_link` が前のパスキーと refresh を消す・I620・I636）。初めての登録と作り直しを見分ける値は、`User.last_login`（`backend/accounts/models.py:164`）が使える: パスキーでログインすると `passkeys.complete_login` が入れる（`backend/accounts/passkeys.py:278`）。リンクで一度でも登録した人・パスワードでログインしたことのある人は空でない。追加しただけでまだ登録していない人（`create_member` は `password=None`）と、運営が作ってまだ一度も入っていない人は空
4. 学ぶ科目の候補（自組織の科目だけ）は `problems/services/tenant_scope.py` の `available_subjects(user)`（`learning_org_id(user)` = `user.organization_id`。組織の無い人は空・全体共有の科目は含めない）。書き換えは `problems/services/user_subject_service.py` の `replace_user_subjects`（自組織で絞って丸ごと置き換え・利用者の行に鍵・キャッシュを確定の後にも消す・`@transaction.atomic`）
5. 設定画面の「学ぶ科目」（I494）は、選べる科目を `GET /api/user/subjects/available/`（`backend/api/views/user_subjects.py`・名前の順・`AvailableSubjectSerializer`〔`id`・`name`・`description`〕）で取り、置き換えは `UserSubjectSelectionSerializer`（1 件以上・最大 `MAX_SELECTABLE_SUBJECTS`=200・自組織でない番号は「選択された科目の一部が無効です」）。画面は `frontend/src/components/settings/LearningSubjectsCard.tsx`（チェックの一覧・科目の説明を下に出す）
6. I543 により、生徒を追加した後に作った科目はまだ登録していない生徒にも入っている（`add_subject_to_org_members` は組織の全員に入れる）。登録の画面を開いた時点で学ぶ科目が何件か入っている生徒がいる
7. 2 つの API はどちらも OpenAPI の契約に入っている（`backend/core/openapi.py:26-27`）。画面の型は `frontend/src/types/api/index.ts` の `RegistrationLinkOptions`・`AvailableSubject`
8. E2E の準備データ（`backend/accounts/management/commands/seed_e2e.py` `_seed_tenant_isolation`）の組織 B（`e2e-org-b`・TC-30 の管理者 `e2e_user_b` の組織）には科目が無い。組織 B の科目を前提にする E2E は無い（`tenant-isolation.spec.ts` は組織 A の科目が組織 B から見えないことだけを見る）
9. 規約との照合: 入力はシリアライザで検証（Django 規約 §6）・業務の処理はサービス（§7）・組織は `request` の値でなくリンクの対象の利用者から決める（§5）・ログに ID だけ（§11）。画面はチェックのまとまりに見出しを結び付ける（React 規約 §13・`FormControl`＋`FormLabel`）・200 行を超えたら部品に分ける（§4）・API の型は `types/api`（§3）
10. 台帳の残り（`docs/reviews/backlog/`）で当たったのは `FILE=-` のハーネスの行だけ（9 に記載）

## 2. 受け入れ条件
- [ ] 初めて登録する人（一度もログインしていない人）の登録用リンクの画面に、その人の組織の科目が名前の順に全部チェックされた状態で、見出し「学ぶ科目」の下に出て、チェックを外したり付け直したりできる
- [ ] 選んで登録した直後、選んだ科目だけがその人の学ぶ科目になり（登録の前から入っていた科目でもチェックを外したものは外れる）、ダッシュボードの「科目を選択」で選んでクイズを始められる
- [ ] 組織に科目があるとき、1 つも選ばないと一覧のすぐ下に「学ぶ科目を 1 つ以上選んでください」が出て「パスキーを登録」が押せない。API に 0 件を送っても 400 で断り、パスキーもリンクの使用済みも学ぶ科目も変わらない
- [ ] 組織に科目が 1 つも無いとき、選ぶ欄は出ず、そのまま登録できる（学ぶ科目は 0 件のまま）
- [ ] 一度でもログインしたことのある人（パスキーの作り直しのリンク）では選ぶ欄が出ず、登録しても学ぶ科目は変わらない（科目の番号を送っても使わない）
- [ ] ほかの組織の科目・組織の無い科目・無い番号は一覧に出ず、送っても 400 で断る（どれも同じ文。パスキーもリンクも学ぶ科目も変わらない）
- [ ] 無効・使用済み・失効・期限切れのリンクでは、科目の一覧を返さない（今までどおりの 400 だけ）
- [ ] パスキーの登録が失敗したとき（重複など）、学ぶ科目は登録の前のまま変わらない

## 3. 影響範囲
- Backend: `accounts` の登録用リンク（options・complete のサービス・シリアライザ・ビュー）。`problems` は読むだけ（`available_subjects`・`replace_user_subjects`・定数）。E2E の準備データ（`seed_e2e`）に組織 B の科目と問題を足す
- Frontend: `/passkey-setup`（`PasskeySetup.tsx`）と、新しい部品 `components/registration/LinkSubjectsField.tsx`・`services/member.service.ts`・`contexts/AuthContext.tsx`（complete に科目を渡す）・作り直す型
- DB: スキーマの変更なし（`UserSubjectAccess` の行が増える・置き換わるだけ）
- Config/Infra: なし。`backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` を作り直す

## 4. 変更点一覧（具体）

### 修正アプローチ
- 「初めての登録か」を `user.last_login is None` の 1 か所の関数で決め、options と complete で同じ関数を使う
- options の応答に `subjects`（初めての登録ならその人の組織の科目の一覧・作り直しなら `null`）を足す。組織は `request` から決めず、使えるリンク（`_usable_link`）の対象の利用者から `available_subjects` で決める
- complete の入力に `subject_ids` を足す。初めての登録のときだけ、challenge を消費する前に検証し（1 件以上〔組織に科目があるとき〕・全部が自組織の科目）、パスキーの作成と同じトランザクションの中で `replace_user_subjects` で置き換える。作り直しのときは受け取っても使わない
- 画面は options の `subjects` が 1 件以上のときだけ、チェックの一覧を出す（初めは全部チェック）。0 件のときはボタンを押せなくして文を出す

### 変更 1: 初めての登録かを決める関数と、options で科目を返す（`backend/accounts/registration_links.py`）
何を達成するか: リンクを持つ人だけが、その人の組織の科目の一覧を受け取れる。作り直しのリンクでは一覧を返さない。
- `is_first_registration(user: User) -> bool`: `return user.last_login is None`（docstring に「パスキーでのログイン〔リンクでの登録を含む〕で last_login が入る」を書く）
- `link_subjects(user: User) -> QuerySet[Subject] | None`: 初めての登録なら `available_subjects(user).order_by('name')`、そうでなければ `None`
- `link_registration_options` の戻り値を `tuple[WebAuthnChallenge, dict, User, QuerySet[Subject] | None]` にし、`link_subjects(link.user)` を返す（使えないリンクは今までどおり `_usable_link` が 400 を投げ、科目を読まない）

### 変更 2: complete で選んだ科目を同じトランザクションで入れる（`backend/accounts/registration_links.py`）
何を達成するか: 選んだ科目だけが学ぶ科目になる。不正な選び方は 400 で断り、そのとき何も変えない。パスキーが失敗したら科目も変えない。
- `_checked_subject_ids(*, user: User, subject_ids: list[int]) -> list[int]`: 重複を除き（`dict.fromkeys`）、
  - 1 件でも `available_subjects(user)` に無い番号があれば `serializers.ValidationError({'subject_ids': [INVALID_SUBJECTS]})`（`INVALID_SUBJECTS = '選択された科目の一部が無効です'`。設定画面と同じ文・番号の存在を漏らさない）
  - 0 件で、`available_subjects(user).exists()` なら `serializers.ValidationError({'subject_ids': [AT_LEAST_ONE_SUBJECT]})`（`problems.serializers.AT_LEAST_ONE_SUBJECT` = '科目を最低1つ選択してください' を読む）
- `complete_link_registration(*, token, challenge_id, credential, user_agent, subject_ids: list[int])`:
  1. `user = _usable_link(token, lock=False).user`（今まで）
  2. `first = is_first_registration(user)`。`first` なら `chosen = _checked_subject_ids(user=user, subject_ids=subject_ids)`（challenge の消費より前。400 で challenge・パスキー・リンクを何も変えない）
  3. `consume_challenge`（今まで）
  4. `transaction.atomic()` の中で、パスキーの作成（今まで）の後、`first and chosen` なら `replace_user_subjects(user=user, subject_ids=chosen)`、そしてリンクの使用済み（今まで）。パスキーの検証が失敗すると例外でトランザクションごと戻る
  5. ログの行に `subjects=%s`（入れた件数・作り直しは `-`）を足す（ID と件数だけ）

### 変更 3: 入出力の形（`backend/accounts/serializers.py`・`backend/accounts/views.py`）
- `RegistrationLinkOptionsSerializer` に `subjects = AvailableSubjectSerializer(many=True, allow_null=True, help_text='初めての登録で選べる科目〔名前の順〕。作り直しのリンクでは null')`（`problems.serializers.AvailableSubjectSerializer`・設定画面と同じ形 `{id, name, description}`）
- `RegistrationLinkCompleteSerializer` に `subject_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, default=list, max_length=MAX_SELECTABLE_SUBJECTS)`（形と上限だけ。0 件・自組織かはサービスが決める〔初めての登録かどうかで変わるため〕）
- `RegistrationLinkOptionsView.post`: 4 つ目の戻り値を `subjects` に入れて返す。`RegistrationLinkCompleteView.post`: `subject_ids=data['subject_ids']` を渡す。権限（`AllowAny`・`authentication_classes = []`・スロットル）は変えない
- API（どちらも今まで）:
  - `POST /api/auth/registration-links/options/` 本文 `{"token": str}` → 200 `{"challenge_id": uuid, "options": {...}, "user_id": str, "subjects": [{"id": int, "name": str, "description": str}] | null}`。使えないリンクは 400 `{"error": {"main_message": ..., "sub_message": "このリンクは使えません。管理者に新しいリンクを発行してもらってください", "details": ...}}`（今まで）
  - `POST /api/auth/registration-links/complete/` 本文 `{"token": str, "challenge_id": uuid, "credential": {...}, "subject_ids"?: [int]}` → 200 `{"access", "refresh", "user"}`（今まで）。科目の誤りは 400 `{"error": {..., "sub_message": "科目を最低1つ選択してください" | "選択された科目の一部が無効です", "details": {"subject_ids": [<同じ文>]}}}`
- `backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` を `docs/runbooks/common-commands.md` の手順で作り直す

### 変更 4: 画面（`frontend/src/pages/PasskeySetup.tsx`・新しい `frontend/src/components/registration/LinkSubjectsField.tsx`）
何を達成するか: 初めての登録で、組織の科目を選んでから登録できる。
- `LinkSubjectsField`（表示だけの部品。props: `subjects: AvailableSubject[]`・`selectedIds: number[]`・`onToggle: (id: number) => void`）
  - `FormControl component="fieldset"`＋`FormLabel component="legend"`「学ぶ科目」、その下に説明「学びたい科目を選んでください。あとから設定画面で変えられます」（`aria-describedby` で結ぶ）
  - 科目ごとに `FormControlLabel`＋`Checkbox`（ラベルは科目名）。説明があれば設定画面と同じく下に小さく出す（`LearningSubjectsCard` と同じ並べ方）
  - `selectedIds` が 0 件なら一覧のすぐ下に `FormHelperText error`「学ぶ科目を 1 つ以上選んでください」（`aria-describedby` に足す）
- `PasskeySetup`:
  - `const [checked, setChecked] = useState<number[] | null>(null)`（null は触っていない = 全部チェック）。`subjects = options.data.subjects ?? []`・`selectedIds = checked ?? subjects.map((s) => s.id)`（計算で出し、状態にしない・規約 §5）
  - 置く場所: 「ユーザーID『○○』のパスキーを登録します」の下、`MULTI_DEVICE_GUIDE` の案内の上に `subjects.length > 0` のときだけ `LinkSubjectsField` を置く
  - 「パスキーを登録」の `disabled` に `subjects.length > 0 && selectedIds.length === 0` を足す
  - `handleRegister` は `completeRegistrationLink({ token, challengeId, credential, subjectIds: subjects.length > 0 ? selectedIds : [] })`
  - complete の 400（科目の誤り）は今までの `registrationErrorText` でサーバーの文をそのまま出す
- `frontend/src/services/member.service.ts` `registrationLinkService.complete(token, challengeId, credential, subjectIds: number[])` が本文に `subject_ids` を入れる
- `frontend/src/contexts/AuthContext.tsx` `completeRegistrationLink` の引数に `subjectIds: number[]` を足し、そのまま渡す（型の宣言も）

### 変更 5: E2E と準備データ（`e2e/tests/registration-link.spec.ts`・`backend/accounts/management/commands/seed_e2e.py`）
- `seed_e2e` の `_seed_tenant_isolation` で、組織 B に科目「E2E Org B の科目」（slug `e2e-org-b-subject`）と問題「E2E Org B の問題文です。」（選択肢 2 つ・正解 1 つ・作った人 `e2e_user_b`）を `get_or_create` で置く
- TC-30 に、リンクの画面で「学ぶ科目」のまとまりの中の「E2E Org B の科目」がチェック済みであることを確かめ、登録の後のダッシュボードで「科目を選択」から「E2E Org B の科目」を選び、クイズを始めて問題文が出ることを足す（ログアウトの手前）

## 5. 実装手順（ステップ）
1. 変更 1〜3（バックエンド）と pytest（`backend/accounts/tests/test_I744_link_subjects.py`）→ TC-01〜TC-10。OpenAPI と画面の型を作り直す → TC-11
2. 変更 4（画面）と Vitest（`PasskeySetup.test.tsx` に足す）→ TC-12〜TC-15（ステップ 1 の型の後）
3. 変更 5（準備データと E2E）→ TC-16（ステップ 1・2 の後）
- 垂直スライス: ステップ 1 で API の形を決め、ステップ 2 で画面、ステップ 3 で通しを確かめる。組織の境界（ステップ 1 の検証）は機能と同じ PR に入れる

## 6. テスト計画
### 自動
- テストのレベル: 組織の境界・検証・トランザクションは pytest（API を通す結合）。画面の振る舞いは Vitest（今の `PasskeySetup.test.tsx` の作りに合わせる）。登録からクイズまでの通しは Playwright の E2E（TC-30 に足す）
- pytest（`backend/accounts/tests/test_I744_link_subjects.py`）: TC-01〜TC-10（詳細は `docs/tests/open/I744_auto_test.md`）。WebAuthn の応答は既存の `SoftAuthenticator` で作り、検証は差し替えない
- 再発防止: TC-05（直す前は学ぶ科目が 0 件のまま・登録の直後に `/api/user/subjects/` で選んだ科目が返る）
- 組織の境界: TC-01（ほかの組織の科目が一覧に出ない）・TC-07（ほかの組織・組織の無い科目・無い番号を送ると 400）
- 今までのテスト（`test_I620_registration_links.py` の complete は `subject_ids` を送らず、組織 A に科目が無い）はそのまま通る想定（科目の無い組織は 0 件で通る）
### 手動
- Playwright MCP で画面を確かめる（Claude）: 初めての登録の画面の並び（360px と 1280px）・全部外したときの文とボタン・登録の後のダッシュボード（`docs/tests/open/I744_manual_test.md`）

## 7. ロールバック
- PR を戻す（revert）だけでよい。DB のスキーマの変更は無い。登録で入った `UserSubjectAccess` の行は残るが、設定画面で入れたのと同じ行で、戻した後も正しく使える

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: ログインの前に科目の一覧を返すので、ほかの組織の科目が漏れる | 組織は使えるリンクの対象の利用者から `available_subjects` で決める（リクエストの値を使わない）。TC-01・TC-04 | 回避 |
| R2: ほかの組織の科目の番号を送って学ぶ科目に入れられる | challenge の消費の前に `available_subjects` で全件を確かめて 400。書き込みも `replace_user_subjects` が自組織で絞る（二重）。TC-07 | 回避 |
| R3: パスキーの検証が失敗しても学ぶ科目だけが変わる | 置き換えをパスキーの作成と同じ `transaction.atomic` の中で、作成の後に行う。TC-10 | 回避 |
| R4: 作り直しのリンクで学ぶ科目が消える・変わる | `is_first_registration` が偽なら `subject_ids` を使わない。TC-02・TC-09 | 回避 |
| R5: 「初めて」の判定（`last_login is None`）が、ログインしたことのない古い利用者（運営が作ってまだ入っていない人）でも真になり、その人のリンクで選ぶ欄が出る | 一度も入っていない人は学ぶ科目を選んだことが無いので、選ぶ欄を出すのが設計確認メモ（発行者で区別しない）に合う | 回避 |
| R6: 画面を開いた後に管理者が科目を足す・消すと、画面の一覧と送る番号がずれ、400（無効な番号・1 件以上）になる | 画面を開き直せば今の一覧になる。めったに起きない・データは壊れない（400 で何も変えない）。丁寧な扱いは「後に回す項目」 | 受け入れ |
| R7: 組織 B に科目を置く準備データの変更で、ほかの E2E の前提が変わる | 組織 B の科目を前提にする E2E が無いことを確かめた（調査結果 8）。CI の E2E で確かめる | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 選ぶ欄は初めての登録だけ。作り直しのリンクでは出さず、学ぶ科目を変えない。発行者（組織の管理者・運営）で区別しない。登録の後に設定画面で足す・外すのは今のまま
- 初めは全部チェック。登録の時点の学ぶ科目は「チェックした科目だけ」に置き換える
- 組織に科目があるときは 1 つ以上必須（画面で止め、API も 400）。科目が無い組織では欄を出さずに登録できる
- 画面の配置・文言（Claude に任された UI/UX をメモに記録済み）: ユーザー ID の文の下・複数の端末の案内とボタンの上／見出し「学ぶ科目」のまとまり（fieldset と legend 相当）／説明「学びたい科目を選んでください。あとから設定画面で変えられます」／0 件のとき一覧の下に「学ぶ科目を 1 つ以上選んでください」とボタンを押せなくする／並びは設定画面と同じ（名前の順）・科目の説明も同じく出す
Claude が決めた（技術的な選択と理由）:
- 「初めての登録」= `User.last_login is None`（仮定で決めた・技術）: リンクでの登録もパスキーのログインも `complete_login` で `last_login` を入れるので、作り直しのリンクの人は必ず偽になる。新しい列を足さずに済む。リンクを使わずに発行し直した人は真のまま（初めてとして扱う）
- 科目の一覧は options の応答に `subjects` を足す（別の API にしない・仮定で決めた・技術）: options は画面を開いたときに必ず呼ばれ、リンクの確かめと一覧を 1 回で済ませられる。使えないリンクは今までどおり options が 400 を返すので、一覧を返さない条件も同じ 1 か所になる
- 一覧の形は設定画面と同じ `AvailableSubjectSerializer`（`id`・`name`・`description`）を使う: 画面の型 `AvailableSubject` をそのまま使え、同じ見え方にできる。`slug`・作った人などは出さない（ログインの前に出す項目を最小にする）
- 作り直しのリンクは `subjects: null`、科目の無い組織は `subjects: []` で区別する（画面はどちらも欄を出さないが、意味を分けておく）
- 科目の検証は challenge の消費の前に行う: 400 のときに challenge・パスキー・リンクを何も変えない。画面は押すたびに options を取り直すので、消費しても困らないが、何も変えない方が単純
- 0 件の判定はシリアライザでなくサービスで行う: 初めての登録かどうか（DB の値）で必須かが変わるため。シリアライザは形（整数・1 以上・最大 200 件）だけを確かめる
- 文は設定画面と同じ定数（`AT_LEAST_ONE_SUBJECT`・「選択された科目の一部が無効です」）を API で使う。画面の文（「学ぶ科目を 1 つ以上選んでください」）は設計確認メモで決めた画面の表示で、画面では 0 件を送れないので API の文は画面に出ない
- 作り直しのときに `subject_ids` が来ても 400 にせず使わない: 画面は作り直しのとき空を送る。番号を送っても何も変わらないので守りの差は無く、400 にすると古い画面の取り違えで登録できなくなるだけ
- 部品を分ける（`LinkSubjectsField`）: `PasskeySetup` に一覧を足すと見通しが悪くなるため、表示だけの部品にする（規約 §4）。設定画面の `LearningSubjectsCard` は取得・保存を持つカードなので使い回さない
- 画面のテストは今の `PasskeySetup.test.tsx` の作り（サービスの差し替え）に合わせる: このイシューでは MSW に移さない（移しは既存の #511 の範囲）
- `granted_by` は `replace_user_subjects` の既定（本人）のまま: 本人が選んだ科目なので
入力の検証・セキュリティ:
- 入力の検証: `subject_ids` は整数・1 以上・最大 200 件をシリアライザで、自組織の科目かと 0 件をサービスで確かめる。組織はリクエストの値から決めない（規約 §5）
- 認証・認可: 2 つの API の `AllowAny`・`authentication_classes = []`・スロットル（`registration_link_options`・`registration_link`）は変えない。本人はリンクの値で決まる（今まで）。最小権限: 返すのはリンクの対象の人の組織の科目の名前と説明だけ
- 機密データ: 科目の名前と説明は組織の中の情報で、リンクを持つ本人（その組織のメンバー）に見せてよいもの。ログには利用者・リンクの ID と件数だけを出す（規約 §11）
- OWASP: SQL は ORM だけ。画面は科目名を React の文字として出す（`dangerouslySetInnerHTML` を使わない）。CSRF は今までの API と同じ（Cookie の認証を読まない API）
- 依存の追加・更新は無い。bandit は MEDIUM 以上を直す（LOW は `# nosec` で抑える）・npm audit は high/critical を直す（今までの基準のまま）
- 一覧 `FILE=-`（`docs/reviews/backlog/I223.md` B1〜B4・`docs/reviews/backlog/I224.md` F9）: 残す — ハーネスの bot・測定の行で、このイシューの変更と関係しない
Danger Ops:
- 無（スキーマ変更なし・データの一括の書き換えなし）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 登録の画面の「すべて選ぶ／すべて外す」と、科目が多い組織での一覧の見せ方（折りたたみ・検索など） | #749 | 幹を先に（I708）。細かい使い勝手 |
| 画面を開いた後に管理者が科目を足す・消したとき（R6）の丁寧な扱い（一覧の取り直し・ずれを知らせる文） | #749 | 幹を先に（I708）。異常系の扱い |
| 作り直しのリンクで登録した、学ぶ科目が 0 件の人への案内 | #749 | 幹を先に（I708）。知らせ。今は設定画面で選べる |
| 科目の番号の確かめ（重複を除く・自組織か・1 つ以上）を 1 つの関数にまとめる（設定画面のシリアライザ・登録用リンク・古い会員登録のシリアライザの 3 か所）と、科目のチェックの一覧の部品を設定画面と登録の画面で共有する | #749 | /simplify の指摘。このイシューの範囲（登録用リンク）の外のファイルの作り直しになるため |

## 10. データ整合性設計
- DB 制約: 変更なし（`UserSubjectAccess` の `unique_together = [user, subject]` のまま）
- トランザクション境界: complete の `transaction.atomic`（リンクの行の鍵）の中で、パスキーの作成 → 学ぶ科目の置き換え（`replace_user_subjects` は内側のセーブポイント・利用者の行の鍵）→ リンクの使用済み。どれかが失敗すれば全部戻る
- 冪等・同時: 同じリンクの同時の complete はリンクの行の鍵で 1 回だけ通る（今まで・I620 TC-07）。2 回目は使用済みで 400 になり、科目も変えない
- キャッシュ: `replace_user_subjects` が確定の後にも学ぶ科目のキャッシュを消す（I491）ので、登録の直後のダッシュボードに選んだ科目が出る（TC-05 で `/api/user/subjects/` を確かめる）
- マイグレーション: なし

## 13. 性能・UX設計
- クエリ: options で科目の一覧を 1 本（組織で絞り名前の順）。ページ分けしない（設定画面の `available` と同じ。1 つの組織の科目の数は大きくない想定・送る数は最大 200）。complete の検証は 1〜2 本（`filter(id__in=...)` の件数・`exists()`）
- 読み込み中・失敗・空: 一覧は options の応答に入るので、読み込み中と失敗は今の画面の表示（「リンクを確かめています」・使えないリンクの文）のまま。科目が 0 件・作り直しのときは欄を出さない
- 破壊的な操作は無い（登録の前に選ぶだけ）。外したチェックで既存の学ぶ科目が外れることは、説明文「あとから設定画面で変えられます」で戻せることを伝える
- アクセシビリティ: チェックのまとまりは fieldset と legend で名前を持ち、説明と 0 件の文を `aria-describedby` で結ぶ（React 規約 §13）。押す的は MUI の `Checkbox`（既定で 42px 前後）・ボタンは今までの `minHeight: 44`

## 15. プライバシー・コンプライアンス設計
- 扱うのは組織の科目の名前と説明（個人情報ではない・組織のデータ）。返す相手は、その組織の管理者・運営が発行したリンクを持つ、その組織のメンバー本人だけ
- テナント横断の混在の禁止: 一覧も書き込みもリンクの対象の人の組織だけ（R1・R2）
- 未成年データ・個人情報の新しい取り扱いは無い。保持・削除は今の `UserSubjectAccess` のまま（利用者を消すと CASCADE で消える）

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | ログインの前の options で、ほかの組織の科目・組織の無い科目が返らない。組織はリンクの対象の利用者から決まり、リクエストの値を使わない（TC-01・TC-04） |
| V2 | 1 | 読んで可 | complete でほかの組織・組織の無い科目・無い番号を送ると 400 で、パスキー・リンク・学ぶ科目のどれも変わらない（TC-07） |
| V3 | 2 | 読んで可 | パスキーの検証の失敗で学ぶ科目が変わらないことを TC-10 が本当に確かめている（置き換えをトランザクションの外に出すと TC-10 が落ちることを実装の時に確かめた記録がある） |
| V4 | 3 | 読んで可 | 作り直しのリンク（`last_login` あり）では一覧が `null` で、送った番号を使わない（TC-02・TC-09）。初めての判定が options と complete で同じ関数 |

## 計画変更記録
- 2026-12-10 plan-review: 計画書の記載: [MSW への移しは #511 の範囲] → 採った方法: [このイシューでは MSW に移さない（移しは既存の #511 の範囲）と言い切る] — 理由: 計画レビュー Info（後に回す項目と読まれないように）。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-10 implement: 計画書の記載: [文は設定画面と同じ定数（`AT_LEAST_ONE_SUBJECT`・「選択された科目の一部が無効です」）を API で使う] → 採った方法: [`backend/problems/serializers.py` に `INVALID_SUBJECTS` の定数を足し、設定画面のシリアライザと登録用リンクの両方がそれを読む] — 理由: 同じ文を 2 か所に書かない（後者の文は今まで文字で直書きだった）。振る舞いは変わらない。計画レビューのやり直し: 不要（同じ文の定数化だけ）
- 2026-12-10 implement（/simplify）: 計画書の記載: [`link_registration_options` の戻り値を 4 つにして `link_subjects` を返す] → 採った方法: [戻り値は 3 つのまま、ビューが `registration_links.link_subjects(user)` を呼ぶ] — 理由: 返している利用者から作れる値を戻り値に足さない（呼び出し元の位置の受け取りを増やさない）。振る舞いは同じ。計画レビューのやり直し: 不要
- 2026-12-10 implement（/simplify）: 計画書に無い整理: [上限の文「選べる科目の数を超えています」を `problems/serializers.py` の `TOO_MANY_SUBJECTS` にし、設定画面と登録用リンクの両方が読む]・[`seed_e2e.py` の「科目と問題 1 つ」を置く処理を `_seed_subject_with_problem` にまとめ、公式の科目と組織 B の科目の両方から呼ぶ]・[画面は選ばない場合も `selectedIds`（空）を送る形にして分岐を消した] — 理由: 同じ文・同じ処理を 2 か所に書かない。振る舞いは同じ。計画レビューのやり直し: 不要
- 2026-12-10 close の後（ユーザーの BP 確認の依頼）: 計画書に無い直し: [学ぶ科目の欄で 1 つも選ばれていないときの文「学ぶ科目を 1 つ以上選んでください」を、画面の読み上げソフトが自動で読む（`role="alert"`）] — 理由: チェックを外した瞬間に出る文で、フォーカスが動かないため、WCAG 2.1 AA（4.1.3 状態の知らせ）を満たすには自動で読ませる必要がある。ボタンを押せなくする作りは `docs/runbooks/ux-rules.md`（押せばエラーで戻されるだけの操作は押せなくする）と設定画面に合わせて変えない。設定画面の同じ穴は #749。方式・範囲・受け入れ条件は変えないので計画レビューのやり直しは不要

## レビュー結果
- [20261210_0919 判定: ✅ 完了](../../reviews/closed/I744_plan_review_20261210_0919.md)

## セキュリティレビュー結果

**実施日**: 2026-12-10

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | マルチテナント | ログインの前の options が組織の科目の一覧を返すので、組織の決め方を誤ると他組織の科目名が漏れる | 必須: 組織は `_usable_link` が返したリンクの対象の利用者だけから `available_subjects(link.user)` で決める。禁止: 本文・クエリ・ヘッダーの値から組織・利用者を決める。使えないリンクでは科目を読む前に 400（TC-01・TC-04） |
| Medium | 入力検証 | `subject_ids` に他組織・組織の無い科目・無い番号を入れて学ぶ科目に入れる（IDOR） | 必須: challenge の消費の前に `available_subjects(user).filter(id__in=ids).count() == len(ids)` を確かめて 400（文は 1 種類で番号の有無を漏らさない）。書き込みも `replace_user_subjects` が自組織で絞る（二重）。形は整数・1 以上・最大 200 件（TC-07） |
| Medium | 認証・認可 | 作り直しのリンクで学ぶ科目を書き換えられる（ログインした本人でない、リンクを持つだけの人の操作で既存の設定が変わる） | 必須: `is_first_registration(user)` が偽なら `subject_ids` を使わない。判定は options と complete で同じ関数（TC-02・TC-09） |
| Low | 機密情報 | 応答・ログに余計な項目が出る | 必須: 応答の科目は `id`・`name`・`description` だけ（作った人・組織の ID を出さない）。ログは利用者・リンクの ID と件数だけ（規約 §11） |
| Low | OWASP Top 10 | 科目名・説明の XSS | 禁止: `dangerouslySetInnerHTML`。React の文字として出す。SQL は ORM のパラメータだけ。CSRF は今までどおり認証の Cookie を読まない API |
| なし | ファイル操作 | 該当なし | — |
| なし | 外部通信 | 該当なし | — |
| なし | 依存ライブラリ | 追加・更新なし | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `POST /api/auth/registration-links/options/` | 未認証（リンクの値なし・推測した値） | 形の誤り・存在しない・使用済み・失効・期限切れの値で科目の一覧を取る | 400 で `subjects` を含めない | Yes: TC-04 | No | 値は 256 ビットの乱数で推測できない。総当たりはスロットル（今まで） | Medium |
| 2 | 同 options | リンクを持つ未登録の生徒 | 自分の組織以外の科目の一覧を見る | 一覧はリンクの対象の利用者の組織の科目だけ | Yes: TC-01 | No | なし | Medium |
| 3 | `POST /api/auth/registration-links/complete/` | リンクを持つ未登録の生徒 | `subject_ids` に他組織・組織の無い科目・無い番号を混ぜる | 400・パスキー／リンク／学ぶ科目のどれも変えない | Yes: TC-07 | No | なし | Medium |
| 4 | 同 complete | リンクを持つ未登録の生徒 | 0 件を送って科目なしで登録する | 組織に科目があれば 400 | Yes: TC-06 | No | なし（困るのは本人だけ） | Low |
| 5 | 同 complete | 作り直しのリンクを手にした人（漏れたリンク） | 登録済みの人の学ぶ科目を書き換える | 作り直しでは `subject_ids` を使わない | Yes: TC-09 | No | 漏れたリンクでパスキーを登録される危険は今までどおり（I620 の発行・失効の仕組みで扱う） | Medium |
| 6 | 同 complete | リンクを持つ未登録の生徒 | わざとパスキーの検証を失敗させて科目だけを書き込む | 同じトランザクションで全部戻る | Yes: TC-10（失敗の注入つき） | No | なし | Medium |
| 7 | 同 complete | 同じリンクを 2 か所で同時に使う | 二重に登録して科目を 2 回書く | リンクの行の鍵で 1 回だけ（I620 TC-07） | 既存: `test_tc07_concurrent_complete_only_once` | No | なし | Low |
| 8 | `/passkey-setup` の画面 | 未認証 | 科目名に仕込んだスクリプトを動かす（管理者が作った科目名） | 文字として出す | No（React が既定で守る・テストを作らない基準） | Yes: 手動テスト No.1 で表示を見る | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 3件 | 5件 |
| Low     | 2件 | 3件 |

どれも計画の設計と TC で防いでいる（計画の変更は要らない）。

### 残余リスク処遇
（retro 段階で決定する）
