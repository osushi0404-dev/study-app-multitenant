# I540 自動テスト: 通常のクイズを最後まで解いたら結果のまとめを出す

実行コマンド（例）: `docker compose exec backend pytest problems/tests/test_I540_quiz_complete.py` / `docker compose exec frontend npx vitest run src/pages/__tests__/QuizSession.complete.test.tsx`（どちらも CI が PR ごとに流す。手元では関係するファイルだけ流す）

結果:
- backend: 2026-12-10 手元で `test_I540_quiz_complete.py`・I166・I466・I452・I078 ほか next_problem を呼ぶテストを流して全件合格（直す前のコードで TC-01・TC-02・TC-04 が落ちることを確かめた）。正は CI
- frontend: 2026-12-10 手元で `src/pages/__tests__/QuizSession*` の 6 ファイル 37 件が合格（直す前のコードで TC-10〜TC-13・TC-15・TC-16 が落ちることを確かめた）。正は CI
- e2e: CI で流す（手元では流していない）

## backend（pytest）: `backend/problems/tests/test_I540_quiz_complete.py`（新規）

準備: 組織 A の利用者 `user_a`、組織 A の科目 `subject_a`（問題 2 問 `p1`・`p2`、選択肢の 1 つ目が正解）、問題 0 問の科目 `empty_a`、組織 B の利用者 `user_b`。回答は `POST /api/quiz/<id>/submit_answer/`（`problem_id`・`selected_choice_ids`）で送る。

| TC | 対象 | 手順 | 期待値 |
|---|---|---|---|
| TC-01 | AC4・AC1 再発防止 | `user_a` が `POST /api/quiz/ {"subject": subject_a.id}` で回を始め、`next_problem` で出た 2 問に順に答える（1 問目だけ正解）。その後 `GET /api/quiz/<id>/next_problem/` | 200。本文が `{"quiz_complete": True, "total_problems": 2, "completed_problems": 2, "correct_answers": 1}` と一致（`id`・`is_review_mode` の鍵は無い）。今のコードでは既出の問題が返り落ちる |
| TC-02 | AC4（苦手を優先） | `{"subject": subject_a.id, "mode": "weak"}` で始め、TC-01 と同じく全問に答えて `next_problem` | 200。本文が `{"quiz_complete": True, "total_problems": 2, "completed_problems": 2, "correct_answers": 1}` |
| TC-03 | AC5（問題の無い科目） | `{"subject": empty_a.id}` で始めて `next_problem` | 404。本文が `{"error": "No problems available in this subject"}` |
| TC-04 | 途中の問題 | TC-01 の回で 1 問だけ答えて `next_problem` | 200。`id` が答えていない問題の ID。本文に `is_review_mode` の鍵が無く、`quiz_complete` の鍵も無い。`total_problems_in_subject == 2` |
| TC-05 | AC6（他の組織） | TC-01 の全問に答えた回に、`user_b` で `GET /api/quiz/<id>/next_problem/` | 404 |
| TC-06 | AC6（認証なし） | TC-01 の回に、認証なしで `GET /api/quiz/<id>/next_problem/` | 401 |
| TC-07 | AC3（終えた回） | TC-01 の回で全問に答え、`POST /api/quiz/<id>/end/` → `GET /api/quiz/<id>/` → `GET /api/quiz/<id>/next_problem/` | end は 200 で `is_active` が False。詳細は 200 で `is_active` False・`ended_at` が null でない。次の問題は 400 `{"error": "Session is not active"}` |
| TC-08 | 既存のテストの直し（AC4） | 出し直しを前提にした既存のテストを、答え終えた応答に合わせて直す: `problems/tests/test_I166_quiz_tenant_isolation.py` の TC-04（全問に答えた後は `quiz_complete` で、他の組織の問題の ID を返さない）・TC-12（他の組織への過去の回答があっても、自組織を全部答えたら `quiz_complete`。`extra_own` の 2 つの場合とも）／`problems/tests/test_I466_weak_mode.py` の TC-11・TC-17（`is_review_mode` の確かめを外す）・TC-13（全問の後は `quiz_complete`）・TC-13b（出し直しが無くなるので消す）／`studylogs/tests/test_I452_quiz_review.py` の `_run_review`（`is_review_mode` の確かめを外す）・`test_normal_session_keeps_serving`（全問の後は 200 で `quiz_complete` が True・`review_complete` の鍵が無い）／`problems/tests/test_I078_is_correct_exposure.py` の `test_next_problem_does_not_expose_is_correct`（答え済みの準備の回でなく、新しく始めた回で出題させる・計画変更記録） | 直したテストがすべて通る |

## frontend（Vitest）: `frontend/src/pages/__tests__/QuizSession.complete.test.tsx`（新規）

準備: 既存の `QuizSession.review.test.tsx` と同じ形（`vi.mock('../../services/api')`・`react-router-dom` の `useNavigate`／`useParams`／`useSearchParams` の差し替え）。回は `total_problems: 2`、問題は複数選択（「回答する」で送る）。

| TC | 対象 | 手順 | 期待値 |
|---|---|---|---|
| TC-10 | AC1・AC2・AC3 再発防止 | `?subject=1` で始め、1 問目に答える（正解）→「次の問題」→ 2 問目に答える（不正解・応答の `session` は `answered_problems: 2, correct_answers: 1`）→「結果を見る」を押す（`next_problem` は `{quiz_complete: true, total_problems: 2, completed_problems: 2, correct_answers: 1}` を返す） | 2 問目の後に「結果を見る」のボタンがあり「次の問題」のボタンが無い。押した後、`POST` が `/api/quiz/s1/end/` へ 1 回送られる。見出し「クイズ完了！」・「50%」・正解 1・不正解 1・問題数 2 が出る。「もう一度挑戦」「ダッシュボードへ」のボタンがある。今のコードでは「結果を見る」が無く落ちる |
| TC-11 | AC3（終える要求の失敗） | TC-10 と同じ流れで、`/end/` だけ失敗（reject）させる | 「クイズ完了！」と「50%」が出る |
| TC-12 | AC1（苦手を優先） | `?mode=weak&subject=1` で TC-10 と同じ流れ | 「結果を見る」→「クイズ完了！」が出て、`/api/quiz/s1/end/` が送られる |
| TC-13 | AC1（分母は答えた数）再発防止 | `useParams` が `{id: 's1'}` を返す形で、`GET /api/quiz/s1/` が `{total_problems: 10, answered_problems: 4, correct_answers: 3, is_active: false}` を返す回を開く | 「75%」・正解 3・不正解 1・問題数 10 が出る。今のコードでは「30%」・不正解 7 で落ちる |
| TC-14 | AC5（中断・終了は今のまま） | (a) 1 問目に答える前に「中断」を押す (b) 別の描画で 1 問目に答えた後（`answered_problems: 1`）に「終了」を押す | どちらも `navigate('/dashboard')` が呼ばれ、`/end/` への `POST` が 0 回。(b) では「次の問題」のボタンがあり「結果を見る」のボタンが無い |
| TC-15 | AC2（もう一度挑戦） | TC-10 の完了の画面で「もう一度挑戦」を押す | `POST /api/quiz/` が `{subject: '1'}` と `Idempotency-Key` のヘッダー付きで送られ、新しい回の最初の問題文が出る |
| TC-15b | AC2（ダッシュボードへ） | 終えた回（`answered_problems: 2, correct_answers: 1`）の完了の画面で「ダッシュボードへ」を押す | `navigate('/dashboard')` が呼ばれる |
| TC-16 | AC3（開き直した有効な回） | `useParams` が `{id: 's1'}` を返す形で、`GET /api/quiz/s1/` が `{total_problems: 2, answered_problems: 2, correct_answers: 2, is_active: true}`、`GET /api/quiz/s1/next_problem/` が `quiz_complete` の応答を返す | `/api/quiz/s1/end/` が送られ、「クイズ完了！」・「100%」が出る。問題文は出ない |

既存のテストのデータの直し: `QuizSession.review.test.tsx:53`・`QuizSession.weak.test.tsx:56` の `is_review_mode: false` を消す（型から消すため）。既存の `QuizSession.test.tsx` の「問題番号が正しく表示される」（`問題 1 / 10`）は変えずに通ること。

## e2e（Playwright）: `e2e/tests/quiz-session.spec.ts`

| TC | 対象 | 手順 | 期待値 |
|---|---|---|---|
| TC-20 | AC1・AC2 | 利用者 A でダッシュボードから「クイズを始める」（E2E Quiz Subject・問題 1 問）→ 1 つ目の選択肢（正解）を押す →「結果を見る」を押す →「ダッシュボードへ」を押す | 答えた後に「結果を見る」のボタンが出る。押すと「クイズ完了！」と「100%」が出て、「もう一度挑戦」「ダッシュボードへ」のボタンがある。「ダッシュボードへ」で URL が `/dashboard` になる |

## 決定論ゲート（自動実走）
<!-- 決定論ゲートは無し。守る振る舞いは pytest・Vitest・E2E が CI で確かめる（plan_I540 の 6）。 -->

## 実行記録
- 2026-12-10 test-gate: `bash scripts/claude/gate-check.sh I540` exit 0（GATE_CHECK: OK）。pytest・Vitest・E2E は CI が 2e6f01c6 で成功（review-gate の CI_WAIT: OK）。決定論ゲートは無し
