# I540 計画書: 通常のクイズを最後まで解いたら結果のまとめを出す

## 基本情報
- **計画書ID**: plan_I540
- **関連イシュー**: #540
- **Draft PR**: #750
- **作成根拠資料**: docs/issues/open/I540.md（起点イシュー・GitHub #540 の本文の写し）
- **実装後評価**: docs/reviews/open/I540_review.md
- **作成日**: 2026-12-10

## 1. 背景/目的
- 通常のクイズ・苦手を優先のクイズを最後の問題まで答えても、ボタンは「終了」だけで、押すとダッシュボードへ戻る。その回の結果（正答率・正解数・問題数）が見られない
- 目的: 最後の問題に答えたら「結果を見る」から回を終えて「クイズ完了！」の画面を出し、「もう一度挑戦」か「ダッシュボードへ」を選べるようにする。あわせて、全問に答えた後に既出の問題を出し直す仕組み（正しく動いていない）を無くす（設計確認メモ）

### 調査結果
**原因の概要**: 結果の画面はあるが、終わった回を開き直したときにしか出ない作りで、答えている流れからつながっていない。また、通常のクイズは最後に回を終える要求を送らないので、回が「途中」のまま残る。

**詳細**:
1. 結果の画面（「クイズ完了！」）は `frontend/src/pages/QuizSession.tsx:343`〜`:421`。出る条件は `sessionComplete` で、立てるのは `loadSession`（`:190`〜`:193`・`is_active` が偽の回を開いたとき）と、今日の復習の終わり（`:98`〜`:108`・別の画面 `reviewResult`）だけ
2. 答えた後のボタン（`:603`〜`:623`）: 「次の問題」は `isReviewSession || session.answered_problems < session.total_problems` のときだけ出る。通常のクイズの最後の問題の後は「終了」（`navigate('/dashboard')`）だけ
3. サーバーの次の問題（`backend/problems/services/quiz_service.py:103` の `get_next_problem`）は、通常・苦手を優先の回で未回答が無くなると、既出の問題から選んで返す（`is_review_mode=True`）。しかし回答の API（`backend/problems/views.py:788`〜`:792`）は同じ回で答えた問題を「Problem already answered」の 400 で断る。出し直しの流れは答えられない問題を出していた（2026-11-17 のコメント）
4. 回を終える API（`backend/problems/views.py:855` の `end`）はモードによらず使える（`is_active=False`・`ended_at` を入れる。終わった回への 2 回目は 400）
5. 完了の画面の正答率は `correct_answers / total_problems`（`:344`〜`:346`）。新しい回を始めると前の有効な回は終わる（`quiz_service.py` の `start_session` の `update(is_active=False)`）ので、途中までの回を開き直すと低く出る（例: 10 問中 4 問答えて 3 問正解 → 30%）。不正解の数も `total_problems - correct_answers`（`:377`）で、答えていない問題まで不正解に数えている
6. `next_problem` の応答は OpenAPI（`backend/openapi.yaml`）に載っていない（`grep next_problem` が 0 件）。応答の形を変えても OpenAPI と画面の型の作り直しは要らない
7. 出し直しの値（`is_review_mode`・周の数）の使い手（grep `is_review_mode|currentRound|problemInRound|周目|既出問題`）:
   - backend: `views.py:754`・`quiz_service.py`、テスト `problems/tests/test_I166_quiz_tenant_isolation.py`（TC-04・TC-12）・`problems/tests/test_I466_weak_mode.py`（TC-11・TC-13・TC-13b・TC-17）・`studylogs/tests/test_I452_quiz_review.py`（`_run_review`・`test_normal_session_keeps_serving`）
   - frontend: `pages/QuizSession.tsx`・`hooks/useQuizDisplayStats.ts`・`types/quiz.ts`（`Problem.is_review_mode`・使われていない `QuizProgress`）、テストのデータ `pages/__tests__/QuizSession.review.test.tsx:53`・`QuizSession.weak.test.tsx:56`
8. 同じファイルを触る #471（部品とフックに分ける）・#536（選択肢のまとまりの名前）は 2026-12-10 時点で OPEN・未着手。先に入ったほうに後のほうが合わせる（このイシューは待たない）

## 2. 受け入れ条件
- [ ] AC1: 通常のクイズ・苦手を優先で最後の問題に答えると「結果を見る」が出て（「次の問題」は出ない）、押すと「クイズ完了！」の画面に、その回の正答率・正解数・不正解数・問題数が出る。正答率は「正解数 ÷ 答えた数」（答えた数が 0 なら 0%）、不正解数は「答えた数 − 正解数」
- [ ] AC2: 完了の画面から「もう一度挑戦」（同じ科目・同じ種類で新しい回が始まり、最初の問題が出る）と「ダッシュボードへ」（`/dashboard` へ移る）を選べる
- [ ] AC3: 最後まで解いた回は終わった回として記録される（回を終える要求が送られる）。回を終える要求が失敗しても完了の画面は出る。全問に答えた回を開き直しても続きの問題は出ず、完了の画面が出る
- [ ] AC4: 全問に答えた回で次の問題を求めても、既出の問題は出し直されない（サーバーは「回の問題を答え終えた」ことと回の数を返す）。「既出問題から再度出題しています」の通知・表示と「○周目」の表示は出ない
- [ ] AC5: 答える前の「中断」と、途中の問題の後の「終了」は今と同じく `/dashboard` へ移るだけで、回を終える要求を送らない。問題が 1 問も無い科目では今と同じく「この科目には問題が登録されていません」でダッシュボードへ戻る
- [ ] AC6: 他の組織の利用者は、この回の次の問題（答え終えたことの応答を含む）を取れない（404）。ログインしていなければ 401

## 3. 影響範囲
- Backend: `backend/problems/services/quiz_service.py`（`NextProblem`・`get_next_problem`）・`backend/problems/views.py`（`next_problem` の応答）。テスト: `backend/problems/tests/test_I540_quiz_complete.py`（新規）・`backend/problems/tests/test_I166_quiz_tenant_isolation.py`・`backend/problems/tests/test_I466_weak_mode.py`・`backend/studylogs/tests/test_I452_quiz_review.py`
- Frontend: `frontend/src/pages/QuizSession.tsx`・`frontend/src/hooks/useQuizDisplayStats.ts`・`frontend/src/types/quiz.ts`。テスト: `frontend/src/pages/__tests__/QuizSession.complete.test.tsx`（新規）・`frontend/src/pages/__tests__/QuizSession.review.test.tsx`・`frontend/src/pages/__tests__/QuizSession.weak.test.tsx`
- E2E: `e2e/tests/quiz-session.spec.ts`
- DB: なし（モデル・マイグレーションの変更なし）
- Config/Infra: なし。OpenAPI（`backend/openapi.yaml`）・画面の型（`frontend/src/types/api/schema.d.ts`）は変わらない（`next_problem` の応答はシリアライザーの定義に無く OpenAPI に載っていない・調査結果 6）

## 4. 変更点一覧（具体）

### 修正アプローチ
- サーバーが「この回の問題を答え終えた」を返す形を、今日の復習（`review_complete`）にそろえて通常・苦手を優先にも足す。画面は「結果を見る」を押したら次の問題を求め、答え終えた応答を受けたら回を終える要求を送って完了の画面を出す（今日の復習と同じ流れ）。こうすると、開き直した回・途中で問題が増減した回でも、サーバーの答えだけで終わりが決まる
- 出し直しの仕組み（既出の問題から選ぶ部分・`is_review_mode`・通知・周の表示）を消す
- 完了の画面の数は答えた数をもとに出す

### 4-1. サーバー: 全問に答えたら「答え終えた」を返す（AC4・AC3・AC6）
- `backend/problems/services/quiz_service.py`
  - `NextProblem` から `is_review_mode` を消す（`problem`・`total_problems_in_subject`・`is_weak_fallback` の 3 つ）
  - `get_next_problem`: 未回答の問題が無ければ `problem=None` で返す（既出の問題から選ぶ部分 `:146`〜`:168` を消す）。`total_problems_in_subject` は科目の出題対象の数のまま（0 なら「問題が無い科目」、1 以上で `problem=None` なら「答え終えた」）。docstring を直す
  - 今日の復習の分岐は変えない
- `backend/problems/views.py` の `next_problem`
  - 今日の復習の `review_complete` の分岐はそのまま
  - 追加: `not picked.problem and picked.total_problems_in_subject > 0` のとき 200 で次を返す（形は今日の復習の応答にそろえ、鍵だけ変える）:
    ```python
    return Response({
        'quiz_complete': True,
        'total_problems': session.total_problems,
        'completed_problems': session.completed_problems,
        'correct_answers': session.correct_answers,
    })
    ```
  - `not picked.problem`（科目に問題が無い）の 404 `{'error': 'No problems available in this subject'}` は今のまま
  - `response_data['is_review_mode'] = ...` の行を消す
  - 権限・組織の絞り込みは変えない（`QuizSessionViewSet`（`views.py:659`）の `permission_classes = [permissions.IsAuthenticated]` と、`get_queryset` の `QuizSession.objects.for_user(user)`（`:668`）で絞った `get_object()`。他の組織・他人の回は 404）

### 4-2. 画面: 最後の問題の後の「結果を見る」と完了の画面へのつなぎ（AC1・AC2・AC3・AC5）
- `frontend/src/pages/QuizSession.tsx`
  - 答えた後のボタン: 「次の問題」／「結果を見る」のボタンをモードによらず出す。文言は `session.answered_problems >= session.total_problems` なら「結果を見る」、そうでなければ「次の問題」（今の `isReviewSession &&` の条件を外す）。押したときの動きは今と同じ `handleNextQuestion`（次の問題を求める）
  - `loadNextProblem`: 応答に `quiz_complete` があれば、回を終える要求 `apiClient.post('/api/quiz/<id>/end/')` を送り（失敗は `console.error` だけで、完了の画面は出す。今日の復習と同じ扱い）、`setSessionComplete(true)` で完了の画面を出す。完了の画面は `session` の状態（答えたときの応答で更新済み）の数を使う。開き直した回では `loadSession` が入れた `session` を使う
  - 完了の画面の数: `answered = session.answered_problems`、正答率 `answered > 0 ? Math.round(session.correct_answers / answered * 100) : 0`、不正解 `answered - session.correct_answers`、問題数 `session.total_problems`（ラベルは今のまま「正答率」「正解」「不正解」「問題数」）
  - 出し直しの片付け: `isReviewMode`・`isReviewModeRef` の状態、トースト「全問題を解き終えました…」、通知「全○問を解き終えました。既出問題から再度出題しています。」、「○周目」の Chip を消す。使わなくなった import（`useLayoutEffect`・`toast.success` の呼び出しが無くなっても `toast` は他で使う）を整える
  - 「中断」（答える前）と「終了」（答えた後）は今のまま `navigate('/dashboard')`
- `frontend/src/hooks/useQuizDisplayStats.ts`
  - 周の計算を消し、返す値を `displayAnsweredProblems`・`displayCorrectAnswers`・`problemNumber`（`displayAnsweredProblems + 1`）・`progressPercentage` にする。分母は今と同じ `totalProblemsInSubject || session.total_problems`（0 なら 0%）、`progressPercentage` は 100 を上限にする
  - 画面の「問題 N / M」は `problemNumber` を使う（今の `problemInRound` の置き換え）
- `frontend/src/types/quiz.ts`
  - `Problem.is_review_mode` を消す。使われていない `QuizProgress`（周の型）を消す
  - 次の問題の応答の「答え終えた」の形を型にする: `interface QuizCompleteResponse { quiz_complete: true; total_problems: number; completed_problems: number; correct_answers: number }`（`loadNextProblem` で `response.data?.quiz_complete` を見る）

### 4-3. テスト（6 節）
- 出し直しを前提にした既存のテストを、答え終えた応答に合わせて直す（調査結果 7 の一覧）

## 5. 実装手順（ステップ）
1. サーバー: 再発防止のテスト `backend/problems/tests/test_I540_quiz_complete.py` を先に書き、今のコードで TC-01・TC-02 が落ちることを確かめる → 4-1 を直す → 既存のテスト（I166・I466・I452）を直す → TC-01〜TC-07・TC-08
2. 画面: `frontend/src/pages/__tests__/QuizSession.complete.test.tsx` を先に書き、今のコードで TC-10・TC-13 が落ちることを確かめる → 4-2 を直す → 既存のテストのデータ（`is_review_mode`）を直す → TC-10〜TC-16
3. E2E: `e2e/tests/quiz-session.spec.ts` に最後まで解く流れを足す → TC-20
- 依存: ステップ 2 はステップ 1 の応答の形（`quiz_complete`）に頼るが、画面のテストは API を差し替えるので並行してよい。ステップ 3 は 1・2 の後
- 実装後のサービスの再起動は要らない（ファイルの削除・設定の変更なし。開発のサーバーは自動で読み直す）

## 6. テスト計画
### 自動
- backend（pytest・CI）: TC-01〜TC-08（`docs/tests/open/I540_auto_test.md`）。必ず書くテスト（Django 規約 §13）のうち、変える action は `next_problem` だけ: 認証なし 401（TC-06）・他の組織 404（TC-05）・入力の誤り（`next_problem` は入力を取らない。終わった回は 400・TC-07）・0 件（問題の無い科目の 404・TC-03）・正常（TC-01・TC-02・TC-04）
- frontend（Vitest・CI）: TC-10〜TC-16。API は既存の画面のテストと同じ `vi.mock('../../services/api')`（MSW への移行は #511 の範囲・規約 §16）
- E2E（Playwright・CI）: TC-20
- 決定論ゲート（review-gate で流す grep 等）: 無し（守る振る舞いは pytest・Vitest・E2E が CI で確かめる）
### 手動
- Claude が Playwright MCP で、開発の画面を最後の問題まで解き、完了の画面の見た目と「もう一度挑戦」「ダッシュボードへ」を確かめる（`docs/tests/open/I540_manual_test.md`）。人の手動テストは無し

## 7. ロールバック
- PR の revert だけで戻る（DB・設定の変更なし）。戻すと、全問に答えた回で既出の問題が出し直される前の動き（答えると 400）に戻る

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 回を始めた後に科目の問題が増えると、`answered_problems >= total_problems` で「結果を見る」を出しても、サーバーは未回答の新しい問題を返す（ボタンの文言と動きが食い違う） | 終わりの判定はサーバーの応答（`quiz_complete`）だけで決めるので、問題が出ればそのまま答えられる（データは壊れない）。文言の食い違いは使い勝手の細部 | 受け入れ（幹を先に・I708。データを失わない・他の環境に及ばない） |
| R2: 回を終える要求が失敗すると、回が有効のまま残る | 完了の画面は出す。開き直すと次の問題を求め、`quiz_complete` を受けて回を終える要求をもう一度送り、完了の画面を出す（AC3・TC-16） | 回避 |
| R3: 今日の復習の流れを壊す | 今日の復習の分岐（`review_complete`・`reviewResult`）は変えない。既存の `QuizSession.review.test.tsx`・`test_I452_quiz_review.py` を流す | 回避 |
| R4: E2E の利用者 A を他の spec と共有しており、同時に別の回を始めると、この回が終わって回答が 400 になる | 既存の E2E と同じ条件（新しいリスクではない） | 受け入れ（既存と同じ・データを失わない） |
| R5: #471・#536 と同じファイルを触り、後に入るほうで衝突が出る | 先に入ったほうに後のほうが合わせる（このイシューは待たない）。衝突は取り込みのときに直す | 受け入れ（コードの衝突だけで、データ・他の環境に及ばない） |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 全問に答えた後の出し直しの仕組みは無くす（サーバーの `get_next_problem` の既出の問題から選ぶ部分・`is_review_mode`、画面のトースト・通知・「○周目」）。解き直しは完了の画面の「もう一度挑戦」で新しい回を始める（ユーザーの回答・2026-12-10）
- 苦手を優先（mode=weak）も同じ流れにする／正答率の分母は答えた数（0 なら 0%）／完了の画面は既にある「クイズ完了！」を使い「もう一度挑戦」は今と同じ／#471・#536 との順番は計画で確かめる（grill-me で Claude が決めてイシューに記録）
- 回を終える要求が失敗してもまとめは出す（イシューの解決方針）
- 「中断」「終了」は今のまま（イシューの解決方針・AC5）

Claude が決めた（技術的な選択と理由）:
- 終わりの判定をサーバーの応答（`quiz_complete`）にする: 今日の復習と同じ流れになり、画面の数（`total_problems` は回の開始時の数）と科目の今の問題数がずれても、サーバーの判定で正しく終わる。開き直した有効な回（終える要求が失敗した回）も同じ道で完了の画面に行ける。画面だけで `answered >= total` を見て終える案は、開き直した回で次の問題を求めたときの扱いが別に要るので採らない
- 応答の鍵は `quiz_complete`（今日の復習の `review_complete` と分ける）: 今日の復習の画面・テストを変えずに済み、復習でない回を `review_complete` と呼ぶ食い違いを作らない。数の鍵（`total_problems`・`completed_problems`・`correct_answers`）は今日の復習の応答と同じにする
- 状態コードは 200: 答え終えたのは正常な状態で、問題の無い科目の 404 と区別する（画面は 404 で「この科目には問題が登録されていません」を出してダッシュボードへ戻すので、404 にすると誤った案内になる）
- 不正解数を「答えた数 − 正解数」にする: 正答率の分母（答えた数）と数を合わせる。問題数は回の問題数（`total_problems`）のまま、ラベルも今のまま（画面の文言は変えない）
- 「結果を見る」の文言は今日の復習の最後と同じ（既存の文言をそろえて使う。新しい文言を作らない）
- 使われていない `QuizProgress` 型を消す: 周の表示を消すのに合わせた片付け（grep で使い手が無いことを確かめた・調査結果 7）
- 組織の境界: `next_problem` の取り方（`get_object()` で本人の回に絞る）と出題の候補（`tenant_scope.available_problems`）は変えない。答え終えた応答に出すのは本人の回の数だけで、他の組織の値は混ざらない（TC-05 で他の組織の 404 を確かめる）
- 一覧 該当: `docs/reviews/backlog/` の `FILE=-` の行（I223 B1〜B4・I224 F9）はどれもハーネスの GitHub・計測の話で、このイシューの変更と関係しない: 残す — 範囲外。実装対象のファイルに当たる行は無し

セキュリティ・ベストプラクティス:
- 入力: `next_problem` は入力を取らない（URL の回の ID は `get_object()` が本人の回に絞る）。新しい入力は無い
- 認証・認可: 変えない（`IsAuthenticated`・本人の回だけ）。TC-05・TC-06 で確かめる
- 機密データ: 応答に足すのは本人の回の数だけ。答え終えた応答に問題文・正解は入れない
- XSS 等: 画面に出すのは数だけ。`dangerouslySetInnerHTML` を使わない
- 依存: 追加・更新なし（pip-audit・npm audit の対象の変化なし）
- 検査の水準: bandit は MEDIUM 以上を直す（LOW は `# nosec` で抑える）、npm audit は high/critical を直す。今回の変更で新しい指摘は想定しない（CI で確かめる）

要件適合性: 範囲は受け入れ条件の中（出し直しの削除は設計確認メモで範囲に入れた）。ステータスの遷移は「有効 → 終わった」（`end`）だけで、今と同じ。境目: 問題 0 問の科目（404 のまま）・答えた数 0 の完了（0%）・終わった回への次の問題（400 のまま）

設計品質: View は応答の組み立てだけ（判定はサービスの `get_next_problem`）。null の扱い: `problem=None` の意味を `total_problems_in_subject` で分ける（0 = 問題が無い・1 以上 = 答え終えた）。新しい定数のハードコードは無し

P3/P5/P8 影響なし（DB 変更・外部 API・非同期処理・新しいインフラ無し）。P9 影響なし（個人情報・テナントデータの扱いを変えない。応答は本人の回の数だけ）

Danger Ops: 無し

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| R1: 回の途中で科目の問題が増えたとき、「結果を見る」の文言と次の問題が出る動きが食い違う | #751 | 幹を先に（I708）。データは壊れず、答えられる。使い勝手の細部 |
| 途中で「終了」した回が有効のまま残り、次に新しい回を始めるまで終わらない（開き直すと続きが出る今の動き） | #751 | 幹を先に（I708）。イシューで「今のまま残す」と決まっている。終え方の作り込みは後 |
| 完了の画面の「もう一度挑戦」「ダッシュボードへ」の文字が、スマホの幅（375px）で 2 行に折り返す（はみ出しはしない） | #751 | 幹を先に（I708）。既存の画面の見た目の細部 |
| 開発の画面で `frontend/src/components/ImageModal.tsx:48`（`CloseIcon`）が React の「type is invalid」の警告をコンソールに出す（クイズの画面を開くたび） | #751 | 今回変えていない既存の部品の不具合（I540 の前から出る）。範囲外 |

## 13. 性能・UX設計
- 性能: 次の問題の取り方は今と同じかそれより少ない（既出の問題から選ぶ問い合わせが無くなる）。N+1 の変化なし
- 読み込み中: 「結果を見る」を押した後は、今の `loadNextProblem` と同じく読み込み中の表示（`CircularProgress`）を出す
- エラー: 次の問題の取得の失敗は今のトースト「問題の読み込みに失敗しました」。回を終える要求の失敗は完了の画面を出す（R2）
- 空: 問題 0 問の科目は今のまま（AC5）
- 破壊的操作: なし（回を終えるのは結果を見るための操作で、記録は消えない）
- 画面の配置: 完了の画面は既にある「クイズ完了！」の配置のまま（正答率の大きな数字 → 正解・不正解・問題数 → 「もう一度挑戦」「ダッシュボードへ」）。答えた後のボタンの並びは今と同じ「終了」（左）・「次の問題／結果を見る」（右）
- アクセシビリティ: ボタンは MUI の `Button`（キーボードで押せる）。文言のあるボタンなので `aria-label` は要らない

## 14. 学習効果設計
- 効果: 回の終わりに正答率と正解・不正解の数を見せ、続けて「もう一度挑戦」で解き直せる（品質基準 C1。次に何をやるかを決める手がかり）
- 指標: 正答率は答えた数で割る（途中で終えた回を低く見せない）
- 出題順・間隔反復は変えない（今日の復習・苦手を優先の並べ方はそのまま）

## 計画変更記録
- 2026-12-10 plan-review: 計画書の記載: [R4 の「不安定になったら #706 に同梱して見る」] → 採った方法: 文言を外した — 理由: 計画レビューの Warning（後に回す項目の表に無い条件付きの行き先）。仮定の話で今は起きていない。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-10 implement: 計画書の記載: [既存のテストの直しは I166・I466・I452]（調査結果 7・TC-08） → 採った方法: `backend/problems/tests/test_I078_is_correct_exposure.py` の `test_next_problem_does_not_expose_is_correct` も直した（答え済みの準備の回でなく、新しく始めた回で出題させる） — 理由: 調査結果 7 の grep は `is_review_mode` などの名前だけを探し、答え済みの回の出し直しに頼るこのテストを拾えなかった。確かめる中身（出題の応答に is_correct が無い）は変えない。計画レビューのやり直し: 不要（既存のテストの準備の直しだけで、方式・範囲・受け入れ条件は変えない）
- 2026-12-10 implement: 計画書の記載: [`interface QuizCompleteResponse` を `types/quiz.ts` に足す] → 採った方法: 足さず、`loadNextProblem` で `response.data?.quiz_complete` を見るだけにした — 理由: 次の問題の応答（`response.data`）は今の画面で型が付いておらず（今日の復習の `review_complete` も同じ読み方）、型を足しても使う場所が無く使われない型になる。応答に型を付け直すのは #471（部品とフックに分ける）の範囲。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件は変えない）
- 2026-12-10 implement: 計画書の記載: [TC-15 で「もう一度挑戦」と「ダッシュボードへ」を確かめる] → 採った方法: 「ダッシュボードへ」を TC-15b に分けた — 理由: 1 つの描画で 2 つのボタンを押せないため（テストの分け方だけ）。計画レビューのやり直し: 不要
- 2026-12-10 implement: 計画書の記載: [後に回す項目は 2 行] → 採った方法: 画面の確かめで見つけた 2 件（完了の画面のボタンの文字がスマホの幅で折り返す・開発の画面で `ImageModal.tsx:48` の `CloseIcon` が「type is invalid」の警告を出す）を後に回す項目に足した — 理由: どちらも今回変えていない既存の見た目・部品の話で、AC（はみ出さない・数が出る）は満たす。計画レビューのやり直し: 不要

## レビュー結果
- [20261210_1057 判定: ✅ 完了](../../reviews/closed/I540_plan_review_20261210_1057.md)
