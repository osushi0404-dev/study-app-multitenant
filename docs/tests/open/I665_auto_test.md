# I665 自動テスト: 「公式」の組織と、ひとりの利用者に公式の科目・問題を見せる仕組み

実行コマンド（例）: `docker compose exec backend pytest problems/tests/test_I665_official_content.py accounts/tests/test_I665_official_org.py accounts/tests/test_I666_signup.py accounts/tests/test_I539_personal_org_signup.py` / `docker compose exec frontend npx vitest run src/components/settings/__tests__/LearningSubjectsCard.test.tsx src/pages/__tests__/Dashboard.test.tsx` / E2E は CI の e2e（`e2e/tests/signup.spec.ts`）

結果:
- backend: 実装前のため未実行
- frontend: 実装前のため未実行

共通の前提（pytest・`backend/problems/tests/test_I665_official_content.py`）: カテゴリー 1 つ。組織 4 つ: 公式 `official`（`is_official=True`）・ひとりの利用者の組織 `solo_org`（`is_individual=True`）・ふつうの組織 `school`（`is_individual=False`）・別のふつうの組織 `other`。利用者: `official_admin`（公式・`role='admin'`）・`solo`（`solo_org`・`role='user'`）・`old_solo_admin`（別の本人だけの組織・`role='admin'`・以前の `/register` の形）・`member`（`school`・`role='user'`）・`school_admin`（`school`・`role='admin'`）。科目と問題（選択肢 2 つ・正解 1 つ）: `official_subject`/`official_problem`（公式）・`school_subject`/`school_problem`（`school`）・`other_subject`/`other_problem`（`other`）・`solo_own_subject`/`solo_own_problem`（`solo_org`・以前作ったもの）。画像: 公式の問題に `MediaAsset` 1 つ（`organization=公式`・`subject=official_subject`）。`APIClient.force_authenticate`。404 の本文の形は `{"error": {...}}`（`core.exceptions.custom_exception_handler`）。差し替え（mock）は使わない（失敗の注入の TC-02-FG・TC-05-FG だけは例外で、テストの中で `monkeypatch` で `learning_org_id` を壊した関数に替える）。

## pytest（`backend/problems/tests/test_I665_official_content.py`）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-01 | ①ひとり×公式＝読める: `solo` で `GET /api/subjects/`・`GET /api/subjects/<official_subject>/`・`GET /api/user/subjects/available/`・`PUT /api/user/subjects/ {"subject_ids": [official_subject]}` の後の `GET /api/user/subjects/`・`GET /api/media/<公式の画像>/` | 一覧の `name` の集合が `{"公式の科目"}`（`solo_own_subject`・`school_subject`・`other_subject` が無い）。詳細は 200・`name == "公式の科目"`。available は `[公式の科目]` だけ。PUT は 200 で本文の `id` の並びが `[official_subject.id]`、GET も同じ。画像は 200 |
| TC-01b | ①ひとり×公式＝解答できる: `solo` で `POST /api/quiz/ {"subject": official_subject.id}`（`Idempotency-Key` なし）→ `GET /api/quiz/<id>/next_problem/` → `POST /api/quiz/<id>/submit_answer/ {"problem_id": official_problem.id, "selected_choice_ids": [<正解>]}` → `GET /api/quiz/<id>/` | 201・next_problem は 200 で `id == official_problem.id`・submit は 200 で `is_correct is True`。`QuizAnswer` が 1 つでき、`answer.session.user == solo`・`answer.problem == official_problem`。`SpacedRepetitionCard.objects.filter(user=solo, problem=official_problem).count() == 1`。retrieve の `answers` に 1 件。`GET /api/study/sr-cards/` の結果に `official_problem` のカードが出る |
| TC-02 | ②組織×公式＝見えない: `member` と `school_admin` で `GET /api/subjects/`・`GET /api/subjects/<official_subject>/`・`GET /api/user/subjects/available/`・`GET /api/problems/`（admin だけ）・`GET /api/problems/<official_problem>/`（admin だけ）・`GET /api/media/<公式の画像>/` | 一覧に「公式の科目」「公式の問題」が出ない（`school` のものだけ）。詳細・画像はどれも 404 |
| TC-02-FG | TC-02 の失敗の注入: `learning_org_id` を「組織の利用者にも公式の組織の id を返す」形に書き換えた写し（テストの中で `monkeypatch` で `problems.querysets.learning_org_id` を差し替え、`tenant_scope`・`subject_service`・`selectors` が使う名前も同じ関数にする）で TC-02 の確かめを流す | 確かめが落ちる（`pytest.raises(AssertionError)` で包んで合格）。実装の後、差し替えずに流すと TC-02 が合格することと対で確かめる |
| TC-03 | ②組織×公式＝解答できない: `member` で `POST /api/quiz/ {"subject": official_subject.id}`。`school_subject` の回を作り、その回に `submit_answer {"problem_id": official_problem.id, ...}`。`PUT /api/user/subjects/ {"subject_ids": [official_subject.id]}`。`POST /api/study/spaced-repetition/create_card/ {"problem_id": official_problem.id}` | 回の作成は 400（`subject` の欄・存在しない科目と同じ）。submit は 404 で `QuizAnswer` が増えない。PUT は 400 で `UserSubjectAccess` が増えない。create_card は 404 でカードが増えない |
| TC-04 | ③ひとり×公式以外のほかの組織: `solo` で `GET /api/subjects/<school_subject>/`・`GET /api/subjects/<solo_own_subject>/`・`POST /api/quiz/ {"subject": school_subject.id}`・公式の回に `submit_answer {"problem_id": other_problem.id}`・`submit_answer {"problem_id": solo_own_problem.id}`・`POST /api/study/spaced-repetition/create_card/ {"problem_id": school_problem.id}` | 詳細はどれも 404。回の作成は 400。submit はどれも 404 で `QuizAnswer` が増えない。create_card は 404 |
| TC-05 | `learning_org_id` の値: `solo` → 公式の組織の id／`member` → `school` の id／`official_admin` → 公式の組織の id／組織の無い利用者 → `None`／公式の組織を `is_active=False` にした後の `solo` → `None`／公式の組織を消した後の `solo` → `None` | それぞれのとおり |
| TC-05-FG | TC-05 の失敗の注入: `is_individual` の判定を外した関数（全員に `user.organization_id` を返す）と、全員に公式を返す関数を、テストの中で同じ期待値に当てる | どちらも期待値の確かめが落ちる（`pytest.raises(AssertionError)` で合格） |
| TC-06 | ④ひとり×公式の作成・編集・削除: `solo` で `POST /api/subjects/ {"name": "x"}`・`PATCH /api/subjects/<official_subject>/ {"name": "y"}`・`DELETE /api/subjects/<official_subject>/`・`GET /api/problems/`・`POST /api/problems/`（科目 `official_subject` の正しい問題）・`PATCH /api/problems/<official_problem>/`・`DELETE /api/problems/<official_problem>/`・`POST /api/problems/<official_problem>/upload_image/`・`POST /api/problems/generate_ai/ {"subject_id": official_subject.id}` | どれも 403（本文 `error` の形）。前後で `Subject`・`Problem`・`MediaAsset` の数と、公式の科目の `name`・公式の問題の `is_deleted` が変わらない |
| TC-07 | 以前の形のひとりの利用者（`old_solo_admin`・`role='admin'`）で `POST /api/subjects/ {"name": "自分の科目"}`・`POST /api/problems/`（本人の組織の科目）・`PATCH /api/subjects/<official_subject>/` | どれも 403。`Subject` の数が変わらない |
| TC-08 | DB の制約: (a) 公式の組織がある状態で `Organization.objects.create(..., is_official=True)` を `transaction.atomic()` の中で (b) 公式の組織が無い DB で `Organization.objects.create(..., is_official=True, is_individual=True)` を `transaction.atomic()` の中で（同時の実行は (a) と同じ一意の制約が止めるので、別の接続での再現はしない） | (a) は `IntegrityError`（制約名 `unique_official_organization` が例外の文に含まれる）、(b) は `IntegrityError`（`official_org_not_individual`）。どちらの後も公式の組織の数は (a) 1・(b) 0 のまま |
| TC-09 | 公式の組織の管理者はふつうに作れる・直せる: `official_admin` で `POST /api/subjects/ {"name": "公式の新しい科目"}`・`POST /api/problems/`（科目 `official_subject`）・`PATCH /api/problems/<official_problem>/ {"question": "直した"}`。その後 `solo` で `GET /api/subjects/` | 201・201・200。`solo` の一覧に「公式の新しい科目」が出る（キャッシュが消える） |
| TC-10 | ⑤公式の管理者×ひとりの記録: TC-01b の後に `official_admin` で `GET /api/quiz/`・`GET /api/quiz/<solo の回>/`・`GET /api/study/sr-cards/`・`GET /api/study/sr-reviews/`・`GET /api/dashboard/overview/`・`GET /api/members/` | 回の一覧・カード・復習の一覧に `solo` の分が無い（0 件）。`solo` の回の詳細は 404。ダッシュボードの回答の数は 0。`GET /api/members/` は 403（公式の組織はメンバー管理の対象外・TC-22）で、本文に `solo` のユーザーIDが出ない |
| TC-11 | 公式の科目が 0 件のとき: 公式の科目を全部消した状態（と、公式の組織が無い状態）で `solo` の `GET /api/user/subjects/available/`・`GET /api/subjects/` | どちらも 200・`[]`（一覧は `count == 0`） |
| TC-11b | 選んだ公式の科目が後で消されたとき: `solo` が `official_subject` を学ぶ科目に選んだ後、公式の管理者が `DELETE /api/subjects/<official_subject>/`。その後 `solo` で `GET /api/user/subjects/`・`GET /api/dashboard/overview/`・`POST /api/quiz/ {"subject": official_subject.id}` | 削除は 204。`/api/user/subjects/` は 200・`[]`。ダッシュボードは 200（500 にならない）。回の作成は 400 |
| TC-22 | 公式の組織は招待の引き当てに出ない: 認証なしで `GET /api/subjects/public/?slug=<公式の slug>`・`GET /api/organizations/subjects/public/?slug=<公式の slug>`。`POST /api/auth/register/<公式の slug>/`（正しい入力）。`official_admin` で `GET /api/auth/me/` | 科目の一覧は 200・`[]`（存在しない組織と同じ応答）。登録は 400・`error.main_message == "組織の設定に失敗しました"`（存在しない slug と同じ）で、公式の組織の利用者が増えない。me の `can_manage_members is False` |
| TC-11c | 公式の問題の論理削除の後の記録（計画 9 節の解釈）: TC-01b の後、公式の管理者が `DELETE /api/problems/<official_problem>/` | 204。`official_problem.is_deleted is True`。`solo` の `QuizAnswer`・`SpacedRepetitionCard` の行は残る（数が変わらない）。`solo` の新しい回の `next_problem` で `official_problem` が出ない |
| TC-12 | 公式の組織のメンバーと、公式でない共有の「個人用」組織（`slug='personal'`）のメンバー: 共有の組織のメンバーで `GET /api/subjects/<official_subject>/` | 404（共有の組織は `is_individual=False` で、例外に当たらない） |
| TC-24 | ひとりの利用者に問題を作った人が届かない（fix-loop で追加・#721 F1）: TC-01b の手順で `solo` が公式の問題に答えた後、`solo` で `GET /api/quiz/<回>/`・`GET /api/study/sr-cards/` | どちらも 200 で、`answers[0].problem.id`・カードの `problem.id` が公式の問題。応答のどの階層のキーにも `created_by`・`created_by_username` が無く、本文に `official_admin` のユーザーID・メールが無い（失敗の注入: 直す前の `ProblemSerializer` で落ちることを確認済み） |

## pytest（`backend/accounts/tests/test_I665_official_org.py`）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-13 | `/signup` のひとりで使う: `POST /api/auth/signup/options/ {"kind": "individual", "user_id": "solo_learner", "email": "solo@example.com"}` → `SoftAuthenticator` の応答で `POST /api/auth/signup/complete/` | 200。組織が 1 つ増え、利用者の組織は `is_individual is True`・`is_official is False`・`slug` が `p-` と 12 桁の 16 進・カテゴリーが「個人利用」。`role == 'user'`。共有の「個人用」組織のメンバーの数は変わらない |
| TC-13b | ひとりで使うの complete で、パスキーの検証が失敗する（`clientDataJSON` の origin を変える） | 400。前後で `Organization`・`User`・`Passkey` の数が同じ（本人の組織が残らない） |
| TC-13c | 「個人利用」のカテゴリーが無い DB で、ひとりで使うの options | 400・`details == {"kind": ["いまは「ひとりで使う」で登録できません"]}`。challenge の行が増えない |
| TC-14 | `GET /api/auth/me/`: ひとりで使うで登録した人／組織の管理者／組織の無い利用者 | 本文の `organization_is_individual` がそれぞれ `true`／`false`／`false` |
| TC-15 | `/signup` で登録したひとりの利用者が、公式の科目を読める（TC-13 のアクセストークンで `GET /api/user/subjects/available/`。公式の科目 1 つ・共有の「個人用」組織の科目 1 つ・別の組織の科目 1 つ） | 公式の科目だけが出る |
| TC-16 | 管理コマンド: `call_command('create_official_organization', '公式の学習', 'official_admin', 'official@example.com', stdout=out)` | 組織が 1 つでき、`is_official is True`・`is_individual is False`・`type == 'corporate'`・`name == '公式の学習'`・`slug == 'official'`（同じ slug の組織があれば重ならない値）・カテゴリーの `slug == 'official'`・`is_active is False`。利用者は `role == 'admin'`・`has_usable_password() is False`・その組織。`out` に `/passkey-setup#token=` を含む URL。続けて同じコマンドを別のユーザーIDで流す → `CommandError`（公式の組織はすでにあります）で、組織・利用者の数が変わらない。使われているユーザーID・メールアドレス（大文字にしたもの）・空の組織名・101 文字の組織名 → `CommandError` で何も作らない。`GET /api/auth/signup/categories/` に「公式」が出ない |
| TC-16c | E2E の種データ（`seed_e2e` の `_seed_official_subject`）: (1) 管理者のいない公式の組織があるときに 2 回流す (2) `e2e_official_admin` がほかの組織にいるときに流す（fix-loop・F2。失敗注入: 管理者を足す処理を外すと (1)(2) とも IntegrityError で落ちることを確かめた） | (1) 公式の組織は 1 つのまま。「E2E ひとり用の科目」はその組織に置かれ、問題の作者はその組織の管理者（`e2e_official_admin` が 1 人だけ）(2) `CommandError` で止まり、その利用者の組織は変わらない |

## 既存のテストの書き換え

| TC | 内容 | 期待値 |
|---|---|---|
| TC-17 | `backend/accounts/tests/test_I666_signup.py` の TC-11・TC-14・TC-16（ひとりで使う）を、本人だけの組織に入る形に書き換える（共有の組織の id と比べていた確かめを、`organization.is_individual is True` と、共有の組織でないことに替える）。TC-14 の「共有の組織の科目だけが出る」は「公式の科目だけが出る」に替える。TC-01・TC-02・TC-02b（0027 のマイグレーション）は残す | CI で合格 |
| TC-18 | `backend/accounts/tests/test_I539_personal_org_signup.py` の `test_subject_created_in_individual_org_is_selected` を「本人だけの組織の管理者（以前の形）は科目を作れない（403）」に、`test_individual_admins_are_isolated` を「本人だけの組織どうしで科目・問題が見えない」の確かめ（作成は管理コマンドではなく ORM で用意する）に書き換える | CI で合格 |

## Vitest

| TC | 内容 | 期待値 |
|---|---|---|
| TC-19 | `frontend/src/components/settings/__tests__/LearningSubjectsCard.test.tsx`: MSW で `GET /api/user/subjects/available/` と `GET /api/user/subjects/` を `[]` にし、ログイン中の利用者の `organization_is_individual` を `true`／`false` で描く | `true`: `role="alert"` の中が「まだ科目がありません」だけで、「組織の管理者」の文字が無い。`false`: 今の文「この組織には選べる科目がありません。組織の管理者に科目の登録を依頼してください」 |
| TC-20 | `frontend/src/pages/__tests__/Dashboard.test.tsx`（今の I539 の空の案内のテストと同じ形）: 選べる科目が 0 件で、ログイン中の利用者の `role=user`・`organization_is_individual` を `true`／`false` にしてダッシュボードを描く | `true`: 「まだ科目がありません」が出て、「管理者が科目を用意するまでお待ちください」が無い。`false`: 今の文「科目がまだ用意されていません。管理者が科目を用意するまでお待ちください」 |

## E2E（`e2e/tests/signup.spec.ts`・CI の e2e が流す）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-21 | TC-25（I666）を、種データの科目「E2E ひとり用の科目」を公式の組織に置いた状態で流す（テストの手順は変えず、冒頭の説明の文を「公式の組織」に直す） | `/signup` →「ひとりで使う」→ 登録 → 設定の「学ぶ科目」に「E2E ひとり用の科目」が出て、選んで保存し、クイズで「E2E ひとり用の問題文です。」が出る |
| TC-23 | `e2e/tests/auth.spec.ts`「招待なしの会員登録（I539・I665）」: 以前の `/register` で登録してパスワードでログインし、ダッシュボード → 「学ぶ科目を選ぶ」→「E2E ひとり用の科目」を選んで保存 → クイズを始める（fix-loop で追加） | ダッシュボードに「まず科目と問題を作りましょう」が出ず、クイズの開始は押せない。保存の後は押せて、`/quiz?subject=` で「E2E ひとり用の問題文です。」が出る |

## 決定論ゲート（自動実走）
（作らない。守る決まりは上の pytest・Vitest・E2E が CI で毎回確かめる。`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」）

## 実行記録
- 2026-12-09 test-gate（F1 の直しの後）: `bash scripts/claude/gate-check.sh I665` → exit 0（コードレビュー 0234・敵対的レビュー 0249 とも OK）。決定論ゲートは無し。pytest（TC-24 を含む）・Vitest・E2E は CI（review-gate で CI_WAIT: OK）。`check-frontend-evidence.sh`・`check-manual-test-executor.sh` → exit 0
- 2026-12-08 test-gate: `bash scripts/claude/gate-check.sh I665` → exit 0（コードレビュー 1516・敵対的レビュー 1526 とも OK）。決定論ゲートは作らない計画なので、ほかに流すものなし。pytest・Vitest・E2E は CI（review-gate の 3 回目で CI_WAIT: OK）
- 2026-12-08 implement: 手元で `pytest`（backend 全体）→ 1049 passed・Vitest（LearningSubjectsCard・Dashboard）→ 70 passed・`npm run build` → 成功

## 再発防止記録（fix-loop・2026-12-08・CI の E2E の失敗）
- なぜ失敗したか: `e2e/tests/auth.spec.ts` の「招待なしの会員登録（I539）」が、以前の `/register` のひとりの利用者が自分で科目・問題を作る流れを確かめていた。I665 はその流れを止め（設計確認メモ Q3・`IsOrgAdmin`）、読む科目を公式の組織にしたので、CI の種データの公式の科目が見えて「まず科目と問題を作りましょう」が出なくなった。計画書の「書き換える既存のテスト」に、この E2E が入っていなかった
- 何を変えたか: テストを「`/register` で登録 → ログイン → 作る案内が出ない → 公式の『E2E ひとり用の科目』を学ぶ科目に選ぶ → クイズで公式の問題が出る」に書き換えた（TC-23 として固定）
- セキュリティ上の考慮点: アプリは変えていない（断るべき書き込みを断った結果）。以前の形の利用者が公式の科目を読めて、自分で作る入口に案内されないことを E2E で固定した
- 次回どう防ぐか: 振る舞いを止める・変える変更では、書き換える既存のテストを backend だけでなく E2E（`e2e/tests`）も文言・URL で grep して挙げる（retro で手順への反映を判断する）
- 確かめた結果: `docker compose --profile e2e run --rm e2e npx playwright test tests/auth.spec.ts -g "I665" --retries=0` → 1 passed。CI の全体は push の後に review-gate が待つ

## 再発防止記録（fix-loop・2026-12-08・コードレビュー F2）
- なぜ失敗したか: 公式の組織は全体で 1 つだけなのに、E2E の種データが既存の公式の組織に管理者がいない場合（問題の作者が None で IntegrityError）と、開発で E2E が先に公式の組織を作った後にその管理者として入る手順を考えていなかった
- 何を変えたか: `seed_e2e` が、管理者のいない公式の組織に `e2e_official_admin` を足す（同じ ID がほかの組織にいれば止める）。開発で公式の組織に入る手順を `docs/runbooks/common-commands.md` と手動テストの前提に書いた。開発の公式の組織に E2E の科目が足されるのは受け入れた（計画書の後に回す項目）
- セキュリティ上の考慮点: `seed_e2e` は DEBUG の環境だけ。足す管理者はパスワード無しで、登録用リンクを出さない限り誰も入れない
- 次回どう防ぐか: 全体で 1 つだけのもの（制約で 1 つに絞るもの）を種データが作るときは、すでにある場合と、その付属物（管理者など）が無い場合をテストに入れる
- 確かめた結果: `pytest accounts/tests/test_I665_official_org.py -k tc16` → 9 passed。失敗注入（管理者を足す処理を外す）で TC-16c の 2 件が落ちることを確かめて戻した

## 再発防止記録（fix-loop・2026-12-09・台帳の F1・ユーザー判断でこの PR で直す）
- なぜ失敗したか: `ProblemSerializer` が `created_by`（作った人の内部の主キー）を返していた。同じ組織の中だけで読む前提の形のまま、I665 でひとりの利用者が公式の組織の問題を読むようになり、回の詳細（`answers[].problem`）と復習のカード（`problem`）の入れ子の応答で、公式の組織の管理者の主キーがひとりの利用者に届いた
- 何を変えたか: `ProblemSerializer` の `fields` から `created_by`・`created_by_username` を外し、`created_by_username` の欄の定義を消した（継ぐ `ProblemAdminSerializer`・AI の生成の応答からも消える。画面は使っていない）。使われなくなった `select_related('created_by')` を外した。作成の時の作者は `ProblemService` が保存するので変わらない
- セキュリティ上の考慮点: 過剰なデータの露出（他の組織の利用者の識別子）を、入れ子のすべての入口で一度に閉じた。欄を `fields` から外したので、書き込みの入力からも作者を指定できない
- 次回どう防ぐか: テナントの分離の例外で読み取りを広げるときは、入れ子の応答に入る他の組織の利用者を指す欄を確かめる（TC-24 は応答の全体のキーと本文の文字列で判定するので、別の入れ子の欄で漏れても落ちる）
- 確かめた結果: TC-24 は直す前に失敗（キーの判定）・直した後に合格。`docker compose exec -T backend python -m pytest problems studylogs` → 325 passed（exit 0）。OpenAPI を作り直して差分なし（これらの入口の応答の型に作者の欄は無かった）
