# I666 自動テスト: /signup の登録の流れ（シンプルな形）

実行コマンド（例）: `docker compose exec backend pytest accounts/tests/test_I666_signup.py accounts/tests/test_I666_shared_personal_admin_command.py` / `docker compose exec frontend npx vitest run src/pages/__tests__/Signup.test.tsx src/pages/__tests__/Login.test.tsx` / E2E は CI の e2e（`e2e/tests/signup.spec.ts`）

結果:
- backend: 実装前のため未実行
- frontend: 実装前のため未実行

共通の前提（pytest）: `APIClient()`（認証なし）。パスキーの応答は `SoftAuthenticator().registration_response(options['challenge'])`（`backend/accounts/tests/webauthn_soft_authenticator.py`）。差し替えない。組織で使うの正しい入力 `ORG = {"kind": "organization", "organization_name": "サンプル学習塾", "organization_type": "school", "category_id": <教育のカテゴリーの id>, "user_id": "new_admin", "email": "admin@example.com"}`、ひとりで使うの正しい入力 `IND = {"kind": "individual", "user_id": "solo_learner", "email": "solo@example.com"}`。エラーの本文の形は `{"error": {"main_message": "入力内容にエラーがあります", "sub_message": ..., "details": {...}}}`。

## pytest（`backend/accounts/tests/test_I666_signup.py`）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-01 | マイグレーション後（テストの DB）に、共有の「個人用」組織がある | `Organization.objects.filter(slug='personal', type='personal', is_individual=False, is_active=True).count() == 1`。`get_shared_personal_organization()` がその行を返す |
| TC-02 | `0027` のデータマイグレーションの関数を、共有の組織がすでにある状態でもう一度流す | 組織の数が変わらない（2 つ目を作らない）。既存の行の `name` を書き換えない |
| TC-02b | 無効（`is_active=False`）の共有組織がある DB で 0027 の関数を呼ぶ（fix-loop F2） | 組織の数は変わらず、その組織が `is_active=True` に戻る。名前は変わらない。`get_shared_personal_organization()` がその行を返す |
| TC-03 | `consume_challenge` の振る舞いが変わらない（`take_challenge` に分けた後）: 1 回目は `bytes` を返し、2 回目・期限切れ・目的違いは `PasskeyError`（文 `VERIFY_FAILED`） | 既存の `test_I619_passkeys.py`・`test_I620_registration_links.py` が通る（CI） |
| TC-04 | `GET /api/auth/signup/categories/`（認証なし） | 200。`count == 3`・`results` の `name` が `["教育", "資格", "ビジネス"]`（`display_order` 順）。「個人利用」と `is_active=False` にしたカテゴリーは出ない。各要素の鍵は `id`・`name`・`description` だけ |
| TC-05 | `POST /api/auth/signup/options/` に `ORG` | 200。本文の鍵は `challenge_id`・`options` だけ。`options["user"]["name"] == "new_admin"`・`options["rp"]["id"] == settings.WEBAUTHN_RP_ID`・`options["excludeCredentials"] == []`。`WebAuthnChallenge` の行が 1 つ増え、`purpose == 'signup'`・`user is None`・`signup_data["kind"] == "organization"`・`signup_data["organization_type"] == "school"`・`uuid.UUID(signup_data["user_uuid"])` が `options["user"]["id"]`（base64url）の元の 16 バイトと一致。この時点で `Organization`・`User` の数は増えない |
| TC-06 | options の入力の誤り（それぞれ 400・`details` の鍵と文）: `kind` が `"admin"` → `kind`／`user_id` が `"ab"` → `user_id`「ユーザーIDは3文字以上で入力してください」／`user_id` が `"a-b"` → `user_id`「ユーザーIDは半角英数字とアンダースコアのみ使用できます」／`email` が `"x"` → `email`／組織で使うで `organization_name` が空 → `organization_name`「組織名を入力してください」／101 文字 → `organization_name`／`organization_type` が `"personal"` → `organization_type`／`organization_type` なし → `organization_type`「組織の種類を選んでください」／`category_id` なし → `category_id`「カテゴリーを選んでください」／`category_id` が「個人利用」・`is_active=False`・存在しない → `category_id`「選べないカテゴリーです」 | すべて 400・`error.main_message == "入力内容にエラーがあります"`・`error.details` にその欄の鍵。`WebAuthnChallenge` の行が増えない |
| TC-07 | 使われている値: 既存の利用者の `user_id` → 400・`details.user_id == ["このユーザーIDは使えません"]`。既存の利用者の `email` を大文字にしたもの → 400・`details.email == ["このメールアドレスは使えません"]` | challenge の行が増えない |
| TC-07b | 組織で使うの options を通した後に、そのカテゴリーを無効化／削除してから complete（fix-loop F3） | どちらも 400・`details == {"category_id": ["選べないカテゴリーです"]}`。組織・利用者・パスキーの数は変わらない |
| TC-08 | ひとりで使う（`IND`）の options。組織で使うの 3 つの欄を送っても無視する | 200。`signup_data["organization_name"] is None`・`["organization_type"] is None`・`["category_id"] is None` |
| TC-09 | 巻き戻り: options の後、`complete` に (a) 別の challenge で作った応答 (b) `SoftAuthenticator` の応答の `clientDataJSON` の origin を `http://evil.example` にしたもの を送る | どちらも 400・`error.sub_message == "パスキーを確かめられませんでした。もう一度お試しください"`。前後で `Organization`・`User`・`Passkey` の数が同じ。challenge の行は消えている（同じ challenge_id でもう一度送っても 400） |
| TC-10 | 使えない challenge: (a) 同じ challenge で 2 回目の complete (b) `expires_at` を過去にした行 (c) `purpose='login'` の challenge の id (d) 存在しない UUID | すべて 400（`VERIFY_FAILED`）。(a) の 2 回目の前後で `Organization`・`User`・`Passkey` の数が同じ。(b)〜(d) は数が増えない |
| TC-11 | 役割・所属を送る: `ORG` に `"role": "user", "organization": <別の組織の id>, "is_staff": true, "is_superuser": true` を足して options → complete。`IND` に `"role": "admin", "organization": <別の組織の id>, "is_staff": true` を足して options → complete | 組織で使う: 新しい組織の `role == 'admin'`・`is_staff is False`・`is_superuser is False`・`organization` は新しい組織。ひとりで使う: `role == 'user'`・`is_staff is False`・`organization` は共有の「個人用」組織 |
| TC-12 | complete の本文に `user_id`・`email`・`kind`・`organization_name` を足して送る（options と違う値） | 作られた利用者・組織は options の値（`new_admin`・`サンプル学習塾`）。足した値は使われない |
| TC-13 | 同時の登録: 同じ `user_id` で options を 2 回（どちらも 200）→ 1 回目の complete は 200、2 回目の complete は 400・`details.user_id == ["このユーザーIDは使えません"]`。メールアドレスでも同じ（`details.email`） | 2 回目の前後で `Organization`・`User`・`Passkey` の数が同じ（組織で使うの 2 回目の組織が残らない） |
| TC-14 | 組織の分離: 組織で使うで登録した管理者のアクセストークンで `GET /api/subjects/` と `GET /api/problems/`（別の組織に科目・問題がある状態）・`GET /api/members/`。ひとりで使うで登録した人のトークンで `GET /api/user/subjects/available/`（共有の組織に科目 1 つ・別の組織に科目 1 つ） | 管理者: 科目・問題の一覧が 0 件（別の組織のものが出ない）・別の組織の科目の詳細は 404・メンバーの一覧は本人だけ。ひとり: 共有の組織の科目だけが出る。ひとりで使う人のトークンで `GET /api/members/` は 403（メンバー管理は管理者だけ）、`GET /api/admin/users/` は 403（運営だけ）で、ほかのメンバーのユーザーIDが本文に出ない |
| TC-15 | ログ: `caplog` で、options と complete（組織で使う・ひとりで使う）を通す | ログの文に `admin@example.com`・`solo@example.com`・`new_admin`・`solo_learner` が出ない。`signup completed` の行がある |
| TC-16 | 正常（組織で使う・ひとりで使う）: options → `SoftAuthenticator` の応答で complete | 200・本文の鍵 `access`・`refresh`・`user`、`user.user_id` が入力の値。組織で使う: 新しい組織 1 つ（`name == "サンプル学習塾"`・`type == "school"`・`is_individual is False`・`slug` が `o-` と 12 桁の 16 進で、既存のどの組織とも違う）、利用者の `email == "admin@example.com"`・`has_usable_password() is False`・`UserSettings` と `StudyStreak` がある・パスキー 1 つ。その後 `POST /api/auth/passkeys/login/options/` → 同じ `SoftAuthenticator` でログインできる。ひとりで使う: 組織の数が増えない・利用者の組織が共有の「個人用」組織。認証なしの 3 本は、`Authorization: Bearer <壊れた値>` を付けても 401 にならない |

## pytest（`backend/accounts/tests/test_I666_shared_personal_admin_command.py`）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-17 | `call_command('create_shared_personal_admin', 'content_admin', 'content@example.com', stdout=out)` | 共有の「個人用」組織に `role='admin'`・`has_usable_password() is False` の利用者ができ、`out` に `/passkey-setup#token=` を含む URL が出る。同じユーザーIDでもう一度・使われているメールアドレス・共有の組織が無い（行を消した状態）は `CommandError` |

## Vitest（`frontend/src/pages/__tests__/Signup.test.tsx`・`Login.test.tsx`）
（service と AuthContext と `@simplewebauthn/browser` を `vi.mock` で差し替える。今の `PasskeySetup.test.tsx` と同じ形）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-18 | ログイン画面 | 「使い始める」のリンクの `href` が `/signup`。「アカウントをお持ちでない方はこちら」が無い |
| TC-19 | `/signup` を開く → 「組織で使う」を押す。戻って「ひとりで使う」を押す | 段 1 に「組織で使う」「ひとりで使う」のボタンと添え書き。組織で使う: 欄「組織名」「学校」「企業」「カテゴリー」「ユーザーID」「メールアドレス」がある。「選び直す」で段 1 に戻る。ひとりで使う: 「ユーザーID」「メールアドレス」だけで、「組織名」が無い |
| TC-20 | 画面の検証: 組織で使うで何も入れずに「パスキーを登録して始める」 | 「組織名を入力してください」「組織の種類を選んでください」「カテゴリーを選んでください」とユーザーID・メールアドレスの必須の文が出て、`signupService.options` を呼ばない |
| TC-21 | サーバーの誤り: `options` が 400・`details: {user_id: ["このユーザーIDは使えません"]}` を返す。別の場合で `complete` が 400（`VERIFY_FAILED`）を返す | 前者: 「ユーザーID」の欄の下に「このユーザーIDは使えません」。後者: `role="alert"` に「パスキーを確かめられませんでした。もう一度お試しください」。どちらも画面を移らない |
| TC-22 | 成功: 正しく入れて送る | `options` に `{kind: 'organization', organization_name, organization_type: 'school', category_id, user_id, email}` を送り、`createPasskeyCredential` の結果で `completeSignup({challengeId, credential})` を呼び、`/dashboard` へ `replace` で移る。送信中はボタンが押せない |
| TC-23 | 非対応のブラウザ（`browserSupportsWebAuthn` が `false`）・カテゴリーの読み込み中・失敗・0 件 | 非対応: 送るボタンが押せず `PASSKEY_UNSUPPORTED` の文。読み込み中: 進み具合の表示。失敗: 「カテゴリーを読み込めませんでした」と［再読み込み］（押すと取り直す）。0 件: 「選べるカテゴリーがありません」で送るボタンが押せない |
| TC-23d | `api.refresh.test.ts`: `/signup` を開いている間に 401・延長も 401 | ログイン画面へ移す関数が呼ばれない（`/login`・`/passkey-setup` と同じ。implement で足した・計画変更記録） |

## E2E（`e2e/tests/signup.spec.ts`・CI の e2e が流す）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-24 | 組織で使う: ログインしていない文脈で `/login` →「使い始める」→「組織で使う」→ 入力（ユーザーIDは毎回違う値）→ 仮想の認証器で「パスキーを登録して始める」 | `/dashboard` に移り、「まず科目と問題を作りましょう」の案内が出る。ログアウトしてから、パスキーでログインできる |
| TC-25 | ひとりで使う: `/signup` →「ひとりで使う」→ 入力 → 登録 | `/dashboard` に「学ぶ科目を選ぶ」の案内。設定の「学ぶ科目」に「E2E ひとり用の科目」が出て、選んで保存し、`/quiz?subject=<その id>` で問題文が出る |

## 決定論ゲート（自動実走）
（作らない。守る決まりは上の pytest・Vitest・E2E が CI で毎回確かめる。`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）

## 実行記録
- 2026-12-08 10:16 test-gate: `bash scripts/claude/gate-check.sh I666` → exit 0（GATE_CHECK: OK）。pytest・Vitest・E2E は CI（PR #715・5fd1f155）で合格（手元では流し直さない）。test-gate で流す重いゲートは無い
- 2026-12-08 10:21 test-gate: `bash scripts/claude/check-frontend-evidence.sh I666` → exit 0・`bash scripts/claude/check-manual-test-executor.sh I666` → exit 0

## 再発防止記録

### 2026-12-08 fix-loop: CI の E2E（I539 の会員登録）の失敗
- なぜ失敗したか: ログイン画面の新規登録の入口を「アカウントをお持ちでない方はこちら」（`/register`）から「使い始める」（`/signup`）に変えたが、既存の E2E（`e2e/tests/auth.spec.ts`「招待なしの会員登録（I539）」）がその古い文を押していた。implement で古い文の参照を `frontend/src` だけで探し、`e2e/` を見落とした
- 何を変えたか: I539 の E2E の入口を `page.goto('/register')` にした（`/register` は撤去〔#668〕まで残る画面。ログイン画面の入口は TC-18・TC-24 が確かめる）
- セキュリティ上の考慮点: 該当なし（テストの入口だけ）
- 次回どう防ぐか: 画面の文・道筋を変えるときは、`frontend/src` に加えて `e2e/` も古い文で `grep` する
- 確かめた結果: 手元の e2e コンテナで `tests/auth.spec.ts` と `tests/signup.spec.ts` の 8 件が合格（`--retries=0`）。全体は push の後に CI が流す

### 2026-12-08 fix-loop（2 回目）: CI の Backend Tests の 2 件の失敗
- なぜ失敗したか: 設定・経路を足したら守りの一覧にも 1 行足す決まりのテスト（`core/tests/test_I127_throttling.py` のスロットルの確定値・`core/tests/test_I446_cross_api_tenant_isolation.py` の全経路の表）を更新していなかった。implement で手元に流したのは新しいテストと関係するテスト（I619・I620・ログ）だけで、この 2 つの一覧を見落とした
- 何を変えたか: I127 の確定値に `signup_options: 20/min`・`signup: 10/min` を足した。I446 の OUT_OF_SCOPE に /signup の 3 本を、理由（ログイン前の入口・番号を受け取らない）と境界を確かめるテスト（test_I666_signup.py の TC-08・TC-14）つきで足した
- セキュリティ上の考慮点: OUT_OF_SCOPE は「組織の境界の横断の確かめにかけない」ことを意味するので、境界を別のテストで確かめていることを理由に書いた（I620 の登録用リンクと同じ扱い）
- 次回どう防ぐか: 新しい経路・スロットルの scope を足すときは、I446 の表・I127 の確定値・I493 の CONTRACT_PATHS の 3 つの一覧を合わせて直す
- 確かめた結果: 手元で `core/tests/test_I127_throttling.py`・`test_I446_cross_api_tenant_isolation.py`・`test_I493_openapi_contract.py` の 126 件が合格。backend の全テストも手元で 1015 件合格


### 2026-12-08 fix-loop（3 回目）: コードレビューの止める指摘 F1〜F3
- なぜ失敗したか: F1 は確かめを減らした理由を計画変更記録に書いていなかった。F2 は 0027 の「ある」の判定が有効かどうかを見ていなかった。F3 は options で確かめたカテゴリーを complete で引き直していなかった（ユーザー ID・メール・共有組織は引き直していたのに、カテゴリーだけ漏れた）
- 何を変えたか: F1 は計画変更記録に理由を書いた。F2 は 0027 で無効の共有組織を有効に戻す（TC-02b）。F3 は complete でカテゴリーを `select_for_update()` で引き直し、無ければ 400（TC-07b）
- セキュリティ上の考慮点: F3 で、運営が止めたカテゴリーに組織を作れない・削除と重なっても 500 にならない
- 次回どう防ぐか: 入力を先に確かめて後で使う 2 段の処理では、後の段で外の状態に依る値（行の存在・有効かどうか）をすべて引き直す。確かめを減らす変更は、テスト文書だけでなく計画変更記録にも書く
- 確かめた結果: TC-02b・TC-07b は直す前に 3 件とも落ち（Red）、直した後に test_I666_signup.py と管理コマンドのテストの 36 件が合格
