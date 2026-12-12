# I737 計画書: 公式の組織を止められないようにする・I734 のレビューの残り

## 基本情報
- **計画書ID**: plan_I737
- **関連イシュー**: #737
- **Draft PR**: #763
- **作成根拠資料**: docs/issues/open/I737.md（起点イシュー・GitHub #737 の本文の写し）
- **実装後評価**: docs/reviews/open/I737_review.md
- **作成日**: 2026-12-12

## 1. 背景/目的
- I734 で、ひとりで使う人は全員「公式」の組織の一般のメンバーになった。そのため、公式の組織を 1 回無効にするだけで、全員のパスキーが消える（F2）。公式の組織は止められないようにして（常に有効）、これを起こらなくする。あわせて I734 のレビューの残り（F4〜F7）と、マージ前の見直しで足した F8（同じ組織のほかの人の記録が見えないことを機械で守る）・F9（見るだけの一覧の見出し）を片付ける。F3 は F2 で起きなくなる。R6 はコードを変えない（I734 の受け入れのまま）。F10（一覧の検索）は #761 に分けた

### 調査結果
**原因の概要**: 組織を無効にするとその組織の全員のパスキーを消す仕組みは、組織ごとに少人数の前提で I619 に入った。I734 で全員が公式の組織に入ったので、公式の組織を無効にする 1 回の操作が全員に及ぶ。公式の組織を無効にしてよいかの決まりが無かった。

**詳細**:
1. F2: `backend/accounts/signals.py:20` の `delete_passkeys_when_organization_deactivated` が、組織の `post_save` で `is_active=False` なら `delete_passkeys_of_inactive_organization`（`backend/accounts/passkeys.py:356`）を呼び、その組織の全員のパスキーを消す。I619 の AC8（組織を無効にするとその組織の利用者のパスキーがすべて消える）のための仕組みで、I619 の計画では「組織の無効化の画面・API は無く、shell・DB だけ」が前提（`docs/plans/closed/plan_I619.md` の調査 2）
2. 組織を無効にできる入口: Django の管理画面には組織が登録されていない（`backend/accounts/admin.py` は User などだけ）。組織の情報の API（I678）は `is_active` を書かない（`backend/accounts/tests/test_I678_organization_settings.py:107` で確かめ済み）。残る入口は `save()`（shell）・`QuerySet.update()`・DB の直接の書き換え。どれも DB の CHECK 制約で止められる
3. 公式の組織は `create_official_organization`（`backend/accounts/services.py:55`）が `is_active=True` で作る。開発の DB の公式の組織（id 48・slug `official`）は `is_active=True`（2026-12-12 に `manage.py shell` で確かめた）。制約を足すマイグレーションは、この DB では流れる
4. 公式の組織を無効にする前提のテストは 1 本だけ: `backend/accounts/tests/test_I734_official_members.py:217` の `test_tc06_individual_signup_without_official` の引数 `{"is_active": False}`。制約を足すとこの引数は作れなくなるので消す（`{"is_official": False}`〔公式の組織が無い〕の引数は残す）。ほかのテストの `is_active=False` の組織は公式でない（`test_I636_member_access.py:25`・`test_I678_getting_started.py:103`・`test_I678_organization_settings.py:35`・`test_I620_registration_links.py:408`・`test_I619_passkeys.py:589/627/703` を読んだ）
5. F3: `learning_org_id`（`backend/problems/querysets.py:13`）は組織の有効を見ず、`_official_organization_or_error`（`backend/accounts/signup.py:45`）は `is_active=True` で探す。F2 で公式の組織が無効にならなくなれば、2 つの食い違いは起きない。どちらも変えない
6. F4: `frontend/src/components/members/MemberListReadOnly.tsx:26` が `member.email ?? '—'` で、空文字が「—」にならない
7. F5: `backend/accounts/management/commands/seed_e2e.py:121` の `_seed_verification_accounts` は `e2e_solo` を公式の組織に作り直すが、I734 より前の seed が作った `e2e-org-solo` の組織（`e2e_solo` が抜けると空になる）を消さない。開発の DB には今は無い（2026-12-12 に確かめた）
8. F6: `backend/accounts/legacy_cleanup.py:49` の `_legacy_members`（T3）は `is_superuser=False` だけで、`is_staff=True`・`is_superuser=False`・`role='user'`・メールありの運営のアカウントを、以前の招待リンクのメンバーとして数えて消す
9. F7: `backend/accounts/tests/test_I668_legacy_cleanup.py:158` の `test_tc20_solo_org_exclusion_needs_personal_type_and_prefix` は、I734 のテスト文書（`docs/tests/closed/I734_auto_test.md:75`）では TC-20b と書かれている
10. F8: 記録の API の境界は `backend/core/tests/test_I446_cross_api_tenant_isolation.py`（I446）がすでに確かめている。アプリの全部の経路を表（`ROUTE_TABLE`・`OUT_OF_SCOPE`）に載せ、表に無い経路があると落ちる（`test_route_table_matches_urlconf`）。番号を受け取る記録の経路には「同じ組織の別の利用者（`a2_i446`）」の番号でも 404 を当てている（`same_org=True`）。一覧・集計（`ListCheck`）は、応答に他人の番号（446xxxx）が出ないかを見る。足りないのは 2 つ:
    - (a) 集計（ダッシュボードの概要・分析、間隔反復の統計など）は番号を返さず数字を返すので、同じ組織の別の人の回答を数えても今の確かめでは見つからない。同じ組織の別の人の記録には回答（`QuizAnswer`）も無い
    - (b) 失敗の注入（`SCOPE_REMOVED`）に「絞り込みを組織だけにする」形が無い（今は「組織の絞り込みを外す」「本人の絞り込みを外す」「全部断る」）
    - ダッシュボードの集計は `dashboard.selectors._answers` が `user_answers(user)`（`dashboard/selectors.py:34`）を呼ぶ。ここを組織だけの絞り込みに差し替えると (a) の失敗を注入できる。クイズの回の詳細は `problems.views.QuizSessionViewSet`（`problems/views.py:691`）
11. F9: メニューは `frontend/src/components/Layout.tsx:87-89` で `can_view_members` なら「メンバー管理」。見るだけの一覧の見出しは `MemberListReadOnly.tsx:33` で「メンバー管理」。今のテストは `frontend/src/components/__tests__/Layout.members.test.tsx`（I734 TC-23）・`frontend/src/pages/__tests__/MemberManagement.test.tsx`（I734 TC-22・見出し「メンバー管理」を期待）
12. 規約の照合: CHECK 制約は `Meta.constraints` に `condition=` で書く（Django 規約 §4・`rules/ultimate_django_coding_standards.md:72`）。`save()` の上書きに業務の処理を書かない（§4・同 80 行）。シグナルに業務の処理を足さない（§7・同 146 行）。テストは Vitest＋Testing Library の `getByRole`（React 規約 §14）。新しい依存は足さない（`backend/requirements.txt`・`frontend/package.json` は変えない）

## 2. 受け入れ条件
- [ ] AC1（F2）: 公式の組織は、`save()`・`QuerySet.update()`・作るとき（`is_active=False` で作る）のどれでも無効にできず、DB の制約の誤り（`IntegrityError`）で断られる。断られた後も公式の組織は有効のままで、メンバーのパスキーは 1 つも消えていない。モデルの検証（`full_clean()`）では決まった文「公式の組織は無効にできません」の `ValidationError` になる
- [ ] AC2（F2）: ふつうの組織を無効にしたときは、今までどおりその組織の人のパスキーがすべて消える（I619 の `test_tc09_deactivation_deletes_passkeys` が変えずに通る）
- [ ] AC3（F3）: `learning_org_id`・`/signup` の公式の組織の探し方は変えない。無効な公式の組織は AC1 で作れないので、読み取りと新規登録の扱いの食い違いは起きない
- [ ] AC4（F4）: 公式の組織の管理者の見るだけの一覧で、メールアドレスが空文字の人も null の人も「—」と出る
- [ ] AC5（F5）: `seed_e2e` を流すと、中身の無い古い `e2e-org-solo`（所属する利用者も科目も無い）は消える。中身のある `e2e-org-solo` は消さない
- [ ] AC6（F6）: 片付けのコマンド（`cleanup_legacy_register_data`）の T3 は、運営（`is_staff=True`）のアカウントを数えず、`--execute` でも消さない
- [ ] AC7（F7）: I668 の片付けのテストの名前が、I734 のテスト文書の番号（TC-20b）とそろっている
- [ ] AC8（F8）: 同じ組織の別の利用者の記録（クイズの回・回答・カード・復習）は、一覧・集計のどの経路の応答も変えない（その記録を消す前と後で応答が同じ）。記録の経路の絞り込みを「組織だけ」に変えると、確かめが落ちる（ダッシュボードの集計・クイズの回の詳細の 2 つで失敗を注入する）
- [ ] AC9（F9）: 一覧を見るだけの管理者（`can_view_members` が真・`can_manage_members` が偽）には、左のメニューと見出しが「メンバー一覧」と出て、見出しの下に「このページは見るだけです。メンバーの学習の記録は表示されません。」と出る。管理できる管理者には今までどおり「メンバー管理」と出て、その説明の文は出ない。URL（`/members`）は変えない
- [ ] AC10（R6）: R6 はコードを変えず、I734 の計画 R6 の受け入れのまま（この計画の 8 の R6）
- [ ] AC11（F10）: 一覧の検索は #761 に分けた（済み・#737 のコメント）

## 3. 影響範囲
- Backend: `accounts`（組織のモデルの制約・マイグレーション・seed_e2e・片付けの T3）・テスト（`accounts`・`core` の I446）
- Frontend: メンバーの見るだけの一覧（`MemberListReadOnly.tsx`）・左のメニュー（`Layout.tsx`）とそのテスト
- DB: `organizations` 表に CHECK 制約を 1 つ足す（データは変えない）
- Config/Infra: なし（依存・Dockerfile・docker-compose は変えない）
- API: 変えない（シリアライザー・URL・権限は変えない。`backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` は変わらない）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 公式の組織の「常に有効」を DB の制約で守る（どの入口からでも止まる・あとから入口が増えても止まる）。パスキーを消すシグナルはふつうの組織のために残し、変えない
- F8 は新しいテストのファイルを作らず、すでに全経路を表で持つ I446 のテストを広げる（入れ忘れの検出〔表と URL の突き合わせ〕もそのまま効く）
- 画面は見るだけのときだけ文言を変え、管理の画面は変えない

### 4.1 公式の組織は常に有効（F2・F3）
**達成すること**: `is_official=True` の行は `is_active=True` でなければ DB が断る。

- `backend/accounts/models.py` の `Organization.Meta.constraints` に足す:
  ```python
  # 公式の組織は止めない（常に有効）。止めるとメンバー全員のパスキーが消え、ひとりで使う人全員が使えなくなる（I737 F2）
  models.CheckConstraint(
      condition=models.Q(is_official=False) | models.Q(is_active=True),
      name='official_organization_always_active',
      violation_error_message='公式の組織は無効にできません',
  ),
  ```
- `backend/accounts/migrations/0032_official_organization_always_active.py`（`makemigrations accounts` で作る `AddConstraint` だけ。データは変えない）
- `backend/accounts/signals.py`・`backend/accounts/passkeys.py`・`backend/problems/querysets.py`・`backend/accounts/signup.py` は変えない
- `backend/accounts/tests/test_I734_official_members.py:217` の `test_tc06_individual_signup_without_official` の引数から `{"is_active": False}` を消す（制約で作れない形。公式の組織が無いときの `{"is_official": False}` は残す）

### 4.2 空のメールアドレスも「—」（F4）
- `frontend/src/components/members/MemberListReadOnly.tsx`: `{member.email ?? '—'}` を `{member.email || '—'}` にする（null・undefined・空文字を「—」に。メールアドレスに空文字以外の偽の値は来ない）

### 4.3 見るだけの一覧の見出しと説明（F9）
- `frontend/src/components/members/MemberListReadOnly.tsx`: 見出し（`h1`）を「メンバー一覧」にし、見出しのすぐ下に `Typography`（`variant="body2"`・`color="text.secondary"`・下に余白）で「このページは見るだけです。メンバーの学習の記録は表示されません。」を出す。並びは 見出し → 説明 → 表（今の表の部品 `MemberListBody` はそのまま）
- `frontend/src/components/Layout.tsx`: メニューの項目の文言を、`user?.can_manage_members` が真なら「メンバー管理」、偽（`can_view_members` だけが真）なら「メンバー一覧」にする。アイコン・道筋（`MEMBER_MANAGEMENT_PATH`）・並び（科目管理の後）は変えない。説明のコメント（85〜86 行）を合わせて直す
- `frontend/src/pages/MemberManagement.tsx` は変えない（管理できる管理者の見出しは「メンバー管理」のまま）

### 4.4 seed_e2e の古い e2e-org-solo（F5）
- `backend/accounts/management/commands/seed_e2e.py` の `_seed_verification_accounts` の最後に、`slug='e2e-org-solo'` の組織のうち、所属する利用者も科目も無いものを消す処理を足す（`Organization.objects.filter(slug=LEGACY_E2E_SOLO_ORG_SLUG, users__isnull=True, subjects__isnull=True).delete()`。逆の関係の名前は `User.organization` の `related_name='users'`・`Subject.organization` の `related_name='subjects'`。定数 `LEGACY_E2E_SOLO_ORG_SLUG = 'e2e-org-solo'` をファイルの先頭の定数の並びに置く）。中身のある組織は消さず、そのまま残す（消す範囲は seed が作った名前の空の組織だけ）

### 4.5 片付けの T3 から運営を外す（F6）
- `backend/accounts/legacy_cleanup.py` の `_legacy_members` の `filter` に `is_staff=False` を足す（`role='user', is_staff=False, is_superuser=False, organization__is_official=False`）。説明の文に「運営（is_staff・is_superuser）は数えない」を足す

### 4.6 テストの名前（F7）
- `backend/accounts/tests/test_I668_legacy_cleanup.py:157-158`: 見出しのコメントを「TC-20b（I734 fix-loop F1）」に、関数名を `test_tc20b_solo_org_exclusion_needs_personal_type_and_prefix` にする（中身は変えない）

### 4.7 同じ組織のほかの人の記録が集計にも出ないこと（F8）
`backend/core/tests/test_I446_cross_api_tenant_isolation.py` を広げる（冒頭の説明の文にも 1 行足す）:
- `world` の同じ組織の別の利用者（`a2_i446`）の記録に、回答を 1 つ足す（`QuizAnswer(session=同じ組織の別の人の回, problem=problem_a, is_correct=True)`）。ほかの人の回答が集計に入ると数字が変わるようにするため
- 新しいテスト `test_list_unchanged_without_other_users_records`（`ListCheck` の経路のうち GET のものを全部、`_params(ListCheck)` で回す）: 呼ぶ → キャッシュを空にする → ほかの利用者（`a2_i446`・`b_i446`）の記録（`QuizAnswer`・`QuizSession`・`SpacedRepetitionReview`・`SpacedRepetitionCard`）を消す → キャッシュを空にする → もう一度呼ぶ。2 回の応答の本文（`_masked`）が同じなら合格。2 回とも `django.utils.timezone.now` を同じ時刻に差し替えて呼ぶ（応答の中の「今」の時刻で揺れないため）。アプリのコードは `from django.utils import timezone` の形で `timezone.now()` を呼び、`from django.utils.timezone import now` の形は無い（2026-12-12 に `backend/dashboard`・`studylogs`・`problems`・`accounts` を grep で確かめた）ので、モジュールの属性の差し替えで全部に効く。`datetime.now()`・`date.today()` を使う所（`studylogs/spaced_repetition.py:57/105`・`studylogs/services.py:327/356/425`。参考: この書き方の直しは既存の #481 の範囲で、この計画では直さない・後に回す項目でもない）は差し替えが効かないが、日付だけか 1 回の呼び出しの中の値で、2 回の呼び出しの間に日付をまたがなければ揺れない。それでも揺れたら R3 のとおり扱う。
  POST の `ListCheck`（`update_analytics`）は書き込みがあるので外す（理由をテストの中のコメントに書く）
- 失敗の注入（`SCOPE_REMOVED` と同じ考え方。確かめ方が false-green でないことを CI で毎回確かめる）:
  - `test_checks_fail_when_scope_is_org_only`（新しい・2 つの場合）:
    - (i) `dashboard.selectors.user_answers` を「組織だけで絞る」もの（`QuizAnswer.objects.filter(problem__subject__organization_id=user.organization_id)`）に差し替えると、`GET api/dashboard/overview/` の上のテストの判定が落ちる
    - (ii) `problems.views.QuizSessionViewSet.get_queryset` を「組織だけで絞る」もの（`QuizSession.objects.filter(subject__organization_id=self.request.user.organization_id)`）に差し替えると、`GET api/quiz/<pk>/` の `IdCheck`（同じ組織の別の利用者）が落ちる
  - どちらも `pytest.raises(AssertionError)` で落ちることを確かめる（今の `test_checks_fail_when_scope_removed` と同じ形）
- 上のテストの判定は関数（`_run_unchanged_check(world, key, check)`）にして、失敗の注入から同じ関数を呼ぶ

## 5. 実装手順（ステップ）
1. F2: TC-01 を先に書き、制約が無い今は落ちることを確かめる → 制約とマイグレーション（4.1）→ TC-01・TC-02・TC-03 が通る（→ TC-01〜TC-03）
2. F8: I446 のテストを広げる（4.7）→ TC-07〜TC-09。ステップ 1 と並行してよい（ファイルが別）。全部の GET の一覧・集計で 2 回の応答が揺れないか（時刻を固定しても揺れる経路が無いか）が不確かなので、早めに流す（未知リスク先行）。揺れる経路が見つかったら、計画変更記録に書いて、その経路だけ理由つきで外す
3. F5・F6・F7（4.4〜4.6）→ TC-04〜TC-06。先に TC-04・TC-05 を書いて落ちることを確かめる
4. F4・F9（4.2・4.3）→ TC-10・TC-11。先にテストを直して落ちることを確かめる
5. マイグレーションを開発の DB に流し、画面を確かめる（→ 手動 1〜4）。ステップ 1・4 の後

## 6. テスト計画
### 自動
- テストのレベル: DB の制約・seed・片付け・API の境界は pytest（結合・本物の DB）。画面の文言と出し分けは Vitest＋Testing Library（部品）。E2E は足さない（流れは変えない）
- 再発防止のテスト: F2（TC-01）・F5（TC-04）・F6（TC-05）・F4（TC-10）は、直す前のコードで落ちることを先に確かめる
- 境界のテスト: F8（TC-07〜TC-09）が、同じ組織の別の利用者・他組織の記録の見え方を、全部の一覧・集計の経路で確かめる
- 細かい中身は `docs/tests/open/I737_auto_test.md`
### 手動
- `docs/tests/open/I737_manual_test.md`（Claude が Playwright MCP と `manage.py` で確かめる。人の分は無い）

## 7. ロールバック
- PR を戻す（revert）。DB は `python manage.py migrate accounts 0031` で制約を外す（`AddConstraint` の逆は `RemoveConstraint` で、データは変わらない）。控えは `/plan-issue` で取った `backup_I737_before_*.sql`

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: ほかのワークツリーの DB に、無効にされた公式の組織があると、0032 のマイグレーションが失敗して backend が起動しない | 失敗はトランザクションの中で戻り、データは変わらない。直し方（その組織を `is_active=True` に戻すか、作り直す）は誤りの文で分かる。開発の DB だけの話で、本番は無い（記憶: 本番の環境はまだ無い）。この DB（app-1）は有効で流れることを確かめた。データを失わない | 受け入れ |
| R2: 運営が公式の組織を一時止めたい場面（障害・メンテナンス）で止められない | 止めたいのはサービス全体の止め方の話で、組織の無効化で代わりにしない（全員のパスキーが消えるため）。組織の止める／戻すの仕組みは #675 で決める。設計確認メモ（2026-12-12 ユーザー判断「全部推奨で」）で、公式は常に有効と決めた | 受け入れ |
| R3: 集計の 2 回の呼び出しが、時刻以外（並び・乱数）で揺れて、F8 のテストが不安定になる | ステップ 2 で早めに全経路を流す。揺れる経路が見つかったら、計画変更記録に書いてその経路だけ理由つきで外す（外すと境界の確かめが減るので、外す経路はレビューで見る） | 回避 |
| R4: 制約を足すと、公式の組織を無効にする前提の既存のテストが落ちる | 調べて 1 本（`test_tc06_individual_signup_without_official` の引数）だけと分かった。4.1 で直す。ほかは CI で見る | 回避 |
| R6: 公式の組織が無い DB で、0030 で公式へ移らなかったひとりで使う人が、本人ひとりの組織に残る | I734 の計画 R6 の受け入れのまま（移すコマンドは作らない・必要なら作り直してもらう。開発の DB だけ）。根拠: 設計確認メモ（2026-12-12 ユーザー判断「全部推奨で」・docs/issues/open/I737.md）と、I734 の設計確認メモ（2026-12-09「推奨で」）。片付けのコマンドが消さないことは I734 の fix-loop で済み（TC-20b） | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 公式の組織は止められないようにする（常に有効）。DB の決まり（`is_official=True` なら `is_active=True`）で、管理画面・shell・`update()` のどの入口からも止められなくする。パスキーを消すシグナルはふつうの組織のために残す（F2）
- F3 は `querysets.py`・`signup.py` を変えずに F2 で解消する
- R6 はコードを変えない（I734 の受け入れのまま）
- F9 はこのイシューで行う。文言は GitHub のコメントのまま（見るだけのとき、メニューと見出しを「メンバー一覧」、見出しの下に「このページは見るだけです。メンバーの学習の記録は表示されません。」。管理できる組織の画面は今のまま。URL は変えない）
- F10 は #761 に分けた。F8 は F2 と一緒に先に行う
- F4〜F7 の方針はイシューの解決方針のまま

Claude が決めた（技術的な選択と理由）:
- 守り方は DB の CHECK 制約（`condition=`）。`save()` の上書きやシグナルでの拒否より、`update()`・DB の直接の書き換えでも止まり、あとから入口（管理画面など）が増えても止まるため（Django 規約 §4）。`violation_error_message` で、モデルの検証（あとで管理画面に登録したときのフォーム）でも決まった文が出る
- 「管理画面」は今は組織を登録していない（調査 2）ので、管理画面への登録や画面の作りは足さない
- F3 で `signup.py` の `is_active=True` の条件は消さない（無害で、制約が外れたときの二重の守りになる）。`can_view_members` の `is_active` の条件も同じ理由で残す
- F8 は新しいファイルを作らず I446 を広げる（全経路の表と、表の入れ忘れの検出がすでにあるため。2 つの表を持つと入れ忘れの検出が二重になる）。比べ方は「ほかの人の記録を消す前と後で応答が同じ」。集計の数字は番号の形でないので、今の「番号が出ないか」では見つからないため
- 時刻の固定は `django.utils.timezone.now` の差し替え（新しい依存〔freezegun など〕を足さない。テストのためだけの差し替えだが、本番の設計を変えて「今」を引数で渡す形にすると、全部の集計の関数の呼び出しを変えることになり、範囲を大きく超える）
- F4 は `||` にする（`??` では空文字が残る。メールアドレスの型は `string | null` で、空文字のほかの偽の値は来ない）
- F5 は「利用者も科目も無い」組織だけを消す（seed が作った名前でも、人やデータが入っていれば消さない。データを壊さない）
- F9 のメニューの判定は `can_manage_members` で分ける（見るだけかの判定は `MemberManagement.tsx` と同じ。裏側の判定と同じ値を使う）
- 説明の文は `Typography variant="body2" color="text.secondary"`（見出しの下の補足。色はテーマの値・React 規約 §9）
- 一覧 docs/reviews/backlog/I224.md F9: 残す — ハーネスの項目で、この計画の変更点に当たらない
- 一覧 docs/reviews/backlog/I223.md B1〜B4: 残す — ハーネス（bot の後片付け）の項目で、この計画の変更点に当たらない

セキュリティ・BP:
- 入力の検証: 新しい入力は無い（API・フォームは変えない）
- 認証・認可: 権限のクラス・判定は変えない（`IsOrgMemberViewer` などそのまま）。F9 の出し分けは見た目だけで、API の権限は裏側のまま
- 機密データ: パスキーを消す範囲を狭める変更（公式の組織では消えなくなる）。消える場面（ふつうの組織・本人の無効化）は変えない。F6 は消す対象を狭める変更。ログに個人情報を足さない
- OWASP: XSS は React の既定の文字の扱い（`dangerouslySetInnerHTML` を使わない）。SQL は ORM だけ
- 依存: 足さない・上げない（pip-audit・npm audit の結果は変わらない）。スキャンの基準: bandit は MEDIUM 以上を直す（LOW は `# nosec` で理由つき）、npm audit は high/critical を直す
- 組織の境界: 変えない。F8 で境界の確かめを強める

P3/P5/P8: 外部 API・非同期・バッチ・新しいインフラは無い（11・12 は無し）。DB の変更はあるので 10 を書く。
P6: 画面の変更は文言と説明の 1 行だけで、読み込み・失敗・空の出し分けは今の `MemberListBody` のまま（13 に書く）。削除などの壊す操作は足さない。
P9: 個人情報・未成年データの扱いは変えない（15 は無し。F8 は同じ組織の別の人の記録が見えないことを確かめる側）。

Danger Ops（有無）:
- 無。DB の変更は CHECK 制約の追加だけで、データを消さない・書き換えない（失敗してもトランザクションで戻る）。F6 は消す対象を狭める変更。マイグレーションの実行は開発の DB のデータの操作で、承認なしで流す（I725）。控えは `/plan-issue` で取った（`backup_I737_before_20261212_144641.sql`・close で消す）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| メンバー一覧の検索（F10） | #761 | 幹を先に（I708）。人数が増えてから効く使い勝手の細部。grill-me で分けると決めた |
| サービス全体を一時止める仕組み（公式の組織を止める代わり） | #675 | 幹を先に（I708）。組織の止める／戻すの仕組みと合わせて決める（R2） |

## 10. データ整合性設計
- DB 制約: `organizations` に CHECK（`NOT is_official OR is_active`）を足す。今の一意の制約（公式の組織は 1 つ）と合わせ、「公式の組織は 1 つで、いつも有効」を DB が守る
- トランザクション: マイグレーションは Django の既定（PostgreSQL では 1 つのトランザクション）。制約に反する行があれば失敗して戻る（データは変わらない・R1）
- 同時更新: 制約は DB が行ごとに確かめるので、同時に無効にしようとしても通らない
- 戻せるか: 戻すマイグレーション（`RemoveConstraint`）は自動で付く。後方互換: 今のコードは公式の組織を無効にしないので、制約を足しても動きは変わらない
- seed の片付け（F5）は空の組織だけを消す（中身のある組織・ほかの組織を消さない）。片付けのコマンド（F6）は消す範囲を狭めるだけ

## 13. 性能・UX設計
- 読み込み中・失敗（再読み込み）・0 件（「メンバーはまだいません」）の表示は今の `MemberListBody` のまま変えない
- 見出し → 説明 → 表 の順。説明はただの文（操作は無い）。見出しは `h1` のまま（見出しの順番を変えない・React 規約 §13）
- 削除などの壊す操作は足さない。性能に関わる変更は無い（F8 はテストだけ）

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | 公式の組織を無効にするどの入口（`save()`・`update()`・無効のまま作る・無効の組織を公式に変える）でも DB の新しい制約（`official_organization_always_active` の名前で見分ける）が断り、パスキーが残る。TC-01（save・update・パスキーの数）と TC-01c（作るとき・公式に変えるとき。公式の組織が無い状態で一意の制約に当たらない）が確かめているか |
| V2 | 2 | 読んで可 | F8 の比べ方が false-green でない: 組織だけの絞り込みに差し替えると落ちる（TC-09 の 2 つの注入）。比べる前後でキャッシュを空にしているか（キャッシュで同じ応答が返って見かけだけ通らないか） |
| V3 | 3 | 読んで可 | ふつうの組織を無効にしたときのパスキーの削除（I619 AC8）が変わっていない（シグナル・`passkeys.py` を変えていない・TC-02） |

## 計画変更記録
- 2026-12-12 implement: 計画書の記載: [手動テストの前提「`e2e_staff` で `/admin/users` から登録用リンクを出す」・4.7「`QuizAnswer`・`QuizSession`・`SpacedRepetitionReview`・`SpacedRepetitionCard` を消す」・4.1「`{"is_active": False}` の引数を消す」] → 採った方法: [登録用リンクは今ある管理コマンド `issue_registration_link e2e_official_admin` で出した（画面で確かめるのは公式の管理者の一覧で、運営の画面ではないため）。ほかの人の記録は `QuizSession`（回答は CASCADE で一緒に消える）・`SpacedRepetitionReview`・`SpacedRepetitionCard` の 3 つを消し、件数は `delete()` の戻り値で数えた。引数が 1 つになった `test_tc06_individual_signup_without_official` は parametrize を外して `update(is_official=False)` を直接書いた。パスキーは `test_I619_passkeys.dummy_passkey` を使った] — 理由: `/simplify` の指摘（重複・余分な件数のクエリ）と、確かめる対象に要らない手順を省くため。確かめる中身（消す記録の範囲・確かめる形）は変えない。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-12 plan-review（2 回目）: 計画書の記載: [4.7 の #481 の書き方・句点の抜け] → 採った方法: [#481 は参考と書き直し、文を 2 つに分けた。TC-01c の先頭で公式の組織が 0 件であることを確かめると書いた] — 理由: 計画レビューの Warning 2 件・Info 1 件への対応。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-12 plan-review: 計画書の記載: [TC-01 の (c)「公式の組織を消した後に作り直す」] → 採った方法: [(c) を公式の組織が無い別のテスト TC-01c に分け、無効のまま作る・無効の組織を公式に変える 2 つにした。(a)〜(c) で制約の名前 `official_organization_always_active` を確かめる。4.7 に時刻の差し替え先の根拠（import の形）を足した。手動テストの公式の管理者を `e2e_official_admin` と書いた] — 理由: 計画レビューの Blocker（消すとメンバーとパスキーも消える・消さずに作ると一意の制約で今のコードでも断られる false-green）と Warning 2 件への対応。計画レビューのやり直し: 要（テストの形を変えた）

## レビュー結果
- [20261212_1457 判定: ✅ 完了](../../reviews/closed/I737_plan_review_20261212_1457.md)
- [20261212_1455 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I737_plan_review_20261212_1455.md)

## セキュリティレビュー結果

**実施日**: 2026-12-12

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Low | 認証・認可 | 公式の組織を止めて、ひとりで使う人全員を一度に締め出す手段が無くなる（乗っ取りなどの非常時に、組織の無効化で全員のログインを止められない） | 非常時は利用者ごとの無効化（`toggle_active`・利用者の `post_save` でパスキーが消える・I619）か、サービス全体の止め方（#675）で行う。組織の無効化を全員の締め出しに使わない（R2）。利用者の無効化でパスキーが消える動きは変えない（シグナルの `delete_passkeys_when_user_deactivated` を変えない） |
| Low | 認証・認可 | 制約を足した後、公式の組織への `is_active=False` の保存が 500 になる入口が将来できる（管理画面に組織を登録したときなど） | `violation_error_message`（「公式の組織は無効にできません」）を付け、モデルの検証（`full_clean()`・ModelForm）では 400 相当の検証の誤りになるようにする（TC-01 (d)）。今は組織を無効にする API・画面が無い（調査 2・`update(is_active=False)` を組織に使う本体のコードも無いことを 2026-12-12 に grep で確かめた） |
| Low | 機密情報 | F6 の片付けのコマンドが、運営のアカウント（メールアドレスあり）を消す | T3 に `is_staff=False` を足して消す範囲を狭める（TC-05・失敗の注入つき）。コマンドの出力はユーザー ID だけで、メールアドレスを出さない（今の TC-02 のまま） |
| Low | 入力検証・マルチテナント | F5 の seed が、名前の同じ中身のある組織を消す | 利用者も科目も無い組織だけを消す（TC-04 (b) で中身のある組織が残ることを確かめる）。seed は DEBUG が真の環境でしか動かない（今の守り） |
| - | マルチテナント | 権限・絞り込みのコードは変えない。F8 で、同じ組織の別の人・他組織の記録が一覧・集計に出ないことの確かめを強める | なし |
| - | OWASP Top 10 | F9 の説明の文は固定の文で、利用者の入力を画面に埋め込まない（`dangerouslySetInnerHTML` を使わない）。SQL は ORM だけ | なし |
| - | ファイル操作・外部通信・依存ライブラリ | ファイル・外部通信の変更は無い。依存を足さない | なし |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | shell・`QuerySet.update()`・DB の直接の書き換え | 運営（サーバーに入れる人）・誤操作 | 公式の組織を `is_active=False` にして、ひとりで使う人全員のパスキーを消す | DB の制約が断り、パスキーが残る | Yes: TC-01・TC-01c | Yes: 手動 1（開発の DB で `save()` が断られる） | DB の管理者が制約そのものを外せば止まらない（DB の権限の話で、この計画の範囲外） | Low |
| 2 | ふつうの組織の無効化 | 運営 | 組織を止めても、その組織の人がパスキーでログインし続ける（I619 の守りが崩れる） | 今までどおりその組織の人のパスキーが消え、無効の組織の人はログインできない | Yes: TC-02（I619 の今のテスト） | No | なし | Low |
| 3 | `GET /api/dashboard/overview/` などの一覧・集計 | 一般の利用者（公式の組織のメンバー＝ほかのひとりで使う人と同じ組織） | 同じ組織のほかの人の回答・回・カードが、自分の数字・一覧に混ざる（絞り込みが組織だけになる将来の変更） | 応答は本人の記録だけで決まり、ほかの人の記録を消しても変わらない | Yes: TC-08・TC-09（組織だけの絞り込みの注入で落ちる） | No | 番号を返す経路の確かめは今の I446 のまま。新しい経路は表と URL の突き合わせが止める | Low |
| 4 | `GET /api/quiz/<pk>/` などの詳細 | 一般の利用者（同じ組織） | 同じ組織のほかの人の回の番号を指定して読む | 存在しない番号と同じ 404 | Yes: 今の I446 の `IdCheck`（`same_org=True`）と TC-09 (ii) | No | なし | Low |
| 5 | `/members` の画面 | 公式の組織の管理者 | 文言が「メンバー一覧」になったことで、見るだけのはずの操作が出る・使える | 画面は文言だけを変え、追加・登録用リンク・パスキーの操作は出さない。API の権限（`IsOrgMemberViewer` など）は変えない | Yes: TC-10・TC-11（今の操作が無いことの確かめも残す） | Yes: 手動 2・3 | なし（API が裏側で断るのは I734 の TC-13 のまま） | Low |
| 6 | `cleanup_legacy_register_data --execute` | 運営（開発の環境） | 運営のアカウントを、以前の招待リンクのメンバーとして消してしまう | T3 は `is_staff` の人を数えず消さない | Yes: TC-05 | No | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 0件 | 0件 |
| Low     | 4件 | 6件 |

### 残余リスク処遇
（retro 段階で決定する）
