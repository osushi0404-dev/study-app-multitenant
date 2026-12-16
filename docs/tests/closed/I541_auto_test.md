# I541 自動テスト: 科目の編集・削除を画面につなぐ

実行コマンド（例）: `docker compose exec -T backend pytest problems/tests/test_I541_subject_edit_delete.py` / `docker compose exec -T frontend npx vitest run src/components/__tests__/SubjectDeleteDialog.test.tsx src/components/__tests__/SubjectFormDialog.test.tsx src/pages/__tests__/SubjectManagement.test.tsx src/pages/__tests__/SubjectDetail.test.tsx` / E2E は CI

結果:
- backend: 実装前のため未実行
- frontend: 実装前のため未実行

## 共通の前提（Backend）
- 組織 A・組織 B。A の管理者 `admin_a`（role='admin'）・A の一般の利用者 `user_a`（role='user'）・B の管理者 `admin_b`
- A の科目 `S1`（名前「科目1」・slug `subj-1`）・`S2`（名前「科目2」）、B の科目 `T1`
- 要求は `/api/subjects/` を使う。エラーの本文は `{"error": {"main_message", "sub_message", "details"}}` の形

## Backend（`backend/problems/tests/test_I541_subject_edit_delete.py`）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-B01 | `admin_a` が `PATCH /api/subjects/{S1}/` に `{"name": "科目1改", "description": "説明"}` | 200。本文の `name == "科目1改"`・`description == "説明"`。DB の `S1.slug == "subj-1"`（変わらない）。続く `GET /api/subjects/` の名前に「科目1改」がある（キャッシュが消えている） |
| TC-B02 | `admin_a` が `S1` の名前を `S2` と同じ「科目2」に PATCH | 400。`error.details.name == ["同名の科目が既に存在します"]`。DB の `S1.name == "科目1"` のまま（直す前のコードでは 500 になる再発防止） |
| TC-B03 | `admin_a` が `{"name": ""}` を PATCH | 400。`error.details` に `name` がある。DB は変わらない |
| TC-B04 | `user_a` が `S1` を PATCH | 403。DB は変わらない |
| TC-B05 | `admin_b` が `S1` を PATCH | 404。DB は変わらない |
| TC-B06 | 認証なしで `S1` を PATCH | 401 |
| TC-B07 | `S1` に問題 2 問（うち 1 問は `is_deleted=True`）・解答 3 件（2 人の回）・学ぶ科目の割り当て 2 人。`admin_a` が `GET /api/subjects/{S1}/deletion-summary/` | 200。本文が `{"problem_count": 2, "answer_count": 3, "learner_count": 2}` と一致 |
| TC-B08 | 何も無い `S2` の件数 | 200。`{"problem_count": 0, "answer_count": 0, "learner_count": 0}` |
| TC-B09 | 認証なしで件数 | 401 |
| TC-B10 | `admin_b` が `S1` の件数 | 404 |
| TC-B11 | `user_a` が `S1` の件数 | 403 |
| TC-B12 | TC-B07 の `S1` に、復習のカード・苦手の分析（`LearningWeakness`）・分野（`Field`）を足す。`admin_a` が `DELETE /api/subjects/{S1}/` | 204。`Subject`（id=S1）・`Problem`（論理削除済みを含む・subject=S1）・`QuizAnswer`（problem__subject=S1）・`QuizSession`（subject=S1）・`SpacedRepetitionCard`（problem__subject=S1）・`UserSubjectAccess`（subject=S1）・`LearningWeakness`（subject=S1）・`Field`（subject=S1）の件数がすべて 0 |
| TC-B13 | TC-B12 と同時に、`S2` に問題 1 問・解答 1 件、`T1` に問題 1 問を作っておく | 削除の後も `S2` の問題 1・解答 1・`T1` の問題 1 が残る（数で確かめる）。続く `GET /api/subjects/` に `S1` が無く `S2` はある |
| TC-B14 | 画像つきの問題（`MediaAsset`〔subject=S1〕＋`ProblemMediaAsset`）がある `S1` を `admin_a` が DELETE（ステップ 1 の未知の確かめ） | 204。`MediaAsset`（subject=S1）・`ProblemMediaAsset`（problem__subject=S1）が 0（`RestrictedError` にならない） |
| TC-B15 | 削除の後、同じ `S1` をもう一度 DELETE | 404 |
| TC-B16 | `admin_b` が `S1` を DELETE | 404。`S1` と問題・解答の件数は変わらない |
| TC-B17 | `user_a` が `S1` を DELETE | 403。`S1` と問題・解答の件数は変わらない |
| TC-B18 | 認証なしで `S1` を DELETE | 401。`S1` は残る |
| TC-B20 | 削除の前に、`S1` の問題の一覧のキャッシュ（`cache_service.set_problems_cache([...], subject_id=S1)`）を入れておく。(a) `django_capture_on_commit_callbacks(execute=False)` の中で `admin_a` が `S1` を DELETE (b) 別の科目で、`execute=True` の中で DELETE | (a) 204 で、確定の前（callbacks を流す前）はキャッシュが残り、callbacks が 1 つ以上たまっている (b) 204 の後、そのキャッシュの取得が `None`（on_commit で消えた） |
| TC-B21 | 組織の無い共有の科目 `G`（`organization=None`）に問題 1 問。`admin_a` が `G` を PATCH・`deletion-summary` を GET・DELETE（design-security-review） | どれも 404。`G` と問題 1 問が残り、名前も変わらない |
| TC-B22 | `admin_a` が `S1` を PATCH し、本文に `{"name": "科目1", "organization": <組織 B の id>, "slug": "evil"}` を入れる（design-security-review・項目の書き換え） | 200。DB の `S1.organization_id` は組織 A のまま、`S1.slug == "subj-1"` のまま |
| TC-B23 | （fix-loop F1）`S1` の問題一覧のキャッシュを作る → `admin_a` が `S1` の名前を PATCH（確定の後の処理を実行） | 200。`cache_service.get_problems_cache(subject_id=S1.id)` が `None` |
| TC-B19 | `backend/openapi.yaml` に `/api/subjects/{id}/` と `/api/subjects/{id}/deletion-summary/` が入る（既存の `core/tests/test_I493_openapi_contract.py` が、作り直し忘れを止める） | 既存のテストが通る |

## Frontend（Vitest＋Testing Library・サービスの関数を `vi.mock` で差し替える）

| TC | ファイル | 内容 | 期待値 |
|---|---|---|---|
| TC-F01 | `frontend/src/components/__tests__/SubjectDeleteDialog.test.tsx` | 件数 `{problem_count: 3, answer_count: 12, learner_count: 5}` で開く | 「問題: 3 問（削除済みの問題を含む）」「解答の記録: 12 件」「この科目を学んでいる人: 5 人」「元に戻せません」の文が出る |
| TC-F02 | 同上 | 件数の取得中 | 「消えるものを確かめています」が出て、`getByRole('button', {name: '削除する'})` が `disabled` |
| TC-F03 | 同上 | 件数 `{3, 12, 5}`・科目名「科目1」。入力欄に「科目」と打つ | `getByRole('button', {name: '削除する'})` が `disabled`。「科目1」まで打つと押せるようになる |
| TC-F04 | 同上 | 件数 `{0, 1, 0}`（解答だけある） | 入力欄（ラベル「確認のため、科目名を入力してください」）が出て、「削除する」は `disabled` |
| TC-F05 | 同上 | 件数 `{0, 0, 0}` | 入力欄が無く「削除してよろしいですか？」が出て、「削除する」を押すと `deleteSubject(科目の id)` が 1 回呼ばれ、`onDeleted` が呼ばれる |
| TC-F06 | 同上 | 件数の取得が失敗 | 「削除で消えるものを確かめられませんでした」が出て、「削除する」が無い |
| TC-F10 | 同上（fix-loop F2） | 件数 `{0, 0, 0}`・`deleteSubject` が終わらない → 「削除する」を押す → Esc | 「キャンセル」が `disabled`、`onClose` が呼ばれない |
| TC-F11 | `frontend/src/components/__tests__/SubjectFormDialog.test.tsx`（fix-loop U1） | `mode="edit"` で「保存」→ `onSubmit` が 400 `{error: {details: {name: ["同名の科目が既に存在します"]}}}` で失敗／欄に当たらない失敗（`Error('network')`・`mode="create"`） | 科目名の欄の説明が「同名の科目が既に存在します」・`aria-invalid="true"`、ダイアログは開いたまま、`toast.error` は呼ばれない／`toast.error('科目の追加に失敗しました')` |
| TC-F12 | 同上（fix-loop F8） | `onSubmit` が終わらない → 「保存」→ Esc | 「キャンセル」が `disabled`、`onClose` が呼ばれない |
| TC-F07 | `frontend/src/components/__tests__/SubjectFormDialog.test.tsx` | `mode="edit"`・初期値 `{name: "科目1", description: "説明"}` で開く | 題が「科目を編集」、科目名の欄が「科目1」、説明の欄が「説明」。名前を変えて「保存」で `onSubmit` が `{name: "科目1改", description: "説明"}` で呼ばれる |
| TC-F09 | `frontend/src/pages/__tests__/SubjectDetail.test.tsx` | 管理者で科目「科目1」の詳細を開く → 「編集」で名前を「科目1改」にして保存（`updateSubject` が名前「科目1改」の科目を返す）／「削除」→ 件数 `{0,0,0}` で「削除する」／一般の利用者で開く | 保存の後、見出しが「科目1改」になる。削除の後、`MemoryRouter` の `/subject-management` の目印の文が出る（一覧へ移った）。一般の利用者: 「このページには組織管理者のみアクセスできます。」が出て、編集・削除のボタンが無い |
| TC-F08 | `frontend/src/pages/__tests__/SubjectManagement.test.tsx` | 管理者で 1 科目の一覧 → 「編集」のボタン／一般の利用者で開く | 管理者: `getByRole('button', {name: '編集'})`・`{name: '削除'}` が押せる（`disabled` でない）。一般の利用者: 「このページには組織管理者のみアクセスできます。」が出て、編集・削除のボタンが無い |

## E2E（Playwright・`e2e/tests/subject-management.spec.ts`）

| TC | 内容 | 期待値 |
|---|---|---|
| TC-E01 | `e2e_user_a@example.com`（組織の管理者）でログイン → `/subject-management` → 「科目を追加」で `E2E科目-<時刻>` を作る → その行の「編集」で名前を `E2E科目改-<時刻>` に → 保存 → その行の「削除」→ 件数 0 のダイアログで「削除する」 | 保存の後、一覧に `E2E科目改-<時刻>` が出て元の名前は無い。削除の後、一覧にその名前が無い |

## 決定論ゲート（自動実走）
<!-- 決定論ゲートは置かない（計画書 9: 守りたい振る舞いは CI の pytest・Vitest・E2E が毎回確かめる） -->

## 実行記録
- 2026-12-10 12:24 test-gate: `bash scripts/claude/gate-check.sh I541` → exit 0（GATE_CHECK: OK）。決定論ゲートは無し。pytest・Vitest・E2E は CI（PR #752・コミット 2abe0d37）が全部成功（review-gate の CI_WAIT: OK）。手元では流し直していない

## 再発防止記録

### 2026-12-10 fix-loop: CI の Backend Tests（I446 の経路の表）
- なぜ失敗したか: `GET /api/subjects/{id}/deletion-summary/`（と `/api/organizations/subjects/` の同じ経路）を足したのに、`backend/core/tests/test_I446_cross_api_tenant_isolation.py` の `ROUTE_TABLE` に載せなかった。手元で流したテストに I446 を入れていなかった
- 何を変えたか: `ROUTE_TABLE` の科目の節に `GET {prefix}<pk>/deletion-summary/`: `[_detail("subject", "org_admin")]` を足した（他組織・共有の科目は存在しない番号と同じ 404、自組織は 200）
- セキュリティ上の考慮点: 経路は前から組織で絞った get_queryset と IsOrgAdmin で守られている（TC-B08・B09）。横断のテストでも同じ境界を確かめるようになった
- 次回どう防ぐか: 経路を足したイシューでは、手元で `core/tests/test_I446_cross_api_tenant_isolation.py` も流す（retro で手順への反映を判断する）
- 確かめた結果: `pytest core/tests/test_I446_cross_api_tenant_isolation.py problems/tests/test_I541_subject_edit_delete.py` 129 passed。`-k deletion` で足した 2 件の確かめが動いたことを確かめた（2 passed）

### 2026-12-10 fix-loop: コードレビューの止める指摘 F1・F2
- なぜ失敗したか: F1 は、更新で古くなるキャッシュを科目の一覧だけと見ていて、科目名を含む問題一覧のキャッシュを消していなかった。F2 は、確認のダイアログに「処理中は閉じない」を入れていなかった（閉じると親が部品を外し、onDeleted が呼ばれない）
- 何を変えたか: F1 は `perform_update` で、確定の後に `invalidate_problem_dependent_caches(subject_id)` を呼ぶ（TC-B23）。F2 は削除の通信中に `close` を何もしないようにし、「キャンセル」を押せなくした（TC-F10）
- セキュリティ上の考慮点: どちらも表示が古い・残るだけで、認可・組織の境界への影響は無い
- 次回どう防ぐか: 応答をキャッシュする API が返す項目の元（ここでは科目名）を変える処理を足すときは、その API のキャッシュも消す。破壊的な操作の確認のダイアログは、処理中に閉じられないようにする
- 確かめた結果: 直す前に TC-B23・TC-F10 が落ちることを確かめた（失敗注入）。直した後 pytest（I541・I104・I446）135 passed、Vitest（削除のダイアログ・2 画面）13 passed、ESLint エラーなし

### 2026-12-10 fix-loop: マージ依頼の後のユーザーの確認（U1 欄の下の誤り・U2 スマホの幅）
- なぜ失敗したか: 保存の失敗を呼び出し側がトーストに出す作りで、フォームの部品がサーバーの欄の誤りを受け取る道が無かった。計画の手動テストに幅の狭い画面の項目が無く、一覧の操作の列が 390px で切れていた
- 何を変えたか: `SubjectFormDialog` が保存を待ち、`fieldErrorsFrom` で欄の誤りを欄の下に出す（TC-F11）。2 画面は Promise を返すだけにした（`any` の onError も消えた）。sm 未満では一覧の説明・登録日の列を隠す（画面確認 list-mobile-a-11.png）
- セキュリティ上の考慮点: なし（表示の場所だけ。文はサーバーの決まった文）
- 次回どう防ぐか: 画面を変えるイシューの画面確認では、スマホの幅（390px）も撮る（retro で手順への反映を判断する）
- 確かめた結果: 直す前に TC-F11 が落ちることを確かめた（失敗注入）。直した後 Vitest（科目まわり 4 ファイル）17 passed・型エラーなし・ESLint エラーなし。画面は Playwright MCP で確かめた

### 2026-12-10 fix-loop: コードレビューの止める指摘 F8
- なぜ失敗したか: 保存をダイアログの中で待つ形にしたとき、削除のダイアログと同じ「処理中は閉じない」を入れなかった。閉じると、後から届いた結果が次に開いたフォームに出る
- 何を変えたか: `SubjectFormDialog` は保存の通信中（isSubmitting）に閉じず、「キャンセル」を押せなくした（TC-F12）
- セキュリティ上の考慮点: なし（表示の取り違えだけ）
- 次回どう防ぐか: 処理を待つダイアログは「処理中は閉じない」をそろえる（削除・追加・編集で同じ形になった）
- 確かめた結果: 直す前に TC-F12 が落ちることを確かめた。直した後 Vitest（科目まわり 4 ファイル）18 passed・型エラーなし・ESLint エラーなし
