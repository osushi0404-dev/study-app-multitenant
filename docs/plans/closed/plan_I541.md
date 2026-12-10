# I541 計画書: 科目の編集・削除を画面につなぐ

## 基本情報
- **計画書ID**: plan_I541
- **関連イシュー**: #541
- **Draft PR**: #752
- **作成根拠資料**: docs/issues/open/I541.md（起点イシュー・GitHub #541 の本文の写し）
- **実装後評価**: docs/reviews/open/I541_review.md
- **作成日**: 2026-12-10

## 1. 背景/目的
- 組織の管理者が科目の名前の打ち間違いを直せず、要らない科目も片付けられない。科目管理の画面（一覧・詳細）の「編集」「削除」のボタンが「この機能は近日対応予定です」のまま押せないため
- 目的: 組織の管理者が、科目の名前・説明を直し、要らない科目を（消えるものを確かめたうえで）削除できるようにする

### 調査結果
**原因の概要**: API の側には更新・削除の道（`SubjectViewSet` は `ModelViewSet`・管理者だけの権限つき）があるが、画面がボタンを `disabled` に固定していて、つないでいない。削除は問題・学習の記録まで消すのに、消える前に何が消えるかを示す仕組みも無い。

**詳細**（行番号は 2026-12-10 の develop fbef76ef）:
1. 画面: `frontend/src/pages/SubjectManagement.tsx:47`（`DISABLED_TOOLTIP`）・`:217`〜`:230`（編集・削除のアイコンが `disabled`）、`frontend/src/pages/SubjectDetail.tsx:149`〜`:160`（編集のボタンが `disabled`・削除のボタンは無い）
2. API: `backend/problems/views.py:51` `SubjectViewSet`。`get_permissions`（`:62`）で create/update/partial_update/destroy は `[IsAuthenticated, IsOrgAdmin]`。`get_queryset` は `subject_service.get_user_subjects`（自分の組織の科目だけ・`backend/core/subject_service.py:44`）なので、他の組織の科目は詳細・更新・削除で 404。同じビューが `/api/subjects/`（`backend/problems/urls.py:7`）と `/api/organizations/subjects/`（`backend/core/urls.py:24`）の 2 か所に登録されている
3. 更新の穴: `perform_update`（`backend/problems/views.py:97`）は `IntegrityError` を受けていない。`Subject` は `unique_together = [['name', 'organization']]`（`backend/problems/models.py:65`）で、シリアライザ（`backend/problems/serializers.py:65`）は organization を項目に持たないので一意の検証をしない。同じ組織の別の科目と同じ名前に変えると 500 になる（作成の `perform_create` は `IntegrityError` を 400 に直している・`:91`）
4. 削除で消えるもの（`Subject` を CASCADE で参照する表）: `Problem`（論理削除済みを含む・`backend/problems/models.py:86`）→ `Choice`・`QuizAnswer`・`ProblemMediaAsset`・`SpacedRepetitionCard`・`SpacedRepetitionReview`、`QuizSession`（`:162`）→ `QuizAnswer`、`Field`（`:222`）、`UserSubjectAccess`（`:239`）、`MediaAsset`（`:301`・画像の中身は DB に保存・I587）、`MistakePattern`・`LearningSuggestion`・`LearningWeakness`（`backend/studylogs/models.py:195`・`:281`・`:332`）。`PROTECT` の参照は無い。`RESTRICT` が 1 つある: `ProblemMediaAsset.asset`（`backend/problems/models.py:420`）。科目の削除では `ProblemMediaAsset` も問題から CASCADE で消えるので、Django の RESTRICT の決まり（同じ削除の中で CASCADE で消える行からの参照なら止めない）により通る見込み。ただし、別の科目の問題が この科目の `MediaAsset` を参照していると `RestrictedError` になる（ステップ 1 で確かめる）
5. 削除の後のキャッシュ: 科目の一覧（`subject_service.invalidate_cache(org_id)`）・問題の一覧（`cache_service.invalidate_problems_cache(subject_id)`）・利用者ごとの分析・統計・復習のキャッシュ（`invalidate_user_dependent_caches(user_id)`・`backend/core/cache_service.py:316`）。学ぶ科目のキャッシュは `UserSubjectAccess` の削除のシグナル（`backend/problems/signals.py:47`）が消す（CASCADE で消える行にもシグナルは送られる）
6. 画面の書き方: 一覧と詳細は `useEffect` の中で `apiClient` を呼んでいる（既存）。フォームは yup（Zod は未導入。移行は #552）。トーストは `react-hot-toast` を直接呼んでいる（`NotificationContext` は実績・連続日数の通知だけで、成功・失敗のトーストの関数を持たない）
7. 契約（OpenAPI）: 科目の API は `backend/core/openapi.py` の `CONTRACT_PATHS` に入っていない。画面の型（`frontend/src/types/api/`）を作るために入れる
8. `git log -S 近日対応予定` の確かめ（ステップ 1・implement）: 固定したのは 1ffe2e54（I017・2026-04-01）。I017 の計画で「編集・削除ボタンは UI 配置のみ行う（機能は別イシュー）」と決めていた。削除の扱いのほかに固定した理由は無いので、計画は見直さない
10. キャッシュの消し方（implement で確かめた）: `cache_service.invalidate_problems_cache` は科目を問わず問題の一覧のキャッシュを全部消す（`backend/core/cache_service.py:122`）。利用者ごとの分析・統計・復習のキャッシュを消す `invalidate_*`（`:183`〜`:224`）は、django-redis の前置きを二重に付ける作りで、もとから効かない（`:233` のコメントに「系統的是正は別イシューで対応する」とある既存の不具合）。今回は既存の `invalidate_user_dependent_caches` を呼ぶだけにし、直しは後に回す（9 の表）
9. 規約の照合: Django 規約 §5（組織の境界・他の組織は 404）・§6（`get_permissions` で action ごとの権限をそろえる・エラーの形）・§7（書き込みはサービス・`transaction.atomic`）・§11（ログは ID だけ）・§13（必ず書くテスト）。React 規約 §4（200 行を超える部品は分ける）・§5（API の値は TanStack Query・書き込みの後に `invalidateQueries`）・§7（4 つの状態）・§13（ダイアログは MUI の `Dialog`）・§16（yup・`React.FC`・`react-router-dom` は移行のイシューで直す）

## 2. 受け入れ条件
- [ ] 組織の管理者が、科目の一覧・詳細の画面から科目の名前・説明を変えられ、一覧・詳細・クイズの科目選び・ダッシュボードに新しい名前が出る。科目の slug は変わらない
- [ ] 同じ組織にある別の科目と同じ名前に変えようとすると、500 でなく 400（`同名の科目が既に存在します`）が返り、画面にその文が出て、科目は変わらない
- [ ] 組織の管理者が、科目の一覧・詳細の画面から科目を削除でき、削除の後はその科目・問題（論理削除済みを含む）・解答の記録・クイズの回・復習のカード・学ぶ科目の割り当て・画像が残らない。同じ組織の別の科目と、ほかの組織のデータは変わらない
- [ ] 削除の確認のダイアログに、問題の数（論理削除済みを含む）・解答の記録の数・この科目を学んでいる人の数と「元に戻せません」が出る
- [ ] 問題か解答の記録が 1 件でもある科目は、科目名を正しく打ち込むまで「削除する」ボタンが押せない。どちらも 0 件の科目は、科目名を打たずに「削除する」を押せる
- [ ] 一般の利用者・ほかの組織の管理者・ログインしていない人は、科目の更新・削除・削除で消える件数の取得ができない（それぞれ 403・404・401）。断られたときデータは変わらない。一般の利用者の画面には編集・削除のボタンが出ない

## 3. 影響範囲
- Backend: `problems` の科目 API（更新の同名の 400・削除で消える件数の取得・削除のサービス）・OpenAPI の契約
- Frontend: 科目管理（一覧）・科目の詳細の画面、科目の通信の関数、新しいフックと 2 つのダイアログの部品、API の型
- DB: スキーマの変更なし（マイグレーションなし）。削除の操作で行が消える
- Config/Infra: なし

## 4. 変更点一覧（具体）

### 修正アプローチ
- 編集は、今ある更新の API をそのまま使い、同名のときに 500 になる穴だけを 400 に直す。画面は「科目を追加」と同じダイアログを、編集にも使えるように部品に切り出す
- 削除は、(1) 削除で消える件数を返す読み取りの API を足し (2) 削除の処理をサービスに移して、1 つのトランザクションで消し、消した件数をログに残し、キャッシュを消す (3) 画面は確認のダイアログで件数を見せ、記録があるときは科目名の入力で確かめてから消す
- 権限は今の `IsOrgAdmin` と組織で絞った `get_queryset` をそのまま使い、新しい action も同じ権限に入れる

### 4-1. 更新の同名を 400 に（Backend）
- `backend/problems/views.py` `SubjectViewSet.perform_update`: `transaction.atomic()` の中で `serializer.save()` し、`IntegrityError` を `DRFValidationError({'name': ['同名の科目が既に存在します']})` に直す（作成と同じ文）。保存の後に `subject_service.invalidate_cache(self.request.user.organization_id)`（今と同じ）
- slug は更新しない（シリアライザの項目に無い・今のまま）

### 4-2. 削除で消える件数の API（Backend）
- URL: `GET /api/subjects/{id}/deletion-summary/`（同じビューなので `/api/organizations/subjects/{id}/deletion-summary/` でも同じ。画面は `/api/subjects/` を使う）
- `SubjectViewSet` に `@action(detail=True, methods=['get'], url_path='deletion-summary')` の `deletion_summary`。`get_permissions` の管理者だけの一覧に `'deletion_summary'` を足す → `[IsAuthenticated, IsOrgAdmin]`
- 対象は `self.get_object()`（組織で絞った `get_queryset` から取る → 他の組織・無い番号は 404）
- 応答 200: `SubjectDeletionSummarySerializer`（`backend/problems/serializers.py` に足す・読むだけ）
  ```json
  {"problem_count": 3, "answer_count": 12, "learner_count": 5}
  ```
  - `problem_count`: `Problem.objects.filter(subject=subject).count()`（論理削除済みを含む）
  - `answer_count`: `QuizAnswer.objects.filter(problem__subject=subject).count()`（`# 組織で絞らない: 組織で絞った get_object() の科目に属する行だけを数える` を直前に書く・I455）
  - `learner_count`: `UserSubjectAccess.objects.filter(subject=subject).count()`
- 件数の組み立ては `backend/problems/services/subject_deletion.py` の `get_subject_deletion_summary(*, subject: Subject) -> SubjectDeletionSummary`（`TypedDict`）に置く（Fat View にしない）
- `extend_schema(responses=SubjectDeletionSummarySerializer)` を付ける

### 4-3. 削除のサービス（Backend）
- `backend/problems/services/subject_deletion.py` `delete_subject(*, subject: Subject, deleted_by: User) -> SubjectDeletionSummary`:
  1. `transaction.atomic()` の中で、件数（4-2 と同じ）と、キャッシュを消す相手の利用者の ID（`UserSubjectAccess`・`QuizSession`・`SpacedRepetitionCard` のその科目の利用者の和）を先に集める
  2. `subject.delete()`（CASCADE で 1 の調査結果 4 の表がすべて消える）
  3. `transaction.on_commit` で、`subject_service.invalidate_cache(org_id)`・`cache_service.invalidate_problems_cache(subject_id)`・集めた利用者ごとの `invalidate_user_dependent_caches(user_id)` を呼ぶ（取り消されたときにキャッシュだけ消えないように）
  4. `logger.info("subject deleted subject_id=%s org_id=%s user_id=%s problems=%s answers=%s learners=%s", ...)`（科目名・個人情報は出さない・規約 §11）
- `SubjectViewSet.perform_destroy` は `delete_subject(subject=instance, deleted_by=self.request.user)` を呼ぶだけにする。応答は今のまま 204（本文なし）
- サーバーの側で科目名の入力を確かめることはしない（9 の判断）

### 4-4. 契約と型（Backend/Frontend）
- `backend/core/openapi.py` の `CONTRACT_PATHS` に `'/api/subjects/{id}/'` と `'/api/subjects/{id}/deletion-summary/'` を足す（`# I541: 科目の更新・削除・削除で消える件数`）
- `docs/runbooks/common-commands.md` の手順で `backend/openapi.yaml` と `frontend/src/types/api/schema.d.ts` を作り直す
- `frontend/src/types/api/index.ts` に `Subject`・`PatchedSubjectRequest`・`SubjectDeletionSummary` の短い名前を足す（schema の名前が違えば、作った名前に合わせる）

### 4-5. 画面の通信とフック（Frontend）
- `frontend/src/services/subjectService.ts` に足す:
  - `updateSubject(id: number, body: PatchedSubjectRequest): Promise<Subject>` → `PATCH /api/subjects/{id}/`
  - `deleteSubject(id: number): Promise<void>` → `DELETE /api/subjects/{id}/`
  - `getSubjectDeletionSummary(id: number): Promise<SubjectDeletionSummary>` → `GET /api/subjects/{id}/deletion-summary/`
  - 失敗は包まずに投げ直す（画面が `extractApiErrorMessage` で 400 の理由を読むため・`updateUserSubjects` と同じ）
- `frontend/src/hooks/useSubjectAdmin.ts`（新規）:
  - `useSubjectDeletionSummary(subjectId: number, enabled: boolean)`: `useQuery`。キー `['subjectDeletionSummary', subjectId]`・`staleTime: 0`（開くたびに最新の件数）
  - `useUpdateSubject()`・`useDeleteSubject()`: `useMutation`。成功で、学ぶ科目・選べる科目・ダッシュボードのキーを先頭の一致で `invalidateQueries` する（`['user-subjects']`・`['available-subjects']`・`DASHBOARD_OVERVIEW_KEY_ROOT`。前の 2 つは `userSubjectsKey(userId)`（`frontend/src/hooks/useUserSubjects.ts:17`）・`availableSubjectsKey(userId)`（`frontend/src/hooks/useAvailableSubjects.ts:12`）の先頭。利用者の ID を問わず消す）

### 4-6. ダイアログの部品（Frontend）
- `frontend/src/components/SubjectFormDialog.tsx`（新規）: 追加と編集で使う 1 つのダイアログ。props は `open`・`mode: 'create' | 'edit'`・`initialValues`・`saving`・`onClose`・`onSubmit(values)`。中身は今の追加のダイアログ（yup のスキーマ・科目名 100 文字・説明 500 文字・ラベル）をそのまま移す。題は `create` で「科目を追加」、`edit` で「科目を編集」。ボタンは「キャンセル」「保存」
- `frontend/src/components/SubjectDeleteDialog.tsx`（新規）: props は `open`・`subject: { id: number; name: string }`・`onClose`・`onDeleted`
  - 題: `科目「{name}」を削除`
  - 読み込み中: `CircularProgress` と「消えるものを確かめています」。「削除する」は `disabled`
  - 件数の取得に失敗: `Alert severity="error"`「削除で消えるものを確かめられませんでした。時間をおいてやり直してください」と「閉じる」だけ（削除は押せない）
  - 件数あり: `Alert severity="warning"`「この科目と、次のものがすべて削除されます。元に戻せません。」の下に 3 行
    - `問題: {problem_count} 問（削除済みの問題を含む）`
    - `解答の記録: {answer_count} 件`
    - `この科目を学んでいる人: {learner_count} 人`
  - `problem_count > 0 || answer_count > 0` のとき: `TextField`（ラベル「確認のため、科目名を入力してください」・補助の文 `「{name}」と入力すると削除できます`）。入力が科目名と完全に一致（前後の空白も含めて同じ文字列）するまで「削除する」は `disabled`
  - どちらも 0 のとき: 入力欄を出さず「削除してよろしいですか？」の文
  - ボタン: 「キャンセル」・「削除する」（`color="error"`・`variant="contained"`・削除中は `disabled`）
  - 成功: `toast.success('科目を削除しました')` → `onDeleted()`。失敗: `toast.error(extractApiErrorMessage(data, '科目の削除に失敗しました'))`、ダイアログは開いたまま
  - 閉じるたびに入力欄を空に戻す

### 4-7. 画面（Frontend）
- `frontend/src/pages/SubjectManagement.tsx`:
  - `DISABLED_TOOLTIP` と `disabled` を外す。編集のアイコン（ツールチップ「編集」）→ `SubjectFormDialog` を `edit` で開く。削除のアイコン（ツールチップ「削除」）→ `SubjectDeleteDialog` を開く
  - 追加のダイアログを `SubjectFormDialog`（`create`）に置き換える
  - 編集の保存: `useUpdateSubject` → 成功で `toast.success('科目を更新しました')`・閉じる・`fetchSubjects()`。失敗で `toast.error(extractApiErrorMessage(data, '科目の更新に失敗しました'))`（ダイアログは開いたまま）
  - 削除の成功: `fetchSubjects()`
  - 一覧の取り方（`useEffect` の中の取得）は変えない（9 の判断）
- `frontend/src/pages/SubjectDetail.tsx`:
  - 下の右のボタンを「編集」（`variant="outlined"`）と「削除」（`variant="outlined"`・`color="error"`）の 2 つにする
  - 編集の保存の成功: 表示している科目を応答の値に置き換える（トーストは一覧と同じ）
  - 削除の成功: `navigate('/subject-management')`
- 一般の利用者は、今のとおり両方の画面が「このページには組織管理者のみアクセスできます。」だけを出す（ボタンは出ない）

## 5. 実装手順（ステップ）
1. **未知の確かめ（先に）**: (a) `git log -S 近日対応予定` で固定した理由を確かめ、調査結果 8 に書く (b) 画像つきの問題がある科目を `subject.delete()` で消せるか（RESTRICT が止めないか）を pytest で確かめる → TC-B14。通らなければ、4-3 に「`ProblemMediaAsset` を先に消す」処理を足す形に計画を直してから進む（ステップ 2 以降はステップ 1 の後）
2. **更新の 400（縦の 1 本目）**: 4-1 → TC-B01〜B06・TC-B22
3. **削除の件数の API とサービス**: 4-2・4-3 → TC-B07〜B13・TC-B15〜B18・TC-B20・TC-B21
4. **契約と型**: 4-4（ステップ 3 の後）→ TC-B19・CI の API Types Up To Date
5. **画面**: 4-5・4-6・4-7（ステップ 4 の後）→ TC-F01〜F09
6. **E2E**: `e2e/tests/subject-management.spec.ts`（ステップ 5 の後）→ TC-E01
- 権限（4-2 の `get_permissions`）は、守る対象の action と同じステップ 3 で入れる

## 6. テスト計画
### 自動
- Backend（pytest・`backend/problems/tests/test_I541_subject_edit_delete.py`）: 更新（正常・同名 400・空の名前 400・401・403・他の組織 404）、件数（論理削除済みを含む数・0 件・401・403・他の組織 404）、削除（消えるもの・残るもの・401・403・他の組織 404 で何も消えない・画像つき・キャッシュが on_commit で消える）。詳細は auto_test の TC-B01〜B20
- Frontend（Vitest＋Testing Library・既存のとおりサービスの関数を `vi.mock` で差し替える）: `SubjectDeleteDialog`（件数の表示・科目名の入力まで押せない・0 件なら押せる・失敗の表示）、`SubjectFormDialog`（編集の初期値）、`SubjectManagement`（ボタンが押せる・一般の利用者にボタンが出ない）、`SubjectDetail`（編集で見出しが変わる・削除で一覧へ・一般の利用者にボタンが出ない）。TC-F01〜F09
- E2E（Playwright）: 管理者で科目を作る → 名前を変える → 一覧に新しい名前 → 削除（0 件なので入力なし）→ 一覧から消える。TC-E01
- 決定論ゲート: なし（守りたい振る舞いは pytest・Vitest・E2E が CI で毎回確かめる）
### 手動
- Claude が Playwright MCP で、開発の環境の画面を確かめる（編集・削除のダイアログ・科目名の入力で押せるようになる・クイズの科目選びとダッシュボードに新しい名前・詳細から消すと一覧へ戻る）。manual_test の 1〜7

## 7. ロールバック
- コードは PR を戻せば元に戻る（マイグレーションなし）
- 利用者が消した科目のデータは、コードを戻しても戻らない。本番の環境はまだ無い（開発の DB は `bash scripts/claude/db-backup.sh` の控えから戻す）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 管理者が押し間違いで、学習の記録ごと科目を消す | 件数と「元に戻せません」を見せ、記録があるときは科目名の入力が一致するまで押せない（設計確認メモ・案 B） | 回避 |
| R2: 他の組織の科目を ID で指して消す・件数を読む | 組織で絞った `get_queryset` からの `get_object()`（404）と `IsOrgAdmin`。TC-B05・B06・B10・B11・B16・B17 | 回避 |
| R3: 削除が途中で失敗して、半分だけ消えたデータが残る | `transaction.atomic` の中で消し、キャッシュは `on_commit` で消す | 回避 |
| R4: 別の科目の問題がこの科目の画像を参照していて、RESTRICT で削除が 500 になる | ステップ 1 で確かめる。起きても 1 つのトランザクションなので何も消えない。丁寧な知らせは後に回す（9 の表） | 回避 |
| R5: 削除の後も、他の人の画面のキャッシュに消えた科目が出る | 科目・問題・利用者ごとのキャッシュを消す（4-3）。画面のキャッシュは書き込みの後に `invalidateQueries`（4-5）。他の人のブラウザの中の古い表示は、次の読み直しで消える | 回避 |
| R6: 他の人がその科目のクイズを解いている最中に消され、クイズの画面が誤りになる | 幹を先に（I708）で後に回す（9 の表）。データは壊れない（回ごと消える） | 受け入れ |
| R7: 管理者が API を直接呼べば、科目名の入力なしで消せる | 管理者だけの操作で、画面からの押し間違いを防ぐのが目的（GitHub の削除と同じく画面の確かめ）。設計確認メモ（案 B・ユーザーが UI/UX の最適な形を任せた）の範囲 | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 削除は案 B（記録ごと物理削除・取り消せない）
- 確認のダイアログに、問題（論理削除済みを含む）・解答の記録・学ぶ科目にしている人の 3 つの数と「元に戻せません」を出す
- 問題か解答の記録が 1 件でもある科目は、科目名を打ち込んで一致するまで削除を押せない。どちらも 0 件なら通常の確認だけ
- 名前を変えても slug は変えない
- 「公式」の組織の科目も、その組織の管理者が同じ流れで消せる（特別な扱いはしない）
- 確認の画面の形・文言は「BP の観点で」「UI/UX 的に最適なもので」とユーザーが任せた（4-6・4-7 の文言は Claude が決めた。GitHub のリポジトリの削除の確認と同じ形）

Claude が決めた（技術的な選択と理由）:
- 件数は別の読み取りの API（`deletion-summary`）で取る — 一覧の応答に足すと、一覧のたびに 3 つの数え上げが走る。ダイアログを開いたときだけ数え、開くたびに最新にする
- 科目名の入力はサーバーで確かめない — 押し間違いを防ぐのは画面の確かめ（GitHub と同じ）。DELETE に本文を付けるのは HTTP の作法から外れ、クエリに科目名を載せるとログに残る（R7 で受け入れ）
- 削除の処理をサービス（`problems/services/subject_deletion.py`）に移す — 規約 §7（書き込みはサービス・トランザクションの境界はサービス）。件数・キャッシュ・ログを 1 か所にまとめる
- キャッシュは `transaction.on_commit` で消す — 取り消されたときにキャッシュだけ先に消えるのを防ぐ
- 更新の同名は `IntegrityError` を受けて 400 にする — 作成と同じ形・同じ文。シリアライザに一意の検証を足す案は、organization を項目に持たないので組み立てが増える
- 画面の一覧の取り方（`useEffect` の中の取得）は変えない — 今回の範囲（編集・削除）の外。新しく書くもの（件数の取得・更新・削除）は規約 §5 のとおり TanStack Query で書く
- フォームは yup のまま — Zod は未導入で、移行は #552（React 規約 §16 の表の差は、その行のイシューで直す）。`React.FC` の外し（#510）・`react-router-dom`（#562）も同じ理由で触らない。新しい部品は関数の部品で `React.FC` を使わない
- トーストは `react-hot-toast` を直接呼ぶ — `NotificationContext` が成功・失敗のトーストの関数を持たない（今の画面と同じ書き方）
- 追加と編集で 1 つのダイアログの部品にする — 一覧の画面が 292 行で、規約 §4 の 200 行を超えるため。同じ形のフォームを 2 つ書かない
- 画面のテストは既存のとおりサービスの関数を `vi.mock` で差し替える — MSW への移行は #511
- 決定論ゲートは置かない — 守りたい振る舞いは CI の pytest・Vitest・E2E が毎回確かめる（`plan-writing-rules.md`「決定論テストの対象の選び方」）

要件適合性・業務ロジック:
- 範囲は受け入れ条件の中（編集・削除・件数・権限）。問題の移し替え・論理削除・slug の付け替えは含まない
- 組織の範囲: 読むのも書くのも `request.user` の組織の科目だけ（`get_user_subjects` → `learning_org_id(user)`）。他の組織の科目は 404。組織の無い管理者は何も当たらず 404
- 状態の変わり方: 科目は「ある」→「無い」だけ。消した科目は戻らない

セキュリティ・BP:
- 入力の検証: 科目名・説明はシリアライザ（`max_length=100`・空の名前は 400）と画面の yup の両方。科目名の入力欄の値は比べるだけで送らない
- 認可: 新しい action も `get_permissions` で `[IsAuthenticated, IsOrgAdmin]`（規約 §6 の `get_permissions` の落とし穴を避ける）。最小権限
- 個人情報: 件数の応答は数だけ（人の名前・メールを返さない）。ログも ID と数だけ
- XSS: 科目名は React の文字として出す（`dangerouslySetInnerHTML` は使わない）。SQL: ORM だけ。CSRF: 今の JWT の API のまま
- 依存の追加: なし（pip-audit・npm audit の対象の変化なし）
- 検査の水準: bandit は MEDIUM 以上を直す（LOW は `# nosec` で理由つき）・npm audit は high/critical を直す
- 高リスクの判定: 当たる見込み（管理画面の変更・画面で止めても API を直接呼ぶと事故になりうる変更）。「必ず確かめる項目」を下に置く

P3/P5/P8（データ整合性・運用・コスト）: 10 に書く。外部の API・非同期の処理・新しいインフラは無いので 11・12 は無し
P6（性能・UX）: 13 に書く
P9（プライバシー）: 15 に書く

Danger Ops:
- Claude が行う危険操作: 無し（DB の操作は pytest の一時の DB・CI の E2E の中だけ）。開発の DB での画面の確かめ（manual_test 6）で消すのは、Claude がその確かめのために作った科目だけ。その前に `bash scripts/claude/db-backup.sh I541_before` で控えを取る
- 作る機能そのものが、利用者のデータを取り消せない形で消す: 影響範囲は 1 つの科目とその下の記録（4-3）。代替案は案 A（問題が無い科目だけ）・案 C（論理削除）で、設計確認メモで案 B に決まった。ロールバックは 7。押し間違いの防ぎ方は 4-6

一覧（台帳の残り）:
- 一覧の該当なし（実装対象のファイルに当たる行は無い。`FILE=-` の行は I223・I224 のハーネスの話で、このイシューと関係しない）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 他の人がクイズを解いている最中にその科目が消されたときの、クイズの画面の知らせ（今は誤りの表示になる） | #753 | 幹を先に（I708）。データは壊れない（R6） |
| 別の科目の問題がこの科目の画像を参照していて RESTRICT で消せないときの、丁寧な知らせ（ステップ 1 で起きると分かった場合だけ） | #753 | 幹を先に（I708）。1 つのトランザクションなので何も消えない（R4） |
| 利用者ごとの分析・統計・復習のキャッシュを消す処理がもとから効かない（django-redis の前置きの二重付与・`backend/core/cache_service.py:233` のコメントで「別イシュー」とされたまま）。科目の削除の後も、その人の統計に古い数がキャッシュの期限まで残りうる | #753 | このイシューの範囲の外の既存の不具合（キャッシュの全体の作り）。データは消えていて、期限で直る |
| 科目管理の一覧・詳細の取得を TanStack Query に移す（今は `useEffect` の中の取得） | #753 | 幹を先に（I708）。今回の範囲（編集・削除）の外で、今の取得で動いている |

## 10. データ整合性設計
- 制約: スキーマの変更なし。同名は既存の `unique_together = [['name', 'organization']]`（DB の制約）で止め、`IntegrityError` を 400 にする
- トランザクション: 削除は `delete_subject` の `transaction.atomic` 1 つ（件数の数え上げ・利用者の ID の収集・削除）。キャッシュは `on_commit`。更新は `transaction.atomic` の中で保存（同名の失敗で途中の書き込みを残さない）
- 冪等: 同じ科目の 2 回目の削除は 404（もう無い）。画面は 1 回目の成功でダイアログを閉じ、削除中はボタンを止める
- 同時更新: 2 人の管理者が同じ科目を同時に消すと、後の 1 人は 404 になり、データは 1 回だけ消える。同時に名前を変えると後の保存が勝つ（今の作成・更新と同じ）
- マイグレーション: なし

## 13. 性能・UX設計
- 件数は `count()` の 3 つ（インデックスのある外部キーで数える）。ダイアログを開いたときだけ。削除は Django の CASCADE の集め方（科目の下の行の数に比例）。今の利用の規模（1 科目で数百問・数千の解答）では問題にならない見込み
- 4 つの状態: 一覧・詳細は今のまま（読み込み中・空・データあり。取得の失敗はトースト）。削除のダイアログは読み込み中・失敗・件数ありを出し分ける（4-6）
- 確認の導線: 4-6（件数・元に戻せない・記録があれば科目名の入力）
- アクセシビリティ: MUI の `Dialog`（フォーカスの閉じ込め・Esc）。アイコンだけのボタンは `aria-label`（「編集」「削除」・今のまま）。入力欄は `TextField` の `label`。「削除する」が押せない理由は入力欄の補助の文で伝える

## 15. プライバシー・コンプライアンス設計
- 科目を消すと、その科目の学習者の解答の記録・復習のカード・苦手の分析が消える。消すのは、その記録を持つ組織の管理者（データの持ち主は組織・学校が管理者）だけ。何人分の記録が消えるかを押す前に見せる
- 件数の応答は数だけで、学習者の名前・メールは返さない。他の組織の数は返さない（404）
- 消した記録は戻らない（保持の期間の決まりは無い。本番の控えの扱いは本番の環境のイシューで決める）

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | 他の組織の管理者が、更新・削除・件数の取得のどれでも他の組織の科目に触れない（404）こと。TC-B05・TC-B10・TC-B16 が、他の組織の管理者の要求で 404 と、データが変わらないことを確かめているか |
| V2 | 1 | 読んで可 | 一般の利用者（role='user'）が、更新・削除・件数の取得のどれもできない（403）こと。新しい action の `deletion_summary` が `get_permissions` の管理者の一覧に入っていること。TC-B04・TC-B11・TC-B17 |
| V3 | 2 | 読んで可 | 削除のテストが、消えるもの（論理削除済みの問題・解答・回・カード・割り当て・画像）が無いことと、残るもの（同じ組織の別の科目・他の組織）が残ることの両方を数で確かめているか（TC-B12・TC-B13・TC-B14） |
| V4 | 3 | 読んで可 | 画面で、問題か解答があるときに科目名の入力が一致するまで「削除する」が押せないこと（TC-F03・TC-F04）。件数の取得に失敗したときに削除が押せないこと（TC-F06） |

## 計画変更記録
- 2026-12-10 fix-loop（マージ依頼の後のユーザーの確認）: 計画書の記載: [4-6・4-7「保存の失敗はトースト」・一覧の表は 5 列のまま] → 採った方法: 追加・編集のダイアログが保存を待ち、サーバーの欄の誤り（同名など）は既存の `fieldErrorsFrom` で科目名の欄の下に出し、欄に当たらない失敗だけトーストに出す（`onSubmit` は Promise を返す・`saving` の引数は消してフォームの `isSubmitting` で押せなくする）。sm 未満の幅では一覧の「説明」「登録日」の列を隠す — 理由: ユーザーの「BP の観点でベストなやり方で進めて」。入力の誤りは欄に出すのがフォームの BP（読み上げでも欄に結び付く）で、/signup・組織の情報と同じ形。スマホの幅で操作の列が切れて見えなかったため。受け入れ条件（同名は 400 で画面にその文が出る）は変えない。計画レビューのやり直し: 不要（見せ方の細部で、方式・範囲・受け入れ条件は変えない）
- 2026-12-10 plan-review: 計画書の記載: [TC-F02「無いか押せない」・キャッシュと詳細の画面の自動テストなし] → 採った方法: TC-F02 を `disabled` に固定し（4-6 にも書いた）、TC-B20（on_commit でキャッシュが消える）・TC-F09（詳細の画面）を足した — 理由: 計画レビューの Warning 3 件への対応。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-10 implement: 計画書の記載: [TC-B20「S2 のキャッシュは残る」「利用者の統計のキャッシュが None」] → 採った方法: TC-B20 を「問題の一覧のキャッシュが on_commit の後にだけ消える」の確かめに直し、利用者ごとのキャッシュの既存の不具合を後に回す項目に足した（調査結果 10） — 理由: 問題の一覧のキャッシュは科目を問わず全部消える作りで、利用者ごとのキャッシュの消し方は既存の不具合で効かないため、元の期待値は成り立たない。方式・範囲・受け入れ条件は変えない。計画レビューのやり直し: 不要（テストの期待値を実際の作りに合わせる直しだけ）
- 2026-12-10 implement（/simplify）: 計画書の記載: [4-3 の 1・3「キャッシュを消す相手の利用者の ID を集め、利用者ごとに `invalidate_user_dependent_caches` を呼ぶ」・4-5「`['user-subjects']`・`['available-subjects']` の先頭で消す」] → 採った方法: 利用者ごとのキャッシュの消去は呼ばない（集める処理も消した）。問題の一覧のキャッシュは既存の `invalidate_problem_dependent_caches(subject_id)` で消す。キーの先頭は `USER_SUBJECTS_KEY_ROOT`（`frontend/src/hooks/useUserSubjects.ts`）・`AVAILABLE_SUBJECTS_KEY_ROOT`（`frontend/src/hooks/useAvailableSubjects.ts`）として書き出して使う。同名の文は `backend/problems/views.py` の定数 `DUPLICATE_SUBJECT_NAME` にした — 理由: 利用者ごとの消去はもとから効かない（調査結果 10）うえに、1 人ごとにキャッシュ全体を 3 回走査する同期の処理で、効かない走査の費用だけが人数に比例して増えるため（直しは後に回す項目の行のとおり）。キーの先頭を文字で写すと、元の名前を変えたときに黙って効かなくなるため。方式・範囲・受け入れ条件は変えない。計画レビューのやり直し: 不要（実装の整理）
- 2026-12-10 design-security-review: 計画書の記載: [共有の科目・書き換えられない項目のテストなし] → 採った方法: TC-B21（組織の無い共有の科目は更新・件数・削除のどれも 404）・TC-B22（本文の organization・slug は無視される）を足した — 理由: セキュリティ設計レビューの Medium 2 件の守りを、今の設計のまま CI で確かめるため。計画レビューのやり直し: 不要（findings への対応の追記だけ）

## レビュー結果
- [20261210_1147 判定: ✅ 完了](../../reviews/closed/I541_plan_review_20261210_1147.md)

## セキュリティレビュー結果

**実施日**: 2026-12-10

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | 認証・認可 | 新しい action `deletion_summary` を `get_permissions` の管理者の一覧に入れ忘れると、一般の利用者が他人の学習の人数を読める（`get_permissions` は `@action(permission_classes=...)` を上書きする・Django 規約 §6） | 必須: `get_permissions` の管理者の一覧に `'deletion_summary'` を入れる。`@action` 側の `permission_classes` に頼らない。TC-B11 |
| Medium | マルチテナント | 組織の無い共有の科目（`organization=None`）を、どの組織の管理者でも消せると、全組織の学習の記録が消える | 必須: 対象は `get_queryset()`（`subject_service.get_user_subjects` → `organization=learning_org_id(user)`）からだけ取る。`Subject.objects.get(pk=...)` で取り直さない。TC-B21 |
| Medium | 入力検証 | 更新の本文で `organization`・`slug` を書き換えて、科目を他の組織へ移す（項目の書き換え） | 禁止: `SubjectSerializer` の書ける項目に `organization`・`slug`・`group` を足さない（`fields` は今の `id, name, description, problem_count, created_at, updated_at` のまま）。TC-B22 |
| Low | 入力検証 | 説明（`TextField`）に API では長さの上限が無い（画面だけ 500 文字） | 今の作成と同じ。今回は変えない（管理者だけの操作で、量で悪用する対策は幹を先に・I708） |
| Low | 機密情報 | 件数の応答とログに、学習者の名前・メール・科目名が載る | 禁止: 応答は 3 つの数だけ。ログは ID と数だけ（`%s` の引数）。科目名を出さない |
| Low | OWASP Top 10 | 科目名を確認のダイアログ・補助の文に出すときの XSS | React の文字として出す（`dangerouslySetInnerHTML` を使わない）。SQL は ORM だけ。CSRF は今の JWT のヘッダーのまま |
| なし | ファイル操作 | 画像は DB に保存（`MediaAssetContent` は `MediaAsset` から CASCADE・`backend/problems/models.py:375`）。ディスクのファイルの削除・パスの組み立ては無い | なし |
| なし | 外部通信 | 外部 API・Webhook は無い | なし |
| なし | 依存ライブラリ | 新しい依存は無い | なし |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `DELETE /api/subjects/{id}/` | 他の組織の管理者 | 他の組織の科目の ID を順に指して消す | 404 で、何も消えない | Yes: TC-B16 | No | なし | High |
| 2 | `DELETE /api/subjects/{id}/` | 一般の利用者 | 自分の組織の科目を消す | 403 で、何も消えない | Yes: TC-B17 | No | なし | High |
| 3 | `GET /api/subjects/{id}/deletion-summary/` | 一般の利用者・他の組織の管理者 | 学習者の人数・解答の数を読む | 403・404 | Yes: TC-B10・TC-B11 | No | なし | Medium |
| 4 | `PATCH /api/subjects/{id}/` | 管理者 | 本文の `organization`・`slug` で科目を他の組織へ移す | 書ける項目は名前と説明だけ | Yes: TC-B22 | No | なし | Medium |
| 5 | 更新・件数・削除 | どの組織の管理者 | 組織の無い共有の科目を指す | 404 | Yes: TC-B21 | No | なし | Medium |
| 6 | `DELETE /api/subjects/{id}/` | 未認証 | 消す | 401 | Yes: TC-B18 | No | なし | Medium |
| 7 | `DELETE /api/subjects/{id}/` | 管理者 | 画面を通さず API を直接呼び、科目名の入力なしで消す | 自分の組織の科目だけ（管理者の権限の範囲） | No | No | 計画 8 の R7（受け入れ・設計確認メモの範囲） | Low |
| 8 | 削除の確認のダイアログ | 管理者 | 科目名に `<script>` などを入れた科目を作り、確認のダイアログを開く | 文字として出る | No（フレームワークが既定で守る・`plan-writing-rules.md`「決定論テストの対象の選び方」） | Yes: レビューで `dangerouslySetInnerHTML` が無いことを見る | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 2件 |
| Medium  | 3件 | 4件 |
| Low     | 3件 | 2件 |

（シナリオの High 2 件は、守る条件が今の設計〔`IsOrgAdmin`・組織で絞った `get_queryset`〕で保証され、TC-B16・TC-B17 で確かめる。設計上の未対処は無い）

### 残余リスク処遇
（retro 段階で決定する）
