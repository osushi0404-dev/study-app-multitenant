# I753 計画書: 科目の更新・削除の後に古い表示を残さない（キャッシュの消去の不具合・削除の細部・I541 のレビューの残り）

## 基本情報
- **計画書ID**: plan_I753
- **関連イシュー**: #753
- **Draft PR**: #754
- **作成根拠資料**: docs/issues/open/I753.md（起点イシュー・GitHub #753 の本文の写し）
- **実装後評価**: docs/reviews/open/I753_review.md
- **作成日**: 2026-12-10

## 1. 背景/目的
- I541 で科目の編集・削除をつないだ後に、古い科目名・古い数がキャッシュの期限まで残る既存の不具合と、削除の細部（クイズ中の削除・画像の参照で消せないとき）、レビューの残り（F3〜F7・F9〜F11）が残った
- 目的: 科目の更新・削除の後に、どの画面にも古い名前・数を出さない。削除の細部を利用者に分かる形にする

### 調査結果
**原因の概要**: 利用者ごとのキャッシュ（復習のカード・統計）を消す処理が、消すキーの名前の付け方を間違えていて、何も消していなかった。画面の側も、統計と「はじめにすること」の取り置きを捨てていなかった。

**詳細**:
1. `backend/core/cache_service.py:186-223`（`invalidate_analytics_cache`・`invalidate_spaced_repetition_cache`・`invalidate_statistics_cache`）は、消すパターンに `learning_app_analytics:` などの KEY_PREFIX を手で書いている。django-redis の `delete_pattern` は KEY_PREFIX とバージョンを自分で付けるので二重になり、どのキーにも当たらない（同じ罠は I073 で問題一覧について直した・`cache_service.py:227` の注記）。キーは `_generate_key(prefix, user_id, ...)` が `"{prefix}_{user_id}_..."` で作る（`cache_service.py:44-63`）が、消す側はそれと別に文字列を手で組んでいる（キーの作り方と消し方が 1 か所で決まっていない）
2. 消去を呼んでいるのは `studylogs/services.py:208-213`（復習のカードを更新した後）と `studylogs/tasks.py:45・82`。これらも今は効いていない。この直しで、クイズに答えた後の復習のカード（`due_cards`・最長 5 分）と統計（`user_statistics`）の取り置きも正しく消えるようになる
3. 利用者ごとに取り置くのは `SpacedRepetitionService.get_due_cards`（`studylogs/services.py:40-58`・カードの行を問題と科目ごと取り置く＝科目名を含む）と `get_user_statistics`（`studylogs/services.py:258-311`・カードの数など）の 2 つだけ。分析のキャッシュ（`get_analytics_cache`・`set_analytics_cache`）はどこからも使われていない（grep で確認）。どちらの中身も、その利用者の復習のカード（`SpacedRepetitionCard`）から作るので、科目の名前の変更・削除で古くなるのは「その科目の問題のカードを持つ利用者」の取り置きだけ
4. 画面のダッシュボード・学習統計（`/dashboard/overview`・`/dashboard/analytics`）・「はじめにすること」はサーバー側の取り置きを持たない（`backend/dashboard/selectors.py` は毎回 QuizAnswer から数える。grill-me で確認）。画面の側は TanStack Query のキーが `['dashboard', 'overview', …]`・`['dashboard', 'analytics', …]`（`hooks/useStatistics.ts:39`）・`['dashboard', 'getting-started', …]`（`hooks/useGettingStarted.ts:11`）で、科目の更新・削除の後は `['dashboard', 'overview']` だけを捨てている（`hooks/useSubjectAdmin.ts:15-19`）
5. 全科目のクイズの回（`QuizSession.subject=None`）は科目の削除で消えない。回の `total_problems`・`correct_answers` は回に保存した数で、科目の削除で数え直さない（grill-me で「そのまま残す」に決定）。この数が見えるのはその回の結果の画面だけ（過去の回の一覧は無い）。削除の確認の「解答の記録」（`subject_deletion.py:35`）は `QuizAnswer.problem__subject` で数えるので、全科目の回の解答ももとから含まれる
6. 科目を指定した回は、科目の削除で回ごと消える（`QuizSession.subject` が CASCADE・`problems/models.py:162`）。クイズの画面で答えを送ると `submit_answer` の `get_object()` が 404、次の問題を取ると `next_problem` が 404 になり、画面は「回答の送信に失敗しました」「この科目には問題が登録されていません」と出す（`frontend/src/pages/QuizSession.tsx:124-133・239-241`）。回の API は回を消す操作を持たない（`http_method_names` に delete が無い・`problems/views.py:681`）ので、続きの途中で回そのものが 404 になるのは、科目（または利用者・組織）が消されたときだけ
7. `ProblemMediaAsset.asset` は RESTRICT（`problems/models.py:420`）。別の科目の問題がこの科目の画像を参照していると `subject.delete()` が `django.db.models.RestrictedError` を出し、今は 500 になる（`delete_subject` は `transaction.atomic` の中なので何も消えない）。DRF の例外でないので `custom_exception_handler`（`core/exceptions.py`）を通らない
8. `custom_exception_handler` は 409 の枝を持たず、409 の `APIException` は `main_message='エラーが発生しました'`・`sub_message=None` になる（`core/exceptions.py:47-68`）。画面は `extractApiErrorMessage` で `sub_message` → `main_message` の順に読む（`frontend/src/utils/apiError.ts:10-18`）
9. 科目管理の 2 画面は `useEffect` の中で `apiClient.get` し（`SubjectManagement.tsx:49-66`・`SubjectDetail.tsx:38-58`）、`catch (e: any)` で受けている（F4）。追加は `apiClient.post` を直接呼び、更新・削除・追加の後に手で取り直している。規約は TanStack Query（React 規約 §1・§5 `rules/react-coding-standards-integrated.md:38・102-104`）と `unknown`（§3 `:71`）
10. F9: `SubjectFormDialog.tsx:69-79` は欄に当たる誤りがあると、残りの誤り（`non_field_errors` など）を出さずに終わる。F10: `useSubjectAdmin.ts:43・51` の `onSuccess: () => invalidate()` は Promise を返すので `mutateAsync` が取り直しの終わりまで待つ。F6・F11: 2 つのダイアログの「通信中は閉じない」のテストは Esc・キャンセルだけで、背景のクリックを確かめていない（`SubjectDeleteDialog.test.tsx:107-125`・`SubjectFormDialog.test.tsx:95`）
11. 事前の確かめ: テストの設定（`core/settings_test.py`）は本物の Redis を使い、並列のプロセスごとに DB を分ける。`delete_pattern` の振る舞いは I073 のテスト（`problems/tests/test_I073_image_update.py`）と同じ形で本物の Redis で確かめられる
12. 依存の追加なし（django-redis・TanStack Query・axios は入っている）
13. （implement で見つけた・計画変更記録）利用者の ID は UUID（`accounts/models.py:142`）。`_generate_key`（`cache_service.py:45-63`）は、引数が `int`・`str` か `.id` を持つ物のときだけキーに足し、UUID は黙って捨てる。そのため利用者ごとの取り置きのキーに利用者が入っていない: 復習のカードのキーは `spaced_repetition_due_cards_20_org<組織>`（同じ組織の全員で共有）、統計のキーは `statistics_spaced_repetition`（**組織をまたいで全員で共有**）。ある人が先に `due_cards`・`user_statistics` を呼ぶと、5 分〜期限まで、ほかの人（統計はほかの組織の人も）がその人の値を受け取る。TC-B08 で再現した（同じ組織の other_a の 1 枚が learner_a に返る）。画面はこの 2 つの API を呼んでいない（画面の復習は `review_summary`・取り置きなし）が、API として誰でも呼べる。`get_daily_study_plan`（`studylogs/services.py:218-`）も両方を使う。`user_profile`・`analytics` の取り置きは、今はどこからも使われていない

## 2. 受け入れ条件
- [ ] 復習のカード（`due_cards`）・統計（`user_statistics`）の取り置きが利用者ごとに分かれ、ほかの人（同じ組織・ほかの組織）の値を返さない
- [ ] 科目の名前を変えた後、その科目の問題の復習のカードを持つ人の `GET /api/study/spaced-repetition/due_cards/` が、取り置きの期限を待たずに新しい科目名を返す
- [ ] 科目を消した後、その科目を学んでいた人の `due_cards` に消えた科目のカードが出ず、`user_statistics` の `total_cards` が消えた分だけ減っている（期限を待たない）
- [ ] 科目の名前の変更・削除の後、画面の学習統計・ダッシュボード・「はじめにすること」が、取り直した新しい値を出す（画面の取り置きを捨てる）
- [ ] 利用者ごとのキャッシュの消去（復習のカード・統計・分析）が、本物の Redis でその利用者のキーを実際に消し、ほかの利用者（番号の頭が同じ人を含む）のキーを消さない
- [ ] ほかの組織の利用者の取り置きは、科目の変更で消えない
- [ ] 全科目のクイズの回の `total_problems`・`correct_answers` が、科目を消した後もそのまま残る
- [ ] 科目を指定したクイズの途中でその科目が消されたとき、答えを送る・次の問題へ進むと「この科目は削除されたため、クイズを続けられません」と出てダッシュボードに戻る（「回答の送信に失敗しました」「この科目には問題が登録されていません」を出さない）。出る知らせはこの 1 つだけで、共通の通知（「要求されたリソースが見つかりません」など）は重ねて出ない
- [ ] 問題が 1 問も無い科目のクイズは、今までどおり「この科目には問題が登録されていません」と出る
- [ ] ほかの科目の問題がこの科目の画像を使っていて消せないとき、`DELETE /api/subjects/{id}/` が 500 でなく 409 を返し、削除のダイアログに「ほかの科目の問題がこの科目の画像を使っているため、削除できません」と出て、科目・問題・解答が 1 件も消えない
- [ ] 科目管理の一覧・詳細の取得が TanStack Query で、追加・更新・削除の後は手で取り直さず、キャッシュを捨てるだけで新しい一覧・詳細が出る。取得の失敗・見つからない・空・ありの 4 つが出し分けられる。取得の失敗（見つからないを除く）のときは、その場に「再読み込み」のボタンがあり、押すと取り直す（ダッシュボード・学習統計と同じ形）。取得の失敗・見つからないのときに出る知らせは画面の中の文だけで、共通の通知（「サーバーエラーが発生しました」「要求されたリソースが見つかりません」）は重ねて出ない
- [ ] 科目管理の 2 画面に `any` が無い
- [ ] 削除と編集の両方のダイアログで、通信中に背景をクリックしても閉じない
- [ ] 編集のダイアログで、欄に当たる誤りと欄に当たらない誤り（`non_field_errors` など）が両方返ったとき、欄の誤りは欄の下に、残りはトーストに出る
- [ ] 編集の保存の成功の後、取り直しの終わりを待たずにダイアログが閉じる

## 3. 影響範囲
- Backend: `core/cache_service.py`（利用者ごとの消去のパターン）・`core/exceptions.py`（409 の形）・`problems/services/subject_cache.py`（新規・科目の変更で古くなる取り置きの消去）・`problems/services/subject_deletion.py`（消せないときの例外・取り置きの消去）・`problems/views.py`（`SubjectViewSet.perform_update`・`perform_destroy`）。消去が効くようになるので、クイズに答えた後の復習のカード・統計の取り置き（`studylogs/services.py:208-213`・`studylogs/tasks.py`）も正しく消える（コードは変えない）
- Frontend: `hooks/useSubjectAdmin.ts`・`services/subjectService.ts`・`pages/SubjectManagement.tsx`・`pages/SubjectDetail.tsx`・`components/SubjectFormDialog.tsx`・`utils/apiError.ts`・`utils/quizSession.ts`（新規）・`pages/QuizSession.tsx`
- DB: なし（マイグレーションなし）
- Config/Infra: なし
- 変えない（意図的除外）: `backend/dashboard/selectors.py`（キャッシュを持たない・設計確認メモ）・`backend/studylogs/services.py`（呼び出しはそのまま・消去の中身が直る）

## 4. 変更点一覧（具体）

### 修正アプローチ
- サーバー: 利用者ごとのキーのパターンを、キーを作る関数と同じ場所の 1 つの関数で作る（KEY_PREFIX を付けない）。科目の更新・削除の後（確定の後・on_commit）に、その科目の問題のカードを持つ利用者の取り置きを消す。画像の参照で消せないときはサービスの業務の例外にして、ビューで 409 にする
- 画面: 科目の変更で古くなる画面のキーを `['dashboard']` の頭でまとめて捨てる。科目管理の取得を TanStack Query に移し、手での取り直しをやめる。クイズの途中の 404 は、回そのものが残っているかを取り直して見分ける

### 4-0. 取り置きのキーに利用者を入れる（調査結果 13・組織の境界）
- 達成すること: 利用者ごとの取り置きのキーに、利用者の ID（UUID）が必ず入る
- `backend/core/cache_service.py` の `_generate_key`: 引数が `uuid.UUID` のときも `str(arg)` を足す（`isinstance(arg, (int, str, uuid.UUID))`）。どの型にも当たらない引数は、今のように黙って捨てず `TypeError` を投げる（キーから値が落ちて、ほかの人と同じキーになる事故を二度と起こさない）。今の呼び出しの引数は `int`・`str`・UUID だけ（grep で確認）
- 既に Redis にある古い形のキー（利用者の入らないキー）は、新しいキーと名前が違うので読まれず、期限（5 分〜1 日）で消える。デプロイの後に古い値を読むことは無い
- → TC-B08・TC-B09

### 4-1. 利用者ごとのキャッシュの消去を直す（1・2 の根っこ）
- 達成すること: `invalidate_*_cache(user_id)` が、その利用者のキーを本当に消す。ほかの利用者のキーは消さない
- `backend/core/cache_service.py`:
  - 新しい private メソッド `_user_key_pattern(self, prefix: str, user_id: int, *parts: str) -> str` を `_generate_key` の隣に置き、`"_".join([prefix, str(user_id), *parts]) + "_*"` を返す（KEY_PREFIX を付けない・`_generate_key` と同じ区切り）。`user_id` の後ろに必ず `_` が入るので、1 番の人のパターンが 12 番の人のキーに当たらない
  - `invalidate_analytics_cache` → `self._user_key_pattern('analytics', user_id)`（`analytics_type` があるときは `self._user_key_pattern('analytics', user_id, analytics_type)`）
  - `invalidate_spaced_repetition_cache` → `self._user_key_pattern('spaced_repetition', user_id)`
  - `invalidate_statistics_cache` → `self._user_key_pattern('statistics', user_id)`
  - `_delete_by_pattern` の注記から「他 invalidate_* は現状この罠を踏んでいる」の 2 行を消す（直したので）
  - 長いキー（200 文字を超えるとハッシュに置き換わる・`cache_service.py:59-61`）はパターンに当たらないが、利用者ごとのキー（`spaced_repetition_<id>_due_cards_<limit>_org<id>`・`statistics_<id>_spaced_repetition`）は 60 文字に届かないので当たらない形にならない。`_user_key_pattern` の docstring にこの前提を書く
- → TC-B01・TC-B02

### 4-2. 科目の変更で古くなる取り置きを消す（1〜2・AC 1・2・5）
- 達成すること: 科目の名前の変更・削除の確定の後に、その科目の問題の復習のカードを持つ利用者の取り置き（復習のカード・統計・分析）と、今までどおり科目の一覧・問題の一覧の取り置きを消す
- 新規 `backend/problems/services/subject_cache.py`:
  ```python
  def subject_learner_ids(*, subject: Subject) -> list[int]:
      """この科目の問題の復習のカードを持つ利用者の ID（取り置きが古くなる人）"""
      # 組織で絞らない: 組織で絞った get_object() の科目に属するカードだけを、科目の外部キーで選ぶ
      return list(SpacedRepetitionCard.objects.filter(problem__subject=subject)
                  .values_list('user_id', flat=True).distinct())

  def invalidate_subject_caches(*, org_id: int, subject_id: int, learner_ids: Iterable[int]) -> None:
      """科目の名前・有無が変わったときの取り置きを消す（確定の後に呼ぶ）"""
      subject_service.invalidate_cache(org_id)
      invalidate_problem_dependent_caches(subject_id)
      for user_id in learner_ids:
          invalidate_user_dependent_caches(user_id)
  ```
- `backend/problems/services/subject_deletion.py` の `delete_subject`: トランザクションの中で削除の前に `learner_ids = subject_learner_ids(subject=subject)` を取り、`transaction.on_commit` の中身を `invalidate_subject_caches(org_id=..., subject_id=..., learner_ids=learner_ids)` に置き換える。docstring の「利用者ごとの…呼ばない」の文を「その科目の問題のカードを持つ人の取り置きも確定の後に消す」に直す
- `backend/problems/views.py` の `SubjectViewSet.perform_update`: `serializer.save()` の後で `learner_ids = subject_learner_ids(subject=serializer.instance)` を取り、今の `subject_service.invalidate_cache(...)` と on_commit の `invalidate_problem_dependent_caches` を `transaction.on_commit(lambda: invalidate_subject_caches(...))` 1 つにまとめる（科目の一覧の取り置きの消去も確定の後になる。今はトランザクションの外なので確定の後と同じ時点）
- → TC-B03・TC-B04・TC-B05

### 4-3. 全科目のクイズの回の数はそのまま（AC 6・コードは変えない）
- 達成すること: grill-me の決定（数え直さない）をテストで固める。コードの変更なし
- → TC-B06

### 4-4. 画像の参照で消せないときの 409（AC 9）
- 達成すること: 500 をやめ、決まった文を 409 で返す。何も消さない
- `backend/problems/services/subject_deletion.py`:
  - 業務の例外 `class SubjectInUseError(Exception)`（「ほかの科目の問題がこの科目の画像を使っていて消せない」）を足す
  - `delete_subject` の `subject.delete()` を `try: ... except RestrictedError as exc: raise SubjectInUseError from exc` で包む（`transaction.atomic` の中で投げるので、件数の数え上げも含めて全部取り消される）。`logger.warning("subject delete restricted subject_id=%s org_id=%s user_id=%s", ...)` を残す（個人情報・科目名は出さない・Django 規約 §11）
- `backend/problems/views.py`:
  - `class SubjectInUse(APIException)`: `status_code = 409`・`default_detail = SUBJECT_IN_USE_MESSAGE`（`'ほかの科目の問題がこの科目の画像を使っているため、削除できません'`・定数をモジュールの頭に置く）・`default_code = 'subject_in_use'`
  - `perform_destroy`: `try: delete_subject(...) except SubjectInUseError: raise SubjectInUse()`
  - OpenAPI: `destroy` に `@extend_schema(responses={204: None, 409: ...})` は付けない（エラーの形は全 API 共通で、今の OpenAPI もエラーの応答を書いていない。型の作り直しは不要）
- `backend/core/exceptions.py`: `custom_exception_handler` に `elif response.status_code == status.HTTP_409_CONFLICT:` の枝を足し、`main_message='操作を完了できません'`・`sub_message` は `response.data['detail']`（APIException の文）にする。今の 409 はどれも `create_error_response` で作っていてこの処理を通らない（`problems/views.py:727-731` など）ので、ほかの API の応答は変わらない
- 画面: `SubjectDeleteDialog` は `extractApiErrorMessage` で `sub_message` をトーストに出すので変えない（ダイアログは開いたまま・科目は残る）
- → TC-B07・TC-F09

### 4-5. 画面の取り置きを捨てる範囲を広げる・F10（AC 3・14）
- `frontend/src/hooks/useSubjectAdmin.ts`:
  - `SUBJECT_DEPENDENT_KEY_ROOTS` の `DASHBOARD_OVERVIEW_KEY_ROOT` を、新しく足す `DASHBOARD_KEY_ROOT = ['dashboard'] as const`（ダッシュボード・学習統計・「はじめにすること」の頭）に置き換える。`ORG_SUBJECTS_KEY_ROOT`・`SUBJECT_DETAIL_KEY_ROOT`（4-6）も足す
  - `useUpdateSubject` の `onSuccess` を `(updated) => { queryClient.setQueriesData<Subject>({ queryKey: SUBJECT_DETAIL_KEY_ROOT }, (old) => (old?.id === updated.id ? updated : old)); void invalidate(); }` にする（F10・詳細はすぐ新しい値・ほかは裏で取り直す）
  - `useDeleteSubject` の `onSuccess` を `(_, id) => { queryClient.removeQueries({ queryKey: SUBJECT_DETAIL_KEY_ROOT, predicate: (q) => q.queryKey[2] === id }); void invalidate(); }` にする（消した科目の詳細を取り直して 404 にしない）
  - 新しい `useCreateSubject`（`mutationFn: SubjectService.createSubject`・`onSuccess: () => { void invalidate(); }`）
  - `DASHBOARD_OVERVIEW_KEY_ROOT` の import をやめる（`useDashboardOverview.ts` の export はほかが使うので残す）
- → TC-F01・TC-F02

### 4-6. 科目管理の取得を TanStack Query に移す・F4（AC 10・11）
- `frontend/src/services/subjectService.ts`: `getOrgSubjects(): Promise<Subject[]>`（`GET /api/organizations/subjects/`・今の画面と同じく配列か `results` を返す）・`getSubject(id: number): Promise<Subject>`（`GET /api/subjects/{id}/`）・`createSubject(body: SubjectUpdateRequest): Promise<Subject>`（`POST /api/subjects/`）を足す。型は `types/api` の `Subject`
- `frontend/src/hooks/useSubjectAdmin.ts`: `ORG_SUBJECTS_KEY_ROOT = ['org-subjects'] as const`・`orgSubjectsKey = (userId: string) => [...ORG_SUBJECTS_KEY_ROOT, userId] as const`・`SUBJECT_DETAIL_KEY_ROOT = ['subject-detail'] as const`・`subjectKey = (userId: string, id: number) => [...SUBJECT_DETAIL_KEY_ROOT, userId, id] as const`・`useOrgSubjects(userId: string, enabled: boolean)`・`useSubject(userId: string, id: number, enabled: boolean)` を足す。どちらも `toLoadState`（`hooks/queryLoadState.ts`）で 4 つの状態にする。キーに利用者を入れる — ログアウトで画面のキャッシュを捨てる仕組みは無く（`queryClient.clear` の呼び出し無し・grep で確認）、ほかのフック（`useGettingStarted`・`useStatistics`）も利用者をキーに入れている（規約 §5「利用者や組織が変わったら前の値を見せない」）。`SUBJECT_DEPENDENT_KEY_ROOTS` に `ORG_SUBJECTS_KEY_ROOT`・`SUBJECT_DETAIL_KEY_ROOT` を足す。利用者の ID は `useAuth().user`（`AuthContext`）から取る
- `frontend/src/pages/SubjectManagement.tsx`: `useState` の `subjects`・`loading` と `useEffect`・`fetchSubjects` を消し、`useOrgSubjects(user?.id ?? '', isOrgAdmin)` を使う（`user` は今の `useAuth()` の値）。追加は `useCreateSubject().mutateAsync`。追加・更新・削除の後の `fetchSubjects()` を消す。失敗のときは、今のトーストと同じ文「科目一覧の取得に失敗しました」を表の場所に `Alert severity="error"` で出す（4 つの状態・React 規約 §7）
- `frontend/src/pages/SubjectDetail.tsx`: `useState` の `subject`・`loading`・`notFound` と `useEffect` を消し、`useSubject(user?.id ?? '', Number(id), isOrgAdmin)` を使う。404 は今の「科目が見つかりません。」と「科目一覧に戻る」、それ以外の失敗は今のトーストと同じ文「科目情報の取得に失敗しました」を `Alert` で出す。404 の見分けは `isAxiosError(error) && error.response?.status === 404`（`unknown` で受ける）。保存の後の `setSubject` を消す（4-5 の `setQueryData` が持つ）
- 取得の失敗の `Alert` に、ダッシュボード（`pages/Dashboard.tsx` の `overview.status === 'error'`）・学習統計と同じ形の「再読み込み」ボタン（`Button color="inherit" size="small" startIcon={<Replay />}`・`onClick` は `toLoadState` の `retry`）を `action` で付ける。詳細の 404（「科目が見つかりません。」）には付けない（取り直しても変わらない）
- `subjectService.ts` の `getOrgSubjects`・`getSubject` に `{ skipErrorToast: true }` を付ける。呼ぶのは科目管理の 2 画面のフック（`useOrgSubjects`・`useSubject`）だけ（grep で確認）で、どちらの画面も失敗を画面の中の文で必ず出すので、共通の通知を重ねない（取り直し 1 回〔`App.tsx` の `retry: 1`〕の分を含めて 2 つ重なっていた）
- 削除の後の動き（一覧はダイアログを閉じる・詳細は一覧へ移る）は今のまま
- → TC-F03・TC-F04・TC-F05・TC-F13・TC-F15

### 4-7. ダイアログの細部（F9・F6・F11・AC 12・13）
- `frontend/src/utils/apiError.ts`: `nonFieldErrorMessagesFrom<F extends string>(error: unknown, fields: ReadonlyMap<string, F>): string[]` を足す（400 の `error.details` のうち `fields` に無いキーの文を返す。`fieldErrorsFrom` と同じ読み方）
- `frontend/src/components/SubjectFormDialog.tsx` の `submit`: 欄の誤りを `setError` した後、`nonFieldErrorMessagesFrom` が空でなければ `toast.error(messages.join(' '))` を出す。欄の誤りが無いときは今のまま
- ダイアログの部品の `close` は変えない（テストだけ足す）
- → TC-F06・TC-F07・TC-F08

### 4-8. クイズの途中で科目が消されたとき（AC 7・8）
- 達成すること: 回そのものが消えた（科目の削除）ときだけ、決まった文を出してダッシュボードへ戻る
- 新規 `frontend/src/utils/quizSession.ts`:
  - `export const QUIZ_SUBJECT_DELETED_MESSAGE = 'この科目は削除されたため、クイズを続けられません';`
  - `export async function isQuizSessionGone(sessionId: string): Promise<boolean>`: `apiClient.get(`/api/quiz/${sessionId}/`, { skipErrorToast: true })`（見分けのための取得で、共通の 404 の通知を出さない）が 404 なら true、成功なら false、それ以外の失敗も false（分からないときは今までの扱い）
- `frontend/src/pages/QuizSession.tsx`:
  - `loadNextProblem` の `catch (error: any)` を `catch (error: unknown)` にし、404 のときに `await isQuizSessionGone(sessionId)` が true なら `toast.error(QUIZ_SUBJECT_DELETED_MESSAGE)`・`navigate('/dashboard')`、false なら今の「この科目には問題が登録されていません」
  - `handleSubmitAnswer` の `catch` で、404 かつ `await isQuizSessionGone(session.id)` が true なら同じ文と移動、ほかは今の「回答の送信に失敗しました」
  - 404 の見分けは `isAxiosError(error) && error.response?.status === 404`
  - 次の問題の取得（`GET /api/quiz/{id}/next_problem/`）と答えの送信（`POST /api/quiz/{id}/submit_answer/`）に `{ skipErrorToast: true }` を付ける。どちらの `catch` も、失敗の状態によらず画面の知らせ（削除の知らせ・「この科目には問題が登録されていません」・「問題の読み込みに失敗しました」・「回答の送信に失敗しました」）を必ず 1 つ出すので、共通の通知を重ねない（失敗の知らせの持ち主を画面に 1 つにする。削除の通信の F1 の直しと同じ形）。回の作成・読み込み・終了の通信は変えない（#618）
- 全科目の回で答えている問題だけが消えたとき（回は残る）は今のまま（後に回す項目）
- → TC-F10・TC-F11・TC-F14

## 5. 実装手順（ステップ）
0. 4-0 のキーの直し（再現のテスト TC-B08・TC-B09 を先に書き、落ちることを確かめてから直す）→ TC-B08・TC-B09
1. 4-1 の消去の直し（再現のテスト TC-B01・TC-B02 を先に書き、落ちることを確かめてから直す）→ TC-B01・TC-B02。FG を付けた TC（TC-B01・B03・B04・B07・B08・B09・TC-F01・F06・F07・F08・F10）は、直す前に落ちた結果（落ちたテストの名前と理由の 1 行）を `docs/reviews/open/I753_review.md` の「## テスト結果」に書く
2. 4-2 の科目の変更での消去（TC-B03〜B05 を先に書く）→ TC-B03・TC-B04・TC-B05（ステップ 1 の後）
3. 4-3 のテスト → TC-B06（ステップ 2 と並行してよい）
4. 4-4 の 409（サービス・ビュー・例外の形・削除のダイアログのテスト）→ TC-B07・TC-F09（ステップ 2 の後・同じファイルを触るため）
5. 4-5・4-6 の画面の取り置きと科目管理の取得（フック → 2 画面）→ TC-F01〜TC-F05（ステップ 1〜4 と並行してよい）
6. 4-7 のダイアログ → TC-F06〜TC-F08（ステップ 5 の後）
7. 4-8 のクイズの画面 → TC-F10・TC-F11（ステップ 5〜6 と並行してよい）
8. 画面の確かめ（手動テスト 1〜4・Playwright MCP）
9. （close の後の計画変更）4-6 の「再読み込み」・4-8 の 2 つの通信・4-6 の 2 つの取得の `skipErrorToast` → TC-F13・TC-F14・TC-F15（先に書いて落ちることを確かめる）・手動テスト 3（重ならない）・5

## 6. テスト計画
### 自動
- テストのレベル: サーバーの消去の振る舞いは本物の Redis を使う結合のテスト（pytest・API を通す）。画面は Vitest＋Testing Library（API は今のテストと同じく `vi.mock` で差し替える。MSW への移行は #511）
- 再発防止: TC-B01・TC-B02（直す前のコードで落ちる）・TC-B07（直す前は 500）・TC-F06（直す前は欄に当たらない誤りが出ない）・TC-F07・TC-F08（`close` の判定を外すと落ちる）・TC-F10（直す前は「回答の送信に失敗しました」）
- テナントの境界: TC-B05（ほかの組織の利用者の取り置きを消さない）・TC-B08（ほかの人の取り置きを返さない）。新しい API は無い（今の `SubjectViewSet` の権限のテスト `test_I104_subject_authz.py`・`test_I541_subject_edit_delete.py` がそのまま守る）
- 詳細は `docs/tests/open/I753_auto_test.md`
### 手動
- `docs/tests/open/I753_manual_test.md`（すべて Claude・Playwright MCP）

## 7. ロールバック
- PR を revert する。DB の変更・マイグレーションは無い。キャッシュは期限で自然に消えるので、戻した後の後片付けは要らない

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 消去が効くようになり、答えるたびに `delete_pattern`（Redis の SCAN）が 3 回流れる。Redis が大きいと回答の後の処理が遅くなる | 呼ぶのは確定の後（on_commit）で、回答のトランザクションの外（今のまま）。Redis の待ちの上限（I703・0.5 秒）があり、失敗は `_delete_by_pattern` が握ってアプリを止めない。今の Redis は開発の規模。本番の規模での見直しは後に回す項目の表 | 受け入れ |
| R2: 科目の変更で、学ぶ人の数だけ SCAN が流れる（N 人で 3N 回）。on_commit は同じリクエストの中で流れるので、科目の変更の応答がその分遅くなる | 科目の名前の変更・削除は組織の管理者のまれな操作で、組織の学ぶ人は数十〜数百人の想定。消去の失敗はアプリを止めない。遅いと分かったら世代の番号でまとめて無効にする作りに移す（後に回す項目） | 受け入れ |
| R3: パターンが広すぎて別の利用者のキーを消す | `user_id` の後ろに `_` を必ず入れる。TC-B01 で番号の頭が同じ利用者（1 と 12 など）が残ることを確かめる | 回避 |
| R4: 409 の枝の追加で、ほかの API の 409 の応答の形が変わる | 今の 409 は `problems/views.py:727-731`（クイズの開始の競合）の 1 つだけで、`create_error_response` で作り `custom_exception_handler` を通らない（`grep -rn HTTP_409 backend` で確認）。TC-B07 で形を確かめる | 回避 |
| R5: 科目管理の取得の移し替えで、画面の動き（並び・空の表示）が変わる | 同じ API・同じ並びを使い、今のテスト（`SubjectManagement.test.tsx`・`SubjectDetail.test.tsx`）を通す。手動テスト 3 で画面を見る | 回避 |
| R6: クイズの途中の 404 で回を取り直す通信が 1 回増える | 404 のときだけ。取り直しの失敗は今までの扱いに戻す | 回避 |
| R7: `_generate_key` が当たらない型で `TypeError` を投げるようになり、今まで黙って動いていた呼び出しが 500 になる | 今の呼び出しの引数を全部 grep で確かめた（`int`・`str`・UUID・`.id` を持つ物だけ）。TC-B09 で型ごとに確かめる | 回避 |
| R8: キーの形が変わり、デプロイの直後は取り置きが空になる（1 回だけ DB から読む） | 取り置きは作り直せる値で、期限も短い。本番の環境は無い | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 全科目のクイズの回の数は数え直さず、そのまま残す。テストで確かめる
- クイズの途中で科目が消されたとき: 「この科目は削除されたため、クイズを続けられません」と出してダッシュボードに戻る
- 画像の参照で消せないとき: 500 でなく 409、「ほかの科目の問題がこの科目の画像を使っているため、削除できません」、何も消えない
- ダッシュボードの数（サーバー側）は取り置きを持たないので直さない
- 範囲: 1〜9 と F9〜F11

Claude が決めた（技術的な選択と理由）:
- キーに入らない型を `TypeError` にする（黙って捨てない） — 値が落ちるとほかの人と同じキーになり、組織の境界を越える（調査結果 13）。黙って動くより、すぐ気づける失敗のほうが安全
- 利用者ごとのパターンを `_user_key_pattern` 1 つで作る — 根本原因が「キーの作り方と消し方が別々」なので、`_generate_key` と同じ区切りの規則を 1 か所に置く。世代の番号での無効化（キーに版を入れる）は SCAN が要らず速いが、キャッシュの全体の作りの見直しで範囲の外（イシューの「含まない」）
- 消す相手は「その科目の問題の復習のカードを持つ利用者」 — 利用者ごとの取り置き 2 つ（復習のカード・統計）はどちらもカードから作る（調査結果 3）。学ぶ科目の割り当て（UserSubjectAccess）だけの人は取り置きに科目が入らない
- 消すのは確定の後（on_commit） — I541 の問題一覧の消去と同じ。取り消されたときに取り置きだけ消えない
- 消せないときは、サービスが業務の例外 `SubjectInUseError` を投げ、ビューが 409 の `APIException` にする — Django 規約 §7（サービスは業務の例外）・§6（エラーの形は `custom_exception_handler`）。409 は「今の状態と食い違う」の意味で、ほかの科目の参照が残っている状態に当たる
- `custom_exception_handler` に 409 の枝を足す（`main_message='操作を完了できません'`） — 画面は `sub_message` を先に読むので、利用者が見るのは決まった文。今の 409 はこの処理を通らない（R4）
- クイズの途中の 404 は、回を取り直して 404 かで見分ける — 回は API で消せないので、回の 404 は科目などの削除のときだけ。応答の本文の文言で見分けるより壊れにくい。サーバーの変更が要らない
- 画面の取り置きは `['dashboard']` の頭で捨てる — 学習統計・ダッシュボード・「はじめにすること」が全部この頭で、科目の名前・数を含む
- 科目管理の取得の失敗は、今のトーストと同じ文を画面の中の `Alert` に出す — React 規約 §7（4 つの状態）。文は変えない
- トーストは今の 2 画面・ダイアログと同じく `react-hot-toast` を直接使う — 同じファイルのほかの通知と揃える。`NotificationContext` への移し替えは画面全体（24 ファイル）の作業で範囲の外
- 画面のテストは今のテストと同じく `vi.mock` で API を差し替える — MSW への移行は #511
- フォームは yup のまま — Zod への移行は #552
- 一覧 docs/reviews/backlog/I223.md B1〜B4: 残す — ハーネスの bot の後片付けで、このイシューのファイルに当たらない（`FILE=-`）
- 一覧 docs/reviews/backlog/I224.md F9: 残す — ハーネスの実測で、このイシューに関係しない（`FILE=-`）
- 実装対象のファイルに当たる一覧の行は無い

セキュリティ・ベストプラクティス:
- 認証・認可の変更なし。`SubjectViewSet` の `destroy`・`update` は今のまま `IsAuthenticated`＋`IsOrgAdmin`、対象は組織で絞った `get_queryset()` から取る（Django 規約 §5）
- 消去の相手（`subject_learner_ids`）は組織で絞った科目の外部キーで選ぶので、ほかの組織の利用者に当たらない（TC-B05）
- 取り置きのキーに利用者が入らず、ほかの人・ほかの組織の人の復習のカード・統計を返していた既存の漏れを直す（4-0・TC-B08）
- 409 の文は決まった文で、例外の中身（どの科目のどの問題か）を出さない（Django 規約 §7）。ログは ID だけ（§11）
- 入力の追加なし。XSS: 文は React がテキストとして出す（`dangerouslySetInnerHTML` を使わない）
- 依存の追加なし。bandit は MEDIUM 以上を直す・LOW は `# nosec` で抑える、npm audit は high/critical を直す（いつもの基準）

要件適合性・業務ロジック:
- 受け入れ条件の外の仕様の追加なし（409 の `main_message` は画面に出ない内部の値）
- 状態の遷移の変更なし。エッジ: 学ぶ人が 0 人の科目（消去は科目・問題の一覧だけ）・カードが無い利用者（消さない）・全科目の回（数はそのまま・TC-B06）

P3/P5/P8（データ整合性・運用・コスト）: DB の変更なし・外部 API／非同期の追加なし・新しいインフラなし。データを壊さない点は TC-B07（消せないとき何も消えない）で確かめる
P6（性能・UX）: 13 節に書く
P9（プライバシー）: 個人情報・未成年データの扱いの変更なし（取り置きを消すだけ）。影響なし

Danger Ops（有無）:
- 無（データの削除・マイグレーション・強制 push なし。テストの Redis は並列のプロセスごとの DB）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 全科目のクイズの回で、答えている問題だけが消えた（回は残る）ときの知らせ（今は「回答の送信に失敗しました」） | #755 | 幹を先に（I708）。知らせの細部で、データは壊れない |
| 利用者ごとの取り置きの無効化を、世代の番号（キーに版を入れる）に移して SCAN をやめる | #755 | 幹を先に（I708）。性能の作り込みで、今の規模では効く。キャッシュの全体の作りの見直しはイシューの範囲の外 |
| 消去（`delete_pattern`・Redis の SCAN）の回数と遅さを、本番の規模で見直す（R1・R2） | #755 | 幹を先に（I708）。本番の環境が無い |
| クイズの画面の回の作成・読み込み・終了の通信の失敗で、共通の通知と画面の知らせが重なって出る（直す前からある。答えの送信・次の問題の取得の分はこのイシューで止めた） | #618 | 共通の通知の出し方（`skipErrorToast` の使い分け）の見直しで、画面全体に関わる |
| 科目管理の一覧（`GET /api/organizations/subjects/`）がページ分け（既定の 20 件）の 1 ページ目だけを読み、21 件目からの科目が画面に出ない（直す前からある・/simplify の再利用の観点で見つけた） | #755 | 移す前の画面と同じ読み方。全件を読むか、画面にページを付けるかは科目管理の画面の作りの判断で、このイシューの範囲の外 |
| 通知（トースト）を `react-hot-toast` の直接の呼び出しから `NotificationContext` 経由に移す（科目管理の 2 画面・ダイアログ・クイズの画面を含む画面全体 24 ファイル） | #618 | 画面全体の移し替えで、このイシューの範囲の外 |
| 画面のテストの API の差し替えを MSW に移す（このイシューの新しいテストも `vi.mock`） | #511 | 既存の移行のイシュー（React 規約 §16） |
| 科目のフォームを yup から Zod に移す | #552 | 既存の移行のイシュー（React 規約 §16） |
| `core/views.py:223` の管理の API（キャッシュの全消し）の `clear_user_cache()` が引数なしで呼ばれていて、`users` を指定すると失敗する（`clear_statistics_cache` も無い） | #755 | 調査で見つけた既存の不具合。このイシューの科目の取り置きと別の管理の操作 |

## 13. 性能・UX設計
- 性能: R1・R2。N+1 なし（`subject_learner_ids` は 1 クエリ）
- 表示の 4 つの状態: 科目管理の一覧（読み込み中＝今のくるくる・失敗＝`Alert`「科目一覧の取得に失敗しました」＋「再読み込み」・空＝今の表示・あり＝今の表）。詳細（読み込み中・404＝「科目が見つかりません。」・失敗＝`Alert`「科目情報の取得に失敗しました」＋「再読み込み」・あり）
- 失敗の知らせは 1 つ: 画面が自分で知らせを出す通信（科目の削除・科目管理の一覧と詳細の取得・クイズの答えの送信・次の問題の取得・回の見分け）は共通の通知を止める
- 削除の確認の導線: 今のまま（件数と「元に戻せません」・科目名の入力）。消せないとき（409）はトーストに文を出し、ダイアログは開いたまま
- 通信中はダイアログを閉じない（Esc・背景・キャンセル）
- アクセシビリティ: 新しい部品なし。`Alert` は MUI の role="alert"

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 2 | 読んで可 | TC-B01 が、直す前のパターン（KEY_PREFIX つき）で落ち、番号の頭が同じ利用者のキーが残ることを確かめているか |
| V2 | 3 | 読んで可 | 科目の変更で古くなる利用者ごとの取り置きが、復習のカード・統計のほかに無いか（`get_*_cache` の呼び出しを全部たどる）。TC-B03・TC-B04 が API の応答で確かめているか |
| V3 | 1 | 読んで可 | 消せないときに 1 件も消えないこと（`RestrictedError` が `transaction.atomic` の中で投げられ、取り消される）。TC-B07 が件数で確かめているか |
| V4 | 3 | 読んで可 | ほかの組織の利用者の取り置きを消さないこと（TC-B05） |
| V5 | 3 | 読んで可 | 利用者ごとの取り置き（復習のカード・統計・分析・利用者の情報）のキーに、どの呼び出しでも利用者の ID が入ること。TC-B08 が直す前のコードで落ち、ほかの人の値を返さないことを API の応答で確かめているか。TC-B09 が UUID と当たらない型を確かめているか |

## 計画変更記録
- 2026-12-10 plan-review: 計画書の記載: [TC-B09・TC-F02 の入力] → 採った方法: TC-B09 に位置引数の `None` を足し、TC-F02 の終わらない取り直しの作り方を具体化 — 理由: 計画レビュー 3 回目の Warning。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-10 implement: 計画書の記載: [4-1 の消去の直しだけ] → 採った方法: 4-0（`_generate_key` が UUID の利用者の ID を捨てていた不具合を直し、当たらない型は `TypeError`）を足した — 理由: TC-B03・B04 が直した後も落ち、原因が「取り置きのキーに利用者が入っていない」ことだった。消去を直すだけでは消せず、ほかの人・ほかの組織の人の値を返す漏れ（組織の境界）もあり、省かない側に当たる。比べた案: 呼び出し側で `str(user.id)` を渡す（呼び出しのたびに忘れうる・型の罠が残る）より、キーを作る 1 か所で型を扱い、当たらない型は止めるほうが再発しない。計画レビューのやり直し: 要（範囲と受け入れ条件を変える）
- 2026-12-10 plan-review: 計画書の記載: [ステップ 1 の「落ちることを確かめてから直す」] → 採った方法: 落ちた結果をレビュー文書に書く指定を足した — 理由: 計画レビュー 2 回目の Warning（FG の記録が残らない）。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-10 implement: 計画書の記載: [`isQuizSessionGone` の取得] → 採った方法: `skipErrorToast: true` を付けた — 理由: 画面の確かめで、見分けの取得の 404 が共通の通知「要求されたリソースが見つかりません」を余分に出した（見分けは中の都合で、知らせは呼ぶ側が 1 つ出す）。元の通信の共通の通知は直す前からの重なりなので後に回す（9 の表）。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件は変えない）
- 2026-12-11 close の後（ユーザーの「BP の観点で評価して問題ないか」への確認から）: 計画書の記載: [クイズの答えの送信・次の問題の取得の共通の通知の重なりは #618 に回す・取得の失敗は `Alert` の文だけ] → 採った方法: 4-8 で 2 つの通信に `skipErrorToast` を付け、4-6 で取得の失敗の `Alert` に「再読み込み」を付けた。AC 7・10 に書き足した — 理由: 削除の知らせはこのイシューで作った流れなのに、共通の通知が重なって分かりにくい（後に回したのは甘かった）。取得の失敗にやり直す手段が無いのは、ダッシュボード・学習統計の形（I473）とそろっておらず、React 規約 §7 のエラー状態として不十分。どちらも既にある仕組み（`skipErrorToast`・`toLoadState` の `retry`）をつなぐだけ。記録を open に戻して計画レビューからやり直す。計画レビューのやり直し: 要（受け入れ条件を変える）
- 2026-12-11 implement: 計画書の記載: [4-6 は「再読み込み」だけ] → 採った方法: 科目管理の一覧・詳細の取得（`getOrgSubjects`・`getSubject`）にも `skipErrorToast` を付け、AC 10 に「共通の通知は重ねない」を足した — 理由: 画面の確かめで、取得の失敗のときに画面の中の文と一緒に共通の通知「サーバーエラーが発生しました」（詳細の 404 は「要求されたリソースが見つかりません」）が、自動の取り直しの分も含めて 2 つ出た。クイズと同じ「失敗の知らせの持ち主は 1 つ」の直しで、この 2 つの取得はこのイシューで TanStack Query に移したもの。計画レビューのやり直し: 要（受け入れ条件を変える）

## レビュー結果
- [20261211_2145 判定: ✅ 完了](../../reviews/closed/I753_plan_review_20261211_2145.md)
- [20261211_2138 判定: ✅ 完了](../../reviews/closed/I753_plan_review_20261211_2138.md)
- [20261210_1802 判定: ✅ 完了](../../reviews/closed/I753_plan_review_20261210_1802.md)
- [20261210_1757 判定: ✅ 完了](../../reviews/closed/I753_plan_review_20261210_1757.md)
- [20261210_1755 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I753_plan_review_20261210_1755.md)

## セキュリティレビュー結果

**実施日**: 2026-12-10

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| High | マルチテナント | （既存・4-0 で直す）取り置きのキーに利用者の ID（UUID）が入らず、`user_statistics` はほかの組織の人と、`due_cards` は同じ組織の人と値を共有していた | 必須: `_generate_key` が UUID をキーに入れ、キーに入らない型（`None`・任意の物）は `TypeError` で止める（黙って捨てない）。TC-B08（API の応答でほかの人の値を返さない）・TC-B09 で確かめる |
| Medium | マルチテナント | 消去の相手を選ぶ `subject_learner_ids` は組織で絞らないクエリ。科目がほかの組織の物なら、ほかの組織の人の取り置きを消しうる | 必須: 呼ぶのは `get_object()`（組織で絞った `get_queryset()`）の科目と、組織で絞った `serializer.instance` だけ。`# 組織で絞らない: <理由>` を付ける。ほかの組織の取り置きを消さないことを TC-B05 で確かめる。消すだけで読まないので、漏れにはならない |
| Low | 機密情報 | 409 の文やログに、どの科目のどの問題が画像を使っているかが出ると、組織の中の構成が出る | 禁止: 409 の本文に例外の中身（`RestrictedError` の文・問題の ID）を入れない。決まった文だけを返す。ログは `subject_id`・`org_id`・`user_id`（ID だけ・Django 規約 §11） |
| Low | 認証・認可 | 変更する `update`・`destroy` の権限 | 変えない: `IsAuthenticated`＋`IsOrgAdmin`（`get_permissions`）・組織で絞った `get_queryset()` のまま。既存の権限・組織のテスト（I104・I541 の TC-B04〜B06・B15〜B18・B21）がそのまま守る |
| Low | OWASP Top 10 | 画面に出す文（トースト・`Alert`）による XSS | 禁止: `dangerouslySetInnerHTML` を使わない。サーバーの文は React がテキストとして出す |
| Low | 入力検証 | 新しい入力は無い（`PATCH` の本文は今のシリアライザーの検証のまま） | なし |
| - | ファイル操作 | ファイルの読み書きの変更なし（画像の参照の有無で削除を止めるだけ） | なし |
| - | 外部通信 | 外部 API・Webhook の追加なし。Redis の待ちの上限は I703 のまま | なし |
| - | 依存ライブラリ | 依存の追加・更新なし | なし |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `GET /api/study/spaced-repetition/due_cards/`・`user_statistics/` | 一般（ほかの組織・同じ組織） | ほかの人が先に呼んで作った取り置きを、自分の呼び出しで受け取る | 取り置きのキーに利用者の ID が入り、自分の値だけを返す | Yes: TC-B08・TC-B09 | No | 既に Redis にある古い形のキーは読まれず、期限で消える（R8） | High |
| 2 | `PATCH`・`DELETE /api/subjects/{id}/` | 管理者（ほかの組織） | ほかの組織の科目を指して、その組織の人の取り置きを消させる | 組織で絞った `get_queryset()` で 404。消去は組織の科目にだけ走る | Yes: 既存の I541 TC-B05・B16・B21 と TC-B05 | No | なし | Medium |
| 3 | `DELETE /api/subjects/{id}/` | 管理者（同じ組織） | 画像の参照が残る科目を消して 500 で記録を壊す／409 の本文から別の科目の構成を探る | 1 つのトランザクションで取り消され何も消えない。409 は決まった文だけ | Yes: TC-B07（件数と本文） | No | なし | Low |
| 4 | `GET /api/quiz/{id}/`（クイズの途中の取り直し） | 一般 | ほかの人の回の ID を入れて「削除された」の表示を出させる・回の有無を探る | 回は `for_user` で絞られ、ほかの人の回は 404。画面は自分が開いている回でだけ取り直す | Yes: 既存の I166・I446 の回の組織のテスト／TC-F10・F11 | No | 自分の画面に「削除された」と出るだけで、ほかの人の情報は出ない | Low |
| 5 | 利用者ごとの取り置きの消去（`delete_pattern`） | 管理者 | 学ぶ人の多い科目の名前を何度も変え、Redis の SCAN を大量に流す | 組織の管理者だけの操作。失敗はアプリを止めない | No | No | 回数の制限は無い（後に回す項目の「本番の規模での見直し」と同じ・幹を先に） | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 1件 | 1件 |
| Medium  | 1件 | 1件 |
| Low     | 4件 | 3件 |

High・Medium はどれも計画の 4-0・4-2 と TC-B05・B08・B09 で防ぐ（設計の変更は要らない）。

### 追加分のセキュリティ設計レビュー（2026-12-11・close の後の計画変更）
対象: 4-6 の「再読み込み」ボタンと科目管理の一覧・詳細の取得の `skipErrorToast`・4-8 のクイズの答えの送信・次の問題の取得の `skipErrorToast`。どちらも画面だけの変更で、backend・API・権限・データは変えない。

## セキュリティ設計レビュー
設計上のリスクなし。`skipErrorToast` は `api.ts` の `handleApiError`（共通の通知）だけを止める。401 のトークンの延長・ログイン画面への移動は `handleApiError` より前のインターセプターの分岐（`api.ts:127`）で動くので、止まらない。「再読み込み」は同じ利用者の同じ取得をもう一度呼ぶだけで、取り置きのキー（利用者の ID 入り）も変わらない。

## 攻撃シナリオレビュー
攻撃シナリオなし（新しい入口・権限・入力が無い）。知らせを止めた通信は、画面が `catch` で必ず知らせを 1 つ出す（TC-F10・F11・F14）ので、失敗が利用者から隠れることも無い。

## レビュー結果サマリー
| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 0件 | 0件 |
| Low     | 0件 | 0件 |

### 残余リスク処遇
（retro・2026-12-10）
| 重大度 | リスク | 処遇 |
|---|---|---|
| High | 取り置きのキーに利用者の ID（UUID）が入らず、ほかの人・ほかの組織の人の値を返す | 解消（4-0。TC-B08・B09 で固定。敵対的レビューの V5 も OK） |
| Medium | 消去の相手を選ぶ `subject_learner_ids` を組織で絞らない | 受け入れ（科目は組織に属し、その科目のカードを持つ人だけを消す。消しすぎても値は取り直されるだけで漏れない。TC-B05 でほかの組織の取り置きを消さないことを固定）。消去の重さは #755 |
| Low | 409 の文・ログから組織の中の構成が出る | 解消（文は決まった文だけ・ログは ID だけ） |
| Low | `update`・`destroy` の権限 | 変更なし（`IsOrgAdmin`・組織で絞る） |
| Low | 画面の文の XSS | 解消（React のテキストとして出す・`dangerouslySetInnerHTML` を使わない） |
| Low | 入力検証 | 該当なし（新しい入力なし） |
