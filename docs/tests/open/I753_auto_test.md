# I753 自動テスト: 科目の更新・削除の後に古い表示を残さない

実行コマンド（例）: `docker compose exec -T backend pytest core/tests/test_I753_user_cache_invalidation.py problems/tests/test_I753_subject_caches.py problems/tests/test_I541_subject_edit_delete.py` / `docker compose exec -T frontend npx vitest run src/hooks/__tests__/useSubjectAdmin.test.tsx src/pages/__tests__/SubjectManagement.test.tsx src/pages/__tests__/SubjectDetail.test.tsx src/components/__tests__/SubjectDeleteDialog.test.tsx src/components/__tests__/SubjectFormDialog.test.tsx src/pages/__tests__/QuizSession.test.tsx`（どれも CI が PR ごとに流す）

結果:
- backend: CI で合格（PR #754・12-10）。12-11 の変更は frontend だけ
- frontend: CI で合格（12-11・bf7d61a6）。手元で関係するテスト 61 件が合格（下の実行記録）

## 共通の前提（Backend）
- テストは本物の Redis を使う（`core/settings_test.py`・並列のプロセスごとに DB を分ける）。各テストの前後に `caches['default']`・`caches['analytics']`・`caches['problems']` を `clear()` する
- 組織 A・組織 B。A の管理者 `admin_a`、A の学ぶ人 `learner_a`（S1 の問題の復習のカードを持つ）、A の学ぶ人 `other_a`（S2 の問題のカードだけを持つ）、B の学ぶ人 `learner_b`（B の科目 T1 の問題のカードを持つ）
- A の科目 `S1`（名前「科目1」・問題 2 問）・`S2`（名前「科目2」・問題 1 問）、B の科目 `T1`（問題 1 問）
- カードは `SpacedRepetitionCard(user, problem, next_review_date=過去の時刻, is_active=True)` で作る
- エラーの本文は `{"error": {"main_message", "sub_message", "details"}}` の形

## Backend（`backend/core/tests/test_I753_user_cache_invalidation.py`）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-B01 | 利用者の ID 1 と 12（番号の頭が同じ・キャッシュの関数に数をそのまま渡す。利用者の行は要らない）について、`cache_service.set_spaced_repetition_cache(uid, 'due_cards_20_org1', [...])`・`set_statistics_cache(uid, 'spaced_repetition', {...})`・`set_analytics_cache(uid, 'progress', {...})` を入れる。`invalidate_user_dependent_caches(1)` を呼ぶ | 1 の 3 つの `get_*_cache` が `None`。12 の 3 つは入れた値のまま。直す前のコード（パターンに KEY_PREFIX つき）では 1 の値が残って落ちる（再発防止・FG） |
| TC-B09 | `cache_service._generate_key('statistics', uuid.UUID(...), 'spaced_repetition')` と、キーに入らない型（`object()`・位置引数の `None`）を渡す | UUID のときキーが `statistics_<uuid の文字列>_spaced_repetition`。`object()`・`None` のとき `TypeError`（位置引数の `None` を黙って捨てない。キーワード引数の `subject_id=None` は今までどおり `subject_id_None`）。FG: 直す前は UUID が落ちて `statistics_spaced_repetition` になり落ちる |
| TC-B02 | `invalidate_analytics_cache(uid, 'progress')`（種類つき）を呼ぶ。同じ利用者の `analytics` の `progress` と `summary` を入れておく | `progress` が `None`、`summary` は残る |

## Backend（`backend/problems/tests/test_I753_subject_caches.py`）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-B03 | `learner_a` が `GET /api/study/spaced-repetition/due_cards/` を 1 回呼んで取り置きを作る → `admin_a` が `PATCH /api/subjects/{S1}/` に `{"name": "科目1改"}`（`django_capture_on_commit_callbacks(execute=True)`）→ `learner_a` がもう一度 `due_cards` を呼ぶ | PATCH は 200。2 回目の `due_cards` の `cards[*].problem.subject_name` が全部「科目1改」（「科目1」が無い）。直す前のコードでは取り置きの「科目1」が残って落ちる（FG） |
| TC-B04 | `learner_a` が `due_cards` と `GET /api/study/spaced-repetition/user_statistics/` を 1 回ずつ呼ぶ（`total_cards == 3`: S1 の 2 枚・S2 の 1 枚）→ `admin_a` が `DELETE /api/subjects/{S1}/`（`execute=True`）→ もう一度両方を呼ぶ | DELETE は 204。2 回目の `due_cards` の `count == 1`（S2 のカードだけ）・`user_statistics` の `total_cards == 1`（FG: 直す前は 3 のまま） |
| TC-B05 | TC-B03 の前に、`other_a`（S1 のカード無し）と `learner_b`（組織 B）の `due_cards` の取り置きを作っておく（`cache_service.get_spaced_repetition_cache` で入っていることを確かめる）→ S1 を PATCH | `other_a`・`learner_b` の取り置き（`get_spaced_repetition_cache`）が残る（消す相手は S1 のカードを持つ人だけ・ほかの組織に当たらない） |
| TC-B06 | `learner_a` が科目を指定しない回（`QuizSession(subject=None, total_problems=3)`）で S1 の問題 1 問・S2 の問題 1 問に答える（`submit_answer`。1 問正解）→ `admin_a` が S1 を DELETE | 回が残り、`total_problems == 3`・`completed_problems == 2`・`correct_answers == 1` のまま（数え直さない）。回の解答は S2 の 1 件だけになる |
| TC-B08 | `other_a`（S2 の 1 枚）が先に `due_cards` を呼び、組織 B の `learner_b`（1 枚）が先に `user_statistics` を呼ぶ → `learner_a`（3 枚）が両方を呼ぶ | `learner_a` の `due_cards` の `count == 3`・`user_statistics` の `total_cards == 3`（ほかの人の取り置きを返さない）。FG: 直す前は `count == 1`（other_a の取り置き）で落ちることを確かめた |
| TC-B07 | `S2` の問題が、S1 の画像（`MediaAsset(subject=S1)`）を `ProblemMediaAsset` で参照している。`admin_a` が `DELETE /api/subjects/{S1}/` | 409。`error.main_message == "操作を完了できません"`・`error.sub_message == "ほかの科目の問題がこの科目の画像を使っているため、削除できません"`。`Subject`（S1）・S1 の問題 2 問・S1 の解答・`MediaAsset`（subject=S1）・S2 の問題の件数が削除の前と同じ（何も消えない）。直す前のコードでは 500 で落ちる（FG） |

既存のテストで守るもの（変えない）: 権限・組織の境界（`problems/tests/test_I541_subject_edit_delete.py` の TC-B04〜B06・B15〜B18・B21・`test_I104_subject_authz.py`）、削除の取り置きの消去が確定の後であること（I541 の TC-B20）。

## 共通の前提（Frontend）
- API は今のテストと同じく `vi.mock` で差し替える（`services/subjectService`・`services/api`）。トーストは `react-hot-toast` を `vi.mock`
- `useAuth` は `vi.mock` で `{ user: { id: 'u1', role: 'admin', organization_name: '組織A' } }`

## Frontend

| TC | ファイル | 内容 | 期待値 |
|---|---|---|---|
| TC-F01 | `src/hooks/__tests__/useSubjectAdmin.test.tsx`（新規） | `QueryClient` に `['dashboard', 'analytics', 'u1', 30, null]`・`['dashboard', 'getting-started', 'u1']`・`['dashboard', 'overview', 'u1', 'all']`・`['org-subjects', 'u1']`・`['user-subjects']` のデータを入れる。`useUpdateSubject` で更新（成功）→ 同じく `useDeleteSubject` で削除（成功） | どちらの後も、入れた 5 つのクエリの `isInvalidated` が true（`queryClient.getQueryState(key)?.isInvalidated`）。FG: 直す前（`['dashboard', 'overview']` だけ）では analytics と getting-started が false で落ちる |
| TC-F02 | 同上 | `['org-subjects', 'u1']` のクエリを、`queryFn` が解決しない Promise（`new Promise(() => {})`）の `useQuery` で読み込んでおく（取り直しが終わらない状態）。`updateSubject` は応答を返す。`await result.current.mutateAsync(...)` を呼ぶ | `mutateAsync` が取り直しの終わりを待たずに解決する（F10）。`['subject-detail', 'u1', 1]` のデータが応答の値になる |
| TC-F03 | `src/pages/__tests__/SubjectManagement.test.tsx` | `getOrgSubjects` が [科目1] を返す → 「科目を追加」で追加を保存（`createSubject` 成功）／編集を保存（`updateSubject` 成功） | 保存の後に `getOrgSubjects` がもう一度呼ばれる（手で取り直さず、キャッシュを捨てたことで取り直す）。表に新しい名前が出る |
| TC-F04 | 同上 | `getOrgSubjects` が失敗（500） | `role="alert"` に「科目一覧の取得に失敗しました」 |
| TC-F05 | `src/pages/__tests__/SubjectDetail.test.tsx` | (a) `getSubject` が 404 (b) 500 (c) 成功（科目1） | (a) 「科目が見つかりません。」と「科目一覧に戻る」 (b) `role="alert"` に「科目情報の取得に失敗しました」 (c) 名前「科目1」が出る |
| TC-F06 | `src/components/__tests__/SubjectFormDialog.test.tsx` | 編集の保存が 400 で `error.details` に `{"name": ["同名の科目が既に存在します"], "non_field_errors": ["ほかの誤り"]}` | 科目名の欄の下に「同名の科目が既に存在します」、`toast.error` が「ほかの誤り」で 1 回呼ばれる。FG: 直す前は `toast.error` が呼ばれず落ちる |
| TC-F07 | 同上 | 保存の通信中（`onSubmit` が終わらない Promise）に、背景（`.MuiBackdrop-root`）をクリック | `onClose` が呼ばれず、ダイアログ（`role="dialog"`）が残る。FG: `close` の `isSubmitting` の判定を外すと落ちる（キャンセルの `disabled` では守られない経路） |
| TC-F08 | `src/components/__tests__/SubjectDeleteDialog.test.tsx` | 削除の通信中（`deleteSubject` が終わらない Promise）に、背景をクリック | `onClose` が呼ばれず、ダイアログが残る。FG: `close` の `deletion.isPending` の判定を外すと落ちる |
| TC-F09 | 同上 | `deleteSubject` が 409 で `{"error": {"main_message": "操作を完了できません", "sub_message": "ほかの科目の問題がこの科目の画像を使っているため、削除できません", "details": {}}}` | `toast.error` が「ほかの科目の問題がこの科目の画像を使っているため、削除できません」で呼ばれ、`onDeleted` は呼ばれず、ダイアログが残る |
| TC-F10 | `src/pages/__tests__/QuizSession.test.tsx` | 科目を指定した回で問題を出した後、`POST /api/quiz/{id}/submit_answer/` が 404、続く `GET /api/quiz/{id}/` も 404 | `toast.error` が「この科目は削除されたため、クイズを続けられません」で呼ばれ、`navigate('/dashboard')`。「回答の送信に失敗しました」は呼ばれない。回の取り直しは `skipErrorToast: true` で呼ぶ（共通の通知を出さない）。同じく `next_problem` が 404・回の取り直しも 404 のときも同じ文と移動。FG: 直す前は「回答の送信に失敗しました」で落ちる |
| TC-F11 | 同上 | `next_problem` が 404、回の取り直し（`GET /api/quiz/{id}/`）は 200（問題が 1 問も無い科目） | `toast.error` が「この科目には問題が登録されていません」・`navigate('/dashboard')`（今までどおり） |
| TC-F12 | `src/services/__tests__/subjectService.test.ts` | `SubjectService.deleteSubject(7)` を呼ぶ（`apiClient` をモック） | `apiClient.delete` が `('/api/subjects/7/', { skipErrorToast: true })` で呼ばれる（共通の通知を止め、削除の失敗の知らせはダイアログの 1 つだけ）。FG: `skipErrorToast` を外すと落ちる（確かめた） |
| TC-F13 | `src/pages/__tests__/SubjectManagement.test.tsx`・`src/pages/__tests__/SubjectDetail.test.tsx` | 一覧の取得（`getOrgSubjects`）・詳細の取得（`getSubject`）が 1 回目は失敗（404 以外）、2 回目は成功 | 失敗の `Alert` に「再読み込み」ボタンがあり、押すと取得が 2 回目に呼ばれ、表（一覧は「科目1」の行・詳細は見出し「科目1」）が出る。詳細の 404 のときは「再読み込み」ボタンが無い。FG: 直す前はボタンが無く落ちる |
| TC-F14 | `src/pages/__tests__/QuizSession.test.tsx` | 次の問題の取得・答えの送信 | `apiClient.get` が `('/api/quiz/test-session-id/next_problem/', { skipErrorToast: true })`、`apiClient.post` が `('/api/quiz/test-session-id/submit_answer/', <本文>, { skipErrorToast: true })` で呼ばれる（画面が知らせを必ず出す通信は共通の通知を止める）。FG: 直す前は指定が無く落ちる |
| TC-F15 | `src/services/__tests__/subjectService.test.ts` | `SubjectService.getOrgSubjects()`・`SubjectService.getSubject(7)` を呼ぶ（`apiClient` をモック） | `apiClient.get` が `('/api/organizations/subjects/', { skipErrorToast: true })`・`('/api/subjects/7/', { skipErrorToast: true })` で呼ばれる（科目管理の画面が失敗を画面の中に出すので、共通の通知を止める）。FG: 直す前は指定が無く落ちる |

## 決定論ゲート（自動実走）
<!-- このイシューの守りは pytest・Vitest（CI が PR ごとに流す）に置く。手順書の文言の確かめは無いのでゲートは無い -->

## 再発防止記録

### fix-loop 1 回目（コードレビュー F1・2026-12-10）
- なぜ失敗したか: 科目を消せないとき（409）に、削除のダイアログの決まった文のトーストと、通信の層の共通の通知「予期しないエラーが発生しました」が重なって出た。ダイアログは失敗の知らせを必ず自分で出すのに、削除の通信が `skipErrorToast` を付けていなかった。TC-F09 はサービスをモックしたので、共通の通知の経路を通らず捕まえられなかった
- 何を変えたか: `SubjectService.deleteSubject` の DELETE に `{ skipErrorToast: true }` を付けた。TC-F12 を足した
- セキュリティ上の考慮点: 通知だけを止める。認証の失敗（401 の延長・ログイン画面への移動）は別の処理で変わらない。例外は呼ぶ側に届き、ダイアログはサーバーの文か「科目の削除に失敗しました」を出すので、知らせが消えることは無い
- 次回どう防ぐか: 画面が失敗の知らせを自分で出す通信は、サービス層で `skipErrorToast` を付け、サービス層のテストでその指定を確かめる（画面のテストはサービスをモックするので、共通の通知の重なりを捕まえられない）
- 確かめた結果: `subjectService.test.ts`・`SubjectDeleteDialog.test.tsx`・`SubjectManagement.test.tsx`・`SubjectDetail.test.tsx`・`useSubjectAdmin.test.tsx` の 24 件が通った。TC-F12 は `skipErrorToast` を外すと落ちることを確かめ、元に戻した

## 実行記録
| 日時 | コマンド | 終了コード | 備考 |
|---|---|---|---|
| 2026-12-10 19:05 | `bash scripts/claude/gate-check.sh I753` | 0 | GATE_CHECK: OK（コードレビュー・敵対的レビューとも OK） |
| 2026-12-10 19:00 | CI（PR #754・`code-review.sh` が待った） | 0 | CI_WAIT: OK。pytest・Vitest・E2E は CI が正（決定論ゲートの宣言は無いので test-gate で流すものは無い） |
| 2026-12-11 21:50 | `docker compose exec -T -e CI=true frontend npm test -- <subjectService・useSubjectAdmin・SubjectManagement・SubjectDetail・QuizSession の各テスト>` | 0 | 61 件合格。直す前は TC-F13・F14・F15 が落ちた。TC-F13 の「404 では出さない」は失敗注入で落ちた |
| 2026-12-11 21:51 | CI（PR #754・`code-review.sh` が待った） | 0 | CI_WAIT: OK |
| 2026-12-11 21:58 | `bash scripts/claude/gate-check.sh I753` | 0 | GATE_CHECK: OK（コードレビュー 21:51・敵対的レビュー 21:57 とも OK） |
